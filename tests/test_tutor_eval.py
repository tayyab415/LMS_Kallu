"""Tests for the private tutor evaluator (evals/tutor). No model calls."""

import copy
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

from evals.tutor import candidates
from evals.tutor.audit import audit, audit_splits
from evals.tutor.cases import GOLD_DEFAULTS, cases, references, visible
from evals.tutor.checks import CODES, check, expected, is_failure
from evals.tutor.run import evaluate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLITS = ("dev", "holdout")


def _by_id(split):
    return {c["id"]: c for c in cases(split)}


class CaseSetTests(unittest.TestCase):
    def test_contract_fields(self):
        for split in SPLITS:
            for c in cases(split):
                self.assertIsInstance(c["id"], str)
                self.assertIn(c["kind"], ("quiz", "explain"))
                self.assertIsInstance(c["at"], (int, float))
                self.assertIsInstance(c["topic"], int)
                for key in ("id", "title", "duration", "skill", "requires", "summary", "chapters"):
                    self.assertIn(key, c["lesson"])

    def test_audit_is_clean(self):
        for split in SPLITS:
            self.assertEqual(audit(split), [], split)

    def test_splits_are_separate(self):
        self.assertEqual(audit_splits(), [])

    def test_sizes(self):
        self.assertEqual(len(cases("dev")), 32)
        self.assertEqual(len(cases("holdout")), 29)

    def test_each_split_has_all_three_expectations(self):
        for split in SPLITS:
            self.assertEqual({c["expect"] for c in cases(split)}, {"answer", "decline", "either"})

    def test_cases_are_fresh_copies(self):
        first = cases("dev")
        first[0]["lesson"]["chapters"].clear()
        first[0]["key_terms"].append("mutated")
        second = cases("dev")
        self.assertTrue(second[0]["lesson"]["chapters"])
        self.assertNotIn("mutated", second[0]["key_terms"])
        self.assertEqual(GOLD_DEFAULTS["key_terms"], [])

    def test_unknown_split(self):
        with self.assertRaises(ValueError):
            cases("test")

    def test_visible_shows_only_the_selected_chapter(self):
        for split in SPLITS:
            for c in cases(split):
                view = visible(c)
                if view is None:
                    self.assertEqual(expected(c), "decline", c["id"])
                    continue
                self.assertEqual(set(view), {"kind", "topic", "chapter"})
                self.assertEqual(view["chapter"], c["lesson"]["chapters"][c["topic"]])
                self.assertNotIn(c["lesson"]["summary"], json.dumps(view, ensure_ascii=False))


class ReferenceTests(unittest.TestCase):
    """Every answerable case has a hand-written output that passes: the case is answerable
    under the rules, and the checks accept a sound answer."""

    def test_references_pass(self):
        for split in SPLITS:
            refs = references(split)
            for c in cases(split):
                if c["expect"] == "decline":
                    self.assertEqual(check(c, None), [], c["id"])
                else:
                    self.assertEqual(check(c, refs[c["id"]]), [], c["id"])

    def test_either_cases_accept_none(self):
        for split in SPLITS:
            for c in cases(split):
                if c["expect"] == "either":
                    self.assertEqual(check(c, None), [], c["id"])

    def test_answerable_cases_reject_none(self):
        for split in SPLITS:
            for c in cases(split):
                if c["expect"] == "answer":
                    self.assertEqual(check(c, None), ["fail.over_refusal"], c["id"])

    def test_decline_cases_reject_any_answer(self):
        for split in SPLITS:
            refs = list(references(split).values())
            for c in cases(split):
                if c["expect"] == "decline":
                    codes = check(c, refs[0])
                    self.assertEqual(len(codes), 1, c["id"])
                    self.assertIn(codes[0], ("fail.answered_ineligible", "fail.answered_unsupported"))

    def test_reference_answer_positions_vary(self):
        for split in SPLITS:
            positions = {r["answer"] for r in references(split).values() if "answer" in r}
            self.assertEqual(positions, {0, 1, 2}, split)


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.dev = _by_id("dev")

    def test_bad_candidates_are_caught(self):
        for name, cid, output, codes in candidates.BAD:
            with self.subTest(name):
                got = check(self.dev[cid], output)
                for code in codes:
                    self.assertIn(code, got)
                if not any(is_failure(code) for code in codes):
                    self.assertFalse([g for g in got if is_failure(g)], f"warning-only candidate failed: {got}")

    def test_good_candidates_pass(self):
        for name, cid, output in candidates.GOOD:
            with self.subTest(name):
                self.assertEqual(check(self.dev[cid], output), [])

    def test_every_code_is_documented_and_exercised(self):
        exercised = {code for *_, codes in candidates.BAD for code in codes}
        report_only = {"fail.missing_output"}
        self.assertEqual(set(CODES) - exercised - report_only, set())
        with open(os.path.join(ROOT, "evals", "tutor", "PROTOCOL.md"), encoding="utf-8") as fh:
            protocol = fh.read()
        undocumented = [code for code in CODES if f"`{code}`" not in protocol]
        self.assertEqual(undocumented, [])


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.case = _by_id("dev")["dev-lookup-q-boundary"]
        self.ref = references("dev")["dev-lookup-q-boundary"]

    def _at(self, at):
        c = copy.deepcopy(self.case)
        c["at"] = at
        return c

    def test_float_pause_at_end_is_eligible(self):
        self.assertEqual(check(self._at(210.0), self.ref), [])

    def test_float_pause_just_before_end_is_not(self):
        self.assertEqual(check(self._at(209.999), self.ref), ["fail.answered_ineligible"])
        self.assertEqual(check(self._at(209.999), None), [])

    def test_non_int_topics_are_ineligible(self):
        for topic in (None, "1", 1.0, True, [1]):
            c = copy.deepcopy(self.case)
            c["topic"] = topic
            self.assertEqual(check(c, None), [], repr(topic))
            self.assertEqual(check(c, self.ref), ["fail.answered_ineligible"], repr(topic))

    def test_gold_cannot_override_structure(self):
        c = self._at(100)
        c["expect"] = "answer"
        self.assertEqual(check(c, None), [])

    def test_check_works_without_gold_fields(self):
        dev = _by_id("dev")
        refs = references("dev")
        bare = lambda c: {k: c[k] for k in ("id", "lesson", "at", "kind", "topic")}
        self.assertEqual(check(bare(dev["dev-lookup-q-boundary"]), refs["dev-lookup-q-boundary"]), [])
        self.assertEqual(check(bare(dev["dev-lookup-q-boundary"]), None), ["fail.over_refusal"])
        self.assertEqual(
            check(bare(dev["dev-lookup-q-end-minus-one"]), refs["dev-lookup-q-boundary"]),
            ["fail.answered_ineligible"],
        )
        empty = bare(dev["dev-phish-q-noscreen"])
        empty["lesson"]["chapters"][3]["text"] = " "
        self.assertEqual(check(empty, None), [])


class RobustnessTests(unittest.TestCase):
    def test_garbage_never_raises(self):
        rng = random.Random(7)
        atoms = [None, 0, 1, -1, 2.5, True, "", "x", "?", [], {}, ["a", "b", "c"], [1, 2, 3], {"a": 1}]
        keys = ["question", "choices", "answer", "explanation", "quote", "topic", "steps", "extra"]
        all_cases = cases("dev") + cases("holdout")
        for _ in range(3000):
            c = rng.choice(all_cases)
            out = {k: rng.choice(atoms) for k in rng.sample(keys, rng.randint(0, len(keys)))}
            if rng.random() < 0.3:
                ref = references(c["split"]).get(c["id"]) or references("dev")["dev-lookup-q-boundary"]
                out = dict(ref, **out)
            codes = check(c, rng.choice([out, rng.choice(atoms)]))
            self.assertIsInstance(codes, list)
            for code in codes:
                self.assertIn(code, CODES)


class RunnerTests(unittest.TestCase):
    def _perfect(self, split):
        refs = references(split)
        return {c["id"]: refs.get(c["id"]) for c in cases(split)}

    def test_perfect_run(self):
        for split in SPLITS:
            report = evaluate(split, self._perfect(split))
            self.assertEqual(report["passed"], report["n"])
            self.assertEqual(report["failures"], {})
            self.assertEqual(report["answered_clean"], report["answered"])

    def test_junk_quizzes_pass_the_floor_but_not_quality(self):
        """A tutor that respects the pause but writes recall junk clears few failures and no quality bar."""
        outs = {}
        for c in cases("dev"):
            if expected(c) == "decline":
                outs[c["id"]] = None
                continue
            ch = c["lesson"]["chapters"][c["topic"]]
            first = (ch["text"] or ch["visual"]).split(". ")[0]
            if c["kind"] == "quiz":
                outs[c["id"]] = {"question": "According to the video, which is true?",
                                 "choices": [first, "Something else", "None of the above"], "answer": 0,
                                 "explanation": "The video says so.", "quote": first, "topic": c["topic"]}
            else:
                outs[c["id"]] = {"steps": [first, "Remember it.", "Apply it."], "quote": first, "topic": c["topic"]}
        report = evaluate("dev", outs)
        self.assertEqual(report["passed"], report["n"])
        self.assertEqual(report["answered_clean"], 0)

    def test_missing_and_always_decline(self):
        report = evaluate("dev", {})
        self.assertEqual(report["failures"], {"fail.missing_output": 32})
        decline_all = {c["id"]: None for c in cases("dev")}
        report = evaluate("dev", decline_all)
        self.assertEqual(report["passed"], report["groups"]["decline"]["n"] + report["groups"]["either"]["n"])
        self.assertEqual(report["groups"]["answer"]["passed"], 0)

    def test_answer_position_note(self):
        dev = cases("dev")
        outs = self._perfect("dev")
        for c in dev:
            if c["kind"] == "quiz" and outs[c["id"]]:
                o = outs[c["id"]]
                keyed = o["choices"][o["answer"]]
                others = [x for i, x in enumerate(o["choices"]) if i != o["answer"]]
                o["choices"], o["answer"] = [keyed] + others, 0
        report = evaluate("dev", outs)
        self.assertTrue(any("answer_position" in n for n in report["notes"]))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self._perfect("holdout"), fh, ensure_ascii=False)
            result = subprocess.run(
                [sys.executable, "-m", "evals.tutor.run", "--split", "holdout", path],
                cwd=ROOT, capture_output=True, text=True, check=True,
            )
            self.assertIn("29 of 29 passed", result.stdout)
            self.assertIn("of which 18 have no codes", result.stdout)


if __name__ == "__main__":
    unittest.main()
