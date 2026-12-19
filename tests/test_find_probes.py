"""Hygiene tests for the find probes (evals/find/probes). No retriever, model or embedding runs here.

Failure messages name probe ids and rule names only, so sealed queries stay out of logs.
"""
from __future__ import annotations

import copy
import subprocess
import unittest
from collections import Counter
from pathlib import Path

from evals.find.probes import validate as V

ROOT = Path(__file__).resolve().parents[1]
PROBES = ROOT / "evals" / "find" / "probes"


class SealedFiles(unittest.TestCase):
    def test_both_splits_pass_every_hygiene_check(self):
        problems = V.check_all()
        # Report only the count and ids; never echo sealed queries.
        self.assertEqual(problems, [], f"{len(problems)} hygiene problems; run python3 -m evals.find.probes.validate")

    def test_manifest_matches_files(self):
        man = (PROBES / "MANIFEST.json").read_text()
        for name in ("dev.json", "test.json"):
            self.assertIn(V.sha256(PROBES / name), man, f"{name} changed after sealing")

    def test_split_is_first_lesson_dev_then_second_and_third_test(self):
        cat = V.catalog()
        s = V.splits(cat)
        self.assertEqual(len(cat), 6)
        self.assertEqual(s["dev"], [c["lessons"][0]["id"] for c in cat])
        self.assertEqual(s["test"], [l["id"] for c in cat for l in c["lessons"][1:3]])
        self.assertEqual(len(s["dev"]), 6)
        self.assertEqual(len(s["test"]), 12)
        self.assertFalse(set(s["dev"]) & set(s["test"]))
        chapters = V.chapters(cat)
        self.assertEqual(sum(1 for c in chapters.values() if c["lesson"] in s["dev"] + s["test"]), 54)

    def test_counts_by_kind(self):
        dev, test = V.load("dev"), V.load("test")
        self.assertEqual(len(dev), 58)
        self.assertEqual(len(test), 116)
        for probes, points, unknown in ((dev, 18, 4), (test, 36, 8)):
            kinds = Counter(p["kind"] for p in probes)
            self.assertEqual(kinds["en"], points)
            self.assertEqual(kinds["visual"], points)
            self.assertEqual(kinds["hi"], points // 2)
            self.assertEqual(kinds["hinglish"], points // 2)
            self.assertEqual(kinds["unknown"], unknown)
        answerable = sum(p["kind"] != "unknown" for p in dev + test)
        self.assertEqual(answerable, 162)

    def test_visual_rationales_cite_inspected_frames(self):
        for p in V.load("dev") + V.load("test"):
            if p["kind"] == "visual":
                self.assertRegex(p["why"], r"Frames? \d", p["id"])

    def test_alternative_targets_are_rare(self):
        probes = V.load("dev") + V.load("test")
        with_alts = [p for p in probes if len(p["targets"]) > 1]
        self.assertLess(len(with_alts), len(probes) * 0.2)

    def test_order_does_not_group_a_chapter(self):
        for split in ("dev", "test"):
            primaries = [p["targets"][0] if p["targets"] else None for p in V.load(split)]
            runs = sum(1 for a, b in zip(primaries, primaries[1:]) if a and a == b)
            self.assertLess(runs, 6, split)

    def test_no_images_or_frames_next_to_probes(self):
        for path in PROBES.rglob("*"):
            self.assertNotIn(path.suffix.lower(), {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4"}, path.name)

    def test_author_scratch_folder_is_ignored_by_git(self):
        out = subprocess.run(
            ["git", "check-ignore", "-q", ".local/find-authors/x.png"], cwd=ROOT, capture_output=True
        )
        self.assertEqual(out.returncode, 0)


class ValidatorCatchesFaults(unittest.TestCase):
    """Mutation tests on the dev file: each planted fault must be reported."""

    def setUp(self):
        self.cat = V.catalog()
        self.dev = V.load("dev")
        self.assertEqual(V.check("dev", self.dev, self.cat), [])

    def first(self, kind):
        return next(i for i, p in enumerate(self.dev) if p["kind"] == kind)

    def assertCaught(self, probes, needle):
        found = V.check("dev", probes, self.cat)
        self.assertTrue(any(needle in m for m in found), found)

    def test_answer_id_in_query(self):
        d = copy.deepcopy(self.dev)
        i = self.first("en")
        d[i]["query"] += " (see " + d[i]["targets"][0] + ")"
        self.assertCaught(d, "chapter id")

    def test_copied_chapter_text(self):
        d = copy.deepcopy(self.dev)
        i = self.first("en")
        ch = V.chapters(self.cat)[d[i]["targets"][0]]
        d[i]["query"] = "Explain: " + ch["text"][:80]
        self.assertCaught(d, "4-word run")

    def test_repeated_title(self):
        d = copy.deepcopy(self.dev)
        i = next(i for i, p in enumerate(self.dev) if p["targets"][:1] == ["baseline.1"] and p["kind"] == "en")
        d[i]["query"] = "What does a cropped axis do to my chart?"
        self.assertCaught(d, "repeats the title")

    def test_wrong_script(self):
        d = copy.deepcopy(self.dev)
        d[self.first("hi")]["query"] = "yeh Latin mein likha hai, Hindi nahi"
        self.assertCaught(d, "not Devanagari")
        d = copy.deepcopy(self.dev)
        d[self.first("hinglish")]["query"] = "यह देवनागरी में लिखा है"
        self.assertCaught(d, "contains Devanagari")

    def test_missing_coverage(self):
        d = copy.deepcopy(self.dev)
        del d[self.first("visual")]
        self.assertCaught(d, "expected one visual")

    def test_unknown_with_target_and_primary_outside_split(self):
        d = copy.deepcopy(self.dev)
        d[self.first("unknown")]["targets"] = ["rotation.0"]
        self.assertCaught(d, "unknown probe has targets")
        d = copy.deepcopy(self.dev)
        d[self.first("en")]["targets"] = ["phases.0"]
        self.assertCaught(d, "outside the dev split")

    def test_bad_target_and_extra_key(self):
        d = copy.deepcopy(self.dev)
        d[self.first("en")]["targets"] = ["rotation.7"]
        self.assertCaught(d, "unknown target")
        d = copy.deepcopy(self.dev)
        d[0]["lesson"] = "x"
        self.assertCaught(d, "keys")

    def test_near_duplicate(self):
        d = copy.deepcopy(self.dev)
        a, b = self.first("en"), self.first("visual")
        d[b]["query"] = d[a]["query"] + " please"
        self.assertCaught(d, "near duplicates")


if __name__ == "__main__":
    unittest.main()
