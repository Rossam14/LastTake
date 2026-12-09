"""Sound effects: list them, listen to them all, and add your own.

  uv run tools/sfx.py list                                  every sound, how strong it is and when it fits
  uv run tools/sfx.py audition [names…]                     a video playing each sound with its name on screen,
                                                            .tmp/review/sfx-audition.mp4 (plays with sound in VS Code)
  uv run tools/sfx.py add ~/Downloads/whoosh.mp3 --name whoosh-big [--start 0.2 --end 1.4]

`add` imports a sound you downloaded (Pixabay, Mixkit, Freesound… see sfx/README.md) into my/sfx/<name>.wav: the
silence before and after is trimmed, rumble removed, the level set like the built-in sounds (peak -3 dB), so it works
with the usual volume. Use it in project.json like any other: {"at": "@word", "sound": "whoosh-big"}.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from common import MY, ROOT, TMP, duration, ffmpeg, rel, run, utf8_console

EXT = (".wav", ".mp3", ".ogg", ".m4a", ".flac", ".aif", ".aiff")


def sounds() -> dict[str, Path]:
    """name -> file; the creator's own (my/sfx/) win over the built-in ones (sfx/)."""
    found: dict[str, Path] = {}
    for base in (ROOT / "sfx", MY / "sfx"):
        for f in sorted(base.glob("*")) if base.is_dir() else []:
            if f.suffix.lower() in EXT:
                found[f.stem] = f
    return dict(sorted(found.items()))


def peak_db(path: Path) -> float:
    r = run([ffmpeg(), "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"], capture=True, check=False)
    m = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr or "")
    return float(m.group(1)) if m else 0.0


def rules() -> dict:
    """sfx/sounds.json (+ my/sfx/sounds.json): when each sound fits, how strong it is."""
    out = {}
    for f in (ROOT / "sfx" / "sounds.json", MY / "sfx" / "sounds.json"):
        if f.exists():
            out.update(json.loads(f.read_text(encoding="utf-8")))
    return out


def cmd_list() -> None:
    r = rules()
    for name, f in sounds().items():
        info = r.get(name) or {}
        where = "mine" if MY in f.parents else ""
        print(f"{name:14} {duration(f):5.2f} s  {info.get('intensity', '?'):7} {where:5} {info.get('use_when', '')}")


def cmd_audition(names: list[str]) -> None:
    all_sounds = sounds()
    pick = names or list(all_sounds)
    missing = [n for n in pick if n not in all_sounds]
    if missing:
        sys.exit(f"unknown sound(s): {', '.join(missing)} (see: uv run tools/sfx.py list)")
    work = TMP / "sfx-audition"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    parts, t, index = [], 0.0, []
    font = "fonts/inter/Inter-Variable.ttf"  # relative to the repo: no drive letter for drawtext to choke on
    for k, name in enumerate(pick):
        src = all_sounds[name]
        d = round(duration(src) + 0.8, 3)
        seg = work / f"{k:03d}.mp4"
        label = name.replace(":", "")
        run([ffmpeg(), "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x111111:s=720x400:r=30:d={d}", "-i", str(src),
             "-filter_complex",
             f"[0:v]drawtext=fontfile={font}:text='{label}':fontsize=64:fontcolor=white:x=(w-tw)/2:y=(h-th)/2[v];"
             f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{d}[a]",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "libopus", "-b:a", "128k",
             "-t", str(d), str(seg)], cwd=ROOT)
        parts.append(seg)
        index.append(f"{int(t // 60)}:{t % 60:04.1f}  {name}")
        t += d
    (work / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    out = TMP / "review" / "sfx-audition.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    run([ffmpeg(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", str(out.resolve())], cwd=work)
    shutil.rmtree(work, ignore_errors=True)
    print("\n".join(index))
    print(f"\nlisten: {rel(out)}")


def cmd_add(src: Path, name: str, start: float | None, end: float | None) -> None:
    if not src.is_file():
        sys.exit(f"not a file: {src}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", name):
        sys.exit("name: lowercase letters, digits and dashes, e.g. whoosh-big")
    dest = MY / "sfx" / f"{name}.wav"
    dest.parent.mkdir(parents=True, exist_ok=True)
    trim = (f"atrim=start={start or 0}" + (f":end={end}" if end else "") + ",asetpts=PTS-STARTPTS,") if (start or end) else ""
    # trim the silence at both ends (reverse trick for the end), remove rumble, short fades so nothing clicks
    af = (f"{trim}silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.01,areverse,"
          "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,areverse,"
          "highpass=f=40,afade=t=in:d=0.004")
    tmp = dest.with_suffix(".tmp.wav")
    run([ffmpeg(), "-v", "error", "-y", "-i", str(src), "-af", af, "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(tmp)])
    gain = -3.0 - peak_db(tmp)
    run([ffmpeg(), "-v", "error", "-y", "-i", str(tmp), "-af", f"volume={gain:.2f}dB", "-c:a", "pcm_s16le", str(dest)])
    tmp.unlink(missing_ok=True)
    print(f"-> {rel(dest)}  ({duration(dest):.2f} s, level matched). Use it as \"sound\": \"{name}\".")
    if name in {p.stem for p in (ROOT / 'sfx').glob('*')}:
        print(f"note: it replaces the built-in \"{name}\" for you (yours win)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    au = sub.add_parser("audition")
    au.add_argument("names", nargs="*")
    ad = sub.add_parser("add")
    ad.add_argument("file")
    ad.add_argument("--name", required=True)
    ad.add_argument("--start", type=float, default=None)
    ad.add_argument("--end", type=float, default=None)
    a = ap.parse_args()
    utf8_console()
    if a.cmd == "list":
        cmd_list()
    elif a.cmd == "audition":
        cmd_audition(a.names)
    else:
        cmd_add(Path(a.file).expanduser(), a.name, a.start, a.end)


if __name__ == "__main__":
    main()
