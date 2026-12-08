"""Turn the words of cut.mp4 into caption groups, and print them to proofread.

  uv run tools/captions.py projects/<p>        prints every caption with its time (build.py uses the same groups)

The groups follow the style (styles/captions/<style>.json: words and characters per caption, punctuation) and the
project's corrections, in project.json "captions":

  "replace": {"glossier": "Glossier", "in my": "and my"}     every occurrence, matched on whole words, any case
  "fixes":   [{"from": 3.2, "to": 4.1, "text": "and my skin"}]  the words between two times (cut.mp4) replaced
  "hide":    [[0, 2.5]]                                        no captions in these time ranges
  "style":   "clean"                                            a file in styles/captions/ or my/styles/captions/
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from common import load_project, mmss, project_dir, read_json, style_names, style_path, utf8_console

CLAUSE_END = re.compile(r"[,.;:?!…]$")
NUMBER = re.compile(r"^[$€£]?\d[\d.,%]*$")
LEAD, TAIL, BRIDGE, GAP = 0.03, 0.35, 0.3, 0.35  # s


def load_style(name: str) -> dict:
    """styles/captions/<name>.json, or the creator's own in my/styles/captions/ (theirs wins on the same name)."""
    path = style_path(name)
    if not path:
        sys.exit(f"no caption style {name!r}: one of {', '.join(style_names())}")
    return read_json(path)


def key(w: str) -> str:
    return re.sub(r"[^a-z0-9%$']", "", w.lower().replace("’", "'"))


def apply_replace(words: list[dict], replace: dict) -> list[dict]:
    for src, dst in replace.items():
        pat = [key(x) for x in src.split()]
        out_words = dst.split()
        i, out = 0, []
        while i < len(words):
            if [key(w["word"]) for w in words[i:i + len(pat)]] == pat:
                span = words[i:i + len(pat)]
                trail = re.search(r"[,.;:?!…]+$", span[-1]["word"])
                t0, t1 = span[0]["start"], span[-1]["end"]
                step = (t1 - t0) / len(out_words)
                for k, tok in enumerate(out_words):
                    text = tok + (trail.group(0) if trail and k == len(out_words) - 1 and not CLAUSE_END.search(tok) else "")
                    out.append({"start": round(t0 + k * step, 3), "end": round(t0 + (k + 1) * step, 3), "word": text})
                i += len(pat)
            else:
                out.append(words[i])
                i += 1
        words = out
    return words


def apply_fixes(words: list[dict], fixes: list[dict]) -> list[dict]:
    for f in fixes:
        idx = [i for i, w in enumerate(words) if f["from"] - 0.01 <= w["start"] <= f["to"] + 0.01]
        if not idx:
            print(f"warning: fix {f} matches no word", file=sys.stderr)
            continue
        t0, t1 = words[idx[0]]["start"], words[idx[-1]]["end"]
        toks = f["text"].split()
        step = (t1 - t0) / len(toks)
        new = [{"start": round(t0 + k * step, 3), "end": round(t0 + (k + 1) * step, 3), "word": tok}
               for k, tok in enumerate(toks)]
        words = words[:idx[0]] + new + words[idx[-1] + 1:]
    return words


def shown(word: str, punctuation: str) -> str:
    if punctuation == "light":  # commas and full stops go; ? ! and the dots inside numbers stay
        word = re.sub(r"[,.;:]+$", "", word)
    return word


def groups(words: list[dict], style: dict, cfg: dict, total: float) -> list[dict]:
    max_words, max_chars = int(style.get("max_words", 3)), int(style.get("max_chars", 18))
    hide = cfg.get("hide", [])
    words = apply_fixes(apply_replace(words, cfg.get("replace", {})), cfg.get("fixes", []))
    words = [w for w in words if not any(a <= w["start"] < b for a, b in hide)]

    raw, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        chars = sum(len(x["word"]) + 1 for x in cur) - 1
        brk = (nxt is None or len(cur) >= max_words or chars + 1 + len(nxt["word"]) > max_chars
               or CLAUSE_END.search(w["word"]) or nxt["start"] - w["end"] > GAP)
        if brk and nxt is not None and NUMBER.match(w["word"]) and len(cur) > 1 and not CLAUSE_END.search(w["word"]):
            cur.pop()  # never leave a number alone at the end of a caption ("2" | "weeks"): it goes with the next word
            raw.append(cur)
            cur = [w]
            continue
        if brk:
            raw.append(cur)
            cur = []

    out = []
    for k, g in enumerate(raw):
        start = max(0.0, g[0]["start"] - LEAD)
        end = g[-1]["end"] + TAIL
        if k + 1 < len(raw):
            nxt = raw[k + 1][0]["start"] - LEAD
            end = nxt if nxt - g[-1]["end"] <= BRIDGE + TAIL else min(end, nxt)
        for a, _b in hide:
            if a > start:
                end = min(end, a)
        end = min(end, total)
        ws = []
        for i, w in enumerate(g):
            text = shown(w["word"], style.get("punctuation", "light"))
            if text:
                ws.append({"t": round(max(start, w["start"]), 3), "text": text})
        if ws and end - start > 0.05:
            out.append({"start": round(start, 3), "end": round(end, 3), "words": ws})
    return out


def project_groups(P: Path) -> tuple[list[dict], dict]:
    project = load_project(P)
    cfg = project.get("captions", {}) or {}
    style = load_style(cfg.get("style", "clean"))
    tr = read_json(P / "transcript.json")
    if not tr:
        sys.exit("no transcript.json: run tools/cut.py first")
    return groups(tr["words"], style, cfg, float(tr["duration"])), style


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    a = ap.parse_args()
    utf8_console()
    P = project_dir(a.project)
    gs, style = project_groups(P)
    for g in gs:
        fast = len(" ".join(w["text"] for w in g["words"])) / max(g["end"] - g["start"], 0.01) > 25
        print(f"{mmss(g['start'])}  {' '.join(w['text'] for w in g['words'])}{'   (fast)' if fast else ''}")
    print(f"\n{len(gs)} captions, style {style.get('label', '')}")


if __name__ == "__main__":
    main()
