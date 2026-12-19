"""Checks for the full public storyboard previews (evals/lecture/previews.py).

Needs the ignored caches under .local/, including .local/lecture/previews/.
Skips when they are absent. Run: python -m pytest tests/test_lecture_previews.py -q
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import math
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import evals.lecture.previews as P
import evals.lecture.timelines as T

EARLIER = [T.LOCAL / p for p in ("teachers", "transfer/source-cache", "workshop-source", "secondpass/cache")]
REGISTRIES = [T.ROOT / p.format(course=c) for p in T.FAMILIES.values() for c in T.COURSES]
HAVE = all(c.exists() for c in EARLIER) and P.STORE.exists()
BOARD_KEYS = {"video_id", "yt_duration", "format_id", "width", "height", "columns", "rows", "count",
              "interval_ms", "interval_source", "lesson", "duration", "sheets", "gaps", "compare"}


def snapshot(paths):
    out = {}
    for base in paths:
        for f in sorted(Path(base).rglob("*") if Path(base).is_dir() else [Path(base)]):
            if f.is_file():
                st = f.stat()
                out[str(f)] = (st.st_size, st.st_mtime_ns)
    return out


def clear():
    P._board.cache_clear()
    P._coverage.cache_clear()


def no_network(*a, **k):
    raise AssertionError("network or subprocess use")


@unittest.skipUnless(HAVE, "local caches not present")
class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = snapshot(EARLIER + REGISTRIES)
        clear()
        with mock.patch.object(socket, "socket", no_network), \
             mock.patch.object(socket, "create_connection", no_network), \
             mock.patch.object(subprocess, "run", no_network), \
             mock.patch.object(subprocess, "Popen", no_network):
            cls.lessons = T.lessons()
            cls.frames = {}
            cls.hashes = {}
            for lid in cls.lessons:
                rows = []
                for at, im in P.frames(lid):
                    rows.append((at, im.mode, im.size))
                    if len(rows) <= 2:
                        cls.hashes[(lid, at)] = hashlib.sha256(im.tobytes()).hexdigest()
                cls.frames[lid] = rows
            cls.report = {r["lesson"]: r for r in P.report()}
            cls.problems = P.check()

    def test_all_thirty_complete_fifteen_each(self):
        self.assertEqual(len(self.lessons), 30)
        done = [lid for lid in self.lessons if P.complete(lid)]
        self.assertEqual(len(done), 30)
        by = {c: sum(self.lessons[l]["course"] == c for l in done) for c in ("gp", "threeblue")}
        self.assertEqual(by, {"gp": 15, "threeblue": 15})
        self.assertEqual(self.problems, [])

    def test_every_slot_once_ascending_to_the_end(self):
        total = 0
        for lid, rows in self.frames.items():
            d, step = self.lessons[lid]["duration"], P.interval(lid)
            times = [t for t, _, _ in rows]
            slots = math.ceil(d / step)
            self.assertEqual(times, [k * step for k in range(slots)], lid)
            self.assertGreaterEqual(slots * step, d, lid)
            self.assertLess((slots - 1) * step, d, lid)
            self.assertEqual({m for _, m, _ in rows}, {"RGB"}, lid)
            self.assertEqual(len({s for _, _, s in rows}), 1, lid)
            total += len(rows)
        self.assertEqual(total, 3876)

    def test_intervals_are_the_published_ones(self):
        for lid in self.lessons:
            b = P._board(lid)
            spec = P.STORE / lid / "spec.json"
            if P.source(lid) == "previews":
                self.assertEqual(P.interval(lid), b["interval_ms"] / 1000)
                self.assertEqual(b["interval_source"], "watch-page playerStoryboardSpecRenderer")
            else:
                s = json.loads(spec.read_text())
                self.assertEqual(s["interval_ms"] / 1000, P.interval(lid), lid)
                self.assertTrue(s["matches_timelines"], lid)
            self.assertIn(P.interval(lid), (2.0, 5.0, 10.0))

    def test_complete_lectures_fall_back_to_timelines(self):
        fallback = [lid for lid in self.lessons if P.source(lid) == "cached-complete"]
        self.assertEqual(len(fallback), 12)
        for lid in fallback:
            ours = [(at, im.size) for at, im in P.frames(lid)]
            theirs = [(at, im.size) for at, im in T.frames(lid)]
            self.assertEqual(ours, theirs, lid)
            self.assertFalse((P.STORE / lid / "board.json").exists(), lid)

    def test_new_tiles_equal_earlier_tiles_at_same_slot(self):
        n = 0
        for lid in self.lessons:
            b = P._board(lid)
            if not b:
                continue
            c = b["compare"]
            self.assertGreater(c["tiles"], 0, lid)
            self.assertEqual(c["mad_same"], 0.0, lid)
            self.assertGreater(c["mad_neighbour"], 5.0, lid)
            self.assertEqual(c["earlier_missing_in_new"], [], lid)
            n += c["tiles"]
        self.assertEqual(n, 54 + 217 + 198 + 169 + 178)  # every earlier tile of the 18 lectures
        earlier = {r["lesson"]: r["frames"] for r in T.coverage() if r["selection"] != T.COMPLETE}
        for lid, k in earlier.items():
            self.assertEqual(P._board(lid)["compare"]["tiles"], k, lid)

    def test_checksums_sizes_and_budget(self):
        new = 0
        for lid in self.lessons:
            b = P._board(lid)
            if not b:
                continue
            self.assertEqual(set(b), BOARD_KEYS, lid)
            for s in b["sheets"]:
                data = (T.ROOT / s["file"]).read_bytes()
                self.assertEqual(len(data), s["bytes"])
                self.assertEqual(hashlib.sha256(data).hexdigest(), s["sha256"])
                if s["origin"] == "fetched":
                    self.assertTrue(s["file"].startswith(".local/lecture/previews/" + lid + "/"))
                    new += s["bytes"]
                else:
                    self.assertEqual(s["origin"], "earlier-cache")
                    self.assertTrue(s["file"].endswith(".sprite"))
        on_disk = sum(p.stat().st_size for p in P.STORE.rglob("*") if p.is_file())
        self.assertLessEqual(on_disk, P.LIMIT)
        self.assertLessEqual(new, on_disk)

    def test_tampered_sheet_is_refused(self):
        lid = next(l for l in self.lessons if P.source(l) == "previews")
        b = copy.deepcopy(P._board(lid))
        b["sheets"][0]["sha256"] = "0" * 64
        with self.assertRaises(P.PreviewError):
            list(P._board_frames(lid, b))

    def test_missing_or_duplicated_sheet_is_refused(self):
        lid = next(l for l in self.lessons if P.source(l) == "previews")
        good = json.loads((P.STORE / lid / "board.json").read_text())
        for change in ("drop", "dup"):
            b = copy.deepcopy(good)
            if change == "drop":
                del b["sheets"][1]
            else:
                b["sheets"].insert(1, b["sheets"][1])
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / lid).mkdir()
                (Path(tmp) / lid / "board.json").write_text(json.dumps(b))
                with mock.patch.object(P, "STORE", Path(tmp)):
                    clear()
                    with self.assertRaises(P.PreviewError):
                        P._board(lid)
        clear()

    def test_without_previews_the_eighteen_are_marked_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(P, "STORE", Path(tmp)):
            clear()
            rows = {r["lesson"]: r for r in P.report()}
            bad = sorted(l for l, r in rows.items() if not r["complete"])
            self.assertEqual(len(bad), 18)
            for lid in bad:
                self.assertEqual(rows[lid]["source"], "cached-partial")
                self.assertTrue(rows[lid]["missing"])
            self.assertEqual(P.check(), [])
        clear()

    def test_reads_no_annotations_and_imports_only_allowed_names(self):
        tree = ast.parse(Path(P.__file__).read_text())
        imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                    and n.module == "evals.lecture.timelines" for a in n.names}
        self.assertEqual(imported, {"lessons", "coverage", "frames"})
        strings = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        for word in ("chapters", "title", "visual", "concept", "queries", "description"):
            self.assertNotIn(word, strings)

    def test_earlier_caches_and_registries_untouched(self):
        self.assertEqual(snapshot(EARLIER + REGISTRIES), self.before)


if __name__ == "__main__":
    unittest.main()
