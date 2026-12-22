"""Check allocation and reasoning jointly, including ties and misleading totals."""
from fractions import Fraction
from itertools import product
import unittest

from learning.chart_mission import grade, present
from learning.learner import InputError


class MissionTests(unittest.TestCase):
    def test_every_decision_and_reason(self):
        # Independent expected indices from the six reports, including both ties.
        for i, expected in enumerate([(0, 1), (1, 2), (1, 2), (0, 0), (2, 0), (2, 1)]):
            task = present([{"kind": "mission"}] * i, 0)
            self.assertEqual(len(set(task["actions"])), 3)
            self.assertEqual(len(set(task["reasons"])), 3)
            changes = []
            for row in task["rows"]:
                fractions = [Fraction(n, total) * 100 for n, total in row["months"]]
                self.assertTrue(all(0 <= pct <= 100 and pct.denominator == 1 for pct in fractions))
                counts = [n for n, _ in row["months"]]
                metric = counts if i % 2 else fractions
                changes.append(metric[2] - metric[0])
            self.assertEqual(expected[0], 2 if changes[0] == changes[1] else changes.index(max(changes)))
            for a, r in product(range(3), repeat=2):
                with self.subTest(report=i, action=a, reason=r):
                    result = grade(task, {"action": a, "reason": r})
                    self.assertIs(result["correct"], (a, r) == expected)
                    self.assertIn(task["actions"][expected[0]], result["feedback"])
                    self.assertIn(task["reasons"][expected[1]], result["feedback"])
                    self.assertEqual(result["skill"], "trend" if i % 2 else "rates")
                    if a == expected[0] and r != expected[1]:
                        self.assertIn(result["tag"], {"units", "endpoint"})
                    elif a != expected[0] and r == expected[1]:
                        self.assertEqual(result["tag"], "allocation")

    def test_evidence_follows_the_data(self):
        task = present([], 0)
        task["rows"].reverse()
        self.assertFalse(grade(task, dict(action=0, reason=1))["correct"])
        self.assertTrue(grade(task, dict(action=1, reason=1))["correct"])

    def test_ignores_other_activities_and_cycles(self):
        history = [{"kind": "teach"}, {"kind": "mission"}] * 6
        self.assertEqual(present(history, 50), present([], 0))

    def test_missing_or_spoofed_answer_is_invalid(self):
        for answer in [None, {}, [], {"action": 0}, {"action": 0, "reason": 1, "helped": False},
                       *[dict(action=i, reason=1) for i in (-1, 3, 0.0, False, "0", None)],
                       *[dict(action=0, reason=i) for i in (-1, 3, 1.0, True, "1", {})]]:
            with self.subTest(answer=answer), self.assertRaises(InputError):
                grade(present([], 0), answer)
