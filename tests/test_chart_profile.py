"""Check the help attached to each result, independently of pooled counts."""
import itertools
import json
import unittest

from learning.chart_profile import summary


def event(correct, helped, skill="baseline", kind="experiment"):
    return dict(skill=skill, kind=kind, correct=correct, helped=helped,
                when=100, tag="private", answer="untrusted")


class ChartProfile(unittest.TestCase):
    def test_empty_and_unrelated_work_are_untested(self):
        empty = summary([])
        self.assertEqual(empty, summary([event(True, False, "another-course")]))
        self.assertEqual(empty["skills"], [
            dict(skill=skill, status="untested", attempts=[])
            for skill in ("baseline", "rates", "trend")
        ])

    def test_same_score_and_hint_total_different_help_on_success(self):
        attempts = [
            [event(False, True), event(True, False)],
            [event(False, False), event(True, True)],
        ]
        def pooled(rows):
            return sum(a["correct"] for a in rows), sum(a["helped"] for a in rows)

        self.assertEqual(pooled(attempts[0]), pooled(attempts[1]))
        self.assertEqual([summary(rows)["skills"][0]["status"] for rows in attempts],
                         ["no_hint_recorded", "hinted"])

    def test_per_skill_order_and_minimal_fields(self):
        rows = [event(False, True), event(True, False, "rates", "diagnosis"),
                event(True, True, kind="revision"), event(None, False, "trend", "teach")]
        report = json.loads(json.dumps(summary(rows)))
        bars, rates, trend = report["skills"]
        self.assertEqual(bars["attempts"], [
            dict(kind="experiment", correct=False, helped=True),
            dict(kind="revision", correct=True, helped=True),
        ])
        self.assertEqual(rates["status"], "no_hint_recorded")
        self.assertEqual(trend["status"], "unscored")
        self.assertNotIn("untrusted", json.dumps(report))
        self.assertNotIn("private", json.dumps(report))

    def test_missing_help_and_invalid_grade_are_never_a_clean_pass(self):
        row = event(True, False)
        del row["helped"]
        self.assertEqual(summary([row])["skills"][0]["status"], "unknown_help")
        for bad in (1, "false", None):
            self.assertEqual(summary([event(bad, False)])["skills"][0]["status"], "unscored")

    def test_all_transitions_preserve_original_hint_link(self):
        outcomes = {(True, True): "hinted", (True, False): "no_hint_recorded",
                    (False, True): "revisit", (False, False): "revisit",
                    (None, True): "unscored", (None, False): "unscored"}
        for sequence in itertools.product(outcomes, repeat=3):
            rows = [event(*pair) for pair in sequence]
            skill = summary(rows)["skills"][0]
            self.assertEqual(skill["status"], outcomes[sequence[-1]])
            self.assertEqual(tuple((a["correct"], a["helped"]) for a in skill["attempts"]),
                             sequence)
