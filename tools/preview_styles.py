"""Picture of what each caption style looks like, to choose one (or check a new one) without rendering a video.

  uv run tools/preview_styles.py                    every style → .tmp/previews/<style>.png + gallery.png
  uv run tools/preview_styles.py my-brand neon      only these styles
  uv run tools/preview_styles.py --out styles/captions/previews --gallery     (maintainer: the README gallery)

Each style is shown on a neutral background, in the Reels safe zone, with the second word being said (so highlights,
karaoke dimming and word boxes show). Styles come from my/styles/captions/ first, then styles/captions/.
About 5 s per style (one browser snapshot each).
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from build import TEMPLATES, fill, font_faces, font_file, js, safe_layout
from captions import load_style
from common import HF_VERSION, ROOT, TMP, hf_cmd, hf_env, platform_spec, rel, run, style_names, utf8_console, write_json

WORDS = ["This", "changed", "my", "whole", "routine"]
CROP = (0, 860, 1080, 1260)  # the caption band of a 1080x1920 Reels frame
INDEX = """<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
  {{FONT_FACES}}
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: 1080px; height: 1920px; overflow: hidden; background: #000; }
  #root { position: relative; width: 100%; height: 100%; overflow: hidden; }
  #bg { position: absolute; inset: 0;
    background: radial-gradient(ellipse 70% 40% at 50% 38%, #d9b49a 0%, #a77b62 45%, #4a3a35 100%); }
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="1.5" data-width="1080" data-height="1920" data-fps="30">
  <div id="bg"></div>
  <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0"
    data-duration="1.5" data-track-index="1" data-track-kind="captions" data-width="1080" data-height="1920"></div>
</div>
<script>
  (function () { const tl = gsap.timeline({ paused: true }); tl.set({}, {}, 1.5); window.__timelines["main"] = tl; })();
</script>
</body></html>
"""


def snapshot(name: str, style: dict, work: Path) -> Path:
    comp = work / name
    shutil.rmtree(comp, ignore_errors=True)
    (comp / "compositions").mkdir(parents=True)
    (comp / "assets" / "fonts").mkdir(parents=True)
    fname, fpath = font_file(style)
    shutil.copy2(fpath, comp / "assets" / "fonts" / fpath.name)
    faces = font_faces({fname: fpath})
    words = WORDS[: max(1, min(int(style.get("max_words", 3)), len(WORDS)))]
    group = {"start": 0.0, "end": 1.5, "words": [{"t": round(0.3 * i, 2), "text": w} for i, w in enumerate(words)]}
    layout, _ = safe_layout(platform_spec("reels"), {"position": "low"})
    html = fill((TEMPLATES / "captions" / "captions.template.html").read_text(encoding="utf-8"), {
        "FONT_FACES": faces, "WIDTH": 1080, "HEIGHT": 1920, "STYLE": js(style), "DATA": js({"groups": [group]}),
        "LAYOUT": js(layout), "DURATION": 1.5})
    (comp / "compositions" / "captions.html").write_text(html, encoding="utf-8")
    (comp / "index.html").write_text(fill(INDEX, {"FONT_FACES": faces}), encoding="utf-8")
    write_json(comp / "package.json", {"name": "preview", "private": True, "type": "module"})
    shots = comp / "shots"
    at = "0.45" if len(words) > 1 else "0.3"
    for attempt in (1, 2):  # the browser now and then misses its first start: one more try
        r = run(hf_cmd("snapshot", "--at", at, "--no-end", "--output", str(shots)), cwd=comp, capture=True, check=False,
                env=hf_env())
        if r.returncode == 0 and list(shots.glob("*.png")):
            break
        if attempt == 2:
            print(((r.stdout or "") + (r.stderr or ""))[-1500:], file=sys.stderr)
    pngs = sorted(shots.glob("*.png"))
    if not pngs:
        sys.exit(f"no snapshot for {name}")
    return pngs[0]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("styles", nargs="*", help="style names (default: all)")
    ap.add_argument("--out", default=str(TMP / "previews"))
    ap.add_argument("--gallery", action="store_true", help="also write gallery.png (always on when previewing all)")
    a = ap.parse_args()
    utf8_console()
    names = a.styles or style_names()
    out = Path(a.out) if Path(a.out).is_absolute() else ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    work = TMP / "preview-work"
    cells = []
    for name in names:
        style = load_style(name)
        shot = snapshot(name, style, work)
        im = Image.open(shot).convert("RGB")
        if im.size != (1080, 1920):
            im = im.resize((1080, 1920))
        im = im.crop(CROP).resize((540, 200), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 8 + 7 * len(name), 20], fill=(0, 0, 0))
        d.text((5, 4), name, fill=(255, 255, 255))
        im.save(out / f"{name}.png", optimize=True)
        cells.append(im)
        print(f"{name:14} -> {rel(out / f'{name}.png')}")
    if a.gallery or not a.styles:
        cols = 3
        rows = (len(cells) + cols - 1) // cols
        g = Image.new("RGB", (540 * cols, 200 * rows), (0, 0, 0))
        for i, im in enumerate(cells):
            g.paste(im, ((i % cols) * 540, (i // cols) * 200))
        g.save(out / "gallery.png", optimize=True)
        print(f"gallery -> {rel(out / 'gallery.png')}")
    shutil.rmtree(work, ignore_errors=True)
    print(f"(HyperFrames {HF_VERSION})")


if __name__ == "__main__":
    main()
