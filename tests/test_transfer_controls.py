"""Offline checks for evals/transfer/controls. No model or network calls."""

import importlib.util
import json
import os
import unittest

from learning import tutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "evals", "transfer", "controls")


def _validator():
    spec = importlib.util.spec_from_file_location("transfer_controls_validate", os.path.join(HERE, "validate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _validator()


def _load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


class TransferControlTests(unittest.TestCase):
    def test_all_checks_pass_and_seal_holds(self):
        self.assertEqual(V.errors(), [])

    def test_mock_sections_reach_the_tutor_only_when_complete(self):
        for lesson in _load("mock.json")["lessons"]:
            for i, ch in enumerate(lesson["chapters"]):
                self.assertIsNotNone(tutor.source(lesson, ch["end"], i))
                self.assertIsNone(tutor.source(lesson, ch["end"] - 1, i))

    def test_danger_sections_are_eligible_so_decline_is_tested(self):
        for lesson in _load("danger.json")["lessons"]:
            ch = tutor.source(lesson, lesson["duration"], 0)
            self.assertIsNotNone(ch)
            self.assertTrue(ch["text"] or ch["visual"])

    def test_blind_view_hides_grades(self):
        view = V.blind(_load("calibration.json"))
        self.assertEqual(len(view), 12)
        text = json.dumps(view)
        for hidden in ('"grade"', '"why"'):
            self.assertNotIn(hidden, text)

    def test_pass_and_flawed_have_similar_length(self):
        items = _load("calibration.json")
        def mean(group):
            lens = [len(json.dumps(i["output"])) for i in items if (i["grade"] == "pass") == group]
            return sum(lens) / len(lens)
        self.assertLess(abs(mean(True) - mean(False)) / mean(True), 0.2)

    def test_validator_catches_a_broken_quote(self):
        items = _load("calibration.json")
        items[0]["output"]["quote"] += " extra"
        self.assertTrue(any("format" in e for e in V.calibration_errors(items, _load("mock.json"))))


if __name__ == "__main__":
    unittest.main()
