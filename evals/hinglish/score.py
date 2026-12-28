"""Rankers and metrics for the rebuilt romanized-Hindi test. Tune on dev, report test once."""
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from learning import hinglish

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".local/hinglish"
VEC = OUT / "vec"
DEPTH = 100


def rows(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines()]


class BM25(hinglish.BM25):
    def rank(self, terms, depth=DEPTH):
        return top(self.scores(terms), depth)


def top(scores, depth=DEPTH):
    part = np.argpartition(-scores, depth)[:depth]
    return part[np.argsort(-scores[part], kind="stable")]


def dense(corpus, queries, depth=DEPTH):
    """Ranked passage rows for each query vector."""
    sims = queries.astype(np.float32) @ corpus.astype(np.float32).T
    return [top(s, depth) for s in sims]


def fuse(*runs, k=60, weights=None, depth=DEPTH):
    """Reciprocal rank fusion of several ranked lists per query."""
    weights = weights or [1.0] * len(runs)
    out = []
    for lists in zip(*runs):
        score = defaultdict(float)
        for w, ranked in zip(weights, lists):
            for r, d in enumerate(ranked):
                score[int(d)] += w / (k + r + 1)
        out.append(np.array(sorted(score, key=lambda d: -score[d])[:depth]))
    return out


def per_query(run, queries, ids):
    """nDCG@10, recall@100 and a top-three hit for each query."""
    out = []
    for ranked, q in zip(run, queries):
        gold = set(q["gold"])
        hits = [ids[d] in gold for d in ranked]
        dcg = sum(1 / math.log2(r + 2) for r, h in enumerate(hits[:10]) if h)
        ideal = sum(1 / math.log2(r + 2) for r in range(min(len(gold), 10)))
        out.append((dcg / ideal, sum(hits[:100]) / len(gold), float(any(hits[:3]))))
    return np.array(out)


def summary(run, queries, ids, split):
    keep = [i for i, q in enumerate(queries) if split in (q["split"], "all")]
    m = per_query([run[i] for i in keep], [queries[i] for i in keep], ids).mean(0)
    return {"n": len(keep), "ndcg10": round(float(m[0]), 4), "recall100": round(float(m[1]), 4),
            "top3": round(float(m[2]), 4)}


def paired(a, b, queries, ids, split, draws=10_000, seed=7):
    """Mean nDCG@10 difference a - b with a percentile bootstrap interval."""
    keep = [i for i, q in enumerate(queries) if split in (q["split"], "all")]
    qs = [queries[i] for i in keep]
    d = per_query([a[i] for i in keep], qs, ids)[:, 0] - per_query([b[i] for i in keep], qs, ids)[:, 0]
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), (draws, len(d)))].mean(1)
    return round(float(d.mean()), 4), [round(float(x), 4) for x in np.percentile(means, [2.5, 97.5])]


def load():
    docs, queries = rows(OUT / "corpus.jsonl"), rows(OUT / "queries.jsonl")
    return docs, queries, [d["id"] for d in docs]


def text(d):
    return d["title"] + " " + d["text"]
