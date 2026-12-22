"""Exact controls for the six chart problems. No app answer key in the oracle."""
from fractions import Fraction
import unittest

from learning.chart_experiment import grade, present
from learning.learner import InputError


class ChartExperimentTest(unittest.TestCase):
    def test_every_axis_position_and_interpretation(self):
        history = [{"kind": "revision"}]
        seen = set()
        for _ in range(6):
            task = present(history, 0)
            self.assertNotIn(task["id"], seen)
            seen.add(task["id"])
            self.assertNotIn("answer", task)
            small, large = task["april"], task["may"]
            self.assertLess(large, 2 * small)
            expected = f"The shop sold {large - small} more items."
            self.assertEqual(task["choices"].count(expected), 1)
            passes = []
            for start in range(small):
                ratio = Fraction(large - start, small - start)
                for choice, caption in enumerate(task["choices"]):
                    answer = {"start": start, "choice": choice}
                    result = grade(task, answer)
                    self.assertIs(result["correct"], ratio == task["multiple"] and caption == expected,
                                  (task["id"], answer))
                    if result["correct"]:
                        passes.append(answer)
            self.assertEqual(len(passes), 1)
            history.append({"kind": "experiment"})
        self.assertEqual(present(history, 0), present([], 1234))

    def test_half_right_is_not_a_pass(self):
        task = present([], 0)
        for start, choice, tag in [(80, 1, "matched"), (80, 0, "sales"),
                                   (79, 1, "axis"), (79, 0, "both")]:
            result = grade(task, {"start": start, "choice": choice})
            self.assertEqual(result["tag"], tag)
            self.assertEqual(result["skill"], "baseline")
            self.assertIn("increase of 10", result["feedback"])
            self.assertIn(f"{90 - start} and {100 - start} units", result["feedback"])

    def test_reject_malformed_or_degenerate_charts(self):
        task = present([], 0)
        for answer in (None, [], {}, {"choice": 1}, {"start": 80, "choice": 1, "correct": True}):
            with self.assertRaises(InputError):
                grade(task, answer)
        for field, upper in (("choice", 3), ("start", 90)):
            for value in (-1, upper, 1.0, True, False, "1", [], None):
                with self.assertRaises(InputError):
                    grade(task, {"start": 80, "choice": 1, field: value})
