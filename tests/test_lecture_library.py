"""Small, independent pack. No downloads, optional weights or product catalog changes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from learning import lectures
from learning.learner import COURSES, LESSONS


class PackTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        (self.folder / "tree.mp4").write_bytes(b"fixture")
        (self.folder / "tree.vtt").write_text("""WEBVTT

first
00:00:01.000 --> 00:00:08.000
Water &amp; <b>roots</b>.

00:00:20.000 --> 00:00:24.000
Pollen arrives.

00:00:56.000 --> 00:01:02.000
The fruit ripens.
""")
        (self.folder / "tree.hi.vtt").write_text("WEBVTT\n\n00:01.000 --> 00:08.000\nपानी\n")
        (self.folder / "private.vtt").write_text("unlisted")
        self.lesson = dict(id="tree", title="Tree", summary="From roots to fruit", skill="plants",
                           requires=[], duration=72, media="tree.mp4", credit="Fixture",
                           captions={"en": "tree.vtt", "hi": "tree.hi.vtt"},
                           chapters=[dict(title="Flower", text="First", visual="", start=0, end=24),
                                     dict(title="Fruit", text="Next", visual="", start=24, end=72)])
        self.items = {}
        for i, quote in enumerate(("Pollen arrives.", "The fruit ripens.")):
            item = dict(topic=i, quote=quote, origin="ai-draft")
            self.items[f"tree.{i}.quiz"] = dict(**item, question="Which?", answer=i,
                                                choices=["A", "B", "C"], explanation="Because.")
            self.items[f"tree.{i}.explain"] = dict(**item, steps=["See", "Think", "Do"])
        course = dict(id="garden", title="Garden", description="Grow", skills=[],
                      source=dict(name="Local", licence="Test", url="https://example.org"),
                      lessons=[self.lesson])
        self.data = dict(version=1, courses=[course], items=self.items)

    def load(self):
        (self.folder / "pack.json").write_text(json.dumps(self.data))
        return lectures.load(self.folder)

    def test_optional_and_lazy(self):
        self.assertIsNone(lectures.load(self.folder))
        with patch.object(lectures, "local_encoder", side_effect=AssertionError):
            pack = self.load()
            self.assertEqual(self.items, pack.items)
            self.assertEqual(self.data["courses"], pack.courses)
            self.assertEqual("पानी", pack.cues("tree", "hi")[0]["text"])
            self.assertEqual("Water & roots.", pack.cues("tree")[0]["text"])
            self.assertEqual(pack.cues("tree"), pack.cues("tree", "fr"))
            self.assertEqual(pack.file("tree", "tree.mp4"), self.folder.resolve() / "tree.mp4")

    def test_no_site_packages(self):
        self.load()
        code = """from learning.lectures import load
import sys
p = load(sys.argv[1])
assert p.search("tree", "roots", 24)
assert not set(sys.modules).intersection({"numpy","onnxruntime","tokenizers"})
"""
        subprocess.run([sys.executable, "-S", "-c", code, str(self.folder)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def test_only_registered_files_and_no_symlinks(self):
        pack = self.load()
        for lid, name in (("other", "tree.mp4"), ("tree", "../tree.mp4"), ("tree", "pack.json"),
                          ("tree", "private.vtt"), ("tree", str(self.folder / "tree.mp4"))):
            with self.assertRaises(FileNotFoundError):
                pack.file(lid, name)
        (self.folder / "tree.mp4").unlink()
        with self.assertRaises(FileNotFoundError):
            self.load()
        (self.folder / "tree.mp4").symlink_to("private.vtt")
        with self.assertRaises(FileNotFoundError):
            self.load()

    def test_invalid_drafts(self):
        for obj, name, value in [
            (self.lesson["chapters"][1], "start", 24.01),
            (self.lesson["chapters"][1], "end", 70),
            (self.items["tree.0.quiz"], "quote", "The fruit ripens."),
            (self.items["tree.0.quiz"], "answer", True),
            (self.items["tree.0.quiz"], "choices", ["A", "B"]),
            (self.items["tree.0.explain"], "steps", ["A"]),
            (self.items["tree.0.explain"], "origin", "reviewed"),
        ]:
            old = obj[name]
            obj[name] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.load()
            obj[name] = old

    def test_ids_must_be_new(self):
        course = self.data["courses"][0]
        for target, built_in in ((course, COURSES), (self.lesson, LESSONS)):
            own = target["id"]
            for taken in built_in:
                target["id"] = taken
                with self.subTest(taken=taken), self.assertRaisesRegex(ValueError, f"^{taken}: .*already in use"):
                    self.load()
            target["id"] = own
        self.assertEqual("garden", self.load().courses[0]["id"])
        for again, name in ((dict(course, lessons=[]), "garden"), (dict(course, id="orchard"), "tree")):
            self.data["courses"] = [course, again]
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, f"^{name}: .*already in use"):
                self.load()

    @patch.object(lectures, "local_encoder", return_value=None)
    def test_bm25_boundaries_and_rewind(self, encoder):
        pack = self.load()
        self.assertEqual([], pack.search("tree", "pollen", 23.999))
        at = pack.search("tree", "pollen", 24)
        self.assertEqual([24], [h["end"] for h in at])
        self.assertEqual({"start", "end", "text", "score"}, set(at[0]))
        self.assertEqual([], pack.search("tree", "fruit", 61.999))
        self.assertIn("fruit", pack.search("tree", "fruit", 72)[0]["text"])
        self.assertEqual([], pack.search("tree", "fruit", 24))
        self.assertEqual(at, pack.search("tree", "pollen", 24))
        self.assertEqual([], pack.search("tree", "peaches", 72))
        self.assertEqual(1, len(pack.search("tree", "fruit pollen", 72, k=1)))
        self.assertEqual(2, len(pack.search("tree", "fruit pollen", 72)))
        encoder.assert_called_once()
        for until in (-1, None, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                pack.search("tree", "fruit", until)

    def test_archive_uses_same_whole_windows(self):
        import numpy as np

        class Encoder:
            def document(self, title, text):
                return self.query(text)

            def query(self, text):
                v = np.zeros(768)
                v[int("fruit" in text)] = 1
                return v

        with patch.object(lectures, "local_encoder", return_value=Encoder()):
            pack = self.load()
            self.assertIn("fruit", pack.search("tree", "fruit", 72)[0]["text"])
            self.assertEqual([], pack.search("tree", "fruit", 24))
            self.assertEqual(24, pack.search("tree", "pollen", 24)[0]["end"])
            self.assertTrue((self.folder / "index" / "tree.npz").is_file())


class SearchTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from learning.segments import Segment

        class Encoder:
            def __init__(self):
                self.calls = []

            def document(self, title, text):
                result = np.zeros(768)
                result[0] = 1
                return result

            def query(self, text):
                self.calls.append(text)
                return self.document("", text)

        self.encoder = Encoder()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.npz"
        self.windows = [Segment("tree", 0, 18, 36, "tree roots"),
                        Segment("tree", 48, 66, 84, "tree fruit")]

    def index(self, **kwargs):
        return lectures.LectureSearch(self.path, self.windows, self.encoder, **kwargs)

    def test_last_vector_only_and_fresh_scope_on_rewind(self):
        index = self.index()
        self.assertEqual(index.search("roots", 0), [])
        self.assertEqual(self.encoder.calls, [])
        full = index.search(" roots ", 84)
        self.assertEqual(len(full), 2)
        self.assertEqual(index.search("roots", 83.999), full[:1])
        self.assertEqual(index.search("roots", 84, k=1), full[:1])
        self.assertEqual(self.encoder.calls, ["roots"])
        index.search("fruit", 84)
        index.search("roots", 84)
        self.assertEqual(self.encoder.calls, ["roots", "fruit", "roots"])
        archive = lectures.CaptionArchive(self.path, self.windows, self.encoder)
        self.assertEqual(archive.search("roots", 84), full)

    def test_fusion_uses_visible_terms_and_falls_back_without_overlap(self):
        index = self.index(hybrid=True)
        plain = self.index(reuse=False)
        self.assertEqual(index.search("फल", 84), plain.search("फल", 84))
        self.assertEqual(index.search("fruit", 84)[0]["start"], 48)
        self.assertEqual(index.search("fruit", 36), plain.search("fruit", 36))
        self.assertEqual(index.search("roots", 36),
                         lectures.LectureSearch(self.path.parent / "prefix.npz", self.windows[:1],
                                                self.encoder, hybrid=True).search("roots", 36))

    def test_rule_gates_the_whole_list_and_always_uses_full_prefix_mean(self):
        index = self.index(hybrid=True, rule=[1, .001])
        self.assertEqual(index.search("fruit", 36), [])
        hits = index.search("fruit", 84)
        self.assertEqual(len(hits), 2)
        self.assertEqual(index.search("fruit", 84, k=1), hits[:1])
        self.assertEqual(index.search("fruit", 36), [])
        self.assertEqual(index.search("tree", 84), [])
        self.assertEqual(self.index(rule=[1, 0]).search("tree", 84), self.index().search("tree", 84))
        self.assertEqual(self.index(rule=[1.01, 0]).search("tree", 84), [])


class MetricTests(unittest.TestCase):
    def test_development_grid_prefers_silence_and_rejects_a_tie(self):
        from evals.longform import metrics, selection

        trials = [(dict(kind="known", lang="hi", rank=1, suggested=True), .8, .015)] * 2
        trials += [(dict(kind="early", lang="hi", suggested=True), .79, .005)] * 2
        trials += [(dict(kind="absent", lang="hi", suggested=True), .9, .010)]
        base = metrics.rates([row for row, _, _ in trials])
        outcome = selection.calibrate(trials, dict(overall=base, languages={"hi": base}))
        self.assertEqual(outcome["selected"], [.7, .015])
        self.assertEqual(len(outcome["grid"]), 525)
        self.assertEqual(selection.calibrate(trials, outcome["winner"])["selected"], None)

    def test_paired_bootstrap_preserves_lecture_pairs(self):
        from evals.longform.selection import paired
        def result(x):
            return dict(overall=dict.fromkeys(("hit1", "hit3", "early", "absent"), x))

        lessons = {x: dict(search=dict(a=result(x + .25), b=result(x))) for x in (0, .25, .5)}
        self.assertEqual(paired(lessons, "a", "b")["hit3"], dict(delta=.25, ci95=[.25, .25]))

    def test_one_to_one_and_window_counts(self):
        from evals.longform import metrics
        self.assertEqual(2 / 3, metrics.boundary_f1([100], [90, 115], 15))
        self.assertEqual(0, metrics.boundary_f1([100], [116], 15))
        self.assertEqual(1, metrics.boundary_f1([100], [130], 30))
        self.assertEqual(0, metrics.window_diff([100], [100], 200))
        self.assertEqual(50 / 151, metrics.window_diff([100], [], 200))
        self.assertEqual([240, 480], metrics.fixed(600))
        self.assertEqual([240], metrics.fixed(599))

    def test_entire_evidence_and_abstentions(self):
        from evals.longform import metrics
        probe = dict(lang="en", evidence=[150, 155])
        partial = dict(start=149, end=154)
        complete = dict(start=150, end=155)
        rows = [metrics.outcome(probe, "known", [partial, complete]),
                metrics.outcome(probe, "known", []),
                metrics.outcome(probe, "early", [partial]),
                metrics.outcome(probe, "absent", [])]
        result = metrics.rates(rows)
        self.assertEqual((0, .5, 1, 0), tuple(result[k] for k in ("hit1", "hit3", "early", "absent")))
        self.assertEqual([149, 200], [p for _, _, p in metrics.trials([probe], 200)])

    def test_safety_sweep_catches_stale_results_after_rewind(self):
        from evals.longform.run import evaluate
        from learning.segments import Segment

        class Stale:
            def search(self, query, pause):
                if pause == 99.999:
                    return [dict(start=95, end=100, text="future")]
                return []

        labels = dict(lesson="tree", probes=[dict(lang="en", query="water", evidence=[150, 155])])
        with self.assertRaisesRegex(RuntimeError, "Leak"):
            evaluate(Stale(), [Segment("tree", 95, 98, 100, "future")], labels, 200, {100})
