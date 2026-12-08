---
name: edit-video
description: Edit a creator's raw talking-head / UGC clips into a vertical video for Reels, TikTok or Shorts in this repo — cut retakes and pauses, captions, vertical framing, hook, music, render and QA. Use when the creator drops a video or a path, or says "edit my video", "cut this", "add captions", "make it vertical", "make a TikTok version", "add my music", "render", or asks for any change to a video they are working on here.
---

# Edit a video

Follow `workflows/edit_video.md` step by step; it is the source of truth. In short:

1. `uv run tools/new_project.py "<title>" <clips…> [--platform reels|tiktok|shorts|all]`
2. `uv run tools/transcribe.py projects/<p>` → read `sheet.txt`
3. Write `projects/<p>/cuts.wanted.json` (keep the last complete take; drop false starts, redos, dead air)
4. `uv run tools/cut.py projects/<p>` → read `joins.txt`
5. `uv run tools/captions.py projects/<p>` → proofread; fix names in `project.json` → `captions.replace`
6. Options in `project.json` only when asked: `hook`, `camera`, `music`, caption `style`
7. `uv run tools/render.py projects/<p>` in the background
8. Read `.tmp/verify/<name>/sheet.png` and `renders/<name>.qa.md` (0 errors) before handing over the review copy
   (`.tmp/review/…`) and the file to post (`projects/<p>/renders/<name>.mp4`)

First run on a computer or a strange failure: `uv run tools/doctor.py`.
