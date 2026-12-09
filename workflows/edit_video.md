# Edit a video: raw clips → a vertical video with clean cuts and captions

**Objective:** the creator gives you one or more raw clips of themselves talking (UGC, review, tutorial, story).
You hand back a vertical video for Reels / TikTok / Shorts: the bad takes and dead air removed, captions that match
what is said, framed for the phone, at the right loudness, checked. The style stays natural unless they ask for more.

**Inputs**

- The raw clip(s): a path they drag into the chat, or files in `inbox/`. Several clips = several takes or parts, in order.
- Platform: Reels (default), TikTok, Shorts, or `all` (clear in all three apps).
- Optional: a script (paste it into `projects/<p>/script.txt`), product or brand names to spell right, a caption
  style, a hook line, a music file they own the rights to.

Ask only what changes the result and isn't obvious. Don't ask for a style before the first version: use the default
and show the options with the result.

## Steps

### 1. Start the project

```
uv run tools/new_project.py "<short title>" <clip> [<clip> …] [--platform reels] [--format product-review]
```

Copies the clips into `projects/<date>-<slug>/raw/` (never touched again) and makes `source.mp4`: rotation fixed,
30 fps, iPhone HDR made normal, joined in order. Takes ~1 s per second of 4K footage.

**Format**: when the video is a known kind (review, unboxing, testimonial, tutorial, before/after, storytime, listicle,
ad, GRWM, hot take: `formats/README.md`, plus the creator's own in `my/formats/`), pass `--format`. Read that format's
file: its `structure` and `cut_notes` guide the cuts (step 3), its `hooks` give hook ideas to adapt in the creator's
own words, and its `preset` already set the project's style, pace and camera. Ask "what kind of video is it?" only if
it isn't obvious from what they said or the transcript.

### 2. Transcribe

```
uv run tools/transcribe.py projects/<p>
```

Read `projects/<p>/sheet.txt`: every phrase with its time in `source.mp4`, the silences, where each file starts.
Parakeet (the engine) hears false starts and stumbles; read the whole sheet before deciding anything.

### 3. Choose the cuts

Write `projects/<p>/cuts.wanted.json` (format in `tools/cut.py`). Times come from the sheet: `from` = the **end** of the
last good word before the bad part (0 = from the start), `to` = the **start** of the next good word.

Drop:
- false starts and phrases said again: **keep the last complete take** (people restart when they stumble). If the
  last take is worse (stumbles, cut off), keep the earlier one and say so.
- "wait", "let me redo that", "cut", "okay so…" before a take, talk to someone off camera, coughs.
- everything before the first good word and after the last one (`end_after` if they keep talking after it).

Keep:
- what they say, in their words: you remove retakes and mistakes, you never change the meaning or reorder ideas
  unless asked.
- repeats said on purpose ("It's fast. Really fast."), natural fillers that sound like them, laughs that belong.

With a script: pick the take that matches it; flag what they said beyond the script, don't drop it unless asked.

Pace (`project.json` → `"pace"`): `natural` (default), `tight` when they want fast jump cuts, `none` to keep the
breathing. Speed (`"speed": 1.1`) when they ask for it faster.

No wanted cuts needed? Skip the file: the pauses are still tightened.

`"remove_fillers": true` cuts every "um", "uh", "erm" the engine heard (experimental: check `joins.txt` and listen;
leave it off for testimonials and storytimes where hesitations sound human).

### 4. Cut

```
uv run tools/cut.py projects/<p>
```

Renders `cut.mp4`, transcribes it (`transcript.txt`, times in the cut) and writes `joins.txt`: the words on each side
of every chosen cut, with warnings (a word across a cut, a phrase repeated around a cut). Read it. A warning or a
sentence that doesn't flow → adjust `cuts.wanted.json` and run again. Tell the creator in one line per cut what
you removed (they can ask to put something back).

### 5. Captions

```
uv run tools/captions.py projects/<p>
```

Prints every caption with its time: proofread it. Fix in `project.json` → `"captions"`:
- `"replace": {"glossy er": "Glossier"}` for names the engine spells wrong (every occurrence),
- `"fixes": [{"from": 3.2, "to": 4.1, "text": "and my skin"}]` for one misheard bit (times in the cut),
- `"hide": [[0, 2.5]]` for no captions in a range.

Captions show the words as said, spelled right: no rewriting. Styles (`"style"`): 18 in `styles/captions/` (see
`styles/captions/previews/gallery.png`), plus the creator's own in `my/styles/captions/`. `"position"`: `low`
(default) or `middle`. To show the creator a style before rendering: `uv run tools/preview_styles.py <style>`.
A style the creator wants to keep (their font, their colours) goes in `my/styles/captions/<name>.json`, their font
files in `my/fonts/`, their usual settings in `my/defaults.json` (see `my/README.md`): never edit the built-in ones.

### 6. Options (only when asked, or offered once)

In `project.json` (all described at the top of `tools/build.py`):
- `"hook": {"text": "…", "until": 3}`: a title at the top for the first seconds. Suggest one from their opening line
  if they want a hook; their words, not hype.
- `"camera": {"jump_zoom": 0.08}`: every other shot slightly closer, hides jump cuts. `"punch": ["@word"]`: a quick
  zoom on a key word.
- `"music": {"file": "music/track.mp3", "level": -16}`: their own track, put in `projects/<p>/music/`. Never add
  music they didn't provide. (For trending sounds, the creator adds them in the app when posting.)
- `"sfx": [{"at": "@word", "sound": "pop"}]`, `"camera": {"punch_sfx": "zoom-in"}`, `"hook": {"sfx": "pop"}`: sound
  effects. Read `sfx/README.md` first: one to three per video, each on a moment the viewer sees; strong sounds only in
  the moment listed in `sfx/sounds.json`, once; none in calm or emotional videos. The build prints a warning or a
  "check" line for each strong sound: verify it. The creator's own sounds: `uv run tools/sfx.py add <file> --name …`.
- `"look": "warm"`: color (natural, bright, warm, cool, punchy, soft, vintage, bw). Subtle on purpose.
- `"progress_bar": true`: a bar filling up at the top (good for tutorials and lists).
- `"audio": {"clean": "light"}`: voice clean-up; `"strong"` also reduces room noise (listen: it can sound processed).
- Animated blocks: `uv run tools/add_block.py projects/<p> tiktok-follow --at 12.5` (list: `--list --tag social`).
  Replace the placeholder handle, name and avatar in `projects/<p>/motion/<block>.html` / `motion/assets/` with the
  creator's own. If QA says it's outside the safe zone, place it with `"move": [0, -800]` (and `"scale": 0.9`) on its
  `"motion"` entry.
- `"cover_at": 1.2`: when the cover picture (`renders/<name>.cover.jpg`) is taken; default: the hook.
- A horizontal clip is made vertical automatically, following the face. `"platform": "feed"` makes a 4:5 feed post.

### 7. Render

```
uv run tools/render.py projects/<p>
```

Run it in the background (about the video's length, plus ~30 s). It builds, checks, renders, sets the loudness,
extracts frames, runs QA and makes a review copy. Each render gets a new name (`<p>-v1`, `-v2`…).
For a quick look at one moment: `--quality draft --start 10 --end 15`.

### 8. Look, then hand over

1. Read `.tmp/verify/<name>/sheet.png`, and two or three frames in full: framing (face not cut off), captions inside
   the red lines and readable, the right font, nothing covering the face or the product.
2. Read `renders/<name>.qa.md`. **Errors block delivery**: fix and render again. Warnings: look and judge.
3. Give the creator the review copy to watch in VS Code with sound (`.tmp/review/…mp4`, it plays inside VS Code) and
   the file to post: `projects/<p>/renders/<name>.mp4`. Say in two or three lines what you did.

A render is not finished until you have looked at its frames.

## Changes after a version

| They want to change | Edit | Then run |
|---|---|---|
| what is cut, the pace, the speed | `cuts.wanted.json` / `project.json` | `cut.py`, then `render.py` |
| caption words, style, position | `project.json` → `captions` | `captions.py` (proofread), `render.py` |
| hook, camera, music, platform | `project.json` | `render.py` |
| the clips themselves | new project | from step 1 |

`render.py` always rebuilds the composition from `project.json`. Never edit `composition/` by hand.

## Edge cases

- **Several clips, same takes**: they are joined in order; the sheet marks where each file starts. Keep the best
  complete take of each part.
- **Long video (over ~3 min)**: works, slower. These tools are made for short-form; suggest cutting it into shorts.
- **No speech** (B-roll, music only): there are no captions; skip the cut choices and say so.
- **Two people talking**: the framing follows the biggest face. Check the frames; for an interview, `"camera"` with
  no reframing (shoot vertical) works best.
- **Music or noise under the voice in the raw**: the silence detection adapts to the room, but a loud background can
  hide pauses. Check `joins.txt` and the result.
- **Text filmed in the video** (a label, a sign) near the edges: QA ignores it; only our text must stay inside.
- **Render stopped halfway**: close leftover `chrome-headless-shell` processes before rendering again.
- **Windows: a folder can't be deleted** for a few minutes after a check: HyperFrames keeps a helper running 5 min.
