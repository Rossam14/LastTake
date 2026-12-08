# Video formats

Ready recipes for common UGC videos. Start a project with one: `uv run tools/new_project.py "title" clip.mov --format product-review`
(or just tell Claude "it's a product review"). A format gives Claude the structure, hook ideas and cutting notes, and
sets the project's starting style, pace and camera. Your own defaults (`my/defaults.json`) still win; your own formats go
in `my/formats/`.

| Format | For | Length | Starts with |
|---|---|---|---|
| `product-review` | An honest take on one product you used. | 25–45 s | clean captions, natural pace, jump zoom |
| `unboxing` | Opening a package and first impressions. | 20–40 s | highlight captions, natural pace, bright look |
| `testimonial` | A customer telling their own story with a product or service. | 30–60 s | minimal captions, pauses kept |
| `tutorial` | Teaching a quick process step by step. | 30–60 s | boxed captions, tight pace, progress bar |
| `before-after` | A transformation: skin, room, hair, setup, results of a routine. | 15–30 s | bold-pop captions, tight pace, jump zoom, bright look |
| `storytime` | Telling something that happened, with a twist or a lesson. | 30–75 s | karaoke captions, natural pace, jump zoom |
| `listicle` | A numbered list: tips, mistakes, reasons, products. | 25–45 s | headline captions, tight pace, progress bar |
| `problem-solution` | A short ad: a pain, then the product as the answer. | 15–35 s | highlight captions, tight pace, jump zoom |
| `grwm` | A chatty routine filmed while getting ready, talking to the camera. | 30–90 s | elegant captions, natural pace, warm look |
| `hot-take` | A strong opinion straight to camera. | 15–40 s | bold-pop captions, tight pace, jump zoom |

Each file: `structure` (the beats), `hooks` (opening lines to adapt: always in the creator's own words), `cut_notes`
(how Claude should cut it) and `preset` (project.json settings it starts with).
