"""Probability metrics and paired learner-cluster bootstrap."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

EPS = 1e-6


def row_logloss(y, p):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece(y, p, bins=10):
    order = np.argsort(p, kind="mergesort")
    total = 0.0
    for chunk in np.array_split(order, bins):
        if len(chunk):
            total += len(chunk) * abs(y[chunk].mean() - p[chunk].mean())
    return total / len(y)


def calibration(y, p):
    z = np.log(np.clip(p, EPS, 1 - EPS) / np.clip(1 - p, EPS, 1))
    m = LogisticRegression(C=1e6, max_iter=1000).fit(z[:, None], y)
    return float(m.intercept_[0]), float(m.coef_[0, 0])


def summary(y, p, users, ll_item=None):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    ll = row_logloss(y, p)
    _, inv = np.unique(users, return_inverse=True)
    per = np.bincount(inv, ll) / np.bincount(inv)
    out = {"n": int(len(y)), "learners": int(len(per)), "logloss": float(ll.mean()),
           "brier": float(((p - y) ** 2).mean()),
           "auc": float(roc_auc_score(y, p)) if 0 < y.mean() < 1 else None,
           "ece": float(ece(y, p)), "learner_macro_logloss": float(per.mean())}
    out["cal_intercept"], out["cal_slope"] = calibration(y, p)
    if ll_item is not None:
        out["gain_vs_item"] = float(1 - out["logloss"] / ll_item)
    return out


def paired_bootstrap(users, ll_a, ll_b, n=2000, seed=7):
    """Row-weighted mean(ll_a - ll_b), resampling learners. Positive = b better."""
    _, inv = np.unique(users, return_inverse=True)
    k = inv.max() + 1
    diff = np.bincount(inv, ll_a - ll_b, minlength=k)
    cnt = np.bincount(inv, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(k, np.full(k, 1.0 / k), size=n).astype(float)
    stats = (w @ diff) / (w @ cnt)
    point = diff.sum() / cnt.sum()
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return {"mean": float(point), "lo": float(lo), "hi": float(hi)}
