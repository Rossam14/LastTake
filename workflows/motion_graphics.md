# Motion graphics on top of an edit (optional)

**Objective:** add designed motion to a video when the creator asks for it: an animated title card, a lower third
with their name, a product callout, a stat that counts up, an end card. The default video stays natural; motion is
an extra.

**What you have:** the HyperFrames skills, installed by the setup script (`npx --yes hyperframes@<pin> skills`). Start
with the `hyperframes` skill: it routes to the right one (`motion-graphics` for a short unit, `hyperframes-animation`
for motion rules, `hyperframes-registry` for ready-made blocks: charts, notifications, transitions…).

## How it fits this repo

`tools/build.py` generates `projects/<p>/composition/` and overwrites `index.html` and `compositions/captions.html`
on every build. So motion pieces live **outside** the generated files:

1. Make the piece as a sub-composition in `projects/<p>/motion/<name>.html` (a `<template>`-wrapped HyperFrames
   composition, its own `data-composition-id`, its own `window.__timelines["<id>"]`), following the skills.
2. List it in `project.json`:

   ```json
   "motion": [{"file": "motion/title.html", "start": 0.4, "duration": 2.5}]
   ```

3. `build.py` copies each file into `composition/compositions/` and mounts it on its own track, at that time, above
   the video and below the captions. Times are in `cut.mp4` (see `transcript.txt`).
4. Keep text inside the platform's safe zone (`styles/platforms.json`, the red box on the verify sheet). Hide the
   captions under a big title with `"captions": {"hide": [[start, end]]}`.
5. `render.py` as usual, then look at the frames at the motion's times: `uv run tools/verify.py <render> --at 0.6,1.5,2.4`.

## Rules

- Only what the creator asked for. Natural is the default.
- No generated images, voices or footage without their explicit yes; nothing passed off as real footage.
- A piece that worked twice becomes a template: put it in `templates/motion/` with a short README, so the next
  creator gets it too.
