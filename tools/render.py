"""One command from project to a finished, checked video.

  uv run tools/render.py projects/<p> [--name serum-v2] [--quality draft|standard|high] [--start 0 --end 10] [--no-qa]

  build   → tools/build.py (the composition, from project.json; cheap, cached)
  check   → HyperFrames' own check (layout, safe zone, fonts, media): stops on an error
  render  → renders/<name>.raw.mp4 (local Chrome + ffmpeg; needs internet for the animation library)
  loud    → -14 LUFS, true peak under -1 dBTP: the level Instagram, TikTok and YouTube play at → renders/<name>.mp4
  verify  → frames to look at, safe zone drawn (tools/verify.py)
  qa      → automatic checks (tools/qa.py): black or frozen picture, loudness, text outside the safe zone,
            speech without captions → renders/<name>.qa.md; errors must be fixed before posting
  review  → a copy that plays with sound in VS Code (tools/review.py)
  cover   → renders/<name>.cover.jpg, a still for the post's cover ("cover_at" in project.json, default: the hook)

--name: default <project>-v1, -v2… (never over an earlier render). --quality: draft (fast, for a look), standard
(default), high (for the final). --start/--end render only part of the video (to check a moment quickly).
A 30 s video takes about as long as its length on a recent laptop. If you stop it halfway, close any leftover
"chrome-headless-shell" processes before the next render.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from common import (ffmpeg, ffprobe, hf_cmd, hf_env, load_project, loudness, platform_spec, project_dir, rel, run,
                    utf8_console)

TOOLS = Path(__file__).resolve().parent
QUALITY = {"draft": "draft", "standard": "looks", "high": "delivery"}


def next_name(P: Path) -> str:
    n = 1
    while (P / "renders" / f"{P.name}-v{n}.mp4").exists():
        n += 1
    return f"{P.name}-v{n}"


def normalize(raw: Path, final: Path) -> None:
    """Two-pass loudnorm to -14 LUFS / -1.5 dBTP, measured after the AAC encode. A voice with hard plosives can keep
    peaks that stop loudnorm from reaching -14; then the peaks are shaved first (5 ms limiter: a faster one crackles)."""
    def attempt(pre: str, post: str) -> tuple[float, float]:
        probe = run([ffmpeg(), "-hide_banner", "-i", str(raw), "-vn", "-af",
                     f"{pre}loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture=True, check=False)
        st = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", probe.stderr).group(0))
        af = (f"{pre}loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
              f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:offset={st['target_offset']}:"
              f"linear=true{post}")
        run([ffmpeg(), "-v", "error", "-y", "-i", str(raw), "-c:v", "copy", "-af", af, "-ar", "48000",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)])
        return loudness(final)

    src_i, _ = loudness(raw)
    def lim(db: float) -> str:
        return f"alimiter=limit={10 ** (db / 20):.4f}:attack=5:release=150:level=false"
    ceiling = min(-1.0, -2.5 - (-14 - src_i))
    tries = [("", ""), (lim(ceiling) + ",", ""), (lim(ceiling) + ",", "," + lim(-2.5))]
    for k, (pre, post) in enumerate(tries):
        out_i, out_tp = attempt(pre, post)
        if abs(out_i + 14) <= 0.5 and out_tp <= -1.0:
            break
    print(f"loudness: {src_i:.1f} -> {out_i:.1f} LUFS, true peak {out_tp:.1f} dBTP")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--name", default=None)
    ap.add_argument("--quality", default="standard", choices=list(QUALITY))
    ap.add_argument("--start", type=float, default=None)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--no-build", action="store_true", help="render the composition as it is")
    ap.add_argument("--skip-check", action="store_true")
    ap.add_argument("--no-qa", action="store_true")
    a = ap.parse_args()
    utf8_console()
    P = project_dir(a.project)
    project = load_project(P)
    platform = project.get("platform", "reels")
    spec = platform_spec(platform)
    comp = P / "composition"

    if not a.no_build:
        run([sys.executable, str(TOOLS / "build.py"), str(P)])
    if not (comp / "index.html").exists():
        sys.exit("no composition: run tools/build.py first")

    name = a.name or next_name(P)
    renders = P / "renders"
    renders.mkdir(exist_ok=True)
    raw, final = renders / f"{name}.raw.mp4", renders / f"{name}.mp4"
    if final.exists():
        sys.exit(f"{rel(final)} exists: choose another --name (renders are never overwritten)")

    if not a.skip_check:
        print("checking …")
        zone = ["--safe-zone", spec["hf_safe_zone"]] if spec.get("hf_safe_zone") else []
        r = run(hf_cmd("check", "--no-craft", *zone), cwd=comp, capture=True, check=False, env=hf_env())
        out = (r.stdout or "") + (r.stderr or "")
        shown = [ln for ln in out.splitlines() if re.search(r"✗|⚠|error\(s\)|Check (passed|failed)|outside_safe_zone", ln)]
        print("\n".join(shown[-25:]))
        if "Check passed" not in out:
            sys.exit("the check did not pass: fix what it lists (often the project.json or a style), then render again")

    print(f"rendering {name} ({a.quality}) …")
    cmd = hf_cmd("render", "--quality", QUALITY[a.quality], "--fps", str(project.get("fps", spec["fps"])), "--sdr",
                 "--output", str(raw))
    if a.start is not None:
        cmd += ["--start", str(a.start)]
    if a.end is not None:
        cmd += ["--end", str(a.end)]
    r = run(cmd, cwd=comp, capture=True, check=False, env=hf_env())
    if r.returncode != 0 or not raw.exists():
        print((r.stdout or "")[-3000:], (r.stderr or "")[-3000:], sep="\n")
        sys.exit("render failed (is the internet on? the animation library loads from a CDN)")
    m = re.search(r"rendered in [^\n]*", (r.stdout or "") + (r.stderr or ""))
    print("render:", m.group(0) if m else "done")

    ew, eh = spec["size"]
    wh = run([ffprobe(), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0",
              str(raw)], capture=True).stdout.strip().split(",")
    if int(wh[0]) > ew or int(wh[1]) > eh:  # the renderer can round the page up to a multiple of 16
        cropped = raw.with_name(raw.stem + ".crop.mp4")
        run([ffmpeg(), "-v", "error", "-y", "-i", str(raw), "-vf", f"crop={ew}:{eh}:0:0", "-c:v", "libx264", "-crf", "14",
             "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "copy", str(cropped)])
        raw.unlink()
        cropped.rename(raw)
    normalize(raw, final)
    raw.unlink()

    run([sys.executable, str(TOOLS / "verify.py"), str(final), "--platform", platform])
    qa_failed = False
    if not a.no_qa:
        q = subprocess.run([sys.executable, str(TOOLS / "qa.py"), str(final)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        line = next((x for x in (q.stdout or "").splitlines() if x.startswith("QA:")), None)
        print(line or "QA crashed: " + ((q.stderr or q.stdout).strip().splitlines() or ["no output"])[-1])
        qa_failed = q.returncode != 0
    run([sys.executable, str(TOOLS / "review.py"), str(final)])
    # a cover picture for the post (Reels/TikTok "cover"): "cover_at" in project.json, else the middle of the hook, else 0.5 s
    hook = project.get("hook") or {}
    at = project.get("cover_at", float(hook.get("until", 3.0)) / 2 if hook.get("text") else 0.5)
    cover = renders / f"{name}.cover.jpg"
    run([ffmpeg(), "-v", "error", "-y", "-ss", f"{float(at) - (a.start or 0):.3f}", "-i", str(final), "-frames:v", "1",
         "-q:v", "2", str(cover)], check=False)
    print(f"video: {rel(final)}" + (f"\ncover: {rel(cover)}" if cover.exists() else ""))
    if qa_failed:
        sys.exit("QA found errors: read the .qa.md report and its flagged frames, fix, render again")


if __name__ == "__main__":
    main()
