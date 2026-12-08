"""Transcribe a project's video word by word (English), locally, with the HyperFrames CLI.

  uv run tools/transcribe.py projects/<p>          source.mp4 → transcript.source.json + sheet.txt
  uv run tools/transcribe.py projects/<p> --cut    cut.mp4 → transcript.json (cut.py runs this for you)

Engine: Parakeet when it is installed (`npx --yes hyperframes@<pin> models install parakeet`, done by the setup
script), else Whisper. Parakeet is fast and hears false starts and stumbles that Whisper smooths over, which is what
the cut needs. Nothing leaves the computer.

sheet.txt is what Claude reads to choose the cuts: every phrase with its time in source.mp4, the silences measured from
the sound, and where each raw file starts. Claude writes the cuts it wants into cuts.wanted.json (see tools/cut.py).

Word times: the engine's word starts are good; its word ends can run on into the silence after a phrase, so each end
is pulled back to where the sound actually stops.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from common import (TMP, duration, hf_cmd, hf_env, levels, load_project, mmss, project_dir, rel, run,
                    silences, utf8_console, write_json)

LINE_GAP = 0.3       # s: a new line in the sheet after a gap this long
SHEET_PAUSE = 0.4    # s: a silence this long gets its own line in the sheet


def transcribe(media: Path, engine: str = "auto", model: str | None = None) -> tuple[list[dict], str]:
    """[{start, end, word}] in media time, and the engine that ran."""
    TMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        cmd = hf_cmd("transcribe", str(media), "--engine", engine, "--language", "en", "--dir", d, "--json")
        if model:
            cmd += ["--model", model]
        r = run(cmd, capture=True, check=False, env=hf_env())
        result = {}
        for line in (r.stdout or "").splitlines():
            if line.startswith("{"):
                try:
                    result = json.loads(line)
                except json.JSONDecodeError:
                    pass
        path = Path(d) / "transcript.json"
        if r.returncode != 0 or not path.exists():
            print((r.stdout or "")[-2000:], (r.stderr or "")[-2000:], sep="\n", file=sys.stderr)
            sys.exit("transcription failed. Run `uv run tools/doctor.py` (is Parakeet installed?)")
        raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("words") or [w for s in raw.get("segments", []) for w in s.get("words", [])]
    words = []
    for w in items:
        text = (w.get("text") or w.get("word") or "").strip()
        if text:
            words.append({"start": round(float(w["start"]), 3), "end": round(float(w["end"]), 3), "word": text})
    words.sort(key=lambda w: w["start"])
    return words, result.get("engine", engine)


def fit_to_sound(words: list[dict], media: Path) -> list[dict]:
    """Put word edges on the sound. The engines place the first word of a phrase up to 0.5 s early, inside the silence
    before it, and stretch the last word over the pause after it: a start inside a silence moves to where the sound
    comes back (less a little, for a quiet first consonant), an end inside a silence to where the sound stops."""
    gaps = silences(levels(media), min_len=0.15)
    for w in words:
        for a, b in gaps:
            if a <= w["start"] < b - 0.06 and b - w["start"] <= 0.7:
                w["start"] = round(b - 0.06, 3)
                break
        for a, b in gaps:
            if w["start"] + 0.08 < a < w["end"]:
                w["end"] = round(a + 0.05, 3)
                break
        w["end"] = round(max(w["end"], w["start"] + 0.08), 3)
    for i in range(len(words) - 1):  # never overlap the next word
        words[i]["end"] = round(max(words[i]["start"] + 0.03, min(words[i]["end"], words[i + 1]["start"])), 3)
    return words


def lines_of(words: list[dict], gap: float = LINE_GAP) -> list[tuple[float, float, str]]:
    """Words as readable lines: a new line at a sentence end or a gap."""
    out, cur = [], []
    for w in words:
        if cur and w["start"] - cur[-1]["end"] >= gap:
            out.append(cur)
            cur = []
        cur.append(w)
        if w["word"].rstrip()[-1:] in ".?!":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [(c[0]["start"], c[-1]["end"], " ".join(w["word"] for w in c)) for c in out]


def write_sheet(P: Path, words: list[dict], media: Path) -> Path:
    project = load_project(P)
    total = duration(media)
    rows = [(a, f"[{a:7.2f} - {b:7.2f}]  {text}") for a, b, text in lines_of(words)]
    rows += [(a, f"                     … silence {a:.2f} - {b:.2f} ({b - a:.1f} s)")
             for a, b in silences(levels(media)) if b - a >= SHEET_PAUSE]
    sources = project.get("sources", [])
    if len(sources) > 1:
        rows += [(s["start"] - 0.001, f"\n=== file {k + 1}: {s['file']} starts at {s['start']:.2f} s ===")
                 for k, s in enumerate(sources)]
    head = [f"# {P.name}: source.mp4, {total:.1f} s. Times are in source.mp4 (seconds).",
            "# Each line is a phrase as heard; silences are measured from the sound.",
            "# Choose what to drop and write it in cuts.wanted.json (see workflows/edit_video.md, step 3).", ""]
    out = P / "sheet.txt"
    out.write_text("\n".join(head + [r for _, r in sorted(rows, key=lambda r: r[0])]) + "\n", encoding="utf-8")
    return out


def write_txt(path: Path, words: list[dict]) -> None:
    path.write_text("\n".join(f"[{mmss(a)}] {t}" for a, _, t in lines_of(words)) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--cut", action="store_true", help="transcribe cut.mp4 into transcript.json instead")
    ap.add_argument("--engine", default="auto", choices=["auto", "parakeet", "whisper"])
    ap.add_argument("--model", default=None, help="Whisper model when Whisper runs (default small.en; medium.en is better, slower)")
    a = ap.parse_args()
    utf8_console()
    P = project_dir(a.project)

    if a.cut:
        media = P / "cut.mp4"
        if not media.exists():
            sys.exit("no cut.mp4 yet: run tools/cut.py first")
        words, engine = transcribe(media, a.engine, a.model)
        words = fit_to_sound(words, media)
        write_json(P / "transcript.json", {"media": "cut.mp4", "engine": engine, "duration": round(duration(media), 3),
                                           "words": words})
        write_txt(P / "transcript.txt", words)
        print(f"{len(words)} words ({engine}) -> {rel(P / 'transcript.json')}")
        return

    media = P / "source.mp4"
    words, engine = transcribe(media, a.engine, a.model)
    words = fit_to_sound(words, media)
    write_json(P / "transcript.source.json", {"media": "source.mp4", "engine": engine,
                                              "duration": round(duration(media), 3), "words": words})
    sheet = write_sheet(P, words, media)
    print(f"{len(words)} words ({engine}) -> {rel(P / 'transcript.source.json')}")
    print(f"read: {rel(sheet)}")


if __name__ == "__main__":
    main()
