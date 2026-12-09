"""Build the HyperFrames composition of a project: cut.mp4 framed for the platform, captions, hook, music.

  uv run tools/build.py projects/<p>          → projects/<p>/composition/ (generated: never edit it, build again)

Everything comes from project.json (Claude edits it; the creator can too):

  "platform": "reels"               styles/platforms.json: frame size and safe zone (reels, tiktok, shorts, all)
  "captions": {
    "style": "clean",               styles/captions/<style>.json (clean, highlight, word-box, boxed, minimal, one-word),
                                    or the creator's own in my/styles/captions/ (theirs wins on the same name)
    "position": "low",              low (just above the apps' bottom buttons) or middle
    "offset": 0,                    px, moves the captions up (+) or down (−)
    "replace": {}, "fixes": [], "hide": []      corrections, see tools/captions.py
  },
  "camera": {
    "jump_zoom": 0,                 e.g. 0.08: every other shot is 8 % closer, which hides jump cuts (0 = off)
    "punch": ["@honestly", 12.4],   punch-ins: on a word ("@word", "@word#2" for its 2nd time) or at a time (s)
    "punch_scale": 1.12             how close a punch-in goes
  },
  "hook": {"text": "I tried this for 2 weeks", "until": 3.0, "look": "white"}    a title at the top (white|dark|outline)
  "music": {"file": "music/track.mp3", "level": -16, "start": 0}    level = dB under the voice (−16 = clearly under)
  "motion": [{"file": "motion/title.html", "start": 0.4, "duration": 2.5}]   optional motion pieces (workflows/motion_graphics.md);
                                    "move": [x, y] (px) and "scale" place a piece, e.g. a block that sits too low
  "sfx": [{"at": "@honestly", "sound": "pop", "volume": 0.3}]   sound effects (sfx/README.md); also "camera": {"punch_sfx":
                                    "whoosh"} on each punch-in and "hook": {"sfx": "pop"} when the hook appears
  "look": "natural"                 colour: natural, bright, warm, cool, punchy, soft, vintage, bw
  "progress_bar": true              a bar filling up at the top ({"color", "height", "position": "top"|"bottom"})

A horizontal video is made vertical by following the face (tools/face_track.py), one framing per shot, so the
picture never drifts inside a shot. All times are in cut.mp4 (transcript.txt shows them).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

from captions import key, load_style, project_groups
from common import (HF_VERSION, ROOT, duration, ffmpeg, find_font, load_project, loudness, platform_spec, probe,
                    project_dir, read_json, rel, run, utf8_console, video_stream, write_json)
from face_track import ensure as ensure_face
from face_track import shot_face, shots_of

TEMPLATES = ROOT / "templates"
PUNCH_IN = 0.25      # s a punch-in takes
PUNCH_MIN = 0.8      # s a punch-in must hold before the next cut, else it is skipped
MARGIN = 24          # px inside the safe zone
BOTTOM_MARGIN = 40   # px between low captions and the bottom safe line (room for descenders and the outline)


def js(data) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def fill(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    left = re.findall(r"\{\{[A-Z_]+\}\}", text)
    if left:
        sys.exit(f"template placeholders left unfilled: {', '.join(sorted(set(left)))}")
    return text


def font_file(style: dict) -> tuple[str, Path]:
    """The style's font: the creator's own in my/fonts/ first, then the ones shipped in fonts/ (common.find_font)."""
    name = style["font"]
    path = find_font(name, style.get("font_file"))
    if not path:
        sys.exit(f"font {name!r} not found: put its file (.ttf, .otf, .woff2) in my/fonts/")
    return name, path


def font_faces(fonts: dict[str, Path]) -> str:
    fmt = {".ttf": "truetype", ".otf": "opentype", ".woff2": "woff2", ".woff": "woff"}
    return "\n        ".join(
        f'@font-face {{ font-family: "{n}"; src: url("assets/fonts/{p.name}") format("{fmt.get(p.suffix.lower(), "truetype")}"); '
        f"font-weight: 100 900; font-display: block; }}" for n, p in fonts.items())


def sync_file(src: Path, dst: Path) -> None:
    """dst = src, linked when possible (no second copy of a big video), copied otherwise; skipped when unchanged."""
    if dst.exists() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    dst.unlink(missing_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def band_at(bands: list, y: float) -> list:
    return next((b for b in bands if b[0] <= y < b[1]), bands[-1] if y >= bands[-1][0] else bands[0])


def centred(W: int, band: list) -> tuple[int, int, bool]:
    """x and width of a box inside a safe band: centred on the frame when that leaves room, else centred in the band
    (TikTok's button rail on the right pushes low captions left of centre)."""
    left, right = band[2] + MARGIN, band[3] - MARGIN
    half = min(W / 2 - left, right - W / 2)
    if 2 * half >= 600:
        return round(W / 2 - half), round(2 * half), False
    return round(left), round(right - left), True


def safe_layout(spec: dict, cfg: dict) -> tuple[dict, str | None]:
    W, H = spec["size"]
    bands = spec["bands"]
    pos = cfg.get("position", "low")
    off = float(cfg.get("offset", 0) or 0)
    lay = {"height": 640, "position": pos}
    if pos == "middle":
        cy = H * 0.5 - off
        lay["center_y"] = round(cy)
        band = band_at(bands, cy)
    else:
        bottom_y = bands[-1][1] - BOTTOM_MARGIN - off
        lay["bottom"] = round(H - bottom_y)
        band = band_at(bands, bottom_y - 80)
    lay["left"], lay["width"], shifted = centred(W, band)
    return lay, "captions sit left of centre to clear TikTok's buttons" if shifted else None


def anchor_time(a, words: list[dict]) -> float | None:
    if isinstance(a, (int, float)):
        return float(a)
    m = re.fullmatch(r"@(.+?)(?:#(\d+))?", str(a).strip())
    if not m:
        return None
    want, nth = [key(x) for x in m.group(1).split()], int(m.group(2) or 1)
    seen = 0
    for i in range(len(words)):
        if [key(w["word"]) for w in words[i:i + len(want)]] == want:
            seen += 1
            if seen == nth:
                return words[i]["start"]
    return None


def camera(P: Path, project: dict, W: int, H: int, sw: int, sh: int, total: float, words: list[dict]) -> tuple[list, list]:
    cfg = project.get("camera") or {}
    jump = float(cfg.get("jump_zoom") or 0)
    punches = cfg.get("punch") or []
    pscale = float(cfg.get("punch_scale", 1.12))
    s0 = max(W / sw, H / sh)
    wider = sw / sh > W / H + 0.01        # horizontal (or square, 4:3…) source: cropped at the sides, face centred
    notes = []
    face = ensure_face(P) if (wider or jump > 0 or punches) else None
    x0, y0 = (W - sw * s0) / 2, (H - sh * s0) / 2
    shots = shots_of(P, total)

    faces, last = [], None
    for t0, t1 in shots:
        f = shot_face(face, t0, t1) if face else None
        faces.append(f or last)
        last = f or last
    if face and not any(faces):
        notes.append("no face found: framing stays centred")

    def frame(f: dict | None, z: float) -> dict:
        s = s0 * z
        cx, eye = (f["cx"], f["eye"]) if f else (sw / 2, sh * 0.4)
        xc = W / 2 if wider else cx * s0 + x0
        yc = eye * s0 + y0
        return {"x": round(min(0.0, max(W - sw * s, xc - cx * s)), 1),
                "y": round(min(0.0, max(H - sh * s, yc - eye * s)), 1), "scale": round(s, 5)}

    cam, prev = [], None
    zooms = []
    for k, (t0, _t1) in enumerate(shots):
        z = 1 + (jump if jump > 0 and k % 2 == 1 else 0)
        zooms.append(z)
        f = frame(faces[k], z)
        if f != prev:
            cam.append({"t": round(t0, 3), "f": f})
        prev = f
    for a in punches:
        t = anchor_time(a, words)
        if t is None:
            notes.append(f"punch-in {a!r}: word not found in transcript.txt, skipped")
            continue
        k = next((i for i, (t0, t1) in enumerate(shots) if t0 <= t < t1), None)
        if k is None or shots[k][1] - t < PUNCH_MIN:
            notes.append(f"punch-in {a!r} at {t:.2f} s: a cut follows too soon, skipped")
            continue
        cam.append({"t": round(t, 3), "f": frame(faces[k], zooms[k] * pscale), "anim": PUNCH_IN})
        nxt = shots[k][1]
        if not any(abs(c["t"] - nxt) < 1e-3 and "anim" not in c for c in cam) and nxt < total - 0.01:
            cam.append({"t": round(nxt, 3), "f": frame(faces[k + 1] if k + 1 < len(faces) else faces[k], zooms[k + 1] if k + 1 < len(zooms) else 1)})
    cam.sort(key=lambda c: (c["t"], "anim" in c))
    if not cam:
        cam = [{"t": 0, "f": frame(None, 1)}]
    if cam[0]["t"] > 0:
        cam.insert(0, {"t": 0, "f": cam[0]["f"]})
    desc = ("horizontal → vertical, following the face" if wider else "full frame") + (
        f", jump zoom {jump:.0%}" if jump else "") + (f", {sum('anim' in c for c in cam)} punch-in(s)" if punches else "")
    return cam, notes + [desc]


def prepare_music(P: Path, project: dict, assets: Path, total: float) -> tuple[str, str | None]:
    m = project.get("music")
    if not m:
        (assets / "music.m4a").unlink(missing_ok=True)
        return "", None
    src = Path(m["file"]) if Path(m["file"]).is_absolute() else P / m["file"]
    if not src.is_file():
        sys.exit(f"music file not found: {src}")
    level, start = float(m.get("level", -16)), float(m.get("start", 0))
    fade_in, fade_out = float(m.get("fade_in", 0.4)), float(m.get("fade_out", 1.5))
    dst = assets / "music.m4a"
    stamp = json.dumps([src.stat().st_size, int(src.stat().st_mtime), level, start, fade_in, fade_out, round(total, 3),
                        (P / "cut.mp4").stat().st_size])
    stamp_file = assets / ".music.stamp"
    if not (dst.exists() and stamp_file.exists() and stamp_file.read_text(encoding="utf-8") == stamp):
        voice, _ = loudness(P / "cut.mp4")
        music, _ = loudness(src)
        gain = voice + level - music
        run([ffmpeg(), "-v", "error", "-y", "-stream_loop", "-1", "-ss", str(start), "-i", str(src), "-t", f"{total:.3f}",
             "-vn", "-af", f"volume={gain:.2f}dB,afade=t=in:st=0:d={fade_in},afade=t=out:st={max(0, total - fade_out):.3f}:d={fade_out}",
             "-ac", "2", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(dst)])
        stamp_file.write_text(stamp, encoding="utf-8")
    tag = (f'      <audio id="music" src="assets/music.m4a" data-start="0" data-duration="{total}" '
           f'data-track-index="21" data-volume="1"></audio>')
    return tag, f"music {src.name}, {level:+.0f} dB under the voice"


def hook_html(hook: dict | None, total: float) -> str:
    if not hook or not hook.get("text"):
        return ""
    until = min(float(hook.get("until", 3.0)), total)
    look = hook.get("look", "white")
    if look not in ("white", "dark", "outline"):
        sys.exit("hook look must be white, dark or outline")
    return (f'      <div id="hook" class="clip" data-start="0" data-duration="{until}" data-track-index="2">\n'
            f'        <span id="hook-text" class="{look}">{html.escape(hook["text"])}</span>\n'
            f"      </div>")


LOOKS = {  # "look" in project.json: a light colour treatment of the footage (CSS/SVG filters, rendered by the browser)
    "natural": "none",
    "bright": "brightness(1.07) contrast(1.04) saturate(1.06)",
    "warm": "url(#lk-warm) saturate(1.05)",
    "cool": "url(#lk-cool) saturate(1.02)",
    "punchy": "contrast(1.12) saturate(1.22)",
    "soft": "contrast(0.93) brightness(1.04) saturate(0.95)",
    "vintage": "sepia(0.3) contrast(0.95) saturate(0.92) brightness(1.03)",
    "bw": "grayscale(1) contrast(1.1)",
}
LOOK_DEFS = ('<svg width="0" height="0" style="position:absolute"><defs>'
             '<filter id="lk-warm"><feColorMatrix type="matrix" values="1.06 0 0 0 0.01  0 1.01 0 0 0  0 0 0.92 0 0  0 0 0 1 0"/></filter>'
             '<filter id="lk-cool"><feColorMatrix type="matrix" values="0.95 0 0 0 0  0 1 0 0 0.005  0 0 1.07 0 0.01  0 0 0 1 0"/></filter>'
             "</defs></svg>")
SOUND_EXT = (".wav", ".mp3", ".ogg", ".m4a")


# Sounds shipped in 0.3.0 and replaced in 0.4.0: projects made before keep a sound on rebuild.
RENAMED_SOUNDS = {"tick": "click", "toggle": "click", "blip": "pop", "pluck": "pop", "swipe-up": "swipe",
                  "swipe-down": "swipe", "glass": "ding", "bong": "chime"}


def find_sound(name: str) -> Path | None:
    """A sound effect by name: the creator's own in my/sfx/ first, then the ones shipped in sfx/ (old names of
    replaced sounds lead to their closest new one)."""
    for n in (name, RENAMED_SOUNDS.get(name)):
        for base in (ROOT / "my" / "sfx", ROOT / "sfx"):
            for ext in SOUND_EXT:
                if n and (base / f"{n}{ext}").is_file():
                    return base / f"{n}{ext}"
    return None


def sfx_html(project: dict, assets: Path, total: float, words: list[dict], cam: list[dict]) -> tuple[str, list[str]]:
    """Sound effects: "sfx": [{"at": "@word" or seconds, "sound": "pop", "volume": 0.5}], plus "camera": {"punch_sfx":
    "whoosh"} on every punch-in and "hook": {"sfx": "pop"} when the hook appears."""
    hits = list(project.get("sfx") or [])
    punch_sfx = (project.get("camera") or {}).get("punch_sfx")
    if punch_sfx:
        hits += [{"at": max(0.0, c["t"] - 0.05), "sound": punch_sfx, "volume": 0.35} for c in cam if c.get("anim")]
    hook = project.get("hook") or {}
    if hook.get("text") and hook.get("sfx"):
        hits.append({"at": 0.0, "sound": hook["sfx"], "volume": 0.45})
    tags, notes = [], []
    rules = {**(read_json(ROOT / "sfx" / "sounds.json", {}) or {}), **(read_json(ROOT / "my" / "sfx" / "sounds.json", {}) or {})}
    used: dict[str, list[float]] = {}
    for k, h in enumerate(hits):
        t = anchor_time(h.get("at", 0), words)
        src = find_sound(str(h.get("sound", "")))
        if t is not None and src:
            used.setdefault(src.stem, []).append(round(t, 2))
        if t is None or not src:
            notes.append(f"sound {h.get('sound')!r} at {h.get('at')!r}: " + ("word not found" if t is None else
                         "no such sound (see sfx/README.md or my/sfx/)") + ", skipped")
            continue
        if t >= total:
            continue
        (assets / "sfx").mkdir(exist_ok=True)
        sync_file(src, assets / "sfx" / src.name)
        d = round(min(duration(src), total - t), 3)
        vol = float(h.get("volume", 0.3))
        tags.append(f'      <audio id="sfx-{k}" src="assets/sfx/{src.name}" data-start="{round(t, 3)}" data-duration="{d}" '
                    f'data-track-index="{30 + k}" data-volume="{vol}"></audio>')
    if tags:
        notes.append(f"{len(tags)} sound effect(s)")
    # sfx/sounds.json: strong sounds only in their moment and once; a few effects per video, not a soundboard
    if len(tags) > 5:
        notes.append(f"⚠ {len(tags)} sound effects: too many for a natural video, keep the few that match a moment (sfx/README.md)")
    for name, times in used.items():
        r = rules.get(name) or {}
        cap = r.get("max_per_video")
        if cap and len(times) > cap:
            notes.append(f"⚠ \"{name}\" used {len(times)} times (max {cap}): {r.get('use_when', '')}")
        if r.get("intensity") == "strong":
            notes.append(f"check \"{name}\" at {', '.join(f'{x} s' for x in times)} is: {r.get('use_when', '')}"
                         + (f" (not: {r['avoid']})" if r.get("avoid") else ""))
    return "\n".join(tags), notes


def progress_html(project: dict, W: int, H: int) -> str:
    """"progress_bar": true or {"color": "#FFFFFF", "height": 8, "position": "top"|"bottom"}: a bar filling up over the video."""
    pb = project.get("progress_bar")
    if not pb:
        return ""
    pb = pb if isinstance(pb, dict) else {}
    h = int(pb.get("height", 8))
    y = 0 if pb.get("position", "top") == "top" else H - h
    color = html.escape(str(pb.get("color", "#FFFFFF")))
    return (f'      <div id="progress" style="position:absolute;left:0;top:{y}px;width:{W}px;height:{h}px;'
            f'background:rgba(0,0,0,0.25)"><div id="progress-fill" style="width:100%;height:100%;background:{color};'
            f'transform-origin:0 50%"></div></div>')


def motion_html(P: Path, project: dict, comp: Path, W: int, H: int, total: float) -> tuple[str, list[str]]:
    """Motion pieces (workflows/motion_graphics.md): sub-compositions from projects/<p>/motion/, mounted above the video
    and under the captions, at their time."""
    tags, notes = [], []
    for k, m in enumerate(project.get("motion") or []):
        src = P / m["file"]
        if not src.is_file():
            sys.exit(f"motion file not found: {src}")
        text = src.read_text(encoding="utf-8")
        cid = re.search(r'data-composition-id="([^"]+)"', text)
        if not cid:
            sys.exit(f"{src}: no data-composition-id (a HyperFrames sub-composition needs one, see workflows/motion_graphics.md)")
        start, dur = float(m.get("start", 0)), float(m.get("duration", 3))
        if start + dur > total + 0.01:
            notes.append(f"motion {src.name} ends after the video ({start + dur:.2f} s > {total} s): cut at the end")
            dur = max(0.1, total - start)
        shutil.copyfile(src, comp / "compositions" / src.name)
        for extra in ((P / "motion" / "assets").glob("*") if (P / "motion" / "assets").is_dir() else []):
            sync_file(extra, comp / "assets" / extra.name)  # images a block uses (avatar, logo), as assets/<name>
        mx, my = (m.get("move") or [0, 0])[:2]
        scale = float(m.get("scale", 1))
        place = (f' style="transform: translate({float(mx)}px, {float(my)}px) scale({scale}); transform-origin: 50% 50%"'
                 if (mx or my or scale != 1) else "")
        tags.append(f'      <div id="motion-{k}" data-composition-id="{cid.group(1)}" data-composition-src="compositions/{src.name}" '
                    f'data-start="{start}" data-duration="{round(dur, 3)}" data-track-index="{3 + k}" data-width="{W}" '
                    f'data-height="{H}"{place}></div>')
        notes.append(f"motion {src.name} at {start}–{start + dur:.2f} s")
    return "\n".join(tags), notes


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    a = ap.parse_args()
    utf8_console()
    P = project_dir(a.project)
    project = load_project(P)
    cut = P / "cut.mp4"
    tr = read_json(P / "transcript.json")
    if not cut.exists() or not tr:
        sys.exit("no cut.mp4 / transcript.json yet: run tools/cut.py first")

    spec = platform_spec(project.get("platform", "reels"))
    W, H = spec["size"]
    fps = int(project.get("fps", spec["fps"]))
    v = video_stream(probe(cut))
    sw, sh = int(v["width"]), int(v["height"])
    total = round(duration(cut), 3)

    cfg = project.get("captions", {}) or {}
    groups, style = project_groups(P)
    style_name = cfg.get("style", "clean")
    layout, layout_note = safe_layout(spec, cfg)
    cam, cam_notes = camera(P, project, W, H, sw, sh, total, tr["words"])

    comp = P / "composition"
    assets = comp / "assets"
    (assets / "fonts").mkdir(parents=True, exist_ok=True)
    (comp / "compositions").mkdir(exist_ok=True)
    sync_file(cut, assets / "cut.mp4")
    music_tag, music_note = prepare_music(P, project, assets, total)

    fname, fpath = font_file(style)
    fonts = {fname: fpath}
    hook = project.get("hook")
    if hook and "look" not in hook and project.get("hook_look"):  # a format's default hook look (formats/*.json)
        hook = {**hook, "look": project["hook_look"]}
    if hook:
        hstyle = load_style(hook["style"]) if hook.get("style") else style
        hn, hp = font_file(hstyle)
        fonts[hn] = hp
    for p in fonts.values():
        sync_file(p, assets / "fonts" / p.name)
    faces = font_faces(fonts)

    captions_html = fill((TEMPLATES / "captions" / "captions.template.html").read_text(encoding="utf-8"), {
        "FONT_FACES": faces, "WIDTH": W, "HEIGHT": H, "STYLE": js(style), "DATA": js({"groups": groups}),
        "LAYOUT": js(layout), "DURATION": total})
    captions_html = re.sub(r"<!--.*?-->\n", "", captions_html, count=1, flags=re.S)
    (comp / "compositions" / "captions.html").write_text(captions_html, encoding="utf-8")

    motion_tags, motion_notes = motion_html(P, project, comp, W, H, total)
    sfx_tags, sfx_notes = sfx_html(project, assets, total, tr["words"], cam)
    look = project.get("look") or "natural"
    if look not in LOOKS:
        sys.exit(f"unknown look {look!r}: one of {', '.join(LOOKS)}")
    top_band = spec["bands"][0]
    hook_left, hook_width, _ = centred(W, top_band)
    index = fill((TEMPLATES / "composition" / "index.template.html").read_text(encoding="utf-8"), {
        "TITLE": html.escape(project.get("title", P.name)), "FONT_FACES": faces, "WIDTH": W, "HEIGHT": H, "FPS": fps,
        "DURATION": total, "SRC_W": sw, "SRC_H": sh, "CAM": js(cam), "MUSIC": music_tag, "HOOK": hook_html(hook, total), "MOTION": motion_tags,
        "SFX": sfx_tags, "LOOK_FILTER": LOOKS[look], "LOOK_DEFS": LOOK_DEFS if look in ("warm", "cool") else "",
        "PROGRESS": progress_html(project, W, H),
        "HOOK_LEFT": hook_left, "HOOK_WIDTH": hook_width, "HOOK_TOP": top_band[0] + MARGIN,
        "HOOK_FONT": list(fonts)[-1], "HOOK_SIZE": int((hook or {}).get("size", 60))})
    index = re.sub(r"<!--.*?-->\n", "", index, count=1, flags=re.S)
    (comp / "index.html").write_text(index, encoding="utf-8")

    hf = f"npx --yes hyperframes@{HF_VERSION}"
    write_json(comp / "package.json", {"name": "composition", "private": True, "type": "module", "scripts": {
        "dev": f"{hf} preview", "check": f"{hf} check", "render": f"{hf} render"}})
    write_json(comp / "meta.json", {"id": P.name, "name": project.get("title", P.name)})
    write_json(comp / "hyperframes.json", {"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                                           "paths": {"blocks": "compositions", "components": "compositions/components",
                                                     "assets": "assets"}, "media": {"autoProxy": True}})

    print(f"-> {rel(comp)}  ({total} s, {W}x{H} {fps} fps, platform {project.get('platform', 'all')})")
    print(f"   captions: {len(groups)}, style {style_name}, {layout['position']}" + (f" ({layout_note})" if layout_note else ""))
    for n in cam_notes:
        print(f"   camera: {n}")
    if hook:
        print(f"   hook: \"{hook.get('text')}\" until {hook.get('until', 3.0)} s")
    if music_note:
        print(f"   {music_note}")
    for n in motion_notes + sfx_notes:
        print(f"   {n}")
    if look != "natural":
        print(f"   look: {look}")
    if project.get("progress_bar"):
        print("   progress bar")
    print(f"next: uv run tools/render.py {rel(P)}")


if __name__ == "__main__":
    main()
