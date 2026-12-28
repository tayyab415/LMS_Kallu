"""Shared paths and helpers. The repository is imported read-only; nothing is written there."""
import os
import sys

sys.dont_write_bytecode = True  # never drop __pycache__ into the repository
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPO = Path(os.environ.get("ORBIT_REPO", Path(__file__).resolve().parents[4]))  # was an absolute local path when run
OUT = ROOT / "out"
MOOC = ROOT / "data" / "mooc" / "mooc.csv"
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import evals.nextstep.stream as S  # noqa: E402

S.SOURCE = MOOC  # same pinned SHA-256 check, file kept outside the repository
TRAIN, TEST, END, ITEMS = S.TRAIN, S.TEST, S.END, S.ITEMS
WIDTH = 16
SEED = 20261221


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def oblivious(trees, x):
    """Exported CatBoost trees on float32 rows, as evals/nextstep/challenge/score.py does."""
    cols = np.ascontiguousarray(x.T)
    total = np.zeros(len(x))
    for splits, leaves in trees:
        leaf = np.zeros(len(x), dtype=np.int32)
        for bit, (idx, border) in enumerate(splits):
            leaf |= (cols[idx] > np.float32(border)).astype(np.int32) << bit
        total += np.asarray(leaves)[leaf]
    return total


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


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2) + "\n")
