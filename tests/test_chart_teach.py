"""Challenge the structured explanation verifier, not free-text understanding."""
import itertools
import unittest

from learning.chart_teach import grade, present
from learning.learner import InputError


def response(claim="rose", evidence="ends", change=5):
    return {"claim": claim, "evidence": evidence, "change": change}


class TeachBack(unittest.TestCase):
    def test_cases_and_counterexamples(self):
        history = [{"kind": "diagnosis"}]
        # Independently calculated keys for the six charts.
        expected = [("rose", 5), ("fell", 11), ("held", 0),
                    ("rose", 8), ("fell", 10), ("held", 0)]
        ids = set()
        for index, (key, size) in enumerate(expected):
            task = present(history, 0)
            self.assertEqual(set(task), {"id", "subject", "values", "skill", "hint"})
            self.assertNotIn(task["id"], ids)
            ids.add(task["id"])
            start, _, previous, end = task["values"]
            self.assertEqual((end - previous) * (end - start) > 0, index in (3, 4))
            self.assertNotEqual(previous, end)
            self.assertEqual(abs(end - start), size)
            for claim, evidence, value in itertools.product(
                    ["rose", "fell", "held"], ["ends", "last", "range"], range(40)):
                result = grade(task, response(claim, evidence, value))
                self.assertIs(result["correct"], (claim, evidence, value) == (key, "ends", size))
                self.assertEqual(result["skill"], "trend")
                self.assertTrue(result["feedback"])
            history.append({"kind": "teach"})
        self.assertEqual(present(history, 0), present([], 0))

    def test_agreeing_for_the_wrong_reason(self):
        task = present([{"kind": "teach"}] * 3, 0)
        self.assertTrue(grade(task, response("rose", "ends", 8))["correct"])
        self.assertFalse(grade(task, response("rose", "last", 8))["correct"])

    def test_wrong_reason_correct_conclusion(self):
        task = present([], 0)
        for option, tag in [("last", "last_step"), ("range", "range")]:
            checked = grade(task, response(evidence=option))
            self.assertIs(checked["correct"], False)
            self.assertEqual(checked["tag"], tag)
        self.assertEqual(grade(task, response("held"))["tag"], "inconsistent")
        self.assertEqual(grade(task, response(change=0))["tag"], "inconsistent")

    def test_unsure_is_neither_correct_nor_wrong(self):
        task = present([], 0)
        for answer in [response("unsure"), response(evidence="unsure"), response(change=None)]:
            self.assertIsNone(grade(task, answer)["correct"])

    def test_malformed_and_free_text_rejected(self):
        task = present([], 0)
        for answer in [None, {}, [], True, response("not rose"), response(evidence="ends last"),
                       response(evidence=[]), response(claim={}), dict(response(), draft="secret"),
                       *(response(change=n) for n in (True, False, -5, 1000, 5.0, "5", [], {}))]:
            with self.subTest(answer=answer), self.assertRaises(InputError):
                grade(task, answer)
