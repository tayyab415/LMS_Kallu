"""Development check: does cross-script keyword matching help search inside real lectures?

Uses the 141 development questions already published in evals/lecture/probes/dev.json and the
private 30-recording caption archive. Known cases, so this guides a decision and makes no new claim.
Run: python3 -m evals.hinglish.lectures
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from learning import hinglish, recordings, retrieval
from learning.encoding import REVISION, Encoder

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / ".local/lecture/local-recordings.npz"
PROBES = ROOT / "evals/lecture/probes/dev.json"
CACHE = ROOT / ".local/hinglish/lecture-dev-queries.npy"


def hit(view, scores, row):
    found = view.rank(scores, k=3)
    return any(m.passage.lesson == row["lesson"] and abs(m.passage.at - row["at"]) <= 30 for m in found)


def main():
    items, table = recordings.load(ARCHIVE, REVISION)
    view = retrieval.Collection(items, {"gemma": table}).select()
    rows = [r for r in json.loads(PROBES.read_text()) if r["kind"] != "unknown"]
    if CACHE.exists():
        q = np.load(CACHE)
    else:
        enc = Encoder()
        q = np.array([enc.query(r["q"]) for r in rows])
        np.save(CACHE, q)
    dense = view.cosine("gemma", q)
    index = hinglish.KeyIndex([s.text for s in items])
    keyed = np.stack([index.scores(r["q"]) for r in rows])
    z = retrieval.standardise
    methods = {"captions (current)": dense, "keys only": keyed}
    for w in (0.2, 0.3, 0.4, 0.5):
        methods[f"captions + {w} keys"] = (1 - w) * z(dense) + w * z(keyed)
    out = {}
    for name, scores in methods.items():
        by = defaultdict(Counter)
        for r, s in zip(rows, scores):
            h = hit(view, s, r)
            teacher = "Purohit" if r["lesson"].startswith("gp") else "3Blue1Brown"
            for group in ("all", r["kind"], teacher):
                by[group]["n"] += 1
                by[group]["hit"] += h
        out[name] = {g: f'{c["hit"]}/{c["n"]}' for g, c in sorted(by.items())}
        print(name, out[name])
    return out


if __name__ == "__main__":
    main()
