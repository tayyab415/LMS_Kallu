"""Roman-script Hindi is read in English before the chapter search; other questions are untouched.

Run `python -m tests.test_hinglish` to score the blind probe set and rewrite its results file.
"""
from collections import Counter
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from learning import hinglish, lookup

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "evals" / "hinglish"


class Gloss(unittest.TestCase):
    def test_roman_hindi_is_given_in_english(self):
        for phrase, words in (("badal kaise bante hain", "cloud how make form"),
                              ("chand ka aakar kyun badalta hai", "Moon shape why change"),
                              ("Taaron ki roshni kahan se aati hai?", "star light where from come arrive"),
                              ("nakshe par doori kaise naapte hain", "map on distance how measure"),
                              ("earth kis direction me rotate karti hai", "earth which direction in rotate")):
            self.assertEqual(words, hinglish.gloss(phrase), phrase)

    def test_english_and_devanagari_are_left_alone(self):
        for phrase in ("Why do photos blur?", "How do I read a map scale?", "चाँद का आकार क्यों बदलता है",
                       "a map of the mile", "", None, 5):
            self.assertIsNone(hinglish.gloss(phrase), phrase)

    def test_search_sends_the_gloss_only_for_roman_hindi(self):
        seen = []
        with patch.object(lookup.Library, "_matches", lambda self, phrase, allowed, preview: seen.append(
                (phrase, allowed, preview)) or []):
            finder = hinglish.Search()
            finder.search("Why do photos blur?", preview=True)
            finder.within("badal kaise bante hain", "clouds", [0, 1])
            finder.search("hai " + "naksha " * 60)
        self.assertEqual([("Why do photos blur?", None, True),
                          ("cloud how make form", {"clouds.0", "clouds.1"}, False)], seen[:2])
        self.assertLessEqual(len(seen[2][0]), 180)


def measure(finder):
    """Per language: was the first chapter shown from the right lesson, a wrong one, or nothing shown."""
    counts = {}
    for probe in json.loads((FOLDER / "probes.json").read_bytes())["probes"]:
        hits = finder.search(probe["query"])
        if hits is None:
            raise SystemExit("The local search model is not installed.")
        if probe["lesson"] is None:
            row = counts.setdefault("absent", Counter(probes=0, silent=0, shown=0))
            row["shown" if hits else "silent"] += 1
        else:
            row = counts.setdefault(probe["lang"], Counter(
                probes=0, right_lesson=0, right_chapter=0, lesson_in_top3=0, wrong_lesson=0, nothing=0))
            row["nothing" if not hits else "right_lesson" if hits[0]["lesson"] == probe["lesson"]
                else "wrong_lesson"] += 1
            row["right_chapter"] += bool(hits) and (hits[0]["lesson"], hits[0]["topic"]) == (
                probe["lesson"], probe["chapter"])
            row["lesson_in_top3"] += any(h["lesson"] == probe["lesson"] for h in hits)
        row["probes"] += 1
    return {name: dict(row) for name, row in counts.items()}


if __name__ == "__main__":
    results = dict(probes="evals/hinglish/probes.json", before=measure(lookup.Library()),
                   after=measure(hinglish.Search()))
    (FOLDER / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    print(json.dumps(results, indent=1))
