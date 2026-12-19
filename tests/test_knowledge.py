"""Leakage and integrity tests for evals/knowledge. Synthetic data only: no raw records needed."""
import json

import numpy as np
import pandas as pd
import pytest
import torch

from evals.knowledge import receipts as R
from evals.knowledge import run as RUN
from evals.knowledge.data import KEEP, assign_splits, clean
from evals.knowledge.features import (LOGISTIC, apply_priors, design, elo_theta, fit_priors,
                                      oof_item_logit, prefix_features)
from evals.knowledge.metrics import paired_bootstrap
from evals.knowledge.models import KTGRU


def synth(n_users=12, n=40, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    skills = ["1", "2", "3", "1_2", "none"]
    for u in range(n_users):
        orders = np.sort(rng.choice(10_000, n, replace=False)) + u * 10_000
        for o in orders:
            item = int(rng.integers(0, 15))
            c = int(rng.random() < 0.6)
            rows.append(dict(user=1000 + u, order=int(o), item=item, skill=skills[item % 5],
                             correct=c, help=int((not c) and rng.random() < 0.5)))
    df = pd.DataFrame(rows)
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)  # unsorted on purpose


def perturb_from(df, user, t, rng):
    """Flip outcome/help of `user`'s events with rank >= t (in time order)."""
    d = df.copy()
    idx = d[d.user == user].sort_values("order").index[t:]
    d.loc[idx, "correct"] = 1 - d.loc[idx, "correct"]
    d.loc[idx, "help"] = rng.integers(0, 2, len(idx))
    return d


def assert_prefix_safe(feature_fn, df, seed=1):
    """feature_fn(df) -> (sorted frame, feature array). Rows up to t must not change."""
    rng = np.random.default_rng(seed)
    d0, f0 = feature_fn(df)
    for user in df.user.unique()[:4]:
        n = (df.user == user).sum()
        for t in (0, 1, n // 2, n - 1):
            d1, f1 = feature_fn(perturb_from(df, user, t, rng))
            rows = d0.index[(d0.user == user).to_numpy()][: t + 1]
            np.testing.assert_allclose(np.asarray(f0)[rows], np.asarray(f1)[rows], equal_nan=True)


def test_prefix_features_ignore_current_and_future_rows():
    df = synth()
    assert_prefix_safe(lambda d: prefix_features(d), df)


def test_design_matrices_ignore_current_and_future_rows():
    df = synth()
    pri = fit_priors(synth(seed=5), 5, 20)

    def fn(d):
        ds, f = prefix_features(d)
        il = apply_priors(ds, pri)
        th = elo_theta(ds, il, 0.4, 0.05)
        return ds, np.hstack([design(n, f, il, th) for n in LOGISTIC])
    assert_prefix_safe(fn, df)


def test_leak_canary_is_caught():
    """A feature that includes the current row's help must fail the check."""
    df = synth()

    def leaky(d):
        ds, f = prefix_features(d)
        return ds, (f["g_help"] + ds["help"]).to_numpy()[:, None]
    with pytest.raises(AssertionError):
        assert_prefix_safe(leaky, df)


def test_one_row_per_attempt_and_multi_skill_not_duplicated():
    df = synth()
    d, f = prefix_features(df)
    assert len(d) == len(f) == len(df)
    assert not d.duplicated(["user", "order"]).any()


def test_multi_skill_counts_sum_components():
    df = pd.DataFrame(dict(user=[1, 1, 1], order=[1, 2, 3], item=[1, 2, 3], skill=["1", "2", "1_2"],
                           correct=[1, 0, 1], help=[0, 1, 0]))
    _, f = prefix_features(df)
    assert f.loc[2, "s_succ"] == 1 and f.loc[2, "s_fail"] == 1 and f.loc[2, "s_help"] == 1
    assert f.loc[2, "s_last"] == 0  # most recent shared-skill event was the wrong one


def test_gru_is_causal():
    torch.manual_seed(0)
    m = KTGRU(10, 4, 8, 8, history=True).eval()
    sk = torch.randint(2, 10, (1, 12))
    oc = torch.randint(0, 3, (1, 12))
    il = torch.randn(1, 12)
    base = m(sk, oc, il)
    for t in (0, 5, 11):
        oc2, sk2, il2 = oc.clone(), sk.clone(), il.clone()
        oc2[0, t:] = (oc2[0, t:] + 1) % 3          # outcome at t is the label: must not matter
        sk2[0, t + 1:] = 2 + (sk2[0, t + 1:] - 1) % 8  # future items must not matter
        il2[0, t + 1:] += 3.0
        out = m(sk2, oc2, il2)
        torch.testing.assert_close(base[0, : t + 1], out[0, : t + 1])


def test_gru_without_history_ignores_outcomes():
    m = KTGRU(10, 4, 8, 8, history=False).eval()
    sk = torch.randint(2, 10, (1, 6))
    il = torch.randn(1, 6)
    a = m(sk, torch.zeros(1, 6, dtype=torch.long), il)
    b = m(sk, torch.ones(1, 6, dtype=torch.long), il)
    torch.testing.assert_close(a, b)


def test_splits_disjoint_deterministic_and_balanced():
    users = np.arange(20_000)
    s1, s2 = assign_splits(users), assign_splits(users)
    assert (s1 == s2).all()
    frac = {k: (s1 == k).mean() for k in ("train", "dev", "final")}
    assert abs(frac["train"] - 0.6) < 0.02 and abs(frac["dev"] - 0.2) < 0.02


def test_oof_item_prior_never_sees_own_learner():
    df = prefix_features(synth(n_users=30))[0]
    il0 = oof_item_logit(df, 5, 20, 5)
    u = df.user.iloc[0]
    d2 = df.copy()
    d2.loc[d2.user == u, "correct"] = 1 - d2.loc[d2.user == u, "correct"]
    il1 = oof_item_logit(d2, 5, 20, 5)
    rows = (df.user == u).to_numpy()
    np.testing.assert_allclose(il0[rows], il1[rows])


def test_eval_priors_ignore_eval_labels():
    fit, ev = synth(seed=2), synth(seed=3)
    pri = fit_priors(fit, 5, 20)
    a = apply_priors(ev, pri)
    b = apply_priors(ev.assign(correct=1 - ev.correct), pri)
    np.testing.assert_allclose(a, b)


def test_clean_keeps_only_allowed_columns_and_rules():
    raw = pd.DataFrame(dict(user_id=[1, 1, 1, 1], order_id=[4, 3, 2, 1], problem_id=[1, 2, 3, 4],
                            skill_id=["7", None, "7_8", "9"], original=[1, 1, 0, 1],
                            attempt_count=[1, 2, 1, 0], correct=[1, 0, 1, 0], hint_count=[0, 2, 0, 0],
                            first_action=[0, 1, 0, 0], teacher_id=[5] * 4, school_id=[6] * 4,
                            ms_first_response=[100] * 4))
    d = clean(raw)
    assert list(d.columns) == KEEP
    assert d["order"].tolist() == [3, 4]          # scaffolding and no-answer rows dropped, time order
    assert d["skill"].tolist() == ["none", "7"]
    assert d["help"].tolist() == [1, 0]


def test_mismatched_control_keeps_items_and_replaces_history():
    d = prefix_features(synth())[0]
    m = RUN.mismatched(d, 11)
    assert (m["item"] == d["item"]).all() and (m["user"] == d["user"]).all()
    for u, g in d.groupby("user"):
        assert not np.array_equal(g["correct"].to_numpy(), m.loc[g.index, "correct"].to_numpy())


def test_bootstrap_sign_and_interval():
    rng = np.random.default_rng(0)
    users = np.repeat(np.arange(200), 10)
    a = rng.random(2000) + 0.1
    r = paired_bootstrap(users, a, a - 0.05, n=500)
    assert r["lo"] > 0 and abs(r["mean"] - 0.05) < 1e-9
    r0 = paired_bootstrap(users, a, a, n=200)
    assert r0["mean"] == 0 and r0["lo"] <= 0 <= r0["hi"]


def test_receipt_chain_detects_tamper(tmp_path):
    p = tmp_path / "r.jsonl"
    R.append("a", {"x": 1}, path=p, now="t")
    R.append("b", {"x": 2}, path=p, now="t")
    assert R.verify_chain(p) == []
    lines = p.read_text().splitlines()
    e = json.loads(lines[0])
    e["x"] = 9
    p.write_text(R.canonical(e) + "\n" + lines[1] + "\n")
    assert R.verify_chain(p)


def test_final_is_locked_without_matching_freeze(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "RECEIPTS", tmp_path / "r.jsonl")
    with pytest.raises(RUN.FinalLocked):
        RUN.check_frozen()
    R.append("freeze", {"files": {"evals/knowledge/run.py": "0" * 64}})
    with pytest.raises(RUN.FinalLocked, match="changed since freeze"):
        RUN.check_frozen()
