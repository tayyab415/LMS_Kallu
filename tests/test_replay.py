"""Tests for the internal real-data replay eval (evals/replay). Synthetic fixtures only."""
from __future__ import annotations

import csv
import io
import itertools
import math
import random
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from evals.replay import fetch, metrics, protocol
from evals.replay.data import Dataset, load, quarter_index, slug, to_contract_course
from evals.replay.methods import BASELINES, build_catalog, build_state, make_oracle
from evals.replay.run import evaluate, main
from evals.replay.split import build_queries, fit, future_counts

ROOT = Path(__file__).resolve().parents[1]
HEADER = ["course_id_DI", "discipline", "userid_DI", "registered", "viewed", "explored", "grade",
          "grade_reqs", "completed_%", "course_reqs", "final_cc_cname_DI", "primary_reason",
          "learner_type", "expected_hours_week", "LoE_DI", "age_DI", "gender", "start_time_DI",
          "course_start", "course_end", "last_event_DI", "nevents", "ndays_act", "ncontent",
          "nforum_posts", "course_length"]
# course id -> (discipline, start, end)
COURSES = {
    "A": ("Education", "2014 Q3", "2014 Q4"),
    "B": ("Humanities", "2014 Q4", "2015 Q1"),
    "C": ("Education", "2015 Q1", "2015 Q2"),
    "D": ("Humanities", "2015 Q1", "2015 Q1"),
    "E": ("Computer Science", "2015 Q1", "2015 Q3"),
    "F": ("Education", "2015 Q2", "2015 Q3"),
    "G": ("Mathematics & Statistics", "2014 Q1", "2014 Q2"),
}
# (user, course, start_time_DI or "")
ROWS = [
    ("u1", "A", ""), ("u1", "C", "2015 Q1"), ("u1", "F", "2015 Q2"),
    ("u2", "B", ""), ("u2", "D", ""), ("u2", "E", "2015 Q1"),
    ("u3", "C", "2015 Q1"), ("u3", "E", "2015 Q1"),                      # no prefix
    ("u4", "A", "2015 Q1"), ("u4", "C", "2015 Q1"),                      # late join -> same quarter
    ("u5", "G", ""), ("u5", "A", ""), ("u5", "E", "2015 Q2"),            # target in Q2 only
    ("u6", "B", ""), ("u6", "G", "2015 Q1"),                             # target closed at Q1
    ("u7", "A", ""), ("u7", "A", "2015 Q1"), ("u7", "D", ""),            # duplicate row
]


def write_fixture(rows=ROWS, courses=COURSES) -> Path:
    tmp = Path(tempfile.mkdtemp()) / "fixture.csv"
    with open(tmp, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=HEADER)
        w.writeheader()
        for user, cid, st in rows:
            d, cs, ce = courses[cid]
            row = {h: "" for h in HEADER}
            row.update(course_id_DI=cid, discipline=d, userid_DI=user, registered=1, start_time_DI=st,
                       course_start=cs, course_end=ce, course_length=56, course_reqs=0, grade_reqs=1,
                       age_DI="{19-34}", gender="{}")
            w.writerow(row)
    return tmp


Q1 = quarter_index("2015 Q1")


class TestData(unittest.TestCase):
    def setUp(self):
        self.ds = load(write_fixture())

    def test_quarter_index(self):
        self.assertEqual(quarter_index("2015 Q1") - quarter_index("2014 Q4"), 1)
        for bad in ("", "2015", "2015 Q5", None):
            with self.assertRaises(ValueError):
                quarter_index(bad)

    def test_event_quarter_and_dedupe(self):
        ev = self.ds.events
        self.assertEqual(ev["u1"]["cn-A"], quarter_index("2014 Q3"))   # no start_time -> course_start
        self.assertEqual(ev["u4"]["cn-A"], Q1)                         # late join uses first interaction
        self.assertEqual(ev["u7"]["cn-A"], quarter_index("2014 Q3"))   # duplicate keeps earliest
        self.assertEqual(len(ev["u7"]), 2)

    def test_contract_course_shape(self):
        c = to_contract_course(self.ds.courses["cn-E"])
        for key in ("id", "title", "description", "skills", "lessons"):
            self.assertIn(key, c)
        self.assertEqual(c["skills"], ["computer-science"])
        les = c["lessons"][0]
        self.assertEqual(set(les) >= {"id", "title", "duration", "skill", "requires", "summary", "chapters"}, True)
        self.assertIsInstance(les["duration"], int)
        self.assertEqual(les["skill"], c["skills"][0])
        ch = les["chapters"][0]
        self.assertTrue(0 <= ch["start"] < ch["end"] <= les["duration"])
        self.assertEqual(slug("Mathematics & Statistics"), "mathematics-and-statistics")


class TestSplit(unittest.TestCase):
    def setUp(self):
        self.ds = load(write_fixture())
        self.qs, self.st = build_queries(self.ds, Q1)
        self.by_user = {q.user: q for q in self.qs}

    def test_eligibility(self):
        self.assertEqual(set(self.by_user), {"u1", "u2", "u7"})
        self.assertNotIn("u3", self.by_user)  # no prefix
        self.assertNotIn("u4", self.by_user)  # late join A is same quarter, never prefix
        self.assertNotIn("u5", self.by_user)  # no event at Q1
        self.assertNotIn("u6", self.by_user)  # only target is closed at Q1
        self.assertEqual(self.st.dropped_targets_not_open, 1)

    def test_prefix_targets_candidates(self):
        u2 = self.by_user["u2"]
        self.assertEqual(u2.prefix, ("cn-B",))
        self.assertEqual(u2.targets, frozenset({"cn-D", "cn-E"}))
        self.assertNotIn("cn-B", u2.candidates)               # enrolled excluded
        u1 = self.by_user["u1"]
        self.assertIn("cn-C", u1.targets)
        self.assertNotIn("cn-F", u1.candidates)               # F not open at Q1
        open_q1 = {c for c, v in self.ds.courses.items() if v.is_open(Q1)}
        for q in self.qs:
            self.assertTrue(set(q.candidates) <= open_q1)
            self.assertTrue(q.targets <= set(q.candidates))
            self.assertFalse(set(q.prefix) & set(q.candidates))
            for c in q.prefix:
                self.assertLess(self.ds.events[q.user][c], Q1)

    def test_prefix_is_oldest_first(self):
        ds = load(write_fixture())
        q = quarter_index("2015 Q2")
        u5 = {x.user: x for x in build_queries(ds, q)[0]}["u5"]
        self.assertEqual(u5.prefix, ("cn-G", "cn-A"))

    def test_fit_uses_only_past(self):
        f = fit(self.ds, Q1)
        self.assertEqual(f.course_count["cn-C"], 0)   # C events are all at Q1
        self.assertEqual(f.course_count["cn-E"], 0)
        self.assertEqual(f.course_count["cn-A"], 3)   # u1, u5, u7 (u4's A is at Q1)
        self.assertEqual(f.recent_course_count["cn-B"], 2)

    def test_no_future_leakage(self):
        """Changing anything at or after q must not change any non-leaky method's output."""
        base = load(write_fixture())
        extra = [("u9", "C", "2015 Q1")] * 1 + [(f"x{i}", "E", "2015 Q2") for i in range(5)] + \
                [(f"y{i}", "C", "2015 Q1") for i in range(7)] + [("u1", "E", "2015 Q3")]
        shifted = load(write_fixture(ROWS + extra))
        qa = {q.user: q for q in build_queries(base, Q1)[0]}
        qb = {q.user: q for q in build_queries(shifted, Q1)[0]}
        fa, fb = fit(base, Q1), fit(shifted, Q1)
        for user, q in qa.items():
            self.assertEqual(q.prefix, qb[user].prefix)
            for name, fn in BASELINES.items():
                self.assertEqual(fn(q, base, fa, 3), fn(qb[user], shifted, fb, 3), name)
            self.assertEqual(build_state(q, base, "interests"), build_state(qb[user], shifted, "interests"))
        # the oracle is supposed to change: it is the leaky reference
        self.assertNotEqual(future_counts(base, Q1)["cn-C"], future_counts(shifted, Q1)["cn-C"])


class TestMethods(unittest.TestCase):
    def setUp(self):
        self.ds = load(write_fixture())
        self.qs, _ = build_queries(self.ds, Q1)
        self.f = fit(self.ds, Q1)

    def test_baselines_valid(self):
        oracle = make_oracle(future_counts(self.ds, Q1))
        for q in self.qs:
            for name, fn in list(BASELINES.items()) + [("oracle", oracle)]:
                out = fn(q, self.ds, self.f, 3)
                self.assertLessEqual(len(out), 3)
                self.assertEqual(len(out), len(set(out)))
                self.assertTrue(set(out) <= set(q.candidates), name)

    def test_new_runs_first(self):
        q = {x.user: x for x in self.qs}["u1"]
        out = BASELINES["new_runs_first"](q, self.ds, self.f, 3)
        self.assertTrue(all(self.ds.courses[c].start_q == Q1 for c in out))

    def test_state_and_catalog(self):
        q = {x.user: x for x in self.qs}["u2"]
        self.assertEqual(build_state(q, self.ds, "history_only"), {"enrolled": ["cn-B"]})
        self.assertEqual(build_state(q, self.ds, "interests")["interests"], ["humanities"])
        cat = build_catalog(q, self.ds, {})
        ids = [c["id"] for c in cat]
        self.assertEqual(set(ids), set(q.candidates) | set(q.prefix))
        self.assertEqual(len(ids), len(set(ids)))
        cat[0]["skills"].append("mutated")
        self.assertNotIn("mutated", build_catalog(q, self.ds, {})[0]["skills"])


class TestMetrics(unittest.TestCase):
    def test_invalid_and_duplicate_ids_miss(self):
        s = metrics.score_ranking(["x", "t", "t"], frozenset({"t"}), {"t", "y"}, 3)
        self.assertAlmostEqual(s["ndcg@k"], 1 / math.log2(3))
        self.assertEqual(s["hit@k"], 1.0)
        self.assertEqual(metrics.score_ranking(["enrolled"], frozenset({"t"}), {"t"}, 3)["hit@k"], 0.0)

    def test_ndcg_matches_sklearn(self):
        try:
            from sklearn.metrics import ndcg_score
        except ImportError:
            self.skipTest("scikit-learn not installed")
        rng = random.Random(7)
        for _ in range(200):
            n = rng.randint(3, 12)
            cands = [f"c{i}" for i in range(n)]
            targets = frozenset(rng.sample(cands, rng.randint(1, n)))
            ranked = rng.sample(cands, 3)
            ours = metrics.score_ranking(ranked, targets, set(cands), 3)["ndcg@k"]
            # scores that put `ranked` first in order, all others below
            score = [0.0] * n
            for pos, c in enumerate(ranked):
                score[cands.index(c)] = 10.0 - pos
            rel = [1 if c in targets else 0 for c in cands]
            self.assertAlmostEqual(ours, ndcg_score([rel], [score], k=3), places=9)

    def test_random_expectation_exact(self):
        for n, t in [(1, 1), (2, 1), (5, 1), (5, 2), (6, 4), (7, 3)]:
            cands = [f"c{i}" for i in range(n)]
            targets = frozenset(cands[:t])
            perms = list(itertools.permutations(cands, min(3, n)))
            avg = {m: sum(metrics.score_ranking(list(p), targets, set(cands), 3)[m] for p in perms) / len(perms)
                   for m in ("hit@k", "recall@k", "ndcg@k")}
            exp = metrics.random_expectation(n, t, 3)
            for m in avg:
                self.assertAlmostEqual(avg[m], exp[m], places=9, msg=(n, t, m))

    def test_bootstrap_cluster(self):
        out = metrics.bootstrap({"m": [1, 0, 1, 1]}, ["a", "a", "b", "c"], 200, 1)
        self.assertAlmostEqual(out["m"]["mean"], 0.75)
        self.assertLessEqual(out["m"]["lo"], out["m"]["mean"])
        self.assertGreaterEqual(out["m"]["hi"], out["m"]["mean"])


class TestEvaluate(unittest.TestCase):
    def setUp(self):
        self.ds = load(write_fixture())

    def test_stub_product_accounting(self):
        seen_states = []

        def bad_product(catalog, state, k=3):
            seen_states.append(state)
            if state["enrolled"] == ["cn-B"]:
                raise RuntimeError("boom")
            return state["enrolled"][:1]  # returns an enrolled course: invalid

        res = evaluate(self.ds, ["2015 Q1"], product_fn=bad_product)
        p = res["info"]["product"]["history_only"]
        self.assertEqual(p["calls"], 3)
        self.assertEqual(p["exceptions"], 1)
        self.assertEqual(p["invalid_outputs"], 2)
        self.assertEqual(res["metrics"]["product[history_only]"]["hit@3"]["mean"], 0.0)
        for st in seen_states:
            self.assertLessEqual(set(st), {"enrolled", "interests"})

    def test_oracle_product_scores_one(self):
        def perfect(catalog, state, k=3):
            # cheating stub for plumbing only: reads targets via closure
            return sorted(targets_by_enrolled[tuple(state["enrolled"])])[:k]
        qs, _ = build_queries(self.ds, Q1)
        targets_by_enrolled: dict = {}
        for q in qs:  # u1 and u7 share a prefix, so take the union
            targets_by_enrolled[q.prefix] = targets_by_enrolled.get(q.prefix, frozenset()) | q.targets
        res = evaluate(self.ds, ["2015 Q1"], product_fn=perfect)
        self.assertEqual(res["metrics"]["product[history_only]"]["hit@3"]["mean"], 1.0)
        self.assertEqual(res["info"]["product"]["history_only"]["invalid_outputs"], 0)
        self.assertIn("product[history_only] - popularity", res["paired_vs_product"])

    def test_cli_holdout_guard_and_dev_run(self):
        path = write_fixture()
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--split", "holdout", "--data", str(path), "--no-product"]), 2)
        out = path.with_name("res.json")
        buf = io.StringIO()
        from contextlib import redirect_stdout
        with redirect_stdout(buf):
            self.assertEqual(main(["--split", "dev", "--data", str(path), "--no-product", "--out", str(out)]), 0)
        self.assertTrue(out.exists())
        self.assertIn("history_discipline_new_runs", buf.getvalue())


class TestIsolationAndProtocol(unittest.TestCase):
    def test_product_never_imports_evals(self):
        for folder in ("learning", "web"):
            for p in (ROOT / folder).rglob("*"):
                if p.is_file() and p.suffix in {".py", ".js", ".ts", ".tsx", ".jsx", ".html"}:
                    text = p.read_text(errors="ignore")
                    self.assertNotIn("evals.replay", text, p)
                    self.assertNotIn("evals/replay", text, p)

    def test_protocol_frozen_values(self):
        md = protocol.PROTOCOL_FILE.read_text()
        self.assertIn(protocol.PROTOCOL_VERSION.split()[0].split("#")[0].strip(), md)
        self.assertEqual(protocol.K, 3)
        self.assertEqual(protocol.DEV_QUARTERS, ("2015 Q1",))
        self.assertEqual(protocol.HOLDOUT_QUARTERS, ("2015 Q2", "2015 Q3"))
        self.assertFalse(set(protocol.DEV_QUARTERS) & set(protocol.HOLDOUT_QUARTERS))
        self.assertEqual(len(protocol.protocol_sha256()), 64)

    def test_fetch_limits_and_pins(self):
        self.assertLessEqual(fetch.MAX_TOTAL_BYTES, 100 * 1024 * 1024)
        self.assertEqual(fetch.RAW_DIR, ROOT / ".local" / "replay" / "raw")
        self.assertIn(fetch.CSV_NAME, fetch.PINNED_SHA256)
        self.assertIn("by/4.0", fetch.LICENCE)


if __name__ == "__main__":
    unittest.main()
