"""Add a ready-made animated block from the HyperFrames catalog to a project (follow card, comment, post, chat…).

  uv run tools/add_block.py --list [--tag social]                       what's available (name: description)
  uv run tools/add_block.py projects/<p> tiktok-follow --at 12.5        install it, shown from 12.5 s (cut.mp4 time)
  uv run tools/add_block.py projects/<p> yt-comment-card --at 0.5 --duration 3

The block lands in projects/<p>/motion/<block>.html (+ its pictures in motion/assets/) and is added to project.json
"motion", so the next render shows it. Blocks come with placeholder text and pictures (a demo handle, avatar, post
text): the tool lists them; replace them in motion/<block>.html with the creator's own (their handle, their avatar
picture in motion/assets/), then render. Blocks are made by HyperFrames (Apache-2.0) and downloaded on demand.
Useful ones for UGC: tiktok-follow, instagram-follow, yt-lower-third (subscribe), yt-comment-card (reply to a
comment), x-post, reddit-post, thread-message-stack (a chat), spotify-card, macos-notification.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys

from common import TMP, hf_cmd, hf_env, load_project, project_dir, rel, run, utf8_console, write_json


def catalog(tag: str | None) -> None:
    args = ["catalog", "--json"] + (["--tag", tag] if tag else [])
    r = run(hf_cmd(*args), capture=True, env=hf_env())
    data = json.loads(r.stdout[r.stdout.index("[") if r.stdout.lstrip().startswith("[") else r.stdout.index("{"):])
    items = data if isinstance(data, list) else data.get("items", [])
    for it in items:
        print(f"{it.get('name'):28} {it.get('type', ''):10} {(it.get('description') or '')[:100]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?")
    ap.add_argument("block", nargs="?")
    ap.add_argument("--at", type=float, default=0.5, help="when it appears, in cut.mp4 seconds")
    ap.add_argument("--duration", type=float, default=None, help="how long it stays (default: the block's own)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--tag", default=None, help="with --list: social, text, transition…")
    a = ap.parse_args()
    utf8_console()
    if a.list:
        return catalog(a.tag)
    if not (a.project and a.block):
        sys.exit("give a project and a block name (see --list)")
    P = project_dir(a.project)
    work = TMP / "blocks" / a.block
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    write_json(work / "package.json", {"name": "block", "private": True})
    (work / "index.html").write_text('<!doctype html><html><body><div id="root" data-composition-id="main" '
                                     'data-width="1080" data-height="1920" data-duration="5"></div></body></html>',
                                     encoding="utf-8")
    r = run(hf_cmd("add", a.block, "--dir", str(work)), capture=True, check=False, env=hf_env())
    src = work / "compositions" / f"{a.block}.html"
    if r.returncode != 0 or not src.exists():
        print((r.stdout or "")[-1500:], (r.stderr or "")[-1500:], sep="\n", file=sys.stderr)
        sys.exit(f"could not add {a.block!r} (see --list for names)")

    motion = P / "motion"
    (motion / "assets").mkdir(parents=True, exist_ok=True)
    dst = motion / src.name
    shutil.copy2(src, dst)
    pictures = []
    for f in (work / "assets").glob("*") if (work / "assets").is_dir() else []:
        if not (motion / "assets" / f.name).exists():
            shutil.copy2(f, motion / "assets" / f.name)
        pictures.append(f.name)
    html = dst.read_text(encoding="utf-8")
    m = re.search(r'data-duration="([\d.]+)"', html)
    dur = a.duration or (float(m.group(1)) if m else 4.0)

    project = load_project(P)
    project["motion"] = [x for x in (project.get("motion") or []) if x.get("file") != f"motion/{src.name}"]
    project["motion"].append({"file": f"motion/{src.name}", "start": a.at, "duration": dur})
    write_json(P / "project.json", project)

    body = re.sub(r"(?s)<style.*?</style>|<script.*?</script>", "", html)
    texts = [t.strip() for t in re.findall(r">([^<>{}]{2,80})<", body) if t.strip() and not t.strip().startswith("&")]
    print(f"-> {rel(dst)}, shown {a.at}–{a.at + dur:.1f} s (project.json \"motion\")")
    if texts:
        print("placeholder text to replace with the creator's own: " + " | ".join(dict.fromkeys(texts)))
    if pictures:
        print(f"placeholder pictures in {rel(motion / 'assets')}: {', '.join(pictures)} (replace the file, same name)")
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
