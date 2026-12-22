import json
import unittest
from fractions import Fraction

from learning.chart_diagnosis import grade, present
from learning.learner import InputError


class AttendanceTests(unittest.TestCase):
    def setUp(self):
        self.task = present([], 0)

    def test_follow_up_changes_the_inference(self):
        def result(first, second):
            return grade(self.task, dict(first=first, second=second))

        repeated = result(1, 0)
        self.assertIs(repeated["correct"], False)
        self.assertEqual(repeated["tag"], "count_for_rate")
        self.assertIn("larger crowd twice", repeated["feedback"])
        # The same first response followed by the right equality comparison
        # should neither diagnose a persistent error nor count as a pass.
        mixed = result(1, 2)
        self.assertIsNone(mixed["correct"])
        self.assertEqual(mixed["tag"], "mixed")
        self.assertIn("could be a slip", mixed["feedback"])
        self.assertIs(result(0, 1)["correct"], True)
        self.assertEqual(result(0, 0)["tag"], "badge_count")
        self.assertEqual(result(1, 1)["tag"], "unequal_rates")

    def test_all_pairs_using_independent_fraction_and_headcount_checks(self):
        history = [{"kind": "teach"}]
        ids = set()
        for _ in range(4):
            task = json.loads(json.dumps(present(history, 1)))
            history.append({"kind": "diagnosis"})
            ids.add(task["id"])
            first = task["first"]
            for i, probe in enumerate(task["probes"]):
                rates = [Fraction(*row) for row in first["rows"]]
                totals = [row[0] for row in first["rows"]]
                higher, larger = rates.index(max(rates)), totals.index(max(totals))
                self.assertNotEqual(higher, larger)
                follow = [Fraction(*row) for row in probe["rows"]]
                if i == higher:
                    self.assertEqual(first["rows"], probe["rows"])
                    self.assertIn("badge", probe["prompt"])
                elif i == larger:
                    self.assertEqual(follow[0], follow[1])
                    self.assertGreater(probe["rows"][higher][0], probe["rows"][larger][0])
                else:
                    self.assertEqual(follow, [Fraction(1, 2), Fraction(1, 4)])
                for j in range(len(probe["choices"])):
                    with self.subTest(case=task["id"], first=i, second=j):
                        out = grade(task, dict(first=i, second=j))
                        self.assertEqual(out["skill"], "rates")
                        self.assertTrue(out["feedback"])
                        if i == 2 or j == 3:
                            self.assertIsNone(out["correct"])
                            self.assertEqual(out["tag"], "unsure")
                        elif i == higher:
                            self.assertIs(out["correct"], j == larger)
                        elif j == 2:
                            self.assertIsNone(out["correct"])
                        else:
                            self.assertIs(out["correct"], False)
                            self.assertEqual(out["tag"] == "count_for_rate", j == higher)
        self.assertEqual(len(ids), 4)
        self.assertEqual(present(history, 2), self.task)

    def test_reject_bad_input_before_grading(self):
        for bad in [False, True, -1, 4, 2.0, [], {}, None, "1"]:
            for field in ["first", "second"]:
                with self.subTest(field=field, value=bad), self.assertRaises(InputError):
                    grade(self.task, {**dict(first=0, second=1), field:bad})
        for bad in [None, [], {}, {"first": 0}, {"first": 3, "second": 0},
                    {"first": 0, "second": 1, "correct": True}]:
            with self.assertRaises(InputError):
                grade(self.task, bad)
