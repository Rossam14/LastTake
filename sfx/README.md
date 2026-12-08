# Sound effects

Short sounds for edits, used by name in `project.json`:

```json
"sfx": [{"at": "@honestly", "sound": "pop"}, {"at": 12.4, "sound": "whoosh", "volume": 0.4}],
"camera": {"punch": ["@wow"], "punch_sfx": "whoosh"},
"hook": {"text": "…", "sfx": "pop"}
```

`at` is a word (`"@word"`, `"@word#2"` for its second time) or a time in seconds (cut.mp4). `volume` defaults to 0.3:
keep effects under the voice. Use them sparingly: one or two per video reads as polished, ten as noise.

| Sound | Good for | Source |
|---|---|---|
| `pop` | a hook, a word popping on screen | Kenney Interface Sounds (`drop_002`), CC0 |
| `pluck` | a light accent, list items | Kenney (`pluck_001`), CC0 |
| `click` | a tap, a cut to a close-up | Kenney (`click_002`), CC0 |
| `tick` | each step or number of a list | Kenney (`tick_002`), CC0 |
| `blip` | small UI-like accents | Kenney (`select_001`), CC0 |
| `toggle` | switching, before/after | Kenney (`toggle_002`), CC0 |
| `ding` | a result, "done", a tip | Kenney (`confirmation_001`), CC0 |
| `glass` | a reveal, something shiny | Kenney (`glass_002`), CC0 |
| `bong` | a punchline | Kenney (`bong_001`), CC0 |
| `wrong` | a mistake, "don't do this" | Kenney (`error_004`), CC0 |
| `scratch` | a sudden stop, "wait…" | Kenney (`scratch_001`), CC0 |
| `swipe-up` / `swipe-down` | a quick transition | Kenney (`maximize_006` / `minimize_006`), CC0 |
| `whoosh` | a punch-in, a fast cut | made for this repo (filtered noise), MIT |
| `riser` | building up to a reveal (1.6 s) | made for this repo (sine sweep), MIT |
| `impact` | the reveal itself, a big moment | made for this repo (low hit), MIT |

Kenney's sounds are public domain (CC0, `LICENSE-kenney.txt`, www.kenney.nl). Your own sounds go in `my/sfx/`
(same names win); only use sounds you have the rights to.
