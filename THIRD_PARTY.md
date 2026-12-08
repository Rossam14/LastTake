# Third-party software, models and fonts

The code in this repository is MIT (`LICENSE`). It uses the following, each under its own license.

## Included in this repository

| What | Where | License |
|---|---|---|
| Fonts: Montserrat, Inter, Poppins, Anton, Bebas Neue, Archivo Black, Bangers, Playfair Display, Caveat, Lilita One, Outfit, Oswald, Rubik (from Google Fonts) | `fonts/<family>/` | SIL Open Font License 1.1 (`OFL.txt` in each folder) |
| Fonts: Luckiest Guy, Permanent Marker (from Google Fonts) | `fonts/<family>/` | Apache License 2.0 (`LICENSE.txt` in each folder) |
| Sound effects from Kenney's *Interface Sounds* (pop, pluck, click, tick, blip, toggle, ding, glass, bong, wrong, scratch, swipe-up, swipe-down) | `sfx/` | CC0 1.0, public domain (`sfx/LICENSE-kenney.txt`, www.kenney.nl) |
| Sound effects whoosh, riser, impact | `sfx/` | made for this repository with ffmpeg; MIT like the code |
| Caption style preview pictures | `styles/captions/previews/` | made by `tools/preview_styles.py`; MIT like the code |
| YuNet face detection model (`face_detection_yunet_2023mar.onnx`, OpenCV Zoo) | `tools/models/` | MIT, © 2020 Shiqi Yu (`tools/models/LICENSE-yunet.txt`) |

## Installed by the setup script or downloaded on first use (not redistributed here)

| What | Used for | License |
|---|---|---|
| [HyperFrames](https://github.com/heygen-com/hyperframes) (HeyGen), via `npx` | rendering, transcription runner, checks | Apache-2.0 |
| [Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) (NVIDIA), downloaded by HyperFrames | speech to text | CC-BY-4.0 |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), installed by HyperFrames | runs Parakeet | Apache-2.0 |
| Chrome headless shell, downloaded by HyperFrames | renders the frames | Chromium / Google terms |
| HyperFrames catalog blocks (follow cards, comment, post…), downloaded by `tools/add_block.py` when a creator adds one | animated overlays | Apache-2.0 (HyperFrames registry) |
| [GSAP](https://gsap.com), loaded from the jsDelivr CDN when rendering | animation timeline | GSAP Standard "No Charge" License |
| [ffmpeg](https://ffmpeg.org), installed separately | video and audio processing | LGPL / GPL (depending on the build) |
| [Node.js](https://nodejs.org), installed separately | runs HyperFrames | MIT |
| [uv](https://github.com/astral-sh/uv), installed separately | runs the Python tools | MIT / Apache-2.0 |

## Python packages (`pyproject.toml`, installed by `uv sync`)

| Package | Used for | License |
|---|---|---|
| NumPy | sound levels, arrays | BSD-3-Clause |
| Pillow | contact sheets, frame pictures | MIT-CMU (HPND) |
| opencv-python | face detection, frame reading | Apache-2.0 (OpenCV) / MIT (packaging) |
| RapidOCR (+ PaddleOCR models) | reading on-screen text in QA | Apache-2.0 |
| ONNX Runtime | runs the OCR models | MIT |

Parakeet attribution (CC-BY-4.0): "Parakeet TDT 0.6B v3" by NVIDIA, https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3,
licensed under CC BY 4.0. Used unmodified (int8 ONNX conversion run by sherpa-onnx).
