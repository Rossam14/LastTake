# LastTake

**Say it twice. Post it once.**

Edit your short vertical videos by talking to Claude. Drop in your raw clips, say what you want, and get back a video
ready for Reels, TikTok or Shorts: retakes and dead air cut out, captions that match what you say, framed for the
phone, at the right volume, checked before you post.

Everything runs on your own computer (Mac or Windows). Your footage never gets uploaded anywhere.

**What it does**

- **Cuts**: removes false starts, repeated takes ("wait, let me redo that"), long pauses, and optionally "um"s.
  Keeps your last good take.
- **Captions**: word-by-word captions in 18 styles and 15 fonts, placed where the app's buttons won't cover them.
- **Video formats**: ready recipes for product reviews, unboxings, testimonials, tutorials, before/afters, storytimes,
  listicles, ads, GRWMs and hot takes (structure, hook ideas, the right pacing).
- **Vertical framing**: a horizontal clip becomes vertical by following your face. Zooms on cuts or key words.
- **Extras when you want them**: a hook title, sound effects, color looks, a progress bar, your own music,
  animated follow cards and comment bubbles, motion graphics, voice clean-up, a cover picture for the post.
- **Checks**: loudness for social apps (-14 LUFS), black or frozen frames, text outside the safe zone, speech without
  captions. Claude looks at the frames before handing the video back.

It is built on [HyperFrames](https://github.com/heygen-com/hyperframes) (video from HTML, rendered locally),
[Parakeet](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) (speech to text, on your computer) and ffmpeg.

---

## What you need

- A Mac (Apple Silicon or Intel) or a Windows 10/11 PC, with about 5 GB free.
- A Claude plan that includes Claude Code (Pro or higher; the free plan doesn't).
- An internet connection for the setup and when rendering.

## Get started (once, about 15 minutes)

1. Install [VS Code](https://code.visualstudio.com/).
2. In VS Code, open **Extensions** (the four squares on the left), search **Claude Code**, install it and sign in.
3. Create an empty folder, for example `Documents/LastTake`, and open it in VS Code (**File → Open Folder…**).
4. Open Claude Code (the Claude icon) and paste this message:

   > Install LastTake from https://github.com/Rossam14/LastTake into this folder: clone it with git (install git
   > first if it's missing), then read its CLAUDE.md and set everything up for me.

Claude downloads the project and installs what it needs (ffmpeg, Node.js, uv, the speech model). Click **Yes** /
**Allow** when Claude or your computer asks. On a Mac without Homebrew, Claude asks you to paste one line in the
Terminal app and type your Mac password: that's the only thing you type yourself. At the end, **quit VS Code and open
it again**, then tell Claude: "check my setup". When it says `All good`, you're ready.

**Prefer not to use git?** On this page click **Code → Download ZIP**, unzip it in your Documents folder, open that
folder in VS Code (step 3), and type **Set me up** in Claude Code. (With the ZIP, updates mean downloading it again.)

**Updates:** Claude tells you when a new version is out. To get it, say **update LastTake**: it shows what's new
and installs it. Your videos stay where they are.

## Your first video

Put your clip(s) in the `inbox/` folder (or drag the file into the chat), then tell Claude what you want:

> Edit the video in inbox. It's a review of a face serum, for Instagram Reels.

Claude will:

1. make a project and transcribe the clip,
2. pick the cuts (and tell you what it removed),
3. proofread the captions,
4. render, look at the frames, run the checks,
5. give you a preview that plays in VS Code with sound, and the file to post
   (`projects/<date>-<name>/renders/<name>-v1.mp4`).

Then just ask for changes:

> Make it faster paced. Use the karaoke captions. The brand is spelled "Lumière".
> Add a hook: "I tried this for 14 days" with a pop. Put my song from Downloads under it, quietly.
> Zoom in with a whoosh when I say "honestly". Warmer colors. Make a TikTok version too.

Each change makes a new version (`-v2`, `-v3`…); earlier versions are kept.

## Caption styles

![The 18 caption styles](styles/captions/previews/gallery.png)

| Style | Looks like |
|---|---|
| `bold-pop` | huge condensed uppercase words, the spoken word in green, bouncing in |
| `boxed` | white text on a dark rounded box, short sentences (native app look) |
| `clean` | bold white words with a black outline, 3 at a time (the default) |
| `comic` | yellow comic-book letters with a thick black outline |
| `elegant` | italic serif in sentence case, soft shadow, rising in (beauty, lifestyle) |
| `handwritten` | a casual marker-pen look, rising in |
| `headline` | tall thin uppercase words, the spoken word in orange, rising in |
| `highlight` | uppercase white words, the word being said in yellow |
| `karaoke` | the whole line shows dimmed, each word lights up yellow as it's said |
| `marker` | bold marker letters, the spoken word on a red box |
| `minimal` | smaller sentence captions with a soft shadow, no animation |
| `modern` | clean geometric sans in sentence case, the spoken word in sky blue |
| `neon` | glowing cyan text, the spoken word in pink |
| `one-word` | one big word at a time, popping in |
| `rounded` | friendly rounded letters with a purple outline, the spoken word growing |
| `subtitle-bar` | classic subtitles, white on a dark bar, full sentences |
| `text-box` | black words on a white rounded box (the apps' own text look) |
| `word-box` | the word being said sits on a coloured box |

`clean` is the default. Say "use the karaoke captions" or "neon captions" to switch. Fonts included: Montserrat,
Inter, Poppins, Anton, Bebas Neue, Archivo Black, Bangers, Luckiest Guy, Permanent Marker, Playfair Display, Caveat,
Lilita One, Outfit, Oswald and Rubik.

**Make it yours:** ask Claude ("make my own caption style with Bebas Neue and a pink highlight, and use it by
default"). Your fonts, styles and defaults go in the `my/` folder, which updates never touch: when a new version adds
fonts or styles, yours stay, and a style of yours with the same name as a built-in one keeps winning. Details in
`my/README.md`. Check a font's license allows video use before adding it.

## Video formats

Say what kind of video it is ("it's a product review", "make it a listicle") and Claude edits it that way:

`product-review` · `unboxing` · `testimonial` · `tutorial` · `before-after` · `storytime` · `listicle` ·
`problem-solution` (ads) · `grwm` · `hot-take`. Details in `formats/README.md`.

## Extras

Ask for any of these in plain words:

- **Sound effects**: "a pop when the title appears", "a whoosh on each zoom", "a ding when I say done". 27 sounds
  made for LastTake, each with the moment it fits (`sfx/README.md`), plus free banks for more.
- **Color look**: natural, bright, warm, cool, punchy, soft, vintage, black & white.
- **Progress bar**: a thin bar filling up at the top, so viewers see how long is left.
- **Follow card, comment bubble, post, chat**: ready-made animated blocks ("add a TikTok follow card at the end
  with my handle").
- **Voice clean-up**: light (removes rumble, evens the voice) or strong (also room noise).
- **Cover picture**: every render also saves a still for the post's cover.

## Platforms

`reels` (default), `tiktok`, `shorts`, `all` (safe in all three apps), or `feed` (a 4:5 feed post). The platform
sets the frame and where captions and titles may sit so the app's buttons and text don't cover them
(`styles/platforms.json`).

## Filming tips that make the cut better

- When you mess up, pause for a second and start the whole sentence again. The last complete take is kept.
- Leave a second of silence at the start and the end.
- Record in a quiet room, phone close to you (or a clip-on mic). Clear sound = accurate captions.
- Several takes in several files is fine: give them all, in order.

## Privacy

Your video files stay on your computer: transcription, rendering and checks all run locally. Like any Claude Code
session, what you type and what Claude reads to do the job (the transcript text and a few still frames it checks) is
sent to Claude. Nothing is posted anywhere for you.

## Troubleshooting

- **Something fails**: ask Claude, or run `uv run tools/doctor.py` and follow the `→` lines.
- **"uv / ffmpeg / node not found" right after the setup**: quit VS Code completely and open it again.
- **Colours look washed out** (iPhone HDR): your ffmpeg lacks HDR conversion; the doctor tells you how to fix it.
- **A render stopped halfway**: close leftover `chrome-headless-shell` processes, then render again.
- **The video plays without sound in VS Code**: open the preview copy Claude gives you (`.tmp/review/…`), or the file
  in your normal video player. The file in `renders/` is the one to post.

## For developers

- `tools/` Python tools (each has a `--help`), run with `uv run tools/<name>.py`. `CLAUDE.md` and `workflows/` are the
  instructions Claude follows.
- HyperFrames is pinned in `tools/common.py`; see `workflows/maintainer.md` to upgrade it or add tools.
- Contributions welcome: open an issue or a pull request.

## License

MIT for the code in this repo (`LICENSE`). Third-party software, models and fonts keep their own licenses:
see `THIRD_PARTY.md`.
