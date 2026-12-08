"""See whether a newer LastTake is out, and install it.

  uv run tools/update.py            what's new since this computer's version (nothing changes)
  uv run tools/update.py --apply    install it: git pull, Python packages, then a setup check

Your videos are never touched: projects/ and inbox/ are not part of the repo.
Works when this folder is a git clone (the README's install). A folder from a ZIP can't update itself: download the
new ZIP and move projects/ and inbox/ into it.
If a file of the repo itself was changed here (a caption style, a template), --apply stops and lists it: copy the
change into a new file (e.g. styles/captions/my-style.json), put the original back (git checkout -- <file>), update.

Standard library only, on purpose: it must not hold the packages it is about to update.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*args: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout)


def version_of(pyproject: str) -> str:
    m = re.search(r'^version = "([^"]+)"', pyproject, re.M)
    return m.group(1) if m else "?"


def vtuple(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) or (0,)


def check(fetch_timeout: int = 20) -> dict:
    """{"state": "no-git"|"no-remote"|"offline"|"current"|"behind", "local", "remote", "behind", "dirty", "notes"}"""
    local = version_of((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    out = {"local": local, "remote": local, "behind": 0, "dirty": [], "notes": []}
    if not shutil.which("git") or git("rev-parse", "--is-inside-work-tree").returncode != 0:
        return {**out, "state": "no-git"}
    if git("rev-parse", "--abbrev-ref", "@{u}").returncode != 0:
        return {**out, "state": "no-remote"}
    try:
        if git("fetch", "--quiet", timeout=fetch_timeout).returncode != 0:
            return {**out, "state": "offline"}
    except subprocess.TimeoutExpired:
        return {**out, "state": "offline"}
    behind = int((git("rev-list", "--count", "HEAD..@{u}").stdout or "0").strip() or 0)
    remote_py = git("show", "@{u}:pyproject.toml").stdout or ""
    remote = version_of(remote_py) if remote_py else local
    dirty = [ln[3:] for ln in (git("status", "--porcelain", "--untracked-files=no").stdout or "").splitlines() if ln.strip()]
    notes = []
    changelog = git("show", "@{u}:CHANGELOG.md").stdout or ""
    for block in re.split(r"(?m)^## ", changelog)[1:]:
        head = block.splitlines()[0]
        m = re.match(r"\s*v?([\d.]+)", head)
        if m and vtuple(m.group(1)) > vtuple(local):
            notes.append("## " + block.strip())
    if behind and not notes:
        notes = [ln for ln in (git("log", "--format=- %s", "HEAD..@{u}").stdout or "").splitlines()]
    return {**out, "state": "behind" if behind else "current", "remote": remote, "behind": behind, "dirty": dirty,
            "notes": notes}


def one_line(st: dict) -> str:
    return {
        "no-git": f"LastTake {st['local']} (from a ZIP: updates mean downloading the new ZIP)",
        "no-remote": f"LastTake {st['local']} (not connected to GitHub: no update check)",
        "offline": f"LastTake {st['local']} (couldn't reach GitHub to check for updates)",
        "current": f"LastTake {st['local']}, up to date",
        "behind": f"LastTake {st['remote']} is out (you have {st['local']}): tell Claude \"update LastTake\"",
    }[st["state"]]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="install the update")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

    st = check()
    print(one_line(st))
    if st["state"] != "behind":
        sys.exit(0)
    if st["notes"]:
        print("\nWhat's new:\n")
        print("\n\n".join(st["notes"]))
    if not a.apply:
        print("\nInstall it with: uv run tools/update.py --apply")
        return

    if st["dirty"]:
        print("\nThese files of the repo were changed on this computer, so the update would overwrite them:")
        print("\n".join(f"  {f}" for f in st["dirty"]))
        print("Copy each change into a new file, put the original back (git checkout -- <file>), then update again.")
        sys.exit(1)
    r = git("pull", "--ff-only", timeout=300)
    if r.returncode != 0:
        print(r.stdout, r.stderr, sep="\n")
        sys.exit("the update could not be applied (see above); nothing was changed in your projects")
    print(f"\nupdated to {version_of((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))}")
    uv = shutil.which("uv")
    if uv:
        subprocess.run([uv, "sync", "--quiet"], cwd=ROOT)
        subprocess.run([uv, "run", "tools/doctor.py"], cwd=ROOT)
    else:
        print("now run: uv sync, then uv run tools/doctor.py")


if __name__ == "__main__":
    main()
