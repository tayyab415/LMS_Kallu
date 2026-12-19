"""Tests for the private recommendation evaluator (evals/recs).

They never build the holdout split and never import learning.*.
"""
import contextlib
import io
import json
import math
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evals.recs import cli, metrics as M, rules as R, splits  # noqa: E402
from evals.recs.population import COHORTS, population_fingerprint  # noqa: E402
from evals.recs.runner import evaluate, load_candidate, observed_counts, summarize  # noqa: E402
from evals.recs.baselines import baseline_systems, ceiling_system  # noqa: E402
from evals.recs.smoke import EXPECTED, smoke_systems  # noqa: E402
from evals.recs.cli import smoke_verdict  # noqa: E402

CONTRACT_STATE_KEYS = {"enrolled", "interests", "attempts", "activity", "progress"}


def quiet(fn, *a, **kw):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*a, **kw)


class SimTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec, cls.world, cls.learners, _ = splits.load_split("test")

    def test_deterministic_and_seed_sensitive(self):
        _, w2, l2, _ = splits.load_split("test")
        self.assertEqual(self.world.fingerprint(), w2.fingerprint())
        self.assertEqual(population_fingerprint(self.learners), population_fingerprint(l2))
        _, w3, _, _ = splits.load_split("dev", n_per_cohort=1)
        self.assertNotEqual(self.world.fingerprint(), w3.fingerprint())

    def test_catalog_matches_contract(self):
        ids = []
        for c in self.world.catalog:
            for key in ("id", "title", "description", "skills", "lessons"):
                self.assertIn(key, c)
            ids.append(c["id"])
            self.assertEqual(c["skills"], list(dict.fromkeys(l["skill"] for l in c["lessons"])))
            for l in c["lessons"]:
                ids.append(l["id"])
                self.assertIsInstance(l["duration"], int)
                self.assertIsInstance(l["skill"], str)
                self.assertEqual(l["chapters"][0]["start"], 0)
                self.assertEqual(l["chapters"][-1]["end"], l["duration"])
                for a, b in zip(l["chapters"], l["chapters"][1:]):
                    self.assertEqual(a["end"], b["start"])
        self.assertEqual(len(ids), len(set(ids)), "course and lesson IDs must be globally unique")

    def test_varied_world(self):
        durs = [l["duration"] for c in self.world.catalog for l in c["lessons"]]
        self.assertGreater(max(durs) / min(durs), 4)
        self.assertGreater(len({len(c["lessons"]) for c in self.world.catalog}), 2)
        external = [l for c in self.world.catalog for l in c["lessons"] if set(l["requires"]) - set(c["skills"])]
        self.assertTrue(external, "some lessons must need skills from other courses")
        novice = R.Evidence([], {})
        self.assertTrue(any(R.reachable(c, novice) for c in self.world.catalog))

    def test_no_leak_of_future_or_hidden_truth(self):
        for L in self.learners:
            st = L["state"]
            self.assertLessEqual(set(st), CONTRACT_STATE_KEYS)
            enrolled = set(st.get("enrolled") or [])
            self.assertFalse(enrolled & set(L["future"]))
            own = {l["id"] for c in enrolled for l in self.world.course_index[c]["lessons"]}
            for a in st.get("activity") or []:
                self.assertIn(a["lesson"], own)
            self.assertLessEqual(set(st.get("progress") or {}), own)
            self.assertEqual(sorted(L["gains"].values(), reverse=True), [3, 2, 1])

    def test_cohorts_have_their_shape(self):
        by = {c: [l for l in self.learners if l["cohort"] == c] for c in COHORTS}
        self.assertTrue(all(by.values()))
        self.assertTrue(all(not (l["state"].get("enrolled")) for l in by["cold"]))
        self.assertTrue(any(l["state"] == {} for l in by["cold"]))
        self.assertTrue(all(ctx["budget"] is not None and ctx["budget"] <= 1200
                            for l in by["short_time"] for ctx in l["contexts"]))
        lesson = lambda lid: self.world.lesson_index[lid][1]
        skims = [lid for l in by["seeker"] for lid, p in (l["state"].get("progress") or {}).items()
                 if p["position"] >= 0.9 * lesson(lid)["duration"] and p["seconds"] < 0.9 * lesson(lid)["duration"]]
        self.assertTrue(skims, "seekers must reach the end without watching")
        gaps = 0
        for l in by["contradictory"]:
            ev = R.Evidence([x for c in self.world.catalog for x in c["lessons"]], l["state"])
            gaps += sum(1 for lid in ev.watched if ev.gap(lesson(lid)["skill"]))
        self.assertGreater(gaps, 0, "contradictory learners need watched-then-failed lessons")
        diag = [a for l in by["diagnostic"] for a in l["state"].get("attempts") or [] if a["kind"] == "diagnostic"]
        self.assertTrue(any(a["correct"] for a in diag) and any(not a["correct"] for a in diag))

    def test_holdout_locked(self):
        with self.assertRaises(splits.HoldoutLocked):
            splits.load_split("holdout")
        with self.assertRaises(splits.HoldoutLocked):
            splits.load_split("holdout", holdout_key=object())


class MetricTests(unittest.TestCase):
    def test_ndcg_by_hand(self):
        gains = {"b": 3, "d": 2, "a": 1}
        dcg = 1 / math.log2(2) + 3 / math.log2(3)
        idcg = 3 + 2 / math.log2(3) + 1 / math.log2(4)
        self.assertAlmostEqual(M.ndcg_at_k(["a", "b", "c"], gains, 3), dcg / idcg)
        self.assertAlmostEqual(M.ndcg_at_k(["b", "d", "a"], gains, 3), 1.0)
        self.assertEqual(M.ndcg_at_k([], gains, 3), 0.0)
        # duplicates count once; extra items past k are ignored
        self.assertAlmostEqual(M.ndcg_at_k(["b", "b", "d", "a"], gains, 3), 1.0)

    def test_recall_hit_mrr(self):
        fut = ["x", "y", "z"]
        self.assertAlmostEqual(M.recall_at_k(["y", "q", "z"], fut), 2 / 3)
        self.assertEqual(M.hit_at_k(["q", "r", "s"], fut), 0.0)
        self.assertEqual(M.mrr_at_k(["q", "x", "s"], "x"), 0.5)

    def test_sklearn_agrees(self):
        try:
            import sklearn  # noqa: F401
        except ImportError:
            self.skipTest("sklearn not installed")
        import random
        rng = random.Random(3)
        universe = [f"c{i}" for i in range(12)]
        for _ in range(200):
            gains = dict(zip(rng.sample(universe, 3), (3, 2, 1)))
            ranked = rng.sample(universe, 3)
            self.assertAlmostEqual(M.ndcg_at_k(ranked, gains), M.sklearn_ndcg(ranked, gains, universe), places=12)

    def test_sign_test_and_bootstrap(self):
        w, l, p = M.sign_test([1] * 9 + [-1] + [0] * 5)
        self.assertEqual((w, l), (9, 1))
        self.assertAlmostEqual(p, 2 * 11 / 1024)
        b = M.Bootstrap(50, B=500, seed=1)
        vals = [i % 2 for i in range(50)]
        mean, lo, hi = b.ci(vals)
        self.assertAlmostEqual(mean, 0.5)
        self.assertLess(lo, 0.5)
        self.assertGreater(hi, 0.5)
        self.assertEqual(b.ci(vals), M.Bootstrap(50, B=500, seed=1).ci(vals))


class RuleTests(unittest.TestCase):
    course = {"id": "c1", "title": "T", "skills": ["a", "b", "c"], "lessons": [
        {"id": "A", "skill": "a", "requires": [], "duration": 100},
        {"id": "B", "skill": "b", "requires": ["a"], "duration": 200},
        {"id": "C", "skill": "c", "requires": ["x"], "duration": 300},
    ]}

    def check(self, plan, state=None, budget=None):
        f, w, _ = R.check_plan(self.course, state or {}, budget, plan, self.course["lessons"])
        return {c for c, _ in f}, {c for c, _ in w}

    def test_prerequisites(self):
        self.assertIn("plan_prereq_unmet", self.check(["B"])[0])
        self.assertEqual(self.check(["A", "B"])[0], set())
        self.assertIn("plan_prereq_unmet", self.check(["B", "A"])[0], "provider must come first")
        self.assertIn("plan_prereq_unmet", self.check(["C"])[0], "unknown skill blocks")
        practice = {"attempts": [{"skill": "x", "correct": True, "kind": "practice", "lesson": "Z"}]}
        self.assertEqual(self.check(["C"], practice)[0], set())

    def test_watched_and_gaps(self):
        watched = {"progress": {"A": {"seconds": 95, "position": 100}}}
        self.assertIn("plan_rewatch", self.check(["A"], watched)[0])
        self.assertEqual(self.check(["B"], watched)[0], set())
        failed = {**watched, "attempts": [{"skill": "a", "correct": True, "kind": "practice", "lesson": "A"},
                                          {"skill": "a", "correct": False, "kind": "independent", "lesson": "A"}]}
        self.assertIn("plan_prereq_unmet", self.check(["B"], failed)[0], "latest incorrect overrides watched")
        self.assertEqual(self.check(["A", "B"], failed)[0], set(), "revisiting a gap is allowed")
        self.assertIn("plan_missed_revisit", self.check(["B"], {**failed, "progress": {}})[1] |
                      self.check([], failed)[1])
        seek_only = {"progress": {"A": {"seconds": 10, "position": 100}}}
        self.assertIn("plan_prereq_unmet", self.check(["B"], seek_only)[0], "seeking is not watching")

    def test_budget_and_ids(self):
        self.assertIn("plan_over_budget", self.check(["A", "B"], budget=250)[0])
        self.assertEqual(self.check(["A"], budget=100)[0], set())
        self.assertIn("plan_unknown_lesson", self.check(["Q"])[0])
        self.assertIn("plan_duplicate", self.check(["A", "A"])[0])
        self.assertIn("plan_type", self.check(("A",))[0])

    def test_quality_ignores_broken_lessons(self):
        _, _, valid = R.check_plan(self.course, {}, 150, ["A", "B", "C"], self.course["lessons"])
        self.assertEqual(valid, ["A"])

    def test_seek_perturb(self):
        st = {"progress": {"A": {"seconds": 20, "position": 20}}}
        p = R.seek_perturb(self.course, st)
        self.assertEqual(p["progress"]["A"]["seconds"], 20)
        self.assertEqual(p["progress"]["A"]["position"], 99.0)
        self.assertEqual(st["progress"]["A"]["position"], 20, "input untouched")

    def test_rec_checks(self):
        ids = {"c1", "c2", "c3", "c4"}
        codes = lambda r, e=(): {c for c, _ in R.check_rec(r, ids, set(e), 3)[0]}
        self.assertEqual(codes(["c1", "c2", "c3"]), set())
        self.assertIn("rec_enrolled", codes(["c1"], ["c1"]))
        self.assertIn("rec_duplicate", codes(["c1", "c1"]))
        self.assertIn("rec_unknown_id", codes(["zz"]))
        self.assertIn("rec_too_many", codes(["c1", "c2", "c3", "c4"]))
        self.assertIn("rec_type", codes(("c1",)))
        self.assertIn("rec_short", {c for c, _ in R.check_rec(["c1"], ids, set(), 3)[1]})

    def test_reason_checks(self):
        ids = ["c-abc123", "s-xyz789"]
        codes = lambda t: {c for c, _ in R.check_reason(t, ids)[0]}
        self.assertEqual(codes("Builds on the filing lessons you finished last week."), set())
        self.assertIn("reason_numeric", codes("Match score 0.87"))
        self.assertIn("reason_numeric", codes("A 92% fit for you"))
        self.assertIn("reason_technical", codes("Close to your interests by embedding distance"))
        self.assertIn("reason_technical", codes("Teaches s-xyz789 next"))
        self.assertIn("reason_age", codes("Great for young learners"))
        self.assertIn("reason_empty", codes("   "))
        self.assertIn("reason_type", codes(None))
        self.assertIn("reason_too_long", codes("word " * 60))


class SmokeTests(unittest.TestCase):
    """The evaluator must catch each deliberately broken candidate."""

    @classmethod
    def setUpClass(cls):
        _, cls.world, cls.learners, _ = splits.load_split("test", n_per_cohort=5)
        counts = observed_counts(cls.learners)
        cls.smokes = smoke_systems(counts)
        cls.systems = baseline_systems(counts) + [ceiling_system(cls.world)] + list(cls.smokes.values())
        cls.res = evaluate(cls.systems, cls.world, cls.learners)
        cls.summary = summarize(cls.systems, cls.world, cls.learners, cls.res, B=300)

    def test_every_broken_candidate_caught(self):
        verdict = smoke_verdict(self.res)
        missed = {k: v for k, v in verdict.items() if not v["ok"]}
        self.assertEqual(missed, {})
        self.assertEqual(set(verdict), {f"smoke:{k}" for k in EXPECTED})

    def test_baselines_and_ceiling_clean(self):
        for name in ("order", "popularity", "interest", "recency", "hybrid", "order_fill",
                     "order_fill_verified", "ceiling"):
            self.assertFalse([f for f in self.res["failures"] if f["system"] == name], name)

    def test_metric_has_signal(self):
        s = self.summary["systems"]
        self.assertGreater(s["ceiling"]["ndcg"]["mean"], s["hybrid"]["ndcg"]["mean"])
        self.assertGreater(s["hybrid"]["ndcg"]["mean"], s["order"]["ndcg"]["mean"])
        self.assertGreater(s["smoke:reference"]["ndcg"]["mean"], s["smoke:enrolled"]["ndcg"]["mean"])

    def test_broken_plans_earn_no_quality(self):
        rows = [r for r in self.res["plan"] if r["system"] == "smoke:over_budget" and r["budget"] is not None]
        self.assertTrue(rows)
        self.assertTrue(all(r["plan_seconds"] <= r["budget"] for r in rows))
        crash = self.summary["plan"]["smoke:crash"]["needed_coverage"]["mean"]
        self.assertEqual(crash, 0.0)

    def test_crosscheck_ran(self):
        xc = self.summary["crosscheck"]
        if xc["tool"] == "unavailable":
            self.skipTest("sklearn not installed")
        self.assertGreater(xc["rows"], 50)
        self.assertLess(xc["max_abs_diff"], 1e-9)

    def test_paired_comparison_present(self):
        p = self.summary["paired"]["smoke:enrolled"]["hybrid"]
        self.assertLess(p["mean"], 0)
        self.assertLess(p["hi"], 0)


class CliGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return quiet(cli.main, list(args) + ["--runs-root", self.root])

    def test_holdout_refused_without_confirmation(self):
        with mock.patch.object(splits, "load_split", side_effect=AssertionError("built holdout")) as m:
            self.assertEqual(self.run_cli("run", "--split", "holdout"), 2)
            self.assertEqual(self.run_cli("run", "--split", "holdout", "--confirm-holdout", "--force"), 2)
            self.assertEqual(self.run_cli("run", "--split", "holdout", "--confirm-holdout",
                                          "--n-per-cohort", "2"), 2)
            self.assertEqual(self.run_cli("smoke", "--split", "holdout"), 2)
            self.assertEqual(self.run_cli("describe", "--split", "holdout"), 2)
            m.assert_not_called()
        os.makedirs(os.path.join(self.root, "holdout", "final"))
        with mock.patch.object(splits, "load_split", side_effect=AssertionError("built holdout")):
            self.assertEqual(self.run_cli("run", "--split", "holdout", "--confirm-holdout", "--name", "final"), 2)
        self.assertEqual(self.run_cli("run", "--split", "test", "--confirm-holdout"), 2)

    def test_dev_overwrite_guard_and_outputs(self):
        args = ("run", "--split", "test", "--n-per-cohort", "2", "--candidate", "smoke:reference", "--name", "t")
        self.assertEqual(self.run_cli(*args), 0)
        out = pathlib.Path(self.root, "test", "t")
        for f in ("manifest.json", "summary.json", "report.md", "examples.md", "rec_rows.jsonl",
                  "plan_rows.jsonl", "reason_rows.jsonl", "failures.jsonl"):
            self.assertTrue((out / f).exists(), f)
        self.assertEqual(self.run_cli(*args), 2)
        self.assertEqual(self.run_cli(*args, "--force"), 0)
        man = json.loads((out / "manifest.json").read_text())
        self.assertEqual(man["split"], "test")
        self.assertIn("world_fingerprint", man)

    def test_fail_on_guardrail_and_file_candidate(self):
        cand = pathlib.Path(self.root, "cand.py")
        cand.write_text(
            "def recommend(catalog, state, k=3):\n"
            "    e = set(state.get('enrolled') or [])\n"
            "    return [c['id'] for c in catalog if c['id'] not in e][:k]\n"
            "def plan(course, state, budget=None):\n"
            "    return [l['id'] for l in course['lessons']]\n"
            "def reason(course, state):\n"
            "    return 'A clear next step after what you have studied.'\n")
        code = self.run_cli("run", "--split", "test", "--n-per-cohort", "2", "--candidate", str(cand),
                            "--name", "f", "--fail-on-guardrail")
        self.assertEqual(code, 1, "plan ignores budget and prerequisites, so it must fail")
        man = json.loads(pathlib.Path(self.root, "test", "f", "manifest.json").read_text())
        self.assertTrue(any(s.get("sha256") for s in man["systems"]))

    def test_plan_catalog_flag(self):
        cand = pathlib.Path(self.root, "cat.py")
        cand.write_text(
            "def recommend(catalog, state, k=3):\n    return []\n"
            "def plan(course, state, budget=None, *, catalog=None):\n    return []\n"
            "def reason(course, state, *, catalog=None):\n"
            "    return 'Uses the full list.' if catalog else 'Course only.'\n")
        for flag, name, text in (([], "plain", "Course only."), (["--plan-catalog"], "withcat", "Uses the full list.")):
            self.assertEqual(self.run_cli("run", "--split", "test", "--n-per-cohort", "1", "--candidate",
                                          str(cand), "--name", name, *flag), 0)
            rows = [json.loads(x) for x in pathlib.Path(self.root, "test", name, "reason_rows.jsonl").read_text().splitlines()]
            texts = {r["text"] for r in rows if r["system"].startswith(str(cand))}
            self.assertEqual(texts, {text})

    def test_missing_module_is_clear(self):
        with self.assertRaises(SystemExit):
            load_candidate("learning.no_such_module_xyz", {})


class SeparationTests(unittest.TestCase):
    def test_app_has_no_eval_code(self):
        hits = []
        for folder in ("learning", "web", "content"):
            for p in (ROOT / folder).rglob("*") if (ROOT / folder).exists() else []:
                if p.is_file() and p.suffix in {".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".json", ".css"}:
                    text = p.read_text(errors="ignore")
                    if "evals.recs" in text or "evals/recs" in text or "smoke:" in text:
                        hits.append(str(p))
        self.assertEqual(hits, [])

    def test_evaluator_does_not_import_candidate_code(self):
        for p in (ROOT / "evals" / "recs").glob("*.py"):
            text = p.read_text()
            self.assertNotIn("from learning", text, p.name)
            self.assertNotIn("import learning", text, p.name)


if __name__ == "__main__":
    unittest.main()
