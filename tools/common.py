"""Shared helpers for every tool: paths, the pinned HyperFrames CLI, ffmpeg/ffprobe, sound levels, project files.

Works the same on macOS and Windows: no shell strings, no OS-specific paths, UTF-8 everywhere.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "projects"
TMP = ROOT / ".tmp"
MY = ROOT / "my"  # the creator's own fonts, caption styles and defaults (my/README.md): updates never touch it
FONT_EXT = (".ttf", ".otf", ".woff2", ".woff")

# HyperFrames ships new versions often, and a new version can change how a video renders. Every render uses this pin.
# To upgrade: change it, render one finished project again and compare (README, "Upgrading HyperFrames").
HF_VERSION = "0.10.24"

HOP = 0.01  # seconds: sound levels are read every 10 ms


def utf8_console() -> None:
    """Windows consoles default to a legacy code page; print UTF-8 instead of crashing on a curly quote."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass


def need(tool: str, hint: str) -> str:
    path = shutil.which(tool)
    if not path:
        sys.exit(f"{tool} was not found. {hint}\nRun `uv run tools/doctor.py` to see what is missing.")
    return path


def ffmpeg() -> str:
    return need("ffmpeg", "Install ffmpeg (Mac: brew install ffmpeg / Windows: winget install Gyan.FFmpeg).")


def ffprobe() -> str:
    return need("ffprobe", "It comes with ffmpeg (Mac: brew install ffmpeg / Windows: winget install Gyan.FFmpeg).")


def hf_cmd(*args: str) -> list[str]:
    """The pinned HyperFrames CLI. Never call a bare `npx hyperframes`: it would take whatever shipped today."""
    npx = need("npx", "Install Node.js 22 or newer (Mac: brew install node / Windows: winget install OpenJS.NodeJS.LTS).")
    return [npx, "--yes", f"hyperframes@{HF_VERSION}", *args]


def hf_env() -> dict:
    return {**os.environ, "HYPERFRAMES_SKIP_SKILLS": "1"}


def run(cmd: list, cwd: Path | None = None, capture: bool = False, check: bool = True, env: dict | None = None,
        quiet_fail: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=capture, text=True, encoding="utf-8",
                       errors="replace", env=env)
    if check and r.returncode != 0:
        if capture and not quiet_fail:
            print((r.stdout or "")[-3000:], (r.stderr or "")[-3000:], sep="\n", file=sys.stderr)
        sys.exit(f"failed: {' '.join(str(c) for c in cmd[:6])}{' …' if len(cmd) > 6 else ''}")
    return r


# ---- media -----------------------------------------------------------------------------------------------------

def probe(path: Path | str) -> dict:
    r = run([ffprobe(), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], capture=True)
    return json.loads(r.stdout)


def duration(path: Path | str) -> float:
    info = probe(path)
    return float(info["format"]["duration"])


def video_stream(info: dict) -> dict | None:
    return next((s for s in info["streams"] if s.get("codec_type") == "video"
                 and not s.get("disposition", {}).get("attached_pic")), None)


def audio_stream(info: dict) -> dict | None:
    return next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)


def rotation(stream: dict) -> int:
    """Degrees a player rotates the picture (phones store portrait video as landscape + a rotation flag)."""
    for sd in stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            return int(round(float(sd["rotation"]))) % 360
    tag = stream.get("tags", {}).get("rotate")
    return int(tag) % 360 if tag else 0


def display_size(stream: dict) -> tuple[int, int]:
    w, h = int(stream["width"]), int(stream["height"])
    return (h, w) if rotation(stream) in (90, 270) else (w, h)


def fps_of(stream: dict) -> float:
    num, _, den = (stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "30/1").partition("/")
    try:
        return float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return 30.0


def is_hdr(stream: dict) -> bool:
    return stream.get("color_transfer") in ("arib-std-b67", "smpte2084")


@lru_cache(maxsize=None)
def ffmpeg_has_filter(name: str) -> bool:
    r = run([ffmpeg(), "-hide_banner", "-filters"], capture=True, check=False)
    return re.search(rf"^\s*\S+\s+{re.escape(name)}\s", r.stdout or "", re.M) is not None


@lru_cache(maxsize=None)
def ffmpeg_major() -> int:
    r = run([ffmpeg(), "-version"], capture=True, check=False)
    m = re.search(r"ffmpeg version n?(\d+)\.", r.stdout or "")
    return int(m.group(1)) if m else 99  # git builds ("N-12345-…") are newer than any release


def filter_script_args(graph: str, script: Path) -> list[str]:
    """Pass a long filter graph through a file: a command line has a length limit on Windows."""
    script.write_text(graph, encoding="utf-8")
    return ["-/filter_complex", str(script)] if ffmpeg_major() >= 7 else ["-filter_complex_script", str(script)]


def levels(media: Path | str) -> np.ndarray:
    """Sound level in dB every HOP seconds (mono, 16 kHz)."""
    sr = 16000
    p = subprocess.run([ffmpeg(), "-v", "error", "-i", str(media), "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                       capture_output=True, check=True)
    x = np.frombuffer(p.stdout, np.int16).astype(np.float64) / 32768
    n = int(sr * HOP)
    x = x[: len(x) // n * n].reshape(-1, n)
    return 20 * np.log10(np.sqrt((x ** 2).mean(axis=1)) + 1e-6)


def silence_threshold(db: np.ndarray) -> float:
    """A threshold between the room's noise floor and the voice, so a quiet bedroom and a noisy kitchen both work."""
    floor, voice = float(np.percentile(db, 5)), float(np.percentile(db, 95))
    return float(np.clip(floor + 0.35 * (voice - floor), floor + 6, voice - 12))


def silences(db: np.ndarray, threshold: float | None = None, min_len: float = 0.02) -> list[tuple[float, float]]:
    thr = silence_threshold(db) if threshold is None else threshold
    quiet = np.concatenate(([0], (db < thr).astype(int), [0]))
    edges = np.flatnonzero(np.diff(quiet))
    return [(round(float(a) * HOP, 2), round(float(b) * HOP, 2))
            for a, b in zip(edges[::2], edges[1::2]) if (b - a) * HOP >= min_len]


def loudness(path: Path | str, af: str = "anull") -> tuple[float, float]:
    """Integrated loudness (LUFS) and true peak (dBTP)."""
    r = run([ffmpeg(), "-hide_banner", "-i", str(path), "-vn", "-af", f"{af},ebur128=peak=true", "-f", "null", "-"],
            capture=True, check=False)
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr or "")
    tp = re.search(r"True peak:\s*Peak:\s*(-?[\d.]+|-inf)", r.stderr or "")
    return (float(i[-1]) if i else -99.0), (float(tp.group(1)) if tp and tp.group(1) != "-inf" else -99.0)


# ---- projects --------------------------------------------------------------------------------------------------

def read_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def project_dir(arg: str) -> Path:
    """`projects/2026-12-08-serum`, `2026-12-08-serum`, or an absolute path."""
    for cand in (Path(arg), ROOT / arg, PROJECTS / arg):
        if (cand / "project.json").exists():
            return cand.resolve()
    sys.exit(f"no project at {arg} (a project folder has a project.json; create one with tools/new_project.py)")


def load_project(P: Path) -> dict:
    return read_json(P / "project.json", {})


def style_path(name: str) -> Path | None:
    """A caption style: the creator's (my/styles/captions/) wins over the built-in one with the same name."""
    for base in (MY / "styles" / "captions", ROOT / "styles" / "captions"):
        if (base / f"{name}.json").is_file():
            return base / f"{name}.json"
    return None


def style_names() -> list[str]:
    return sorted({p.stem for base in (MY / "styles" / "captions", ROOT / "styles" / "captions") for p in base.glob("*.json")})


def find_font(name: str, hint: str | None = None) -> Path | None:
    """A font file: the style's "font_file" if given (a path from the repo root, or from my/), else the first file in
    my/fonts/, then fonts/, whose name starts with the font's name ("Montserrat" → Montserrat-Variable.ttf)."""
    if hint:
        for base in (ROOT, MY, MY / "fonts"):
            if (base / hint).is_file():
                return base / hint
    def norm(s: str) -> str:
        return re.sub(r"[^a-z0-9]", "", s.lower())
    for base in (MY / "fonts", ROOT / "fonts"):
        found = [f for f in (base.rglob("*") if base.is_dir() else [])
                 if f.suffix.lower() in FONT_EXT and norm(f.stem).startswith(norm(name))]
        if found:  # the closest name: "Playfair Display" → PlayfairDisplay-Variable, not PlayfairDisplay-Italic-Variable
            return min(found, key=lambda f: (len(norm(f.stem)), f.name))
    return None


def my_defaults() -> dict:
    """my/defaults.json: the creator's own defaults for new projects (platform, pace, captions, camera…)."""
    return read_json(MY / "defaults.json", {}) or {}


def platform_spec(name: str) -> dict:
    specs = read_json(ROOT / "styles" / "platforms.json")
    if name not in specs:
        sys.exit(f"unknown platform {name!r}: one of {', '.join(k for k in specs if not k.startswith('_'))}")
    return specs[name]


def mmss(t: float) -> str:
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m)}:{s:05.2f}"


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


utf8_console()  # at import: argparse prints --help (with its arrows and quotes) before a tool's main() runs
