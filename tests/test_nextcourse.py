"""Developer-only OULAD replay harness (evals/nextcourse): leakage, sealing,
metrics and the candidate contract. Synthetic data, plus one check against the
local dev cache when it exists."""
import copy
import hashlib
import itertools
import json
import math
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from evals.nextcourse import data as D
from evals.nextcourse import methods as M
from evals.nextcourse import run as R
from evals.nextcourse.candidates import peer_next
from evals.nextcourse.metrics import Bootstrap, random_expectation, score_ranking
from learning.recommend import recommend as product

ROOT = Path(__file__).resolve().parents[1]
TYPES = ["resource", "oucontent", "quiz", "forumng", "url"]


def synthetic(seed=0, n_students=40, n_items=30, days=60, extra_after=None):
    """A one-run split in the cache format. extra_after(day) -> bool adds noise after a cutoff."""
    rng = np.random.default_rng(seed)
    rows = set()
    for s in range(n_students):
        for _ in range(25):
            d = int(rng.integers(-5, days))
            rows.add((0, 1000 + s, 500 + int(rng.integers(0, n_items)), d))
    if extra_after is not None:
        for s in range(n_students):
            for i in range(n_items):
                d = int(rng.integers(-5, days))
                if extra_after(d):
                    rows.add((0, 1000 + s, 500 + i, d))
    ev = np.array(sorted(rows), dtype=np.int32)
    wf = np.array([-1 if i % 3 else i // 5 for i in range(n_items)], np.int16)
    return {
        "split": "dev",
        "pres": {0: {"pid": 0, "module": "ZZZ", "presentation": "2013B", "length": days, "split": "dev"}},
        "ev_pid": ev[:, 0], "ev_student": ev[:, 1], "ev_site": ev[:, 2], "ev_day": ev[:, 3].astype(np.int16),
        "ev_clicks": np.ones(len(ev), np.int32),
        "item_pid": np.zeros(n_items, np.int32), "item_site": np.arange(500, 500 + n_items, dtype=np.int32),
        "item_type": np.array([TYPES[i % len(TYPES)] for i in range(n_items)]),
        "item_week_from": wf, "item_week_to": wf,
        "reg_pid": np.zeros(n_students, np.int32), "reg_student": np.arange(1000, 1000 + n_students, dtype=np.int32),
        "reg_from": np.full(n_students, -30, np.int32), "reg_to": np.full(n_students, 10**6, np.int32),
    }


def inputs(groups):
    """Everything a ranker or a non-leaky control may see, keyed by (run, cutoff)."""
    out = {}
    for g in groups:
        out[(g.run, g.cutoff)] = {
            "catalog": json.dumps(g.catalog, sort_keys=True),
            "learners": g.learners, "recent": g.recent, "cos": g.cos.round(6).tolist(),
            "states": {c.student: json.dumps(c.state, sort_keys=True) for c in g.cases},
            "candidates": {c.student: sorted(c.candidates) for c in g.cases},
        }
    return out


class Leakage(unittest.TestCase):
    CUTS = (14, 28, 42)

    def test_future_events_do_not_change_inputs(self):
        cut = 28
        base = synthetic()
        noisy = synthetic(extra_after=lambda d: d >= cut)
        a = inputs(g for g in D.iter_groups(base, cutoffs=(cut,), per_group=1000))
        b_groups = list(D.iter_groups(noisy, cutoffs=(cut,), per_group=1000))
        b = inputs(b_groups)
        key = ("ZZZ-2013B", cut)
        self.assertIn(key, a)
        for field in ("catalog", "learners", "recent", "cos"):
            self.assertEqual(a[key][field], b[key][field], field)
        # Learners present in both: identical state and candidates
        common = set(a[key]["states"]) & set(b[key]["states"])
        self.assertTrue(common)
        for s in common:
            self.assertEqual(a[key]["states"][s], b[key]["states"][s])
            self.assertEqual(a[key]["candidates"][s], b[key]["candidates"][s])
        # The extra post-cutoff events do change targets, so the test can detect leakage
        self.assertNotEqual(
            {c.student: c.targets for c in next(iter(D.iter_groups(base, cutoffs=(cut,), per_group=1000))).cases},
            {c.student: c.targets for c in b_groups[0].cases})

    def test_history_before_cutoff_and_targets_in_window(self):
        d = synthetic(seed=3)
        groups = list(D.iter_groups(d, cutoffs=self.CUTS, per_group=1000))
        self.assertTrue(groups)
        for g in groups:
            for c in g.cases:
                self.assertTrue(all(day < g.cutoff for _, day in c.history))
                self.assertTrue(all(a["day"] < g.cutoff for a in c.state["activity"]))
                self.assertFalse(c.targets & set(c.enrolled))
                self.assertTrue(c.targets <= c.candidates)
                self.assertFalse(c.candidates & set(c.enrolled))
                for iid in c.candidates:
                    w = g.planned[iid]
                    self.assertTrue(w is None or w <= g.week)
                # targets really are first opens inside [c, c+7)
                m = (d["ev_student"] == c.student)
                for iid in c.targets:
                    days = d["ev_day"][m & (d["ev_site"] == int(iid[1:]))]
                    self.assertGreaterEqual(int(days.min()), g.cutoff)
                    self.assertLess(int(days.min()), g.cutoff + D.WINDOW)

    def test_sampling_is_deterministic_and_capped(self):
        d = synthetic(seed=5)
        a = [(g.cutoff, [c.student for c in g.cases]) for g in D.iter_groups(d, cutoffs=self.CUTS, per_group=7)]
        b = [(g.cutoff, [c.student for c in g.cases]) for g in D.iter_groups(d, cutoffs=self.CUTS, per_group=7)]
        self.assertEqual(a, b)
        self.assertTrue(all(len(s) <= 7 for _, s in a))

    def test_withdrawn_learners_excluded(self):
        d = synthetic(seed=7)
        d["reg_to"][:] = 10  # everyone withdrew on day 10
        self.assertEqual(list(D.iter_groups(d, cutoffs=(14,), per_group=1000)), [])

    def test_controls_other_than_oracle_ignore_window(self):
        d = synthetic(seed=9)
        g = next(iter(D.iter_groups(d, cutoffs=(28,), per_group=1000)))
        before = {n: [f(g, c) for c in g.cases] for n, f in M.CONTROLS.items()}
        g.window_counts = {i: 10**6 - k for k, i in enumerate(g.items)}
        after = {n: [f(g, c) for c in g.cases] for n, f in M.CONTROLS.items()}
        self.assertEqual(before, after)

    def test_state_has_no_future_or_identity_fields(self):
        d = synthetic(seed=11)
        g = next(iter(D.iter_groups(d, cutoffs=(28,), per_group=1000)))
        blob = json.dumps([c.state for c in g.cases]) + json.dumps(g.catalog)
        self.assertNotIn("window", blob)
        for c in g.cases:
            self.assertNotIn(str(c.student), json.dumps(c.state))


class Sealing(unittest.TestCase):
    def test_final_split_requires_confirmation(self):
        with self.assertRaises(D.HoldoutSealed):
            D.load_split("final")
        with self.assertRaises(SystemExit):
            R.main(["--split", "final", "--quiet"])

    def test_confirm_flag_rejected_on_dev(self):
        with self.assertRaises(SystemExit):
            R.main(["--split", "dev", "--confirm-holdout", "--quiet"])

    def test_tuning_is_dev_only(self):
        with self.assertRaises(SystemExit):
            R.main(["--split", "final", "--tune", "--quiet"])

    def test_final_refuses_without_or_with_stale_freeze(self, tmp=None):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            missing = Path(t) / "FREEZE.json"
            with mock.patch.object(R, "FREEZE", missing):
                with self.assertRaises(SystemExit):
                    R.check_freeze()
            stale = Path(t) / "stale.json"
            stale.write_text(json.dumps({"files": {"run.py": "0" * 64}, "final_cache_sha256": "x"}))
            with mock.patch.object(R, "FREEZE", stale):
                with self.assertRaises(SystemExit):
                    R.check_freeze()

    def test_product_does_not_import_harness(self):
        for p in (ROOT / "learning").glob("*.py"):
            self.assertNotIn("evals", p.read_text(), p.name)


class Metrics(unittest.TestCase):
    def test_score_ranking(self):
        c = {"a", "b", "c", "d"}
        self.assertEqual(score_ranking(["a", "b", "c"], {"a"}, c)["ndcg@3"], 1.0)
        r = score_ranking(["x", "a", "a"], {"a", "b"}, c)
        self.assertEqual(r["invalid"], 2)
        self.assertAlmostEqual(r["ndcg@3"], (1 / math.log2(3)) / (1 + 1 / math.log2(3)))
        self.assertEqual(score_ranking("abc", {"a"}, c)["ndcg@3"], 0.0)

    def test_random_expectation_matches_enumeration(self):
        for n, t in [(5, 1), (6, 2), (7, 4), (3, 3), (2, 1)]:
            cands = [str(i) for i in range(n)]
            tg = set(cands[:t])
            perms = list(itertools.permutations(cands, min(3, n)))
            mean = {m: np.mean([score_ranking(list(p), tg, set(cands))[m] for p in perms])
                    for m in ("ndcg@3", "hit@3", "recall@3")}
            exp = random_expectation(n, t)
            for m, v in mean.items():
                self.assertAlmostEqual(exp[m], v, places=9, msg=(n, t, m))

    def test_bootstrap_paired_and_grouped(self):
        students = [1, 1, 2, 3, 3, 3]
        b = Bootstrap(students, resamples=200, seed=1)
        x = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
        z = b.paired(x, x)
        self.assertEqual((z["mean"], z["lo"], z["hi"]), (0.0, 0.0, 0.0))
        s = b.summary(x)
        self.assertLessEqual(s["lo"], s["mean"])
        self.assertGreaterEqual(s["hi"], s["mean"])
        self.assertEqual(len(b.keys), 3)


class Contract(unittest.TestCase):
    def setUp(self):
        d = synthetic(seed=13)
        self.g = next(iter(D.iter_groups(d, cutoffs=(28,), per_group=1000)))

    def test_peer_next_returns_valid_deterministic_ids(self):
        for c in self.g.cases:
            cat, st = copy.deepcopy(self.g.catalog), copy.deepcopy(c.state)
            out = peer_next.recommend(cat, st, 3)
            self.assertLessEqual(len(out), 3)
            self.assertEqual(len(set(out)), len(out))
            self.assertTrue(set(out) <= c.candidates)
            self.assertEqual(out, peer_next.recommend(copy.deepcopy(self.g.catalog), copy.deepcopy(c.state), 3))
            self.assertEqual(cat, self.g.catalog)  # inputs not mutated
            self.assertEqual(st, c.state)

    def test_product_runs_on_contract(self):
        for c in self.g.cases:
            out = product(copy.deepcopy(self.g.catalog), copy.deepcopy(c.state), 3)
            self.assertTrue(set(out) <= c.candidates)

    def test_peer_next_delegates_to_product_on_local_catalogue(self):
        cat = json.loads((ROOT / "content" / "catalog.json").read_text())
        states = [{}, {"enrolled": ["sky"], "interests": ["astronomy"]},
                  {"enrolled": [cat[0]["id"]], "activity": [{"lesson": cat[0]["lessons"][0]["id"], "type": "watch"}]}]
        for st in states:
            self.assertEqual(peer_next.recommend(copy.deepcopy(cat), copy.deepcopy(st), 3),
                             product(copy.deepcopy(cat), copy.deepcopy(st), 3))

    def test_harness_call_isolates_and_counts_errors(self):
        def bad(catalog, state, k=3):
            catalog.clear()
            raise ValueError("boom")
        cat_json = json.dumps(self.g.catalog)
        out, err = R._call(bad, cat_json, self.g.cases[0].state)
        self.assertEqual(out, [])
        self.assertIn("ValueError", err)
        self.assertEqual(json.loads(cat_json), self.g.catalog)


@unittest.skipUnless((D.CACHE / "dev.npz").exists(), "local dev cache not built")
class RealDevCache(unittest.TestCase):
    def test_one_run_inputs_identical_without_future_events(self):
        data = D.load_split("dev")
        pid = min(data["pres"])
        run = f"{data['pres'][pid]['module']}-{data['pres'][pid]['presentation']}"
        cut = 56
        full = list(D.iter_groups(data, cutoffs=(cut,), per_group=20, runs=[run]))
        keep = ~((data["ev_pid"] == pid) & (data["ev_day"] >= cut))
        trimmed = {k: (v[keep] if k.startswith("ev_") else v) for k, v in data.items()}
        # Trimming the future removes all targets, so compare signals and catalogue only.
        g_full = full[0]
        cat_full = json.dumps(g_full.catalog, sort_keys=True)
        # Rebuild the group from trimmed events, with no target data at all
        mt = trimmed["ev_pid"] == pid
        st, si, dy = trimmed["ev_student"][mt], trimmed["ev_site"][mt], trimmed["ev_day"][mt].astype(np.int32)
        col = np.array([g_full.index.get(D.item_id(s), -1) for s in si])
        ok = col >= 0
        g2 = D._group(run, g_full.module, cut, g_full.items, g_full.index, g_full.item_type, g_full.planned,
                      st[ok], col[ok], dy[ok], np.zeros(0, np.int32), np.zeros(0, np.int64),
                      np.zeros(0, np.int32), {}, 20)
        self.assertEqual(g2.learners, g_full.learners)
        self.assertEqual(g2.recent, g_full.recent)
        self.assertTrue(np.allclose(g2.cos, g_full.cos))
        g2.catalog = D.build_catalog(g2)
        self.assertEqual(json.dumps(g2.catalog, sort_keys=True), cat_full)
        self.assertEqual(hashlib.sha256(cat_full.encode()).hexdigest(),
                         hashlib.sha256(json.dumps(g2.catalog, sort_keys=True).encode()).hexdigest())


if __name__ == "__main__":
    unittest.main()
