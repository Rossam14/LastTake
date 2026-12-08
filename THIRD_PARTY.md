# Third-party software, models and fonts

The code in this repository is MIT (`LICENSE`). It uses the following, each under its own license.

## Included in this repository

| What | Where | License |
|---|---|---|
| Montserrat font | `fonts/montserrat/` | SIL Open Font License 1.1 (`fonts/montserrat/OFL.txt`) |
| Inter font | `fonts/inter/` | SIL Open Font License 1.1 (`fonts/inter/OFL.txt`) |
| YuNet face detection model (`face_detection_yunet_2023mar.onnx`, OpenCV Zoo) | `tools/models/` | MIT, © 2020 Shiqi Yu (`tools/models/LICENSE-yunet.txt`) |

## Installed by the setup script or downloaded on first use (not redistributed here)

| What | Used for | License |
|---|---|---|
| [HyperFrames](https://github.com/heygen-com/hyperframes) (HeyGen), via `npx` | rendering, transcription runner, checks | Apache-2.0 |
| [Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) (NVIDIA), downloaded by HyperFrames | speech to text | CC-BY-4.0 |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), installed by HyperFrames | runs Parakeet | Apache-2.0 |
| Chrome headless shell, downloaded by HyperFrames | renders the frames | Chromium / Google terms |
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
