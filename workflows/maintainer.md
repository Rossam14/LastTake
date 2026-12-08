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
  After adding or changing a style, refresh the README gallery:
  `uv run tools/preview_styles.py --out styles/captions/previews --gallery` (all styles, ~1 min).
- Formats (`formats/*.json`) and sound effects (`sfx/`, listed in `sfx/README.md`) follow the same rules: add, don't
  rename; creators' own go in `my/formats/` and `my/sfx/` and win on the same name.
- Creators keep their own fonts, styles and defaults in `my/` (gitignored except its README). Lookups go `my/` first,
  then the built-in folder, so a creator's `my/styles/captions/clean.json` beats yours: never rename or remove a
  built-in style or font a creator may rely on (add new ones instead). Nothing in the repo may live under `my/`.
  `tools/update.py` moves a creator's edits of built-in styles or fonts into `my/` before pulling, and moves a file of
  theirs aside when an update adds one at the same path.
- `styles/platforms.json` copies HyperFrames' safe areas so its check and `tools/qa.py` agree. When an app changes its
  overlay, update both together (or upgrade HyperFrames and copy its numbers).

## Testing a change

There is no footage in the repo (creators' videos never go in git). Test on a short clip of your own, the whole way:
`new_project` → `transcribe` → `cut` → `captions` → `render`, then read the frames and the QA report. A quick
English test clip can be made locally with HyperFrames' own text-to-speech (`npx --yes hyperframes@<pin> tts`, needs
`pip install kokoro-onnx soundfile` in a separate environment) mixed with pauses and repeated phrases.

Test on both systems before a release when the change touches paths, processes or setup.

## Releasing

Creators get new versions through `tools/update.py` (git pull + `uv sync` + doctor), which Claude runs before each
new video and when they say "update LastTake". No Docker, no installer to rebuild. To publish a version:

1. Bump `version` in `pyproject.toml` (0.1.0 → 0.2.0 for new features, 0.1.1 for fixes) and run `uv lock`.
2. Add its section at the top of `CHANGELOG.md`, in plain words for creators ("captions can now…"). `update.py` shows
   every section newer than the creator's version, so this is what they read before updating.
3. Commit, push to `main`, tag it (`git tag v0.2.0 && git push --tags`) and make a GitHub Release from the tag with the
   same notes.

Everything on `main` reaches creators at their next update, so test before pushing (see "Testing a change"). Never
rewrite pushed history (`push --force`): a creator's `git pull --ff-only` would refuse to update.
