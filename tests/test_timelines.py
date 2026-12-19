"""Checks for the local lecture timeline adapter (evals/lecture/timelines.py).

Needs the ignored caches under .local/. Skips when they are absent.
Run: python -m pytest tests/test_timelines.py -q
"""
from __future__ import annotations

import hashlib
import json
import math
import socket
import unittest
from pathlib import Path
from unittest import mock

import evals.lecture.timelines as T

CACHES = [T.LOCAL / p for p in ("teachers", "transfer/source-cache", "workshop-source", "secondpass/cache")]
REGISTRIES = [T.ROOT / p.format(course=c) for p in T.FAMILIES.values() for c in T.COURSES]
FORBIDDEN = {"chapters", "chapter", "title", "text", "visual", "concept", "trap", "skill", "skills",
             "description", "evidence_kind", "requires"}
HAVE_CACHE = all(c.exists() for c in CACHES)


def snapshot(paths):
    out = {}
    for base in paths:
        for f in sorted(Path(base).rglob("*") if Path(base).is_dir() else [Path(base)]):
            if f.is_file():
                st = f.stat()
                out[str(f)] = (st.st_size, st.st_mtime_ns)
    return out


class Guard(dict):
    """A JSON object that fails loudly if annotation fields are read."""

    def __getitem__(self, key):
        if key in FORBIDDEN:
            raise AssertionError(f"read forbidden field {key!r}")
        return super().__getitem__(key)

    def get(self, key, default=None):
        if key in FORBIDDEN:
            raise AssertionError(f"read forbidden field {key!r}")
        return super().get(key, default)


@unittest.skipUnless(HAVE_CACHE, "local caches not present")
class TimelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = snapshot(CACHES + REGISTRIES)

        def no_network(*a, **k):
            raise AssertionError("network use")

        T.lessons.cache_clear()
        T._paths.cache_clear()
        with mock.patch.object(socket, "socket", no_network), \
             mock.patch.object(socket, "create_connection", no_network):
            cls.lessons = T.lessons()
            cls.timelines = T.timelines()
            cls.frames = {lid: [(at, im.mode, im.size) for at, im in T.frames(lid)] for lid in cls.lessons}
            cls.coverage = {r["lesson"]: r for r in T.coverage()}

    def test_thirty_distinct_lectures(self):
        self.assertEqual(len(self.lessons), 30)
        self.assertEqual(len({x["video_id"] for x in self.lessons.values()}), 30)
        self.assertEqual(set(self.timelines), set(self.lessons))

    def test_captions_sorted_bounded_and_clean(self):
        for lid, rows in self.timelines.items():
            d = self.lessons[lid]["duration"]
            self.assertGreater(len(rows), 20, lid)
            self.assertEqual(rows, sorted(rows, key=lambda r: (r["start"], r["end"])), lid)
            for r in rows:
                self.assertEqual(set(r), {"start", "end", "text"})
                self.assertIsInstance(r["start"], float)
                self.assertTrue(0 <= r["start"] < r["end"] <= d, (lid, r))
                self.assertTrue(r["text"] and r["text"] == r["text"].strip() and "\n" not in r["text"])

    def test_full_lecture_not_sections(self):
        # Captions run from the first minute to the final minute of every lecture.
        for lid, rows in self.timelines.items():
            d = self.lessons[lid]["duration"]
            self.assertLess(rows[0]["start"], 60, lid)
            self.assertGreater(rows[-1]["end"], d - 60, lid)

    def test_caption_counts_match_raw_files(self):
        total = sum(len(r) for r in self.timelines.values())
        dropped = sum(sum(c["dropped"].values()) for c in self.coverage.values())
        raw = sum(sum(1 for _ in T._raw_intervals(T._paths(lid)["captions"])) for lid in self.lessons)
        self.assertEqual(total + dropped, raw)
        self.assertEqual(total, 6970)

    def test_interval_policy(self):
        clean = T._clean
        self.assertEqual(clean(-1.0, 2.0, " a\n b ", 10), {"start": 0.0, "end": 2.0, "text": "a b"})
        self.assertEqual(clean(9.0, 12.0, "x", 10), {"start": 9.0, "end": 10.0, "text": "x"})
        self.assertEqual(clean(3.0, 3.0, "x", 10), "non-positive-length")
        self.assertEqual(clean(4.0, 3.0, "x", 10), "non-positive-length")
        self.assertEqual(clean(math.nan, 3.0, "x", 10), "non-finite")
        self.assertEqual(clean(1.0, math.inf, "x", 10), "non-finite")
        self.assertEqual(clean(10.0, 11.0, "x", 10), "outside-lecture")
        self.assertEqual(clean(-3.0, 0.0, "x", 10), "outside-lecture")
        self.assertEqual(clean(1.0, 2.0, "  ", 10), "empty-text")
        self.assertEqual(clean(1.0, 2.0, None, 10), "empty-text")

    def test_trim_overlap_option(self):
        rows = T.timeline("gp-01", trim_overlap=True)
        self.assertTrue(all(a["end"] <= b["start"] or a["start"] == b["start"] for a, b in zip(rows, rows[1:])))
        self.assertTrue(all(r["start"] < r["end"] for r in rows))
        self.assertEqual(len(rows), len(self.timelines["gp-01"]))

    def test_frames_ascending_rgb_and_counted(self):
        total = 0
        for lid, rows in self.frames.items():
            d = self.lessons[lid]["duration"]
            times = [t for t, _, _ in rows]
            self.assertEqual(times, sorted(set(times)), lid)
            self.assertTrue(all(0 <= t < d for t in times), lid)
            self.assertTrue(all(m == "RGB" and s[0] >= 159 and s[1] >= 90 for _, m, s in rows), lid)
            self.assertEqual(len(rows), self.coverage[lid]["frames"], lid)
            total += len(rows)
        self.assertEqual(total, 2428)

    def test_coverage_selection(self):
        by = {}
        for r in self.coverage.values():
            by.setdefault(r["selection"], []).append(r["lesson"])
            if r["selection"] == T.COMPLETE:
                self.assertEqual(r["frames"], r["expected_frames"], r["lesson"])
            else:
                self.assertLess(r["frames"], r["expected_frames"], r["lesson"])
        self.assertEqual({k: len(v) for k, v in by.items()},
                         {T.SECTION_TILES: 6, T.COMPLETE: 12, T.SELECTED_SHEETS: 12})

    def test_frame_times_agree_with_independent_cut(self):
        # An earlier script cut single 3Blue1Brown tiles at index x interval.
        # Our tile at the same time must match it far better than a neighbour slot.
        import numpy as np
        from PIL import Image
        rows = json.loads((T.LOCAL / "teachers/frames/threeblue.json").read_text())
        vid2lid = {v["video_id"]: k for k, v in self.lessons.items()}
        same, near = [], []
        for lid in {vid2lid[r["video"]] for r in rows}:
            fr = dict(T.frames(lid))
            step = T._board("sheets", T._paths(lid)["frames"][1])["interval"]
            for r in (r for r in rows if vid2lid[r["video"]] == lid):
                ref = np.asarray(Image.open(T.LOCAL / "teachers/frames" / r["tile"]).convert("RGB").resize((160, 90)), float)
                diff = lambda t: np.abs(np.asarray(fr[t].resize((160, 90)), float) - ref).mean()
                t = float(r["approx_seconds"])
                same.append(diff(t))
                near.append(min(diff(x) for x in (t - step, t + step) if x in fr))
        self.assertEqual(len(same), 69)
        self.assertLess(np.mean(same), 2.0)
        self.assertGreater(np.mean(near), 3 * np.mean(same))

    def test_never_reads_annotations(self):
        real = T._load

        def guarded(path):
            def wrap(x):
                if isinstance(x, dict):
                    return Guard({k: wrap(v) for k, v in x.items()})
                if isinstance(x, list):
                    return [wrap(v) for v in x]
                return x
            path = Path(path)
            if path.name in ("captions.json", "english_sentence_timings.json") or path.parent.name == "captions":
                return real(path)  # raw caption text is the payload
            return wrap(real(path))

        T.lessons.cache_clear()
        T._paths.cache_clear()
        try:
            with mock.patch.object(T, "_load", guarded):
                self.assertEqual(len(T.timelines()), 30)
                for lid in T.lessons():
                    for _ in T.frames(lid):
                        pass
                T.coverage()
        finally:
            T.lessons.cache_clear()
            T._paths.cache_clear()

    def test_check_passes_and_caches_unchanged(self):
        self.assertEqual(T.check(), [])
        self.assertEqual(snapshot(CACHES + REGISTRIES), self.before)


if __name__ == "__main__":
    unittest.main()
