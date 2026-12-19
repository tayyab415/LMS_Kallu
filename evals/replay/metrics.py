"""Ranking metrics with binary relevance and a user-cluster bootstrap."""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np


def _dcg_weights(n: int) -> list[float]:
    return [1.0 / math.log2(i + 2) for i in range(n)]


def score_ranking(ranked: list[str], targets: frozenset, candidates: set, k: int) -> dict:
    """Invalid (non-candidate) and duplicate IDs count as misses but still use a slot."""
    ranked = list(ranked)[:k]
    seen, rel = set(), []
    for cid in ranked:
        ok = cid in candidates and cid in targets and cid not in seen
        rel.append(1 if ok else 0)
        seen.add(cid)
    w = _dcg_weights(k)
    dcg = sum(r * w[i] for i, r in enumerate(rel))
    ideal_n = min(len(targets), k)
    idcg = sum(w[:ideal_n])
    hits = sum(rel)
    return {"hit@k": float(hits > 0), "recall@k": hits / ideal_n if ideal_n else 0.0,
            "ndcg@k": dcg / idcg if idcg else 0.0}


def random_expectation(n_cands: int, n_targets: int, k: int) -> dict:
    """Exact expected metrics of a uniformly random top-k from n_cands with n_targets relevant."""
    if n_cands == 0 or n_targets == 0:
        return {"hit@k": 0.0, "recall@k": 0.0, "ndcg@k": 0.0}
    kk = min(k, n_cands)
    p_miss = math.comb(n_cands - n_targets, kk) / math.comb(n_cands, kk)
    p_rel = n_targets / n_cands  # P(slot i relevant), every i
    w = _dcg_weights(k)
    ideal_n = min(n_targets, k)
    return {"hit@k": 1 - p_miss, "recall@k": kk * p_rel / ideal_n,
            "ndcg@k": p_rel * sum(w[:kk]) / sum(w[:ideal_n])}


def bootstrap(per_query: dict[str, list[float]], users: list[str], resamples: int, seed: int) -> dict:
    """Mean and 95% CI per metric, resampling users (clusters) with replacement."""
    groups: dict[str, list[int]] = defaultdict(list)
    for i, u in enumerate(users):
        groups[u].append(i)
    keys = list(groups)
    idx = [np.array(groups[u]) for u in keys]
    rng = np.random.default_rng(seed)
    out = {}
    arrays = {m: np.asarray(v, dtype=float) for m, v in per_query.items()}
    sums = {m: np.array([a[ix].sum() for ix in idx]) for m, a in arrays.items()}
    counts = np.array([len(ix) for ix in idx])
    draws = rng.integers(0, len(keys), size=(resamples, len(keys))) if keys else None
    for m, a in arrays.items():
        mean = float(a.mean()) if len(a) else float("nan")
        if draws is None:
            out[m] = {"mean": mean, "lo": float("nan"), "hi": float("nan")}
            continue
        boot = sums[m][draws].sum(axis=1) / counts[draws].sum(axis=1)
        out[m] = {"mean": mean, "lo": float(np.percentile(boot, 2.5)), "hi": float(np.percentile(boot, 97.5))}
    return out
