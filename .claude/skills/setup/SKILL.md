---
name: setup
description: Install everything this repo needs on the creator's computer (macOS or Windows) and check it. Use when the creator says "set me up", "install", "install everything", "get started", "procède à l'installation", "it doesn't work", when they've just opened this folder for the first time, or when tools/doctor.py reports a FIX line. Also use when a tool fails because uv, ffmpeg, node or npx is not found.
---

# Set up this computer

The creator is probably not technical. Do the work, explain in one short line what each step does, and only ask them
to act when the computer needs a human (a password, an "Allow" / "Yes" click on an installer).

## 1. Already set up?

Run `uv run tools/doctor.py`. If `uv` is not found, skip to step 2. If it ends with `All good`, say so and offer to
edit their first video: they put a clip in `inbox/` (or drag it into the chat). Otherwise do step 2, then the `→` fixes.

## 2. Run the setup script for this system

Tell the creator first: "I'm installing ffmpeg, Node.js, uv and the video tools. It takes 5 to 15 minutes; your
computer may ask you to approve an installer." Then:

**macOS** (`uname` says Darwin):

1. Is Homebrew there? `command -v brew || ls /opt/homebrew/bin/brew /usr/local/bin/brew 2>/dev/null`
2. If not, Homebrew needs the Mac password, which you can't type for them. Ask them to open the **Terminal** app
   (Cmd+Space, type Terminal), paste this, press Enter, type their Mac password when asked (nothing shows while
   typing, that's normal), and tell you when it says "Installation successful":

   ```
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```

   If macOS offers to install the "command line developer tools", they click Install and wait.
3. Then run: `bash setup/setup-mac.sh` (in the background: it takes minutes; the Parakeet model is ~640 MB).

**Windows**:

1. Run: `powershell -ExecutionPolicy Bypass -File setup\setup-windows.ps1` (in the background).
2. Windows may show "Do you want to allow this app to make changes?" for Git and Node.js: they click **Yes**.
3. If winget is missing, they install **App Installer** from the Microsoft Store, then you run the script again.

## 3. Restart, then check

New programs are only found by VS Code after a restart. When the script is done, ask the creator to **quit VS Code
completely and open it again** (same folder), then type "check my setup". Then run `uv run tools/doctor.py`:
- `All good` → done. Offer the first video.
- A `FIX` line → run the command it prints (or the script again), and check again.
- Still failing: read the error, fix what you can (see Troubleshooting), and tell the creator in one sentence what's
  wrong and what they can do.

## Troubleshooting

- **`uv`/`node`/`ffmpeg` not found right after installing**: VS Code wasn't restarted. Restart it.
- **macOS `brew` not found after installing it**: the setup script adds Homebrew to `~/.zprofile` and `~/.zshrc`
  (the shell you run reads `~/.zshrc`); restart VS Code. In the meantime, prefix commands with
  `eval "$(/opt/homebrew/bin/brew shellenv)";` (Intel Macs: `/usr/local/bin/brew`).
- **Parakeet download stopped**: run `npx --yes hyperframes@<pin> models install parakeet` again (pin: `HF_VERSION`
  in `tools/common.py`). It resumes.
- **A company laptop blocks installers**: the creator needs their IT team, or a personal computer.
- **Node.js too old**: Mac `brew upgrade node`, Windows `winget upgrade OpenJS.NodeJS.LTS`.
- Never ask for or handle the creator's password yourself; never disable security software.

## Updating later

When the creator asks to update: `uv run tools/update.py` (shows what's new), then `uv run tools/update.py --apply`
(see "Updates" in CLAUDE.md). A folder that came from a ZIP can't update itself: tell them to download the new ZIP and
copy their `projects/` and `inbox/` folders into it, or offer to install with git instead (README, step 4).
