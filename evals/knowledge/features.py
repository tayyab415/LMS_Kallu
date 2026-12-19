"""Prefix-only learner features and fitting-set item priors.

Input frame columns: user, order, item, skill, correct, help (one row per
attempt, any order). Every feature for a row uses only earlier rows of the
same learner plus the row's own item and skill identity.
"""
import hashlib

import numpy as np
import pandas as pd


def components(skill):
    return skill.split("_")


def sort_events(df):
    return df.sort_values(["user", "order"], kind="mergesort").reset_index(drop=True)


def prefix_features(df):
    """Return a frame aligned with sort_events(df) holding prefix counts."""
    d = sort_events(df)
    g = d.groupby("user", sort=False)
    c = d["correct"].astype(float)
    h = d["help"].astype(float)
    f = pd.DataFrame(index=d.index)
    f["g_n"] = g.cumcount().astype(float)
    f["g_succ"] = g["correct"].cumsum() - c
    f["g_fail"] = f["g_n"] - f["g_succ"]
    f["g_help"] = g["help"].cumsum() - h
    f["g_last"] = g["correct"].shift(1)
    prev = g["correct"].shift(1)
    f["g_recent5"] = prev.groupby(d["user"], sort=False).transform(
        lambda s: s.rolling(5, min_periods=1).mean())

    gi = d.groupby(["user", "item"], sort=False)
    f["i_n"] = gi.cumcount().astype(float)
    f["i_last"] = gi["correct"].shift(1)

    e = d[["user", "order", "correct", "help"]].copy()
    e["comp"] = d["skill"].map(components)
    e["rid"] = d.index
    e = e.explode("comp").reset_index(drop=True)
    ge = e.groupby(["user", "comp"], sort=False)
    e["s_n"] = ge.cumcount().astype(float)
    e["s_succ"] = ge["correct"].cumsum() - e["correct"]
    e["s_help"] = ge["help"].cumsum() - e["help"]
    e["prev_order"] = ge["order"].shift(1)
    e["prev_correct"] = ge["correct"].shift(1)
    agg = e.groupby("rid").agg(s_n=("s_n", "sum"), s_succ=("s_succ", "sum"), s_help=("s_help", "sum"))
    has_prev = e.dropna(subset=["prev_order"])
    if len(has_prev):
        latest = has_prev.loc[has_prev.groupby("rid")["prev_order"].idxmax().to_numpy()]
        last = latest.set_index("rid")["prev_correct"]
    else:
        last = pd.Series(dtype=float)
    f["s_n"] = agg["s_n"].reindex(d.index).to_numpy()
    f["s_succ"] = agg["s_succ"].reindex(d.index).to_numpy().astype(float)
    f["s_help"] = agg["s_help"].reindex(d.index).to_numpy().astype(float)
    f["s_fail"] = f["s_n"] - f["s_succ"]
    f["s_last"] = last.reindex(d.index).to_numpy().astype(float)
    return d, f


def elo_theta(d, item_logit, K, a):
    """Online ability before each event (rows sorted by user, order)."""
    users = d["user"].to_numpy()
    y = d["correct"].to_numpy()
    b = -np.asarray(item_logit, dtype=float)
    theta = np.zeros(len(d))
    cur, n, t = None, 0, 0.0
    for i in range(len(d)):
        if users[i] != cur:
            cur, n, t = users[i], 0, 0.0
        theta[i] = t
        p = 1.0 / (1.0 + np.exp(-(t - b[i])))
        t += K / (1.0 + a * n) * (y[i] - p)
        n += 1
    return theta


# ---------------------------------------------------------------- priors

def _logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_priors(fit, item_k, skill_m):
    g = float(fit["correct"].mean())
    s = fit.groupby("skill")["correct"].agg(["sum", "count"])
    skill_rate = (s["sum"] + skill_m * g) / (s["count"] + skill_m)
    it = fit.groupby("item").agg(sum=("correct", "sum"), count=("correct", "count"),
                                 skill=("skill", "first"))
    base = it["skill"].map(skill_rate).fillna(g)
    item_rate = (it["sum"] + item_k * base) / (it["count"] + item_k)
    return {"global": g, "skill": skill_rate.to_dict(), "item": item_rate.to_dict()}


def apply_priors(df, pri):
    base = df["skill"].map(pri["skill"]).fillna(pri["global"])
    rate = df["item"].map(pri["item"]).fillna(base)
    return _logit(rate.to_numpy(dtype=float))


def fold_of(user, k):
    return int(hashlib.sha256(f"fold{user}".encode()).hexdigest(), 16) % k


def oof_item_logit(fit, item_k, skill_m, folds):
    """Item logits for fitting rows, each from priors fitted without its learner's fold."""
    fold = fit["user"].map(lambda u: fold_of(u, folds)).to_numpy()
    out = np.empty(len(fit))
    for k in range(folds):
        m = fold == k
        if not m.any():
            continue
        pri = fit_priors(fit[~m], item_k, skill_m)
        out[m] = apply_priors(fit[m], pri)
    return out


# ---------------------------------------------------------------- design matrices

def _onehot_last(x):
    x = np.asarray(x, dtype=float)
    return np.column_stack([(x == 1).astype(float), (x == 0).astype(float)])


def design(name, f, item_logit, theta=None):
    L = np.log1p
    cols = [np.asarray(item_logit, float)[:, None]]
    if name == "item":
        pass
    elif name == "last":
        cols += [_onehot_last(f["s_last"]), _onehot_last(f["g_last"])]
    elif name == "counts":
        cols += [L(f[["s_succ", "s_fail"]].to_numpy())]
    elif name == "elo":
        cols += [np.asarray(theta, float)[:, None]]
    elif name.startswith("lr"):
        succ = L(f[["s_succ", "g_succ"]].to_numpy())
        fail = L(f[["s_fail", "g_fail"]].to_numpy())
        rest = [f["g_recent5"].fillna(0).to_numpy()[:, None],
                (f["g_n"].to_numpy() > 0).astype(float)[:, None],
                _onehot_last(f["s_last"]), _onehot_last(f["g_last"]),
                L(f[["i_n"]].to_numpy()), _onehot_last(f["i_last"])]
        if not name.endswith("nosucc"):
            cols.append(succ)
        if not name.endswith("nofail"):
            cols.append(fail)
        cols += rest
        if name.startswith("lr_help"):
            cols.append(L(f[["s_help", "g_help"]].to_numpy()))
    else:
        raise KeyError(name)
    return np.hstack(cols)


LOGISTIC = ["item", "last", "counts", "elo", "lr", "lr_help", "lr_help_nofail", "lr_help_nosucc"]
