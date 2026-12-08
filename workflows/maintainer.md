# Maintaining this repo

For the owner and contributors: keeping the tools working for every creator, on Mac and Windows.

## Upgrading HyperFrames

HyperFrames ships often and a new version can change how a video renders, so every render uses the version pinned in
`tools/common.py` (`HF_VERSION`). To upgrade:

1. Render a finished test project with the current pin and keep the file.
2. Change `HF_VERSION`, run `uv run tools/doctor.py`, then render the same project again (`--name upgrade-test`).
3. Compare: `ffmpeg -i old.mp4 -i new.mp4 -lavfi ssim -f null -` (≥ 0.99 = same picture), and look at the frames.
4. Read the HyperFrames changelog for anything about captions, media, fonts or safe zones; run `check` on a project.
5. Commit the new pin with what you compared. The setup scripts read the pin from `tools/common.py`.

## Adding a tool

- One tool = one Python file in `tools/`, a docstring that says what it does and how to run it, `--help`.
- Shared helpers in `tools/common.py` (paths, ffmpeg, the pinned HyperFrames CLI, levels). No shell strings, no
  OS-specific paths: it must run the same on macOS and Windows (`subprocess` with a list, `pathlib`, UTF-8).
- No paid APIs, no network calls during editing (setup and the renderer's CDN excepted), no data sent anywhere.
- New Python dependencies go in `pyproject.toml` with their license in a comment, and in `THIRD_PARTY.md`. No GPL
  dependencies (the repo is MIT).
- Add the step to `workflows/edit_video.md` (or a new workflow) and to `CLAUDE.md` if Claude must know it exists.

## Bringing in code from other public repos

1. Check the license: MIT, BSD, Apache-2.0 and similar are fine; GPL/AGPL code cannot be copied into this repo
   (calling a separately installed GPL program, like ffmpeg, is fine).
2. Keep the original copyright notice in the file header, and list it in `THIRD_PARTY.md`.
3. Adapt it to the conventions above (cross-platform, no network, docstring), test it on a real clip.
4. Models: note where they download from, their size and license (CC-BY needs attribution in `THIRD_PARTY.md`).

## Caption styles and platforms

- A style is a JSON file in `styles/captions/` (keys: see `clean.json`). Test it with a render and look at the frames.
- `styles/platforms.json` copies HyperFrames' safe areas so its check and `tools/qa.py` agree. When an app changes its
  overlay, update both together (or upgrade HyperFrames and copy its numbers).

## Testing a change

There is no footage in the repo (creators' videos never go in git). Test on a short clip of your own, the whole way:
`new_project` → `transcribe` → `cut` → `captions` → `render`, then read the frames and the QA report. A quick
English test clip can be made locally with HyperFrames' own text-to-speech (`npx --yes hyperframes@<pin> tts`, needs
`pip install kokoro-onnx soundfile` in a separate environment) mixed with pauses and repeated phrases.

Test on both systems before a release when the change touches paths, processes or setup.

## Releasing

Tag a version (`git tag v0.2.0`) and write what changed for creators in the release notes (plain words: "captions
can now…"). Creators update with `git pull` (or by downloading the ZIP again), then `uv sync`.
