"""Shared pieces of the session study: the replay, second-stage rows and numpy scorers.

The features come from learning/session.py, the module the app runs, so every number here is a
number about shipped code. Scoring uses numpy for speed; parity.py checks the app's
standard-library scorer against it.
"""
import hashlib
import itertools
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from learning.session import KEEP, ALL_COLUMNS, Session
from ..stream import TRAIN, TEST, END, ITEMS, read  # noqa: F401

HERE = Path(__file__).parent
WORK = Path(".local/nextstep/session")
FIRST = Path("content/pace.json")
SECOND = Path("content/pace-session.json")
SHIPPED_WIDTH = 16
SEED = 20261221


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2) + "\n")


def oblivious(trees, x):
    """The first ranker's exported trees on float32 rows, as challenge/score.py scores them."""
    cols = np.ascontiguousarray(x.T)
    total = np.zeros(len(x))
    for splits, leaves in trees:
        leaf = np.zeros(len(x), dtype=np.int32)
        for bit, (idx, border) in enumerate(splits):
            leaf |= (cols[idx] > np.float32(border)).astype(np.int32) << bit
        total += np.asarray(leaves)[leaf]
    return total


def forest(trees, x):
    """The second ranker's exported trees on float32 rows. A leaf points at itself."""
    rows = np.arange(len(x))
    total = np.zeros(len(x))
    for tree in trees:
        feature, threshold, left, right, value = (np.asarray(c) for c in zip(*tree))
        node = np.zeros(len(x), dtype=np.int64)
        for _ in range(len(tree)):
            inner = left[node] != right[node]
            if not inner.any():
                break
            go_left = x[rows, feature[node]] <= threshold[node]
            node = np.where(inner, np.where(go_left, left[node], right[node]), node)
        total += value[node]
    return total


def stream(events, wanted):
    """The challenge study's replay, also yielding the second the prediction is made in."""
    ranker = Session()
    h, t = defaultdict(list), defaultdict(list)
    for seconds, group in itertools.groupby(events, key=lambda e: e[3]):
        batch = list(group)
        for n, u, target, _ in batch:
            if wanted(n):
                yield n, u, target, seconds, ranker, h[u], t[u]
        for _, u, item, _ in batch:
            ranker.update(h[u], t[u], item, seconds)
            h[u].append(item)
            t[u].append(seconds)


class Rows:
    """Turn replayed events into second-stage rows, a few thousand events at a time."""

    def __init__(self, trees, width, sink):
        self.trees, self.width, self.sink = trees, width, sink
        self.base, self.new, self.info = [], [], []

    def add(self, n, u, item, clock, ranker, h, t):
        order, rows = ranker.timed_features(h, t, ITEMS, self.width)
        self.base.append(rows)
        self.new.append(ranker.extra(h, t, order, self.width, clock))
        self.info.append((n, u, item, int(item in h), len(h), order.index(item)))
        if len(self.info) == 2048:
            self.flush()

    def flush(self):
        if not self.info:
            return
        base = np.asarray(self.base, dtype="f").reshape(-1, len(self.base[0][0]))
        raw = oblivious(self.trees, base)
        new = np.asarray(self.new, dtype="f").reshape(len(base), -1)
        x = np.concatenate([raw[:, None].astype("f"), base[:, KEEP], new], axis=1)
        assert x.shape[1] == ALL_COLUMNS, x.shape
        self.sink(np.asarray(self.info), x.reshape(len(self.info), self.width, -1),
                  raw.reshape(len(self.info), self.width))
        self.base, self.new, self.info = [], [], []


def rerank(score, truth, width):
    """Rank of the truth when `score` reorders the first `width` items of the first order."""
    idx = np.argsort(-score[:, :width], axis=1, kind="stable")
    place = np.argmax(idx == truth[:, None], axis=1)
    return np.where(truth < width, place, truth) + 1


def summary(rank):
    rank = np.asarray(rank)
    return dict(n=int(len(rank)), mrr=float(np.mean(1 / rank)), hit1=int(np.sum(rank == 1)),
                hit3=int(np.sum(rank <= 3)), hit10=int(np.sum(rank <= 10)),
                recall10=float(np.mean(rank <= 10)))


def learner_bootstrap(users, columns, draws=2000, seed=SEED):
    """Percentile intervals from resampling whole learners. `columns` maps name -> per-row values."""
    users = np.asarray(users)
    ids, inverse = np.unique(users, return_inverse=True)
    counts = np.bincount(inverse).astype(float)
    sums = {k: np.bincount(inverse, weights=np.asarray(v, dtype=float)) for k, v in columns.items()}
    rng = np.random.default_rng(seed)
    out = {k: [] for k in columns}
    for _ in range(draws):
        pick = rng.integers(0, len(ids), len(ids))
        n = counts[pick].sum()
        for k in columns:
            out[k].append(sums[k][pick].sum() / n)
    return {k: dict(mean=float(np.sum(sums[k]) / counts.sum()),
                    lo=float(np.percentile(v, 2.5)), hi=float(np.percentile(v, 97.5)))
            for k, v in out.items()}
