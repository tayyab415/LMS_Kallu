"""The second look at the next-step order: what it may read, when it runs, and its frozen evidence."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from learning import nextstep, session
from learning.pace import GroupPace
from learning.server import create_app

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "evals/nextstep/session"
DAY = 86400


def replayed(visits):
    """One learner's visits, [(item, second), ...], fed to a fresh stream."""
    stream, seen, past = session.Session(), [], []
    for item, second in visits:
        stream.update(seen, past, item, second)
        seen.append(item)
        past.append(second)
    return stream, seen, past


VISITS = [("a", 100), ("b", 160), ("a", 900), ("c", 4000), ("b", 4100), ("d", 90000), ("a", 90050)]
READY = ["a", "b", "c", "d", "e"]


class Bands(TestCase):
    def test_the_time_away_falls_in_five_bands(self):
        edges = {0: 0, 599: 0, 600: 1, 3599: 1, 3600: 2, 8 * 3600 - 1: 2, 8 * 3600: 3, 3 * DAY - 1: 3,
                 3 * DAY: 4, 400 * DAY: 4}
        self.assertEqual({gap: session.return_bucket(gap) for gap in edges}, edges)

    def test_only_the_band_of_the_time_away_reaches_the_rows(self):
        stream, h, t = replayed(VISITS)
        first = nextstep._paced_model()[1]

        def rows(away):
            return session.columns(stream, h, t, READY, first, t[-1] + away)

        # Anywhere inside one band: the same rows, to the last digit.
        self.assertEqual(rows(0), rows(599))
        self.assertEqual(rows(3 * DAY), rows(300 * DAY))
        # Across bands only the last ten columns move. The rest read past visits alone.
        (order, near), (again, far) = rows(30), rows(2 * DAY)
        self.assertEqual(order, again)
        self.assertNotEqual(near, far)
        past_only = session.STRICT_COLUMNS
        self.assertEqual([r[:past_only] for r in near], [r[:past_only] for r in far])
        self.assertEqual({len(r) for r in near}, {session.ALL_COLUMNS})

    def test_ranking_reads_and_changes_nothing_else(self):
        stream, h, t = replayed(VISITS)
        first, (width, second) = nextstep._paced_model()[1], nextstep._session_model()
        before = copy.deepcopy((stream.__dict__, h, t))
        one = session.rank_visits(stream, h, t, READY, first, second, t[-1] + 60, width)
        two = session.rank_visits(stream, h, t, READY, first, second, t[-1] + 60, width)
        self.assertEqual(one, two)
        self.assertEqual(sorted(one), sorted(READY))
        self.assertEqual(before, (stream.__dict__, h, t))

    def test_the_second_look_keeps_items_beyond_its_width_in_place(self):
        stream, h, t = replayed(VISITS)
        first, (_, second) = nextstep._paced_model()[1], nextstep._session_model()
        order, _ = stream.timed_features(h, t, READY, 2)
        ranked = session.rank_visits(stream, h, t, READY, first, second, t[-1] + 60, 2)
        self.assertEqual(sorted(ranked[:2]), sorted(order[:2]))
        self.assertEqual(ranked[2:], order[2:])


class Scorer(TestCase):
    def test_a_tree_walk_follows_thresholds_and_sums_leaves(self):
        leaf = lambda i, v: [0, 0., i, i, v]  # noqa: E731
        tree = [[1, .5, 1, 2, 0.], leaf(1, -1.), [0, 3., 3, 4, 0.], leaf(3, 2.), leaf(4, 5.)]
        self.assertEqual(session.walk([9, .5], [tree]), -1.)          # equal goes left
        self.assertEqual(session.walk([3, .6], [tree]), 2.)
        self.assertEqual(session.walk([3.5, .6], [tree, tree]), 10.)
        # Compared at the precision the rows were stored in for fitting.
        self.assertEqual(session.walk([0, .1], [[[1, float.fromhex("0x1.99999ap-4"), 1, 2, 0.], leaf(1, 1.), leaf(2, 2.)]]), 1.)

    def test_the_shipped_model_matches_the_feature_code(self):
        model = json.loads((ROOT / "content/pace-session.json").read_bytes())
        self.assertEqual((model["width"], model["columns"]), (session.WIDTH, session.ALL_COLUMNS))
        self.assertEqual(len(model["trees"]), 300)
        used = {node[0] for tree in model["trees"] for node in tree if node[2] != node[3]}
        self.assertLess(max(used), session.ALL_COLUMNS)
        # The model does lean on the time away, or the study's claim would be about nothing.
        self.assertTrue(used & set(range(session.STRICT_COLUMNS, session.ALL_COLUMNS)))
        for tree in model["trees"]:
            for index, (_, _, left, right, _) in enumerate(tree):
                self.assertTrue(left == right == index or index < left < len(tree) and index < right < len(tree))


class WhenItRuns(TestCase):
    history = [item for item, _ in VISITS]
    times = [second for _, second in VISITS]

    def test_it_needs_a_trustworthy_request_time(self):
        last = self.times[-1]
        self.assertEqual(nextstep._timed(self.history, self.times, READY, last + 30)[1], "session")
        self.assertEqual(nextstep._timed(self.history, self.times, READY, last + .5)[1], "session")
        for now in (None, last - 1, float("inf"), float("nan"), "soon", True):
            order, by = nextstep._timed(self.history, self.times, READY, now)
            self.assertEqual(by, "timing", now)
            self.assertEqual(order, nextstep._timed_order(self.history, self.times, READY))

    def test_without_its_model_or_its_first_ranker_the_old_order_stands(self):
        plain = nextstep._timed(self.history, self.times, READY)
        with patch.object(nextstep, "_session_model", return_value=None):
            self.assertEqual(nextstep._timed(self.history, self.times, READY, self.times[-1] + 30), plain)
        factory, trees = nextstep._paced_model()
        self.assertIs(factory, GroupPace)

        class Other(GroupPace):
            pass

        with patch.object(nextstep, "_paced_model", return_value=(Other, trees)):
            self.assertEqual(nextstep._timed(self.history, self.times, READY, self.times[-1] + 30)[1], "timing")

    def test_a_broken_model_file_is_ignored(self):
        for text in ("", "{}", '{"width":24,"columns":65,"trees":[]}', '{"width":0,"columns":66,"trees":[]}'):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "content").mkdir()
                (Path(tmp) / "content/pace-session.json").write_text(text)
                (Path(tmp) / "learning").mkdir()
                nextstep._session_model.cache_clear()
                try:
                    with patch.object(nextstep, "__file__", str(Path(tmp) / "learning/nextstep.py")):
                        self.assertIsNone(nextstep._session_model(), text)
                finally:
                    nextstep._session_model.cache_clear()
        self.assertIsNotNone(nextstep._session_model())

    def test_the_dashboard_says_which_rule_ordered_the_courses(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = [1000]
            client = create_app(tmp, clock=lambda: now[0]).test_client()
            client.get("/api/state")
            for lesson, start in (("contours", 9), ("phases", 13), ("mixing", 7), ("contours", 11)):
                reply = client.post("/api/view", json=dict(lesson=lesson, position=start + 1, ranges=[[start, start + 1]]))
                self.assertEqual(reply.status_code, 200)
                now[0] += 40
            state = client.get("/api/state").get_json()
            self.assertEqual(state["nextCoursesBy"], "session")
            self.assertEqual(set(state["nextCourses"]), {"maps", "sky", "optics"})
            now[0] += 5 * DAY                       # the same learner, back after five days
            later = client.get("/api/state").get_json()
            self.assertEqual(later["nextCoursesBy"], "session")
            self.assertEqual(set(later["nextCourses"]), {"maps", "sky", "optics"})
            with patch.object(nextstep, "_session_model", return_value=None):
                self.assertEqual(client.get("/api/state").get_json()["nextCoursesBy"], "timing")
            client.post("/api/profile", json=dict(name="", signals=False, interests=[]))
            off = client.get("/api/state").get_json()
            self.assertEqual((off["nextCourses"], off["nextCoursesBy"]), ([], None))


class Evidence(TestCase):
    def test_fixed_artifacts(self):
        lock = json.loads((HERE / "lock.json").read_text())
        for path, expected in lock["files"].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), expected, path)
        for name in ("learning/session.py", "content/pace-session.json", "content/pace.json", "learning/pace.py",
                     "learning/sequence.py", "evals/nextstep/session/ranks.npz", "evals/nextstep/session/test.json"):
            self.assertIn(name, lock["files"])

    def test_the_saved_counts_add_up_and_support_the_claim(self):
        results = json.loads((HERE / "test.json").read_text())
        self.assertEqual((results["rows"], results["learners"]), (41175, 1760))
        for name, row in results["methods"].items():
            self.assertEqual(row["n"], 41175)
            for key in ("n", "hit1", "hit3", "hit10"):
                self.assertEqual(row[key], sum(results["by_visit"][name][part][key] for part in ("first", "repeat")))
        first, second = results["methods"]["first"], results["methods"]["session"]
        self.assertEqual((first["hit1"], first["hit3"], first["hit10"]), (19204, 31640, 38290))
        self.assertEqual((second["hit1"], second["hit3"], second["hit10"]), (21133, 32703, 38631))
        paired = results["paired_vs_first"]["session"]
        self.assertGreater(paired["mrr"]["lo"], 0)
        self.assertGreater(paired["recall10"]["lo"], 0)
        published = results["published"]
        self.assertEqual((published["mrr"], published["recall10"]), (.630, .912))
        self.assertEqual(results["whole_interval_above_published"],
                         second["interval"]["mrr"]["lo"] > .630 and second["interval"]["recall10"]["lo"] > .912)
        self.assertTrue(results["whole_interval_above_published"])

    def test_the_results_file_is_what_the_saved_ranks_give(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy is needed to recount")
        from evals.nextstep.session import recount
        saved = (HERE / "test.json").read_bytes()
        recount.main()                               # raises if the two disagree
        self.assertEqual((HERE / "test.json").read_bytes(), saved)
