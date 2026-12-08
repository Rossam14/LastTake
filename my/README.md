# my/: your own fonts, caption styles and defaults

Everything you put here is yours: **updates never touch this folder**, and it is not sent to GitHub.

```
my/fonts/                 your font files (.ttf, .otf, .woff2). A style uses one by its name: "font": "Bebas Neue"
                          finds my/fonts/BebasNeue-Regular.ttf. Check the font's license allows video use.
my/styles/captions/       your caption styles (JSON, same keys as styles/captions/clean.json). Use one with
                          "captions": {"style": "<file name>"} in a project. A style here with the same name as a
                          built-in one (clean, highlight…) replaces it.
my/sfx/                   your sound effects (.wav, .mp3, .ogg), used by name like the built-in ones (sfx/README.md)
my/formats/               your own video formats (same keys as formats/product-review.json)
my/defaults.json          what every new project starts with, for example:
                          {"platform": "tiktok", "pace": "tight",
                           "captions": {"style": "my-brand", "replace": {"glossy er": "Glossier"}},
                           "camera": {"jump_zoom": 0.08}}
```

See your styles before using them: `uv run tools/preview_styles.py <style>` (a picture in .tmp/previews/).

The easy way: ask Claude ("make my own caption style with this font, pink highlight, and use it by default"). It
saves everything here.
