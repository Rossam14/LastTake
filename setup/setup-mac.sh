#!/usr/bin/env bash
# One-time setup on a Mac (Apple Silicon or Intel). In Terminal, from this folder:
#   bash setup/setup-mac.sh
# Installs ffmpeg, Node.js, uv and git with Homebrew, the Python packages, the HyperFrames renderer, the Parakeet
# speech model (about 640 MB) and the HyperFrames skills for Claude, then checks everything. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")/.."
HF_VERSION=$(sed -n 's/^HF_VERSION = "\(.*\)".*/\1/p' tools/common.py)
HF="hyperframes@${HF_VERSION}"

step() { printf '\n==> %s\n' "$1"; }

if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    [ -x "$b" ] && eval "$("$b" shellenv)" && break
  done
fi
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is not installed. Install it first (it asks for your Mac password), then run this script again:"
  echo
  echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
  echo
  exit 1
fi

# Make Homebrew's programs findable in every new shell: Terminal reads ~/.zprofile, the shell Claude Code runs reads
# ~/.zshrc. The Homebrew installer only prints this step; do it for both, once.
BREW_LINE="eval \"\$($(command -v brew) shellenv)\""
for rc in "$HOME/.zprofile" "$HOME/.zshrc"; do
  if ! grep -qs "brew shellenv" "$rc"; then
    printf '\n# Homebrew (added by video-creation setup)\n%s\n' "$BREW_LINE" >> "$rc"
    echo "added Homebrew to $rc"
  fi
done

step "ffmpeg, Node.js, uv, git (Homebrew)"
for pkg in ffmpeg node uv git; do
  if brew list --formula "$pkg" >/dev/null 2>&1; then echo "ok: $pkg"; else brew install "$pkg"; fi
done

step "Python packages"
uv sync

step "HyperFrames ${HF_VERSION}"
HYPERFRAMES_SKIP_SKILLS=1 npx --yes "$HF" --version

step "Parakeet speech model (once, ~640 MB)"
HYPERFRAMES_SKIP_SKILLS=1 npx --yes "$HF" models install parakeet

step "HyperFrames skills for Claude (motion graphics)"
npx --yes "$HF" skills || echo "skills not installed (optional): run 'npx --yes $HF skills' later"

step "Check"
uv run tools/doctor.py || true
echo
echo "Done. Quit VS Code completely and open it again (same folder), so it finds the new programs."
