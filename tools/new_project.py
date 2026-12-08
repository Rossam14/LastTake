"""Start a project: copy the raw clips in, and prepare one clean working video from them.

  uv run tools/new_project.py "serum review" ~/Desktop/IMG_0412.MOV [more clips…] [--platform reels] [--date 2026-12-08]

Creates projects/<date>-<slug>/:
  raw/          the original clips, copied as they are and never modified
  source.mp4    the clips joined in the order given, prepared for editing:
                  - phone rotation applied, 30 fps constant (phones record a variable frame rate)
                  - iPhone HDR (HLG / Dolby Vision) converted to normal SDR colour, so it doesn't look washed out
                  - vertical clips at 1080x1920 at most; horizontal clips keep up to 4K, so a vertical crop stays sharp
                  - H.264 + AAC, which every tool and the browser renderer read
  project.json  the project's settings (platform, captions style, camera, music…), edited by Claude or by hand;
                it starts from my/defaults.json when the creator has one (my/README.md)

Several clips = several takes or parts of one video: they are joined in the given order, and sheet.txt shows where each
file starts so the best take can be kept.
"""
from __future__ import annotations

import argparse
import json
import datetime as dt
import re
import shutil
import sys
import unicodedata
from pathlib import Path

from common import (MY, PROJECTS, ROOT, audio_stream, display_size, duration, ffmpeg, ffmpeg_has_filter, filter_script_args,
                    fps_of, is_hdr, my_defaults, platform_spec, probe, rel, run, utf8_console, video_stream, write_json)

TONEMAP = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
           "zscale=t=bt709:m=bt709:r=tv")


def merge(base: dict, extra: dict) -> dict:
    """extra over base; nested settings (captions, camera, audio…) are merged key by key, not replaced."""
    out = dict(base)
    for k, v in (extra or {}).items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def slugify(text: str) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:48] or "video"


def even(x: float) -> int:
    return max(2, int(round(x / 2)) * 2)


def target_size(w: int, h: int) -> tuple[int, int]:
    """Vertical: no bigger than needed to cover 1080x1920. Horizontal or square: keep up to 2160 high (a 9:16 crop of
    4K is 1215x2160, still sharp at 1080x1920; a crop of 1080p would be upscaled)."""
    s = min(1.0, max(1080 / w, 1920 / h)) if h > w else min(1.0, 2160 / h)
    return even(w * s), even(h * s)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("title", help="a short name for the video, e.g. \"serum review\"")
    ap.add_argument("clips", nargs="+", help="the raw video files, in order")
    ap.add_argument("--platform", default=None, help="reels (default, or my/defaults.json's), tiktok, shorts, or all (clear in all three): see styles/platforms.json")
    ap.add_argument("--format", default=None, help="a video format from formats/ or my/formats/ (product-review, "
                    "tutorial, storytime…): its structure, hooks and starting settings")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    a = ap.parse_args()
    utf8_console()

    clips = [Path(c).expanduser() for c in a.clips]
    for c in clips:
        if not c.is_file():
            sys.exit(f"not a file: {c}")
    fmt = {}
    if a.format:
        path = next((p for p in (MY / "formats" / f"{a.format}.json", ROOT / "formats" / f"{a.format}.json") if p.is_file()), None)
        if not path:
            names = sorted({p.stem for d in (MY / "formats", ROOT / "formats") for p in d.glob("*.json")})
            sys.exit(f"no format {a.format!r}: one of {', '.join(names)}")
        fmt = json.loads(path.read_text(encoding="utf-8"))
    mine = my_defaults()
    a.platform = a.platform or mine.get("platform", "reels")
    spec = platform_spec(a.platform)
    fps = spec["fps"]
    P = PROJECTS / f"{a.date}-{slugify(a.title)}"
    if P.exists():
        sys.exit(f"{rel(P)} already exists: pick another title, or delete that folder first")

    infos = []
    for c in clips:
        info = probe(c)
        v = video_stream(info)
        if not v:
            sys.exit(f"no video in {c}")
        infos.append((c, info, v, audio_stream(info)))

    tw, th = target_size(*display_size(infos[0][2]))
    hdr_any = any(is_hdr(v) for _, _, v, _ in infos)
    can_tonemap = ffmpeg_has_filter("zscale")
    if hdr_any and not can_tonemap:
        print("warning: HDR clips, but this ffmpeg has no zscale filter: colours may look washed out. "
              "Install a full ffmpeg build (Mac: brew install ffmpeg / Windows: winget install Gyan.FFmpeg).")

    (P / "raw").mkdir(parents=True)
    sources, chains, labels, t = [], [], [], 0.0
    inputs: list[str] = []
    for i, (c, info, v, au) in enumerate(infos):
        dst = P / "raw" / (c.name if not (P / "raw" / c.name).exists() else f"{i + 1:02d}-{c.name}")
        print(f"copying {c.name} …")
        shutil.copy2(c, dst)
        w, h = display_size(v)
        if (w * th != h * tw) and i:
            print(f"note: {c.name} is {w}x{h}, a different shape from the first clip: it gets black bars")
        d = float(v.get("duration") or info["format"]["duration"])
        hdr = is_hdr(v)
        vf = (TONEMAP + "," if hdr and can_tonemap else "") + (
            f"scale={tw}:{th}:force_original_aspect_ratio=decrease:flags=lanczos,pad={tw}:{th}:-1:-1:color=black,"
            f"setsar=1,fps={fps},format=yuv420p")
        chains.append(f"[{i}:v:0]{vf}[v{i}]")
        if au:
            chains.append(f"[{i}:a:0]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={d:.3f},"
                          f"atrim=0:{d:.3f}[a{i}]")
        else:
            chains.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{d:.3f}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
        inputs += ["-i", str(dst)]
        sources.append({"file": rel(dst).split("/", 2)[-1], "start": round(t, 3), "end": round(t + d, 3),
                        "size": [w, h], "fps": round(fps_of(v), 2), "hdr": hdr})
        t += d

    graph = ";".join(chains) + ";" + "".join(labels) + f"concat=n={len(infos)}:v=1:a=1[v][a]"
    script = P / ".source.filter.txt"
    out = P / "source.mp4"
    print(f"preparing source.mp4 ({tw}x{th}, {fps} fps{', HDR to SDR' if hdr_any and can_tonemap else ''}) …")
    run([ffmpeg(), "-hide_banner", "-v", "error", "-stats", "-y", *inputs, *filter_script_args(graph, script),
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-g", str(fps * 2),
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
    script.unlink(missing_ok=True)
    total = duration(out)

    project = {
        "title": a.title,
        "created": a.date,
        "format": a.format,
        "platform": a.platform,
        "fps": fps,
        "sources": sources,
        "source": {"file": "source.mp4", "size": [tw, th], "duration": round(total, 3)},
        "pace": "natural",
        "speed": 1.0,
        "captions": {"style": "clean", "position": "low", "replace": {}, "fixes": [], "hide": []},
        "camera": {"jump_zoom": 0, "punch": []},
        "hook": None,
        "music": None,
    }
    # the format's starting settings, then the creator's own defaults (theirs win)
    project = merge(merge(project, fmt.get("preset", {})), {k: v for k, v in mine.items() if k != "platform"})
    write_json(P / "project.json", project)
    print(f"\n-> {rel(P)}  ({len(clips)} clip{'s' if len(clips) > 1 else ''}, {total:.1f} s, {tw}x{th}"
          + (f", format {a.format}" if a.format else "") + ")")
    print(f"next: uv run tools/transcribe.py {rel(P)}")


if __name__ == "__main__":
    main()
