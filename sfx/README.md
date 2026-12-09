# Sound effects

27 sounds made for LastTake (synthesized from scratch, so they carry no license: use them anywhere, ads included).
Listen to all of them with their names: `uv run tools/sfx.py audition` (or ask Claude "let me hear the sound effects").

## How to use them well

A natural UGC video needs **few** sound effects. Each one should match something the viewer sees or hears.

1. **No moment, no sound.** A sound goes with an event on screen: a cut, a zoom, text appearing, a reveal, a
   notification. Never add one just to fill a gap.
2. **One to three per video** is plenty for a review or a story. A fast listicle or a tutorial can take a soft one per
   step. More than five sounds like a soundboard.
3. **Stay under the voice.** The default volume (0.3) keeps them under it. Never put a sound on top of a key word.
4. **Strong sounds once, in their moment.** Risers, impacts, sub-drops, bass hits, the record scratch, ka-ching and the
   countdown are strong: each has one job (below) and is used at most once. A riser must end exactly on the reveal.
5. **Match the mood.** Calm, emotional or serious videos (testimonials, personal stories) get no strong sounds, often
   none at all.
6. **On the exact frame.** A pop lands with the text, an impact on the reveal cut, a shutter on the freeze.

The build warns when a video breaks these (a strong sound used twice, too many effects) and reminds Claude what each
strong sound is for.

## The sounds

**Subtle** (use freely where they match):

| Sound | When |
|---|---|
| `whoosh` | a cut to a new scene or angle, a punch-in, text sliding in |
| `whoosh-fast` | a quick jump cut or zoom in a fast-paced edit |
| `swish` | a very short accent: quick text or a sticker appearing, a fast camera move |
| `swipe` | a screen or app being swiped, a slide to the next item |
| `zoom-in` / `zoom-out` | a punch-in on a key word or the product / pulling back out |
| `pop` | a caption word, sticker, emoji or price popping on screen |
| `click` | a tap on a phone or computer screen, a checkbox, a button |
| `send` | a message, comment or DM being sent on screen |
| `typing` | typing a message, a search or a caption on screen (under the voice) |
| `notification` | a phone notification, text, DM or comment appearing or being mentioned |
| `ding` | a point landing: a list item, a checkmark, the right answer |
| `shutter` | a photo moment, a freeze frame, a product shot snapping on screen |

**Medium** (a clear accent, a few per video at most):

| Sound | When |
|---|---|
| `whoosh-deep` | a big scene change: the start of the "after", a new chapter of the story |
| `chime` | a key tip, a "pro tip" card, a small success |
| `sparkle` | a glow or clean-result reveal (skin, hair, a cleaned space, a new product) |
| `coins` | saving money, a price or a discount on screen |
| `ticking` | time pressure said out loud ("only 24 hours"), low under the voice |

**Strong** (only in their moment, once per video):

| Sound | Only for | Never for |
|---|---|---|
| `riser` / `riser-short` | the 2 s / 1 s right before a reveal, ending exactly on the reveal cut | anything not followed by a reveal |
| `reverse` | a swell into a reveal or a big cut, ending on it | talking parts with no visual change |
| `impact` | the reveal itself (the after shot, the final result), on the exact frame | ordinary cuts, emotional lines |
| `sub-drop` | a dramatic reveal or a bold statement landing, under the voice | calm, soft or emotional videos |
| `bass-hit` | a beat-synced hit on the hook or the reveal in an energetic edit | calm, soft or emotional videos |
| `scratch` | a sudden stop or twist ("wait…"), the picture freezing | serious or emotional moments |
| `ka-ching` | a price drop, a deal, a "worth it" verdict about money | anything not about money |
| `countdown` | a 3-2-1 countdown shown on screen | anything without a visible countdown |

The same list, machine-readable, is `sfx/sounds.json` (what the build checks).

## In project.json

```json
"sfx": [{"at": "@honestly", "sound": "pop"}, {"at": 12.4, "sound": "impact"}],
"camera": {"punch": ["@wow"], "punch_sfx": "zoom-in"},
"hook": {"text": "…", "sfx": "pop"}
```

`at` is a word (`"@word"`, `"@word#2"` for its second time) or a time in seconds (cut.mp4); `volume` defaults to 0.3.

## More sounds: free banks

These sites have free sound effects you can use in your videos. You can't copy their files into this repo (their
licenses don't allow sharing them as a collection), but you can download what you like and add it to your own folder:

| Site | Use in videos (ads too)? | Credit needed? |
|---|---|---|
| [Pixabay](https://pixabay.com/sound-effects/) | yes | no |
| [Mixkit](https://mixkit.co/free-sound-effects/) | yes | no |
| [Freesound](https://freesound.org/) | depends on each sound: **CC0** yes; **CC BY** yes with credit; **CC BY-NC** no ads | CC BY: yes |
| [Sonniss GDC bundles](https://gdc.sonniss.com/) | yes (large free packs, released yearly) | no |
| [ZapSplat](https://www.zapsplat.com/) | yes | yes on the free plan |

Avoid the BBC Sound Effects archive for this: its license is for personal and educational use, not for ads or paid
content. Always check the license page of the site before using a sound.

**Add one:** put the file anywhere (Downloads is fine) and ask Claude "add this sound as whoosh-big", or run
`uv run tools/sfx.py add ~/Downloads/file.mp3 --name whoosh-big`. It trims the silence, removes rumble and sets the
same level as the built-in sounds, then saves it in `my/sfx/` (yours win over built-in sounds with the same name;
updates never touch it). To give it a "when" like the built-in ones, add it to `my/sfx/sounds.json`.
