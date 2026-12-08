"""Find the speaker's face through the video, so the vertical framing and the punch-ins aim at it.

  uv run tools/face_track.py projects/<p>      cut.mp4 → face.json, and a summary per shot

build.py runs it for you when the framing needs it (a horizontal video made vertical, jump zooms, punch-ins).
Detector: YuNet (OpenCV, MIT, tools/models/face_detection_yunet_2023mar.onnx), local, about 10 frames a second read.
Output, in pixels of cut.mp4: {"hz", "w", "h", "shots": [[t0, t1], …], "samples": [[t, cx, eye_y, mouth_y, chin_y,
top_y, left_x, right_x], …]}, smoothed inside each shot (never across a cut). The biggest face is the speaker.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from common import ROOT, project_dir, read_json, rel, utf8_console, write_json

MODEL = ROOT / "tools" / "models" / "face_detection_yunet_2023mar.onnx"
DETECT_W = 640  # px: faces are found on a downscaled frame (same result at a talking-head face size, much faster)


def shots_of(P: Path, total: float) -> list[list[float]]:
    """The cut's shots on cut.mp4's timeline (cuts.json keep ranges, divided by the speed)."""
    cuts = read_json(P / "cuts.json")
    if not cuts:
        return [[0.0, round(total, 3)]]
    speed = float(cuts.get("speed", 1) or 1)
    out, t = [], 0.0
    for a, b in cuts["keep"]:
        d = (b - a) / speed
        out.append([round(t, 3), round(t + d, 3)])
        t += d
    out[-1][1] = round(max(out[-1][1], total), 3)
    return out


def smooth(col: np.ndarray, win: int) -> np.ndarray:
    ok = ~np.isnan(col)
    if not ok.any():
        return col
    col = np.interp(np.arange(len(col)), np.flatnonzero(ok), col[ok])
    if len(col) >= 5:  # median of 5 kills one-frame jumps, then a moving average (a camera operator, not a jitter)
        pad = np.pad(col, 2, mode="edge")
        col = np.median(np.lib.stride_tricks.sliding_window_view(pad, 5), axis=1)
    if win > 1 and len(col) > 1:
        pad = np.pad(col, (win // 2, win - 1 - win // 2), mode="edge")
        col = np.convolve(pad, np.ones(win) / win, mode="valid")
    return col


def track(video: Path, shots: list[list[float]] | None = None, hz: float = 10.0) -> dict:
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    scale = min(1.0, DETECT_W / max(w, h))
    sw, sh = int(w * scale), int(h * scale)
    det = cv2.FaceDetectorYN.create(str(MODEL), "", (sw, sh), 0.6, 0.3, 5000)
    step = max(1, round(fps / hz))
    raw, i = [], 0
    while cap.grab():
        if i % step == 0:
            _, frame = cap.retrieve()
            _, faces = det.detect(cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA))
            t = i / fps
            if faces is not None and len(faces):
                f = max(faces, key=lambda r: r[2] * r[3]) / scale
                x, y, fw, fh = f[0:4]
                raw.append([t, (f[4] + f[6]) / 2, (f[5] + f[7]) / 2, (f[11] + f[13]) / 2, y + fh, y, x, x + fw])
            else:
                raw.append([t] + [np.nan] * 7)
        i += 1
    cap.release()
    total = i / fps
    arr = np.array(raw, dtype=float).reshape(-1, 8)
    shots = shots or [[0.0, round(total, 3)]]
    misses = int(np.isnan(arr[:, 1]).sum()) if len(arr) else 0
    win = max(1, int(round(hz * 0.5)))
    for t0, t1 in shots:
        m = (arr[:, 0] >= t0) & (arr[:, 0] < t1)
        for c in range(1, 8):
            arr[m, c] = smooth(arr[m, c], win)
    samples = [[round(r[0], 2)] + [None if np.isnan(v) else round(float(v), 1) for v in r[1:]] for r in arr.tolist()]
    return {"video": video.name, "hz": hz, "w": w, "h": h, "shots": shots, "samples": samples,
            "found": len(samples) - misses, "missed": misses}


def shot_face(face: dict, t0: float, t1: float) -> dict | None:
    """The median face of a shot: {cx, eye, chin, width}, or None when no face was seen in it."""
    rows = [s for s in face["samples"] if t0 <= s[0] < t1 and s[1] is not None]
    if not rows:
        return None
    a = np.array([[r[1], r[2], r[4], r[7] - r[6]] for r in rows], dtype=float)
    md = np.median(a, axis=0)
    return {"cx": float(md[0]), "eye": float(md[1]), "chin": float(md[2]), "width": float(md[3])}


def ensure(P: Path) -> dict:
    """face.json for cut.mp4, redone only when cut.mp4 changed."""
    video = P / "cut.mp4"
    st = video.stat()
    stamp = f"{st.st_size}-{int(st.st_mtime)}"
    cached = read_json(P / "face.json")
    if cached and cached.get("stamp") == stamp:
        return cached
    from common import duration
    print("finding the face …")
    face = track(video, shots_of(P, duration(video)))
    face["stamp"] = stamp
    write_json(P / "face.json", face)
    return face


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    a = ap.parse_args()
    utf8_console()
    P = project_dir(a.project)
    face = ensure(P)
    print(f"{face['found']} frames with a face, {face['missed']} without; {face['w']}x{face['h']} -> {rel(P / 'face.json')}")
    print("shot              face x   eyes   chin   face width")
    for t0, t1 in face["shots"]:
        f = shot_face(face, t0, t1)
        print(f"{t0:6.2f}-{t1:6.2f}   " + (f"{f['cx']:6.0f} {f['eye']:6.0f} {f['chin']:6.0f} {f['width']:8.0f}" if f else "no face"))


if __name__ == "__main__":
    main()
