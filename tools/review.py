"""Make a copy of a video that plays with sound inside VS Code, and optionally open it in the computer's player.

  uv run tools/review.py projects/<p>/renders/<name>.mp4 [--open]

VS Code plays H.264 video but not AAC audio, so a normal MP4 plays silent there. The copy in .tmp/review/ keeps the
video as it is (instant) and re-encodes only the sound to Opus, which VS Code plays: click its path in the chat.
--open also opens the original in the default player (QuickTime on a Mac, Movies & TV / VLC on Windows).
The file to post is always the one in renders/, never the review copy.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from common import TMP, ffmpeg, rel, run, utf8_console


def review_copy(src: Path) -> Path:
    out = TMP / "review"
    out.mkdir(parents=True, exist_ok=True)
    project = src.parent.parent.name if src.parent.name == "renders" else src.parent.name
    dst = out / f"{project}--{src.stem}.mp4"
    run([ffmpeg(), "-y", "-v", "error", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "copy",
         "-c:a", "libopus", "-b:a", "160k", "-movflags", "+faststart", str(dst)])
    return dst


def open_file(path: Path) -> None:
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    elif os.name == "nt":
        os.startfile(str(path))  # noqa: S606 (Windows only)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args()
    utf8_console()
    for v in a.videos:
        src = Path(v).resolve()
        print(f"review: {rel(review_copy(src))}")
        if a.open:
            open_file(src)


if __name__ == "__main__":
    main()
