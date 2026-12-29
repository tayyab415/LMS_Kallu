"""The two languages carry the same strings, with the same values to fill in."""
import re
import unittest

from learning.learner import ROOT

LINE = re.compile(r'^\s*"([^"]+)":\s*"((?:[^"\\]|\\.)*)",?\s*$')
PAIRS = (("en.js", "hi.js"), ("teacher.en.js", "teacher.hi.js"))


def strings(name):
    found = {}
    for line in (ROOT / "web/strings" / name).read_text().splitlines():
        if line.lstrip().startswith('"'):
            key, text = LINE.match(line).groups()
            assert key not in found, f"{name} has {key} twice"
            found[key] = text
    return found


class Strings(unittest.TestCase):
    def test_both_languages_have_the_same_keys(self):
        for english, hindi in PAIRS:
            self.assertEqual(sorted(strings(english)), sorted(strings(hindi)), english)

    def test_a_string_fills_in_the_same_values_in_both_languages(self):
        slots = lambda text: sorted(set(re.findall(r"\{(\w+)\}", text)))
        for english, hindi in PAIRS:
            there = strings(hindi)
            different = {key: (slots(text), slots(there[key])) for key, text in strings(english).items()
                         if slots(text) != slots(there[key])}
            self.assertEqual({}, different, english)

    def test_no_string_is_left_empty_or_carries_markup(self):
        for name in (name for pair in PAIRS for name in pair):
            for key, text in strings(name).items():
                self.assertTrue(text.strip(), f"{name} {key}")
                self.assertNotRegex(text, r"[<>]", f"{name} {key}")
