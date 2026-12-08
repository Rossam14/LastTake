"""Pull frames out of a render to look at, with the platform's safe zone drawn on a contact sheet.

  uv run tools/verify.py projects/<p>/renders/<name>.mp4 [--frames 8] [--at 1.2,5.6] [--platform reels]

Frames land in .tmp/verify/<name>/ (frame_XX_<time>s.png) with sheet.png: every frame side by side, the safe zone in
red (text and the product belong inside it). A render is not finished until someone has looked at these frames:
framing, captions readable and inside the lines, font loaded, nothing covered.
render.py runs this for you.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw

from common import (TMP, audio_stream, ffmpeg, load_project, loudness, platform_spec, probe, rel, run, utf8_console,
                    video_stream)


def draw_bands(im: Image.Image, bands: list, frame_w: int, frame_h: int, color=(255, 40, 40), width: int = 2) -> None:
    """The safe zone (bands of [top, bottom, left, right] px on the full frame) drawn on a possibly smaller image."""
    sx, sy = im.width / frame_w, im.height / frame_h
    d = ImageDraw.Draw(im)
    for top, bottom, left, right in bands:
        d.rectangle([left * sx, top * sy, right * sx, bottom * sy], outline=color, width=width)


def sheet(frames: list[tuple[float, Path]], path: Path, bands: list | None, frame_w: int, frame_h: int,
          cell_w: int = 300, cols: int = 4) -> None:
    cells = []
    for t, f in frames:
        im = Image.open(f).convert("RGB")
        im = im.resize((cell_w, round(im.height * cell_w / im.width)))
        if bands:
            draw_bands(im, bands, frame_w, frame_h)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 70, 22], fill=(0, 0, 0))
        d.text((5, 5), f"{t:.2f}s", fill=(255, 255, 255))
        cells.append(im)
    rows = (len(cells) + cols - 1) // cols
    ch = cells[0].height
    out = Image.new("RGB", (cell_w * min(cols, len(cells)), ch * rows), (0, 0, 0))
    for i, im in enumerate(cells):
        out.paste(im, ((i % cols) * cell_w, (i // cols) * ch))
    out.save(path)


def verify(video: Path, platform: str | None, n: int = 8, at: list[float] | None = None) -> tuple[Path, list[str]]:
    info = probe(video)
    v, a = video_stream(info), audio_stream(info)
    dur = float(info["format"]["duration"])
    problems = []
    if not v:
        problems.append("no video stream")
    if not a:
        problems.append("no audio stream")
    w, h = (int(v["width"]), int(v["height"])) if v else (0, 0)
    spec = platform_spec(platform) if platform else None
    if spec and [w, h] != spec["size"]:
        problems.append(f"size {w}x{h}, the platform wants {spec['size'][0]}x{spec['size'][1]}")
    lufs, tp = loudness(video) if a else (None, None)
    print(f"video     {w}x{h}  {v.get('avg_frame_rate') if v else ''}  {dur:.2f} s")
    print(f"audio     {'%.1f LUFS, true peak %.1f dBTP (target -14 LUFS)' % (lufs, tp) if a else 'none'}")

    out = TMP / "verify" / video.stem
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    times = at or [dur * (i + 0.5) / n for i in range(n)]
    frames = []
    for i, t in enumerate(times):
        f = out / f"frame_{i:02d}_{t:06.2f}s.png"
        run([ffmpeg(), "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(f)])
        frames.append((t, f))
    sheet(frames, out / "sheet.png", spec["bands"] if spec else None, w, h)
    return out, problems


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--at", default=None, help="comma-separated times in seconds")
    ap.add_argument("--platform", default=None, help="default: the project's")
    a = ap.parse_args()
    utf8_console()
    video = Path(a.video).resolve()
    platform = a.platform
    if not platform and video.parent.name == "renders" and (video.parent.parent / "project.json").exists():
        platform = load_project(video.parent.parent).get("platform", "reels")
    out, problems = verify(video, platform, a.frames, [float(x) for x in a.at.split(",")] if a.at else None)
    print(f"frames    {rel(out)}  (look at sheet.png, then any frame in full)")
    print("PROBLEMS  " + ("; ".join(problems) if problems else "none"))


if __name__ == "__main__":
    main()
