"""Check that this computer has everything the tools need, and say how to fix what is missing.

  uv run tools/doctor.py

Run it after the setup script, and whenever something fails in a strange way. Every line is OK, WARN (works, with a
limit) or FIX (must be fixed; the command to run is printed under it, for this computer).
"""
from __future__ import annotations

import importlib
import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

from common import HF_VERSION, ffmpeg_has_filter, hf_env, utf8_console

MAC = sys.platform == "darwin"
WIN = sys.platform == "win32"
NODE_MIN = (22, 19)
problems = 0


def say(status: str, what: str, detail: str = "", fix: str = "") -> None:
    global problems
    if status == "FIX":
        problems += 1
    print(f"{status:4}  {what}" + (f": {detail}" if detail else ""))
    if fix:
        print(f"      → {fix}")


def out(cmd: list[str], timeout: int = 60) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env=hf_env())
        return (r.stdout or "") + (r.stderr or "") if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def by_os(mac: str, win: str) -> str:
    return mac if MAC else win if WIN else mac.replace("brew install", "your package manager: install")


def main() -> None:
    utf8_console()
    print(f"LastTake doctor: {platform.system()} {platform.release()} ({platform.machine()}), "
          f"Python {platform.python_version()}\n")

    # ffmpeg
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        v = re.search(r"ffmpeg version (\S+)", out(["ffmpeg", "-version"]) or "")
        say("OK", "ffmpeg", v.group(1) if v else "")
        if not ffmpeg_has_filter("zscale"):
            say("WARN", "ffmpeg has no zscale filter", "iPhone HDR clips can't be converted to normal colour",
                by_os("brew reinstall ffmpeg", "winget install Gyan.FFmpeg  (the full build has it)"))
    else:
        say("FIX", "ffmpeg not found", "", by_os("brew install ffmpeg", "winget install Gyan.FFmpeg   (then open a new terminal)"))

    # node / npx
    node = out(["node", "--version"]) if shutil.which("node") else None
    m = re.search(r"v(\d+)\.(\d+)", node or "")
    if not m:
        say("FIX", "Node.js not found", "HyperFrames needs Node 22.19 or newer",
            by_os("brew install node", "winget install OpenJS.NodeJS.LTS   (then open a new terminal)"))
    elif (int(m.group(1)), int(m.group(2))) < NODE_MIN:
        say("FIX", "Node.js too old", node.strip(), by_os("brew upgrade node", "winget upgrade OpenJS.NodeJS.LTS"))
    else:
        say("OK", "Node.js", node.strip())
    npx = shutil.which("npx")

    # HyperFrames
    if npx and m:
        hv = out([npx, "--yes", f"hyperframes@{HF_VERSION}", "--version"], timeout=300)
        if hv:
            say("OK", "HyperFrames", f"{HF_VERSION} (pinned in tools/common.py)")
            models = out([npx, "--yes", f"hyperframes@{HF_VERSION}", "models", "list", "--json"], timeout=120)
            try:
                pk = next(x for x in json.loads(models[models.index("{"):])["models"] if x["engine"] == "parakeet")
                if pk.get("installed"):
                    say("OK", "Parakeet speech model", "installed")
                else:
                    say("FIX", "Parakeet speech model not installed", "transcription needs it",
                        f"npx --yes hyperframes@{HF_VERSION} models install parakeet")
            except (ValueError, TypeError, StopIteration, KeyError):
                say("WARN", "could not list HyperFrames models", "", f"npx --yes hyperframes@{HF_VERSION} models list")
            dr = out([npx, "--yes", f"hyperframes@{HF_VERSION}", "doctor"], timeout=300) or ""
            chrome = next((ln for ln in dr.splitlines() if "Chrome" in ln), "")
            if "✓" in chrome:
                say("OK", "Chrome for rendering", "found")
            else:
                say("WARN", "Chrome for rendering", "not found yet; HyperFrames downloads it on the first render",
                    f"npx --yes hyperframes@{HF_VERSION} doctor   (shows details)")
        else:
            say("FIX", "HyperFrames would not start", "check the internet connection",
                f"npx --yes hyperframes@{HF_VERSION} --version")

    # Python packages
    missing = []
    for mod in ("numpy", "PIL", "cv2", "rapidocr", "onnxruntime"):
        try:
            importlib.import_module(mod)
        except Exception:  # noqa: BLE001 (any import failure means the same fix)
            missing.append(mod)
    if missing:
        say("FIX", "Python packages missing", ", ".join(missing), "uv sync")
    else:
        say("OK", "Python packages", "numpy, pillow, opencv, rapidocr, onnxruntime")

    # Claude Code skills for motion work (optional)
    skills = Path.home() / ".claude" / "skills" / "hyperframes"
    if skills.exists():
        say("OK", "HyperFrames skills for Claude", "installed (motion graphics, animation)")
    else:
        say("WARN", "HyperFrames skills for Claude not installed", "only needed for motion graphics",
            f"npx --yes hyperframes@{HF_VERSION} skills")

    # git and updates
    if not shutil.which("git"):
        say("WARN", "git not found", "needed to download updates of this repo", by_os("xcode-select --install", "winget install Git.Git"))
    else:
        from update import check, one_line
        st = check(fetch_timeout=10)
        say("WARN" if st["state"] == "behind" else "OK", one_line(st))

    print()
    print("All good: drop a video and ask Claude to edit it." if not problems else
          f"{problems} thing{'s' if problems > 1 else ''} to fix (the → lines), then run this again.")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
