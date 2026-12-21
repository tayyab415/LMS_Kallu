import hashlib
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from learning import nextstep
from learning.server import create_app, COOKIE
from learning.pace import Pace, GroupPace
from evals.nextstep.challenge.fit import stream

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "evals/nextstep/challenge"


class TimingTests(TestCase):
    def test_unknown_future_wait_cannot_change_any_feature(self):
        for kind in (Pace, GroupPace):

            def features(when, target):
                events = [(0, 1, 8, 1), (1, 1, 4, 6), (2, 1, 5, 16), (3, 1, target, when)]
                return next(
                    model.timed_features(h, t, [4, 5, 8])
                    for _, _, _, model, h, t in stream(events, 3, factory=kind)
                )

            self.assertEqual(features(17, 4), features(200000, 8))

    def test_tied_events_share_a_history(self):
        events = [(0, 8, 1, 1), (1, 8, 3, 2), (2, 8, 5, 2), (3, 8, 7, 4)]
        features = []
        for n, u, item, model, h, t in stream(events, 1, factory=GroupPace):
            features.append(model.timed_features(h, t, [1, 3, 5, 7]))
            if n == 3:
                self.assertEqual(model.group_counts[0, 1], {3: 1, 5: 1})
                self.assertEqual(model.group_counts[0, 3], {})
        self.assertEqual(features[0], features[1])
        self.assertNotEqual(features[1], features[2])

    def test_clock_offset_and_snapshot_isolation(self):
        def run(offset):
            saved = {}

            def snapshot(u, m, h, t):
                saved[u] = m.timed_features(h, t, [1, 2, 3])

            events = [
                (0, 1, 3, 1 + offset),
                (1, 2, 1, 2 + offset),
                (2, 2, 3, 3 + offset),
                (3, 1, 1, 4 + offset),
            ]
            result = []
            for n, u, _, m, h, t in stream(events, 1, save=snapshot, factory=GroupPace):
                result.append(saved[1])
            self.assertEqual(result[0], result[-1])
            return result

        self.assertEqual(run(0), run(1_000_000))

    def test_missing_and_nonmonotonic_clocks_use_fallback(self):
        for times in [[None, 8, 11], [18, 12, 13], [1, 2, None]]:
            self.assertIsNone(nextstep._timed_order(["a", "b", "c"], times, ["a", "b"]))
        with patch.object(nextstep, "_paced_model", return_value=None):
            self.assertIsNone(nextstep._timed_order(["a", "b", "c"], [2, 4, 5], ["a", "b"]))

    def test_clock_is_local_and_opt_out_clears_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = [1000]
            app = create_app(tmp, clock=lambda: now[0])
            client = app.test_client()
            client.get("/api/state")

            def visit(lid, start, stop):
                res = client.post(
                    "/api/view",
                    json=dict(lesson=lid, position=stop, ranges=[[start, stop]], when=999999),
                )
                self.assertEqual(res.status_code, 200)
                now[0] += 10

            visit("contours", 9, 10)
            visit("contours", 10, 12)
            visit("phases", 13, 14)
            visit("mixing", 7, 8)
            token = client.get_cookie(COOKIE).value
            row = app.extensions["records"].get(token)
            self.assertEqual([r["when"] for r in row["activity"][-4:]], [1000, 1010, 1020, 1030])
            self.assertIsNotNone(nextstep._paced_model())
            with patch.object(nextstep, "_trees", side_effect=AssertionError("unexpected fallback")):
                data = client.get("/api/state").get_json()
                self.assertEqual(set(data["nextCourses"]), {"maps", "sky", "optics"})
                self.assertNotIn("activity", data)
            client.post("/api/profile", json=dict(name="", signals=False, interests=[]))
            visit("phases", 14, 16)
            self.assertEqual(app.extensions["records"].get(token)["activity"], [])
            self.assertEqual(client.get("/api/state").get_json()["nextCourses"], [])

    def test_fixed_artifacts(self):
        lock = json.loads((HERE / "lock.json").read_text())
        for path, expected in lock["files"].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), expected, path)
        results = json.loads((HERE / "recount.json").read_text())
        self.assertEqual(results["scores"]["pace"]["n"], 41175)
        for key in ("n", "hit1", "hit3", "hit10"):
            self.assertEqual(
                results["scores"]["pace"][key],
                sum(results["groups"][s]["pace"][key] for s in ["first", "repeat"]),
            )
