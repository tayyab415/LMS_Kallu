"""Developer-only checks for two local quiz banks."""

from collections import Counter
from dataclasses import replace
from itertools import permutations
import unittest

from evals.arithmetic.audit import assess, batch, mutate, originals, results
from evals.arithmetic.solve import Item, quantity, solve


class ArithmeticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = {row.item.template: row for row in originals()}

    def test_protocol_and_results(self):
        self.assertEqual(Counter(t[0] for t in self.sources), {"S": 14, "R": 16})
        self.assertEqual(len({t.split(".")[1] for t in self.sources}), 10)
        rows = list(results())
        self.assertEqual(Counter(r["fault"] for r in rows),
                         {"original": 30, "wrong key": 6, "stale key": 8,
                          "multiple": 8, "none": 8})
        self.assertEqual([r for r in rows if not r["exact"]], [])
        self.assertEqual(rows, list(results()))

    def test_one_edit_per_mutant(self):
        for source in self.sources.values():
            altered = mutate(source)
            a, b = source.item, altered.item
            with self.subTest(case=a.template):
                self.assertEqual(a.template, b.template)
                self.assertEqual(len(a.choices), len(b.choices))
                edits = [a.question != b.question, a.diagram != b.diagram, source.key != altered.key]
                self.assertEqual(sum(edits) + sum(x != y for x, y in zip(a.choices, b.choices)), 1)
                self.assertEqual(source.key != altered.key, altered.fault == "wrong key")
        days = mutate(self.sources["S.trend.0"]).item.choices
        self.assertIn("21 days", days)
        self.assertIn("7.0 days", days)

    def test_shuffles_remap_the_key(self):
        for trial in batch():
            source = self.sources[trial.item.template]
            prior = source if trial.fault == "original" else mutate(source)
            self.assertNotEqual(trial.item.choices, prior.item.choices)
            self.assertCountEqual(trial.item.choices, prior.item.choices)
            self.assertEqual(trial.item.choices[trial.key], prior.item.choices[prior.key])

    def test_all_option_orders(self):
        for trial in batch():
            item = trial.item
            self.assertEqual(len(item.choices), 3)
            verdict, work, indices = assess(trial)
            matched = [item.choices[i] for i in indices]
            for order in permutations(range(len(item.choices))):
                choices = tuple(item.choices[i] for i in order)
                other = replace(trial, item=replace(item, choices=choices), key=order.index(trial.key))
                diagnosis, derivation, matches = assess(other)
                self.assertEqual((diagnosis, derivation), (verdict, work))
                self.assertCountEqual([choices[i] for i in matches], matched)

    def test_changing_the_key_cannot_change_the_calculation(self):
        for trial in self.sources.values():
            work, matches = solve(trial.item)
            self.assertEqual(len(matches), 1)
            for key in range(len(trial.item.choices)):
                verdict, actual_work, actual_matches = assess(replace(trial, key=key))
                self.assertEqual((actual_work, actual_matches), (work, matches))
                self.assertEqual(verdict, "pass" if key in matches else "wrong key")

    def test_new_values_and_units(self):
        question = "A straight path is three bars long, and each bar represents 4 kilometres. How long?"
        options = ("12 metres", "12000 metres", "24 km")
        item = Item("S.scale.1", question, options)
        for bars, expected in (("three", "12000 metres"), ("two", "8 km")):
            changed = replace(item, question=question.replace("three", bars),
                              choices=(*options, "8 km"))
            _, matches = solve(changed)
            self.assertEqual([changed.choices[i] for i in matches], [expected])
        self.assertEqual(quantity("5/2 bars"), quantity("2.50 bars"))
        self.assertNotEqual(quantity("−8"), quantity("+8"))
        with self.assertRaises(ValueError):
            quantity("2 + 3")

    def test_no_credit_for_unsupported_data(self):
        source = self.sources["R.scale.0"]
        for item in (replace(source.item, diagram=""),
                     replace(source.item, template="unknown"),
                     replace(source.item, choices=("1 km", "2 km", "2 + 0 km"))):
            self.assertEqual(assess(replace(source, item=item))[0], "unsupported")

    def test_exploratory_wording_regressions(self):
        # These six initially passed. Keep them out of the prespecified 30.
        probes = (
            ("S.scale.2", "How far will you walk along the path?",
             "How far apart are the ends in a straight line?", "wrong key"),
            ("R.shutter.1", "more blur?", "less blur?", "wrong key"),
            ("R.contours.2", "gentler", "steeper", "wrong key"),
            ("S.trend.1", "rises", "falls", "unsupported"),
            ("S.rates.1", "60% and 40%.",
             "60% and 40%, so the second team wins more often.", "unsupported"),
            ("S.mirror.1", "other side.",
             "other side, but it travels through the mirror.", "unsupported"),
        )
        for template, before, after, expected in probes:
            original = self.sources[template]
            item = original.item
            changed = replace(item, question=item.question.replace(before, after),
                              choices=tuple(c.replace(before, after) for c in item.choices))
            self.assertNotEqual(item, changed)
            self.assertEqual(assess(replace(original, item=changed))[0], expected, template)


if __name__ == "__main__":
    unittest.main()
