# Changelog

What's new in each version, in plain words for creators. `uv run tools/update.py` shows the entries newer than the
version on your computer. Newest first; each heading starts with the version number.

## 0.3.0 (2026-12-08)

- 12 new caption styles (18 in all): karaoke, neon, comic, bold pop, headline, elegant, handwritten, marker, rounded,
  modern, text box and classic subtitles. See them all in the README gallery.
- 13 new fonts (15 in all), free for video: Poppins, Anton, Bebas Neue, Archivo Black, Bangers, Luckiest Guy,
  Permanent Marker, Playfair Display, Caveat, Lilita One, Outfit, Oswald, Rubik.
- Video formats: product review, unboxing, testimonial, tutorial, before/after, storytime, listicle, ad, GRWM, hot take.
  Say what kind of video it is and Claude cuts it that way, with fitting captions, pacing and hook ideas.
- 16 sound effects (pop, ding, whoosh, riser, impact, record scratch…), on a word, on each zoom or with the hook.
- Color looks (bright, warm, cool, punchy, soft, vintage, black & white) and a progress bar.
- Animated blocks: TikTok / Instagram follow cards, YouTube comment, X or Reddit post, chat bubbles…
- Voice clean-up (light or strong), optional removal of "um" and "uh" (experimental), a cover picture with every
  render, and a 4:5 feed format.

## 0.2.0 (2026-12-08)

- Your own fonts, caption styles and default settings now live in the `my/` folder. Updates never touch it: new
  fonts and styles arrive next to yours, and a style of yours with the same name as a built-in one keeps winning.
- Ask Claude to make your own caption style ("Bebas Neue, pink highlight, use it by default"): it saves it in `my/`.
- `my/defaults.json`: what every new video starts with (platform, pace, caption style, brand spellings, camera).
- If you had edited a built-in style or font, the update keeps your version in `my/` instead of stopping.

## 0.1.0 (2026-12-08)

First release.

- Edit by talking to Claude Code: raw clips in, a vertical video for Reels, TikTok or Shorts out.
- Retakes, false starts and dead air cut out, keeping your last good take.
- Word-by-word captions in six styles, kept clear of the apps' buttons.
- Horizontal clips made vertical by following your face; optional zooms, hook title, your own music.
- Checks before you post: loudness, black or frozen frames, text outside the safe zone, speech without captions.
- One-message setup on Mac and Windows; `update LastTake` to get new versions.
