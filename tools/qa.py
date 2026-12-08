"""Automatic checks on a finished render, so a person only has to look at what was flagged.

  uv run tools/qa.py projects/<p>/renders/<name>.mp4 [--step 0.5] [--no-ocr] [--no-asr]

Checks (E = error, fix before posting; W = warning, have a look):
  format     size and fps of the platform, an audio track, duration as the composition, yuv420p          E / W
  picture    black for 0.15 s or more, or a black first frame (E); a frozen picture for 2 s or more (W)
  audio      -14 LUFS (W outside ±1, E outside ±1.5), true peak above -1 dBTP (E), silence of 1.2 s or more (W)
  safe zone  text read on screen (OCR every --step s) outside the platform's safe zone (E). Text that is in the
             filmed video itself (a product label, a sign) is ignored.
  captions   the render's speech transcribed again: speech for 1.5 s or more with no caption on screen (E) (the
             project's "hide" ranges excepted), captions late or early against the voice (W over 0.2 s, E over 0.35 s)

Writes renders/<name>.qa.md (findings, measurements, the on-screen text over time: the quickest proofread) and
.tmp/qa/<name>/ (a picture of each flagged moment, safe zone in red, the problem boxed). Prints
"QA: <n> errors, <m> warnings -> <report>" and exits with 1 when there are errors.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import re
import statistics
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from captions import key
from common import (TMP, audio_stream, ffmpeg, fps_of, levels, load_project, loudness, mmss, platform_spec, probe, rel,
                    run, silences, utf8_console, video_stream)
from verify import draw_bands

TOL = 16                 # px an OCR box may cross a safe line (its own padding, ~10-15 px, and the caption outline)
OCR_SCALE = 0.6          # frames are read at 60 % size: captions are big, 2.7x faster
OCR_MIN_SCORE = 0.6


class Report:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, sev: str, check: str, msg: str, t: float | None = None, img: Path | None = None) -> None:
        self.items.append({"sev": sev, "check": check, "msg": msg, "t": t, "img": img})

    def count(self, sev: str) -> int:
        return sum(i["sev"] == sev for i in self.items)


def comp_duration(P: Path) -> float | None:
    idx = P / "composition" / "index.html"
    if not idx.exists():
        return None
    m = re.search(r'data-composition-id="main"[^>]*data-duration="([\d.]+)"', idx.read_text(encoding="utf-8"))
    return float(m.group(1)) if m else None


def caption_groups(P: Path) -> list[dict]:
    """The captions exactly as rendered: the DATA literal in composition/compositions/captions.html."""
    f = P / "composition" / "compositions" / "captions.html"
    if not f.exists():
        return []
    m = re.search(r"const DATA = (\{.*?\});\n", f.read_text(encoding="utf-8"), re.S)
    import json
    return json.loads(m.group(1).replace("<\\/", "</"))["groups"] if m else []


def picture(render: Path) -> tuple[list, list]:
    r = run([ffmpeg(), "-hide_banner", "-i", str(render), "-an", "-vf",
             "blackdetect=d=0.15:pix_th=0.10,freezedetect=n=-60dB:d=2", "-f", "null", "-"], capture=True, check=False)
    log = r.stderr or ""
    blacks = [(float(a), float(b)) for a, b in re.findall(r"black_start:(\S+) black_end:(\S+)", log)]
    freezes = [float(x) for x in re.findall(r"freeze_start: (\S+)", log)]
    return blacks, freezes


def frames(video: Path, w: int, h: int, step: float):
    """(t, RGB array) every `step` seconds, read at OCR_SCALE."""
    sw, sh = int(w * OCR_SCALE) // 2 * 2, int(h * OCR_SCALE) // 2 * 2
    p = subprocess.Popen([ffmpeg(), "-v", "error", "-i", str(video), "-vf", f"fps=1/{step},scale={sw}:{sh}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n, size = 0, sw * sh * 3
    while True:
        b = p.stdout.read(size)
        if len(b) < size:
            break
        yield n * step, np.frombuffer(b, np.uint8).reshape(sh, sw, 3)
        n += 1
    p.wait()


def frame_at(video: Path, t: float, w: int, h: int) -> np.ndarray:
    sw, sh = int(w * OCR_SCALE) // 2 * 2, int(h * OCR_SCALE) // 2 * 2
    r = subprocess.run([ffmpeg(), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-vf",
                        f"scale={sw}:{sh}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(sh, sw, 3) if len(r.stdout) == sw * sh * 3 else np.zeros((sh, sw, 3), np.uint8)


class Ocr:
    def __init__(self) -> None:
        from rapidocr import RapidOCR
        self.eng = RapidOCR(params={"Global.log_level": "error", "Global.use_cls": False})

    def __call__(self, img: np.ndarray) -> list[dict]:
        res = self.eng(img[:, :, ::-1].copy())  # RapidOCR takes BGR
        out = []
        if res is None or getattr(res, "boxes", None) is None:
            return out
        for box, txt, score in zip(res.boxes, res.txts, res.scores):
            txt = re.sub(r"[⺀-鿿가-힯　-〿]", "", txt).strip()
            if score < OCR_MIN_SCORE or not re.search(r"[0-9A-Za-z]", txt):
                continue
            b = np.asarray(box, float) / OCR_SCALE
            out.append({"text": txt, "box": [int(b[:, 0].min()), int(b[:, 1].min()), int(b[:, 0].max()), int(b[:, 1].max())]})
        return out


def crossed(box: list[int], bands: list) -> list[str]:
    """The safe-zone edges a box crosses (the rule HyperFrames' check uses)."""
    x0, y0, x1, y1 = box
    edges = set()
    if y0 < bands[0][0] - TOL:
        edges.add("top")
    if y1 > bands[-1][1] + TOL:
        edges.add("bottom")
    for top, bottom, left, right in bands:
        if y1 <= top + TOL or y0 >= bottom - TOL:
            continue
        if x0 < left - TOL:
            edges.add("left")
        if x1 > right + TOL:
            edges.add("right")
    return [e for e in ("left", "top", "right", "bottom") if e in edges]


def save_flag(img: np.ndarray, boxes: list[list[int]], bands: list, w: int, h: int, path: Path) -> Path:
    im = Image.fromarray(img).convert("RGB")
    draw_bands(im, bands, w, h)
    d = ImageDraw.Draw(im)
    for x0, y0, x1, y1 in boxes:
        d.rectangle([x0 * OCR_SCALE, y0 * OCR_SCALE, x1 * OCR_SCALE, y1 * OCR_SCALE], outline=(255, 220, 0), width=3)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)
    return path


def check_captions(groups: list[dict], heard: list[dict], hide: list, rep: Report) -> dict:
    stats = {}
    if not heard:
        return stats
    def covered(t: float) -> bool:
        return any(g["start"] - 0.25 <= t <= g["end"] + 0.25 for g in groups) or any(a <= t < b for a, b in hide)
    run_words: list[dict] = []
    for w in heard + [{"start": 1e9, "end": 1e9, "word": ""}]:
        if w["word"] and not covered(w["start"]):
            run_words.append(w)
            continue
        if run_words and run_words[-1]["end"] - run_words[0]["start"] >= 1.5:
            rep.add("E", "captions", f"{run_words[-1]['end'] - run_words[0]['start']:.1f} s of speech with no caption: "
                    f"\"{' '.join(x['word'] for x in run_words)}\"", run_words[0]["start"])
        run_words = []
    offsets = []
    for g in groups:
        k = key(g["words"][0]["text"])
        near = [w for w in heard if key(w["word"]) == k and abs(w["start"] - g["words"][0]["t"]) < 1.0]
        if near:
            w = min(near, key=lambda w: abs(w["start"] - g["words"][0]["t"]))
            offsets.append(g["words"][0]["t"] - w["start"])
    if len(offsets) >= 3:
        med = statistics.median(offsets)
        stats["caption timing"] = f"median {med:+.2f} s against the voice ({len(offsets)} captions matched)"
        if abs(med) > 0.35:
            rep.add("E", "captions", f"captions are {abs(med):.2f} s {'late' if med > 0 else 'early'} against the voice")
        elif abs(med) > 0.2:
            rep.add("W", "captions", f"captions are {abs(med):.2f} s {'late' if med > 0 else 'early'} against the voice")
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("render")
    ap.add_argument("--step", type=float, default=0.5)
    ap.add_argument("--no-ocr", action="store_true")
    ap.add_argument("--no-asr", action="store_true", help="skip transcribing the render again")
    a = ap.parse_args()
    utf8_console()
    render = Path(a.render).resolve()
    P = render.parent.parent
    project = load_project(P) if (P / "project.json").exists() else {}
    spec = platform_spec(project.get("platform", "reels"))
    bands = spec["bands"]
    name = render.stem
    flags = TMP / "qa" / name
    if flags.exists():
        for old in flags.glob("*.png"):
            old.unlink()
    rep, stats = Report(), {}

    info = probe(render)
    v, au = video_stream(info), audio_stream(info)
    if not v:
        sys.exit(f"no video in {render}")
    W, H = int(v["width"]), int(v["height"])
    dur = float(v.get("duration") or info["format"]["duration"])
    fps = fps_of(v)
    stats["format"] = f"{W}x{H}, {fps:g} fps, {dur:.2f} s, {v.get('codec_name')} {v.get('pix_fmt')}"
    if [W, H] != spec["size"]:
        rep.add("E", "format", f"size {W}x{H}, the platform wants {spec['size'][0]}x{spec['size'][1]}")
    if abs(fps - float(project.get("fps", spec["fps"]))) > 0.05:
        rep.add("W", "format", f"{fps:g} fps, the project is {project.get('fps', spec['fps'])} fps")
    if not au:
        rep.add("E", "format", "no audio track")
    cd = comp_duration(P)
    full = cd is not None and abs(dur - cd) <= 0.1
    if cd is not None and not full:
        rep.add("W", "format", f"duration {dur:.2f} s, the composition is {cd:.2f} s (a partial render?)")
    if v.get("pix_fmt") != "yuv420p":
        rep.add("W", "format", f"pixel format {v.get('pix_fmt')}: the apps expect yuv420p")

    blacks, freezes = picture(render)
    for s, e in blacks:
        rep.add("E", "picture", f"black picture {s:.2f}–{e:.2f} s" if s > 0.01 else "the video starts on a black frame", s)
    for s in freezes:
        rep.add("W", "picture", "the picture is frozen for 2 s or more", s)

    if au:
        lufs, tp = loudness(render)
        stats["loudness"] = f"{lufs:.1f} LUFS, true peak {tp:.1f} dBTP"
        if abs(lufs + 14) > 1.5:
            rep.add("E", "audio", f"{lufs:.1f} LUFS (target -14)")
        elif abs(lufs + 14) > 1.0:
            rep.add("W", "audio", f"{lufs:.1f} LUFS (target -14)")
        if tp > -1.0:
            rep.add("E", "audio", f"true peak {tp:.1f} dBTP: over -1, the apps' encoders will distort it")
        for s, e in silences(levels(render), threshold=-45, min_len=1.2):
            if e < dur - 1.0:
                rep.add("W", "audio", f"silence of {e - s:.1f} s", s)

    timeline: list[tuple[float, str]] = []
    if not a.no_ocr:
        ocr = Ocr()
        cut = P / "cut.mp4"
        last_flag = -9.0
        for t, img in frames(render, W, H, a.step):
            boxes = ocr(img)
            texts = " | ".join(b["text"] for b in sorted(boxes, key=lambda b: (b["box"][1] // 40, b["box"][0])))
            if not timeline or timeline[-1][1] != texts:
                timeline.append((t, texts))
            bad = [(b, crossed(b["box"], bands)) for b in boxes]
            bad = [(b, e) for b, e in bad if e]
            if bad and cut.exists():  # text filmed in the video itself (label, sign) is not ours to move
                filmed = [x["text"].lower() for x in ocr(frame_at(cut, t, W, H))]
                bad = [(b, e) for b, e in bad if not any(difflib.SequenceMatcher(None, b["text"].lower(), f).ratio() > 0.7
                                                         for f in filmed)]
            if bad and t - last_flag >= 1.0:
                img_path = save_flag(img, [b["box"] for b, _ in bad], bands, W, H, flags / f"t{t:06.2f}.png")
                for b, edges in bad:
                    rep.add("E", "safe zone", f"\"{b['text']}\" crosses the {' and '.join(edges)} edge", t, img_path)
                last_flag = t

    if au and not a.no_asr:
        from transcribe import transcribe
        heard, engine = transcribe(render)
        groups = caption_groups(P)
        stats.update(check_captions(groups, heard, (project.get("captions") or {}).get("hide", []), rep) if full else {})

    errors, warnings = rep.count("E"), rep.count("W")
    lines = [f"# QA: {name}", "", f"{dt.datetime.now():%Y-%m-%d %H:%M}, platform {project.get('platform', 'reels')}. "
             f"**{errors} error{'s' if errors != 1 else ''}, {warnings} warning{'s' if warnings != 1 else ''}.**", ""]
    if rep.items:
        lines += ["## Findings", ""]
        for i in sorted(rep.items, key=lambda i: (i["sev"] != "E", i["t"] if i["t"] is not None else -1)):
            where = f" at {mmss(i['t'])}" if i["t"] is not None else ""
            pic = f" (see {rel(i['img'])})" if i["img"] else ""
            lines.append(f"- **{i['sev']}** {i['check']}{where}: {i['msg']}{pic}")
        lines.append("")
    lines += ["## Measurements", ""] + [f"- {k}: {v}" for k, v in stats.items()] + [""]
    if timeline:
        lines += ["## Text on screen (read by OCR; proofread the captions here)", ""]
        lines += [f"- {mmss(t)}  {txt or '(none)'}" for t, txt in timeline]
    out = render.with_suffix(".qa.md")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"QA: {errors} errors, {warnings} warnings -> {rel(out)}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
