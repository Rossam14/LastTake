"""Cut the video: drop the bad takes Claude chose, tighten the pauses, render cut.mp4, transcribe it.

  uv run tools/cut.py projects/<p> [--pace natural|tight|none] [--speed 1.1]

Reads projects/<p>/cuts.wanted.json if it exists (no file = only the pauses are tightened):

  {
    "drop": [
      {"from": 0,     "to": 3.52,  "why": "\"Okay, so\" before the first take"},
      {"from": 6.16,  "to": 7.12,  "why": "false start: \"I've been using this serum for two weeks and my\""},
      {"from": 26.4,  "to": 28.64, "why": "\"Wait, let me redo that\""}
    ],
    "end_after": 30.9
  }

  Times are in source.mp4, read from sheet.txt. "from" = the END of the last good word before the bad part (0 = from
  the very start); "to" = the START of the next good word. "end_after" (optional) = the end of the last good word, when
  the creator keeps talking after the take. Each edge is moved into the nearest silence, so a cut never lands inside a
  word, and leaves a short natural pause.

Pace (project.json "pace", or --pace):
  natural  pauses over 0.6 s become 0.35 s   (default: sounds like a person, not a machine)
  tight    pauses over 0.25 s become 0.18 s  (fast jump-cut style)
  none     only pauses over 3 s are shortened, to 0.8 s

Speed (project.json "speed", or --speed): 1.1 plays the whole video 10 % faster, same voice pitch.

Voice clean-up (project.json "audio": {"clean": "light"|"strong"}): light = rumble cut + gentle levelling; strong = also
background-noise reduction and de-essing, for a noisy room (listen: it can sound processed).
Fillers (project.json "remove_fillers": true, experimental): every "um", "uh", "erm"… the engine heard is cut out.

Writes cuts.json (the ranges kept, in source time), cut.mp4, transcript.json (the words of cut.mp4, which the captions
use), and joins.txt: the words heard on each side of every cut, to check that no word is clipped and no take is
repeated. Read joins.txt before going on.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np

from common import (HOP, duration, ffmpeg, filter_script_args, levels, load_project, mmss, project_dir, read_json, rel,
                    run, silence_threshold, silences, utf8_console, write_json)
from transcribe import transcribe, fit_to_sound, write_txt

PACES = {  # max pause kept as is, then the silence kept after the last word and before the next one
    "natural": {"max": 0.6, "tail": 0.2, "lead": 0.15},
    "tight": {"max": 0.25, "tail": 0.1, "lead": 0.08},
    "none": {"max": 3.0, "tail": 0.45, "lead": 0.35},
}
OPEN_LEAD = 0.12   # s kept before the first sound
END_HOLD = 0.5     # s kept after the last sound
MIN_KEEP = 0.08    # s: a kept sliver shorter than this is dropped (a click, not speech)
FADE = 0.006       # s audio fade at every cut, so joins never click


def snap(t: float, gaps: list, db: np.ndarray, after_word: bool, tail: float, lead: float) -> tuple[float, str | None]:
    """A cut's edge moved into the silence nearest t: just after the word it leaves, or just before the word it joins."""
    side = 0 if after_word else 1
    near = [g for g in gaps if -0.5 <= g[side] - t <= 0.6]
    if near:
        g = min(near, key=lambda g: abs(g[side] - t))
        room = (g[1] - g[0]) / 2
        return round(g[0] + min(tail, room) if after_word else g[1] - min(lead, room), 3), None
    i = int(t / HOP)
    lo = max(0, i - 15)
    k = lo + int(np.argmin(db[lo:i + 15]))
    return round(k * HOP, 3), f"no silence near {t:.2f} s: cut at the quietest point ({db[k]:.0f} dB), listen to it"


def plan(P: Path, pace: dict) -> tuple[list, list, list]:
    """The ranges of source.mp4 to keep, what was dropped (and why), and notes for joins.txt."""
    src = P / "source.mp4"
    db = levels(src)
    total = round(len(db) * HOP, 3)
    gaps = silences(db, silence_threshold(db))
    wanted = read_json(P / "cuts.wanted.json", {}) or {}
    drops, notes = [], []

    for d in wanted.get("drop", []):
        why = d.get("why", "")
        if d.get("exact"):
            drops.append({"range": [float(d["from"]), float(d["to"])], "why": why})
            continue
        a, n1 = (0.0, None) if d["from"] <= 0 else snap(float(d["from"]), gaps, db, True, pace["tail"], pace["lead"])
        b, n2 = (total, None) if d["to"] >= total else snap(float(d["to"]), gaps, db, False, pace["tail"], pace["lead"])
        notes += [f"{why}: {n}" for n in (n1, n2) if n]
        if b <= a:
            notes.append(f"{why}: {d['from']}-{d['to']} snapped to nothing ({a}-{b}), skipped")
            continue
        drops.append({"range": [a, b], "why": why})

    if load_project(P).get("remove_fillers"):  # "um", "uh"… cut out where the engine heard them, edges clipped to the
        words = (read_json(P / "transcript.source.json", {}) or {}).get("words", [])  # neighbouring words
        def quietest(lo: float, hi: float) -> float:  # the engine's word edges are loose: cut where the sound dips
            i0, i1 = max(0, int(lo / HOP)), max(int(lo / HOP) + 1, int(hi / HOP))
            return round((i0 + int(np.argmin(db[i0:i1]))) * HOP, 3)
        for i, w in enumerate(words):
            if re.sub(r"[^a-z]", "", w["word"].lower()) in FILLERS:
                prev_end = words[i - 1]["end"] if i else 0.0
                nxt = words[i + 1]["start"] if i + 1 < len(words) else total
                a = quietest(max(prev_end - 0.02, 0.0), max(w["start"] + 0.08, prev_end + 0.06))
                b = quietest(max(w["end"], a + 0.05), min(nxt + 0.02, total))
                if b - a > 0.08:
                    drops.append({"range": [a, b], "why": f"filler \"{w['word']}\""})

    sound = [g for g in gaps if not (g[0] <= 0.0 and g[1] >= total)]
    first = next((g[1] for g in sound if g[0] <= 0.0), 0.0)                      # the opening silence ends here
    last = next((g[0] for g in reversed(sound) if g[1] >= total - 0.02), total)   # the closing silence starts here
    if "end_after" in wanted:
        cand = [g for g in gaps if g[0] >= wanted["end_after"] - 0.3]
        last = cand[0][0] if cand else wanted["end_after"]
    if first - OPEN_LEAD > 0.02:
        drops.append({"range": [0.0, round(first - OPEN_LEAD, 3)], "why": "opening silence"})
    end = min(total, round(last + END_HOLD, 3))
    if end < total - 0.02:
        drops.append({"range": [end, total], "why": "the end"})
    for g in gaps:
        if g[1] - g[0] > pace["max"] and g[0] > first and g[1] < last:
            drops.append({"range": [round(g[0] + pace["tail"], 3), round(g[1] - pace["lead"], 3)],
                          "why": f"pause of {g[1] - g[0]:.1f} s"})

    drops.sort(key=lambda d: d["range"][0])
    merged: list[dict] = []
    for d in drops:
        if merged and d["range"][0] <= merged[-1]["range"][1] + MIN_KEEP:
            merged[-1]["range"][1] = max(merged[-1]["range"][1], d["range"][1])
            merged[-1]["whys"].append(d["why"])
        else:
            merged.append({"range": list(d["range"]), "whys": [d["why"]]})
    for m in merged:  # a chosen cut swallows the pauses next to it: only its reason is kept
        chosen = [w for w in m.pop("whys") if w and not w.startswith("pause")]
        m["why"] = " + ".join(chosen) if chosen else "pause"
    keep, t = [], 0.0
    for d in merged:
        if d["range"][0] - t >= MIN_KEEP:
            keep.append([round(t, 3), round(d["range"][0], 3)])
        t = max(t, d["range"][1])
    if total - t >= MIN_KEEP:
        keep.append([round(t, 3), round(total, 3)])
    return keep, merged, notes


CLEAN = {  # project.json "audio": {"clean": ...}: voice clean-up applied to the whole cut
    "light": "highpass=f=80,acompressor=threshold=-21dB:ratio=2.5:attack=8:release=120",
    "strong": "highpass=f=90,afftdn=nr=12:nf=-35:tn=1,deesser=i=0.3,acompressor=threshold=-22dB:ratio=3:attack=6:release=100",
}
FILLERS = {"um", "uh", "uhm", "umm", "erm", "er", "hmm", "mm", "mhm", "ah"}


def render(src: Path, keep: list, dest: Path, speed: float, fps: int, clean: str | None = None) -> None:
    parts, labels = [], []
    for i, (s, e) in enumerate(keep):
        d = e - s
        parts.append(f"[0:v]trim={s}:{e},setpts=PTS-STARTPTS[v{i}];"
                     f"[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,afade=t=in:d={FADE},"
                     f"afade=t=out:st={max(0.0, d - FADE):.4f}:d={FADE}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    vchain = f"setpts=PTS/{speed},fps={fps}" if speed != 1 else "null"
    achain = ",".join(([f"atempo={speed}"] if speed != 1 else []) + ([CLEAN[clean]] if clean else [])) or "anull"
    tail = f"[cv][ca];[cv]{vchain}[v];[ca]{achain}[a]"
    graph = ";".join(parts) + ";" + "".join(labels) + f"concat=n={len(keep)}:v=1:a=1" + tail
    script = dest.with_suffix(".filter.txt")
    run([ffmpeg(), "-hide_banner", "-v", "error", "-stats", "-y", "-i", str(src), *filter_script_args(graph, script),
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(dest)])
    script.unlink(missing_ok=True)


def norm(w: str) -> str:
    return re.sub(r"[^a-z0-9']", "", w.lower())


def joins_report(P: Path, keep: list, dropped: list, notes: list, words: list[dict], speed: float) -> list[str]:
    lines = [f"# {P.name}: the words on each side of every cut (times in cut.mp4).",
             "# Check: no clipped word, no phrase said twice, nothing good removed. Fix cuts.wanted.json and run cut.py again.",
             ""]
    lines += [f"NOTE {n}" for n in notes]
    t, warnings = 0.0, 0
    for k in range(len(keep) - 1):
        t += (keep[k][1] - keep[k][0]) / speed
        j = round(t, 3)
        lo, hi = keep[k][1], keep[k + 1][0]
        whys = [d["why"] for d in dropped if d["range"][0] >= lo - 1e-3 and d["range"][1] <= hi + 1e-3]
        whys = [w for w in whys if w != "pause"]
        if not whys:
            continue  # pauses are many and safe; only the chosen cuts are listed
        why, rng = " + ".join(whys), [lo, hi]
        before = [w for w in words if j - 3.5 <= w["start"] < j]
        after = [w for w in words if j <= w["start"] <= j + 3.5]
        lines += ["", f"cut at {mmss(j)} (removed {rng[0]}–{rng[1]} of source.mp4: {why})",
                  f"   … {' '.join(w['word'] for w in before)}  ||  {' '.join(w['word'] for w in after)} …"]
        inside = [w for w in words if w["start"] < j - 0.05 and w["end"] > j + 0.05]
        if inside:
            warnings += 1
            lines.append(f"   ! a word runs across the cut: \"{inside[0]['word']}\": listen to it")
        a2 = [norm(w["word"]) for w in after[:3]]
        b_all = [norm(w["word"]) for w in before]
        if len(a2) >= 2 and any(b_all[i:i + 2] == a2[:2] for i in range(len(b_all) - 1)):
            warnings += 1
            lines.append(f"   ! \"{' '.join(w['word'] for w in after[:2])}\" is said just before the cut too: a repeated take?")
    lines += ["", f"{warnings} warning{'s' if warnings != 1 else ''}."]
    return lines


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--pace", choices=list(PACES), default=None)
    ap.add_argument("--speed", type=float, default=None)
    ap.add_argument("--no-transcribe", action="store_true", help="skip transcribing cut.mp4")
    a = ap.parse_args()
    utf8_console()
    P = project_dir(a.project)
    project = load_project(P)
    pace_name = a.pace or project.get("pace", "natural")
    speed = float(a.speed or project.get("speed", 1.0) or 1.0)
    if not 0.5 <= speed <= 2.0:
        sys.exit("speed must be between 0.5 and 2.0")
    src = P / "source.mp4"

    keep, dropped, notes = plan(P, PACES[pace_name])
    if not keep:
        sys.exit("nothing left to keep: check cuts.wanted.json")
    write_json(P / "cuts.json", {"source": "source.mp4", "pace": pace_name, "speed": speed, "keep": keep, "dropped": dropped})
    print(f"rendering cut.mp4 ({len(keep)} pieces, pace {pace_name}{f', speed {speed}x' if speed != 1 else ''}) …")
    clean = (project.get("audio") or {}).get("clean") or None
    if clean and clean not in CLEAN:
        sys.exit(f"audio clean must be one of: {', '.join(CLEAN)}")
    render(src, keep, P / "cut.mp4", speed, int(project.get("fps", 30)), clean)
    before, after = duration(src), duration(P / "cut.mp4")
    print(f"{before:.1f} s -> {after:.1f} s")
    for n in notes:
        print("note:", n)
    if a.no_transcribe:
        return

    words, engine = transcribe(P / "cut.mp4")
    words = fit_to_sound(words, P / "cut.mp4")
    write_json(P / "transcript.json", {"media": "cut.mp4", "engine": engine, "duration": round(after, 3), "words": words})
    write_txt(P / "transcript.txt", words)
    report = joins_report(P, keep, dropped, notes, words, speed)
    (P / "joins.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"{len(words)} words in the cut -> {rel(P / 'transcript.json')}")
    print(f"read: {rel(P / 'joins.txt')}  ({report[-1]})")


if __name__ == "__main__":
    main()
