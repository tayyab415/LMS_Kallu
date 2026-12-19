"""Learner-profile benchmark: dev tuning, freeze, one final run.

    python3 -m evals.knowledge.run dev --round 1 --reason "first grid"
    python3 -m evals.knowledge.run freeze
    python3 -m evals.knowledge.run final
    python3 -m evals.knowledge.run verify

Raw records stay in .local/knowledge/. Only aggregate JSON and a short
report are written under evals/knowledge/results/.
"""
import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd

from . import receipts as R
from .data import CONFIG, load, temporal_cut, with_splits
from .features import LOGISTIC, apply_priors, design, elo_theta, fit_priors, oof_item_logit, prefix_features
from .metrics import paired_bootstrap, row_logloss, summary
from .models import SkillVocab, fit_logistic, predict_gru, predict_logistic, sequences, train_gru

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
HISTORY = ["lr", "lr_help", "last", "counts", "elo", "gru"]


class FinalLocked(RuntimeError):
    pass


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------- shared pieces

class Prepared:
    """Features and item logits for one (fit, eval) pair at one item_k."""

    def __init__(self, fit_df, ev_df, item_k, cfg=CONFIG, score_mask=None):
        m = cfg["priors"]["skill_m"]
        self.d_fit, self.f_fit = prefix_features(fit_df)
        self.d_ev, self.f_ev = prefix_features(ev_df)
        self.il_fit = oof_item_logit(self.d_fit, item_k, m, cfg["oof_folds"])
        self.priors = fit_priors(self.d_fit, item_k, m)
        self.il_ev = apply_priors(self.d_ev, self.priors)
        self.y_fit = self.d_fit["correct"].to_numpy()
        self.y_ev = self.d_ev["correct"].to_numpy()
        self.mask = (np.ones(len(self.d_ev), bool) if score_mask is None
                     else np.asarray(score_mask(self.d_ev), bool))
        self.global_rate = float(self.y_fit.mean())

    def theta(self, K, a, which):
        d, il = (self.d_fit, self.il_fit) if which == "fit" else (self.d_ev, self.il_ev)
        return elo_theta(d, il, K, a)

    def X(self, name, which, theta=None):
        f, il = (self.f_fit, self.il_fit) if which == "fit" else (self.f_ev, self.il_ev)
        return design(name, f, il, theta)


def logistic_pred(prep, name, C, K=None, y_fit=None, ev=None):
    """Fit one logistic model on fitting rows, predict scored eval rows."""
    a = CONFIG["elo"]["a"]
    tf = prep.theta(K, a, "fit") if name == "elo" else None
    model = fit_logistic(prep.X(name, "fit", tf), prep.y_fit if y_fit is None else y_fit,
                         C, CONFIG["lr"]["max_iter"])
    if ev is None:
        te = prep.theta(K, a, "ev") if name == "elo" else None
        return predict_logistic(model, prep.X(name, "ev", te)), model
    return ev(model), model


def gru_pred(prep, vocab_skills, hidden, lr, history, epochs=None, early_stop=False):
    cfg = CONFIG["gru"]
    vocab = SkillVocab(vocab_skills)
    fit_seqs = sequences(prep.d_fit, prep.il_fit, vocab)
    ev_seqs = sequences(prep.d_ev, prep.il_ev, vocab)
    val = (ev_seqs, len(prep.d_ev), prep.y_ev, prep.mask) if early_stop else None
    model, best_ep, curve = train_gru(fit_seqs, len(vocab), cfg, hidden, lr, history, epochs, val)
    p = predict_gru(model, ev_seqs, len(prep.d_ev), cfg["batch_learners"])
    return p, best_ep, curve, model, vocab


def ll(prep, p):
    return float(row_logloss(prep.y_ev[prep.mask], p[prep.mask]).mean())


# ---------------------------------------------------------------- dev

def run_dev(df, round_no, reason):
    if R.last("final"):
        sys.exit("a final run exists; dev tuning is closed for protocol v1")
    grid = CONFIG["dev_grid"]
    df = with_splits(df)
    df = df[df.split != "final"].reset_index(drop=True)  # final learners never enter dev
    fit, ev = df[df.split == "train"], df[df.split == "dev"]
    log("dev rows", len(fit), len(ev))
    out = {"round": round_no, "reason": reason, "item_k": {}, "logistic": {}, "elo": {}, "gru": {}}

    preps = {}
    for k in grid["item_k"]:
        preps[k] = Prepared(fit, ev, k)
        p, _ = logistic_pred(preps[k], "item", 1.0)
        out["item_k"][k] = ll(preps[k], p)
        log("item_k", k, out["item_k"][k])
    item_k = min(out["item_k"], key=out["item_k"].get)
    prep = preps[item_k]

    for name in LOGISTIC:
        if name == "elo":
            continue
        out["logistic"][name] = {}
        for C in grid["C"]:
            p, _ = logistic_pred(prep, name, C)
            out["logistic"][name][C] = ll(prep, p)
        log(name, out["logistic"][name])
    for K in grid["elo_K"]:
        out["elo"][K] = {}
        for C in grid["C"]:
            p, _ = logistic_pred(prep, "elo", C, K=K)
            out["elo"][K][C] = ll(prep, p)
        log("elo", K, out["elo"][K])

    skills = prep.d_fit["skill"].unique()
    for history in (True, False):
        key = "gru" if history else "gru0"
        out["gru"][key] = {}
        for h in grid["gru_hidden"]:
            for lr in grid["gru_lr"]:
                t0 = time.time()
                _, ep, curve, _, _ = gru_pred(prep, skills, h, lr, history, early_stop=True)
                out["gru"][key][f"{h}|{lr}"] = {"best_epoch": ep, "best": min(curve), "curve": curve,
                                                 "seconds": round(time.time() - t0, 1)}
                log(key, h, lr, ep, min(curve), round(time.time() - t0))

    sel = {"item_k": item_k,
           "C": {n: min(v, key=v.get) for n, v in out["logistic"].items()}}
    best_elo = min(((K, C) for K in out["elo"] for C in out["elo"][K]), key=lambda kc: out["elo"][kc[0]][kc[1]])
    sel["elo_K"], sel["C"]["elo"] = best_elo
    for key, runs in out["gru"].items():
        best = min(runs, key=lambda r: runs[r]["best"])
        h, lr = best.split("|")
        sel[key] = {"hidden": int(h), "lr": float(lr), "epochs": runs[best]["best_epoch"]}
    out["selected"] = sel
    out["best_dev_logloss"] = {**{n: out["logistic"][n][sel["C"][n]] for n in out["logistic"]},
                               "elo": out["elo"][sel["elo_K"]][sel["C"]["elo"]],
                               **{k: min(r["best"] for r in out["gru"][k].values()) for k in out["gru"]}}
    # Full report on dev with the selected settings, including controls.
    sel["best_logistic"] = min(["lr", "lr_help", "last", "counts", "elo"], key=out["best_dev_logloss"].get)
    sel["best_history"] = min(HISTORY, key=out["best_dev_logloss"].get)
    out["dev_report"] = evaluate(df, "train", "dev", sel, with_temporal=True)
    RESULTS.joinpath("dev").mkdir(parents=True, exist_ok=True)
    path = RESULTS / "dev" / f"round-{round_no}.json"
    path.write_text(json.dumps(out, indent=1, default=float))
    (RESULTS / "dev" / "selected.json").write_text(json.dumps(sel, indent=1))
    e = R.append("dev-round", {"round": round_no, "reason": reason,
                               "results": {str(path.relative_to(R.ROOT)): R.sha256_file(path)},
                               "files": R.hash_files(R.CODE_FILES)})
    log("receipt", e["entry_hash"])


# ---------------------------------------------------------------- full evaluation

def predictions(prep, sel, d_override=None):
    """Predictions of every model on scored eval rows (optionally with replaced history)."""
    preds, fitted = {}, {}
    for name in LOGISTIC:
        p, m = logistic_pred(prep, name, sel["C"][name], K=sel["elo_K"] if name == "elo" else None)
        preds[name], fitted[name] = p, m
    skills = prep.d_fit["skill"].unique()
    for key in ("gru", "gru0"):
        s = sel[key]
        p, _, _, model, vocab = gru_pred(prep, skills, s["hidden"], s["lr"], key == "gru", epochs=s["epochs"])
        preds[key], fitted[key] = p, (model, vocab)
    preds["global"] = np.full(len(prep.d_ev), prep.global_rate)
    return preds, fitted


def mismatched(d, seed):
    """NC1: give each learner another learner's outcome/help sequence (cycled)."""
    rng = np.random.default_rng(seed)
    users = d["user"].unique()
    perm = rng.permutation(len(users))
    while len(users) > 1 and np.any(perm == np.arange(len(users))):
        perm = rng.permutation(len(users))
    donor = dict(zip(users, users[perm]))
    seqs = {u: (g["correct"].to_numpy(), g["help"].to_numpy()) for u, g in d.groupby("user", sort=False)}
    c = np.empty(len(d), np.int8)
    h = np.empty(len(d), np.int8)
    for u, g in d.groupby("user", sort=False):
        dc, dh = seqs[donor[u]]
        idx = np.arange(len(g)) % len(dc)
        c[g.index] = dc[idx]
        h[g.index] = dh[idx]
    return d.assign(correct=c, help=h)


def evaluate(df, fit_split, ev_split, sel, with_temporal):
    cfg = CONFIG
    fit_mask = df.split.isin(fit_split if isinstance(fit_split, list) else [fit_split])
    fit, ev = df[fit_mask], df[df.split == ev_split]
    prep = Prepared(fit, ev, sel["item_k"])
    log("evaluate", ev_split, "fit rows", len(fit), "eval rows", len(ev))
    preds, fitted = predictions(prep, sel)
    report = score(prep, preds, sel)

    # Negative control 1: mismatched history, same fitted models, true targets.
    d_mis = mismatched(prep.d_ev, cfg["nc_seed"])
    mis = Prepared.__new__(Prepared)
    mis.__dict__.update(prep.__dict__)
    mis.d_ev, mis.f_ev = prefix_features(d_mis)
    assert (mis.d_ev["item"].to_numpy() == prep.d_ev["item"].to_numpy()).all()
    nc1 = {}
    il_item = ll(prep, preds["item"])
    a = cfg["elo"]["a"]
    for name in ["last", "counts", "elo", "lr", "lr_help"]:
        te = mis.theta(sel["elo_K"], a, "ev") if name == "elo" else None
        p = predict_logistic(fitted[name], mis.X(name, "ev", te))
        nc1[name] = {"logloss": ll(prep, p), "gain_over_item_nats": il_item - ll(prep, p)}
    model, vocab = fitted["gru"]
    p = predict_gru(model, sequences(mis.d_ev, prep.il_ev, vocab), len(prep.d_ev), cfg["gru"]["batch_learners"])
    nc1["gru"] = {"logloss": ll(prep, p), "gain_over_item_nats": il_item - ll(prep, p)}
    report["nc1_mismatched_history"] = nc1

    # Negative control 2: permuted training labels.
    rng = np.random.default_rng(cfg["nc_seed"])
    p, _ = logistic_pred(prep, "lr_help", sel["C"]["lr_help"], y_fit=rng.permutation(prep.y_fit))
    report["nc2_permuted_labels"] = {"lr_help_logloss": ll(prep, p), "global_logloss": ll(prep, preds["global"])}
    gains = []  # post-hoc supplement (protocol amendment 2)
    for s in cfg["nc2_supplement_seeds"]:
        p, _ = logistic_pred(prep, "lr_help", sel["C"]["lr_help"],
                             y_fit=np.random.default_rng(s).permutation(prep.y_fit))
        gains.append(ll(prep, preds["global"]) - ll(prep, p))
    report["nc2_supplement_gain_over_global"] = {"seeds": cfg["nc2_supplement_seeds"], "gains": gains,
                                                 "mean": float(np.mean(gains)), "max": float(np.max(gains))}

    coef = fitted["lr_help"].named_steps["logisticregression"].coef_[0]
    report["lr_help_standardised_coefficients"] = dict(zip(
        ["item_logit", "s_succ", "g_succ", "s_fail", "g_fail", "recent5", "has_history",
         "s_last_right", "s_last_wrong", "g_last_right", "g_last_wrong", "same_item_n",
         "same_item_last_right", "same_item_last_wrong", "s_help", "g_help"], map(float, coef)))

    if with_temporal:
        cut = temporal_cut(pd.concat([fit, ev]))
        fit_t = fit[fit["order"] < cut]
        prep_t = Prepared(fit_t, ev, sel["item_k"], score_mask=lambda d: d["order"].to_numpy() >= cut)
        preds_t, _ = predictions(prep_t, sel)
        report["temporal"] = score(prep_t, preds_t, sel)
        report["temporal"]["cut_quantile"] = cfg["temporal_cut_quantile"]
    return report


def score(prep, preds, sel):
    cfg = CONFIG
    m = prep.mask
    y = prep.y_ev[m]
    users = prep.d_ev["user"].to_numpy()[m]
    n_prior = prep.f_ev["g_n"].to_numpy()[m]
    ll_item = float(row_logloss(y, preds["item"][m]).mean())
    rep = {"models": {k: summary(y, p[m], users, ll_item) for k, p in preds.items()}}
    rows = {k: row_logloss(y, p[m]) for k, p in preds.items()}
    bs = cfg["bootstrap"]

    def pair(a, b):
        return paired_bootstrap(users, rows[a], rows[b], bs["n"], bs["seed"])

    best_log = sel["best_logistic"]  # chosen on dev, never on the scored rows
    rep["best_logistic_history_model"] = best_log
    rep["paired"] = {f"item-{k}": pair("item", k) for k in HISTORY + ["gru0", "global"]}
    rep["paired"][f"{best_log}-gru"] = pair(best_log, "gru")
    rep["paired"]["gru0-gru"] = pair("gru0", "gru")
    rep["paired"]["lr-lr_help"] = pair("lr", "lr_help")
    rep["paired"]["lr_help_nofail-lr_help"] = pair("lr_help_nofail", "lr_help")
    rep["paired"]["lr_help_nosucc-lr_help"] = pair("lr_help_nosucc", "lr_help")
    rep["paired"]["last-lr_help"] = pair("last", "lr_help")

    edges = cfg["history_bins"] + [np.inf]
    rep["by_prior_attempts"] = {}
    for lo, hi in zip(edges[:-1], edges[1:]):
        b = (n_prior >= lo) & (n_prior < hi)
        if b.sum() == 0:
            continue
        label = f"{lo}-{'' if hi == np.inf else int(hi) - 1}"
        rep["by_prior_attempts"][label] = {"n": int(b.sum()), "learners": int(len(np.unique(users[b]))),
                                           **{k: float(r[b].mean()) for k, r in rows.items()}}

    s_help = prep.f_ev["s_help"].to_numpy()[m]
    s_n = prep.f_ev["s_n"].to_numpy()[m]
    groups = {"prior_help_on_skill": s_help > 0, "skill_history_no_help": (s_n > 0) & (s_help == 0)}
    rep["help_subgroups"] = {}
    for g, b in groups.items():
        rep["help_subgroups"][g] = {"n": int(b.sum()),
                                    "lr": float(rows["lr"][b].mean()), "lr_help": float(rows["lr_help"][b].mean()),
                                    "paired_lr-lr_help": paired_bootstrap(users[b], rows["lr"][b], rows["lr_help"][b],
                                                                          bs["n"], bs["seed"])}
    rep["base_rate"] = float(y.mean())
    return rep


# ---------------------------------------------------------------- freeze / final

def freeze_payload():
    files = R.hash_files(R.CODE_FILES + [R.SELECTION])
    return {"files": files, "data_sha256": CONFIG["dataset"]["sha256"]}


def check_frozen():
    fr = R.last("freeze")
    if fr is None:
        raise FinalLocked("no freeze receipt; run `freeze` after dev")
    now = R.hash_files(R.CODE_FILES + [R.SELECTION])
    changed = [p for p in now if fr["files"].get(p) != now[p]]
    if changed:
        raise FinalLocked(f"files changed since freeze: {changed}")
    if R.verify_chain():
        raise FinalLocked("receipt chain broken")
    return fr


def run_final(df):
    fr = check_frozen()
    prior = R.last("final")
    sel = json.loads((R.ROOT / R.SELECTION).read_text())
    df = with_splits(df)
    counts = df.groupby("split").agg(rows=("user", "size"), learners=("user", "nunique")).to_dict("index")
    report = evaluate(df, ["train", "dev"], "final", sel, with_temporal=True)
    report["splits"] = counts
    report["selected"] = sel
    report["environment"] = {"python": platform.python_version(), "numpy": np.__version__,
                             "pandas": pd.__version__, "sklearn": __import__("sklearn").__version__,
                             "torch": __import__("torch").__version__, "threads": 1}
    report["decisions"] = decide(report)
    body = json.dumps(report, indent=1, sort_keys=True, default=float)
    import hashlib
    digest = hashlib.sha256(json.dumps({k: v for k, v in report.items() if k != "environment"},
                                       sort_keys=True, default=float).encode()).hexdigest()
    RESULTS.joinpath("final").mkdir(parents=True, exist_ok=True)
    if prior is None:
        (RESULTS / "final" / "results.json").write_text(body)
        e = R.append("final", {"freeze": fr["entry_hash"], "results_sha256": digest,
                               "results_file_sha256": R.sha256_file(RESULTS / "final" / "results.json")})
        log("final receipt", e["entry_hash"], "results", digest)
    else:
        same = digest == prior["results_sha256"]
        (RESULTS / "final" / "reproduce-latest.json").write_text(body)
        e = R.append("reproduce", {"freeze": fr["entry_hash"], "results_sha256": digest, "matches_final": same})
        log("reproduce receipt", e["entry_hash"], "matches final:", same)


def decide(rep):
    d = CONFIG["decisions"]
    P = rep["paired"]
    best_hist = rep["selected"]["best_history"]  # chosen on dev
    bl = rep["best_logistic_history_model"]
    g = P[f"{bl}-gru"]
    slope = rep["models"]["gru"]["cal_slope"]
    nc1 = rep["nc1_mismatched_history"]
    return {
        "best_history_model": best_hist,
        "personal_history_has_value": P[f"item-{best_hist}"]["mean"] >= d["personal_value_min_nats"]
        and P[f"item-{best_hist}"]["lo"] > 0,
        "prefer_neural": g["mean"] >= d["neural_over_logistic_min_nats"] and g["lo"] > 0
        and d["calibration_slope_range"][0] <= slope <= d["calibration_slope_range"][1],
        "prior_help_adds_information": P["lr-lr_help"]["lo"] > 0,
        "prior_mistakes_add_information": P["lr_help_nofail-lr_help"]["lo"] > 0,
        "nc1_passed": all(v["gain_over_item_nats"] <= d["nc1_max_gain_over_item_nats"] for v in nc1.values()),
        "nc2_passed": rep["nc2_permuted_labels"]["lr_help_logloss"]
        >= rep["nc2_permuted_labels"]["global_logloss"] - d["nc2_tolerance_nats"],
        "nc2_supplement_passed": rep["nc2_supplement_gain_over_global"]["mean"] <= d["nc2_tolerance_nats"],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["dev", "freeze", "final", "verify"])
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--reason", default="")
    a = ap.parse_args(argv)
    if a.cmd == "verify":
        problems = R.verify_chain()
        print("chain:", problems or "ok")
        fr = R.last("freeze")
        if fr:
            now = R.hash_files(R.CODE_FILES + [R.SELECTION])
            print("files match freeze:", all(fr["files"].get(p) == h for p, h in now.items()))
        fin = R.last("final")
        if fin:
            p = RESULTS / "final" / "results.json"
            print("results.json matches final receipt:", R.sha256_file(p) == fin["results_file_sha256"])
        return
    if a.cmd == "freeze":
        if R.last("final"):
            sys.exit("final already run; start a new protocol version instead")
        if not (R.ROOT / R.SELECTION).exists():
            sys.exit("no dev selection yet")
        print(R.append("freeze", freeze_payload())["entry_hash"])
        return
    df = load()
    if a.cmd == "dev":
        run_dev(df, a.round, a.reason)
    else:
        run_final(df)


if __name__ == "__main__":
    main()
