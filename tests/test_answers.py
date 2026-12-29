"""The next-answer estimate: the shipped model, what this app feeds it, and where it shows."""
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from learning import answers, learner, review
from learning.materials import BANK
from learning.server import COOKIE, create_app

FIXTURE = json.loads((Path(__file__).parent / "fixtures/answers/learners.json").read_text())
DAY = 24 * 60 * 60


def attempt(lesson, topic, correct, when=None, took=None, kind="practice", variant=0, **more):
    a = dict(skill=lesson, correct=correct, kind=kind, lesson=lesson, topic=topic, variant=variant, **more)
    if when is not None:
        a["when"] = when
    if took is not None:
        a["took"] = took
    return a


class Model(unittest.TestCase):
    """The plain-Python scorer against the fitted model's own library, on made-up learners."""

    def replay(self, person, tables):
        me, scores, features = answers.Learner(tables), [], []
        for item, skill, right, ts, start, end, ms in person["rows"]:
            row = me.features(item, skill, ts, start)[0]
            features.append([row[c] for c in answers.model()["columns"]])
            scores.append(answers.score(row))
            me.observe(item, skill, right, ts, start, end, ms)
        return scores, features

    def test_scores_match_the_fitted_model_with_and_without_class_tables(self):
        klass = answers.Tables([(r[0], r[1], r[2], r[6]) for person in FIXTURE["class"] for r in person])
        self.assertEqual(FIXTURE["class_p0"], klass.p0)
        seen = {"class": 0, "none": 0}
        for person in FIXTURE["learners"]:
            scores, features = self.replay(person, klass if person["tables"] == "class" else answers.Tables())
            seen[person["tables"]] += len(scores)
            for i, (mine, theirs) in enumerate(zip(scores, person["scores"], strict=True)):
                self.assertAlmostEqual(theirs, mine, delta=1e-9, msg=(person["tables"], i))
            for mine, theirs in zip(features, person.get("features", []), strict=bool(person.get("features"))):
                for name, a, b in zip(answers.model()["names"], mine, theirs, strict=True):
                    if b is None:
                        self.assertTrue(math.isnan(a), name)
                    else:
                        # The study keeps features at single precision.
                        self.assertAlmostEqual(b, a, delta=1e-6 * max(1, abs(b)), msg=name)
        self.assertGreater(seen["class"], 200)
        self.assertGreater(seen["none"], 200)

    def test_the_model_reads_nothing_this_app_cannot_supply(self):
        m = answers.model()
        self.assertEqual(300, len(m["trees"]))
        names = set(m["names"])
        self.assertLessEqual(names, set(answers.NAMES))
        # No identity of a benchmark question or skill, no hour of a school day, and nothing built
        # from hints, attempt counts, first actions or overlap: none means here what it meant there.
        self.assertFalse(names & {"item", "skill", "hour", "weekday", "last_overlap", "last_first_action"})
        self.assertFalse({n for n in names if "hint" in n or "attempt" in n or "bottom" in n or "retry" in n})
        # A split never reads a column the model does not list.
        self.assertTrue(all(0 <= node[0] < len(m["names"]) for tree in m["trees"] for node in tree))
        self.assertTrue(0 < m["p0"] < 1)

    def test_a_learner_never_fills_a_column_the_model_does_not_list(self):
        me = answers.Learner(answers.Tables())
        me.observe(("a", 0, 0), "a", 1, 100, 100.5, 112.5, 12000.0)
        me.observe(("a", 1, 0), "a", 0, 200, 200.0)
        row = me.features(("a", 2, 0), "a", 5000, 5000.0)[0]
        listed = set(answers.model()["columns"])
        self.assertEqual([], [answers.NAMES[i] for i, v in enumerate(row) if v == v and i not in listed])


class Records(unittest.TestCase):
    """What a record's answers look like to the model."""

    def test_answers_are_read_oldest_first_with_time_taken_when_recorded(self):
        data = dict(attempts=[
            attempt("winds", 0, True, when=5000.0, took=20.0),
            attempt("winds", 1, False, when=2000.0),
            attempt("rain", None, True, when=1000.0, kind="diagnostic"),
        ])
        self.assertEqual([
            (("rain", -1, "entry"), "rain", 1, 1000, 1000.0, None, None),
            (("winds", 1, 0), "winds", 0, 2000, 2000.0, None, None),
            # Shown twenty seconds before it was answered.
            (("winds", 0, 0), "winds", 1, 4980, 4980.0, 5000.0, 20000.0),
        ], answers.rows(data))

    def test_an_undated_answer_takes_the_date_before_it_and_its_time_is_not_read(self):
        data = dict(attempts=[
            attempt("winds", 0, True),
            attempt("winds", 1, True, when=3000.0),
            attempt("winds", 2, False, took=9.0),
        ])
        self.assertEqual([(3000, None), (3000, None), (3000, None)], [(r[3], r[6]) for r in answers.rows(data)])
        self.assertEqual([0, 1, 2], [r[0][1] for r in answers.rows(data)])
        # No date anywhere: the results are still read, in the order saved.
        self.assertEqual([1, 0], [r[2] for r in answers.rows(dict(attempts=[
            attempt("winds", 0, True), attempt("winds", 1, False)]))])

    def test_a_miss_the_learner_moved_on_from_is_still_read(self):
        data = dict(attempts=[attempt("winds", 0, False, when=1.0, dismissed=True), attempt("winds", 1, True, when=2.0)])
        self.assertEqual([(("winds", 0, 0), 0), (("winds", 1, 0), 1)], [(r[0], r[2]) for r in answers.rows(data)])

    def test_a_review_that_reuses_the_one_question_is_that_question(self):
        reused = lambda lid: lid == "lecture"
        self.assertEqual(("lecture", 0, 0), answers.slot("lecture", 0, 2, reused=reused))
        self.assertEqual(("winds", 0, 2), answers.slot("winds", 0, 2, reused=reused))
        self.assertEqual(("winds", 0, "entry"), answers.slot("winds", 0, 0, "diagnostic", reused))

    def test_an_estimate_is_a_chance_and_nothing_without_answers(self):
        self.assertEqual({}, answers.estimates(dict(attempts=[]), [("winds", 0)], 10.0))
        data = dict(attempts=[attempt("winds", 0, True, when=1000.0, took=8.0), attempt("winds", 1, False, when=1100.0)])
        got = answers.estimates(data, [("winds", 0), ("winds", 2)], 1000.0 + DAY)
        self.assertEqual({("winds", 0), ("winds", 2)}, set(got))
        self.assertTrue(all(0 < p < 1 for p in got.values()))
        # A clock behind the last answer is read as the moment of that answer.
        self.assertEqual(answers.estimates(data, [("winds", 0)], 1100.0), answers.estimates(data, [("winds", 0)], 5.0))

    def test_class_tables_come_from_the_other_records_only(self):
        mine = dict(attempts=[attempt("winds", 0, False, when=1000.0)])
        easy = [dict(attempts=[attempt("winds", 0, True, when=float(i), took=5.0)]) for i in range(40)]
        hard = [dict(attempts=[attempt("winds", 0, False, when=float(i), took=5.0)]) for i in range(40)]
        t = answers.tables(easy)
        self.assertEqual((1.0, 40.0), (t.p0, t.item(("winds", 0, 0))[1]))
        self.assertAlmostEqual(math.log1p(5.0), t.item(("winds", 0, 0))[2])
        # A question nobody else answered is of average difficulty, with nothing seen.
        self.assertEqual((1.0, 0.0), t.item(("rain", 0, 0))[:2])
        # No other record: every question is unseen and no usual time is known.
        cold = answers.Tables()
        self.assertEqual((answers.model()["p0"], 0.0), cold.item(("winds", 0, 0))[:2])
        self.assertTrue(math.isnan(cold.item(("winds", 0, 0))[2]))
        section = [("winds", 0)]
        self.assertNotEqual(answers.estimates(mine, section, 2000.0, easy), answers.estimates(mine, section, 2000.0, hard))


class App(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = 1_800_000_000.0
        self.app = create_app(Path(tmp.name), finder=None, teacher_code="246810", clock=lambda: self.now,
                              classmates=3)
        self.records = self.app.extensions["records"]
        self.c = self.app.test_client()
        self.c.get("/api/state")
        self.post("persona", id="ravi")

    def post(self, route, status=200, **payload):
        r = self.c.post("/api/" + route, json=payload)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def get(self, route):
        r = self.c.get("/api/" + route)
        self.assertEqual(200, r.status_code, (route, r.json))
        return r.json

    def record(self):
        return self.records.get(self.c.get_cookie(COOKIE).value)

    def answer(self, topic, seconds, right=True, lesson="winds"):
        """Ravi has watched winds in full. One practice question, answered after `seconds`."""
        q = self.post("study", lesson=lesson, kind="quiz", topic=topic,
                      at=learner.LESSONS[lesson]["chapters"][topic]["end"])
        self.now += seconds
        key = BANK[f"{lesson}.{topic}.quiz"]["answer"]
        return self.post("check", id=q["id"], choice=key if right else (key + 1) % 3)

    def switch(self, on):
        state = self.get("state")
        return self.post("profile", name=state["name"], interests=state["interests"], signals=on)

    def test_the_time_an_answer_took_is_kept_with_it(self):
        self.answer(0, 12.34)
        last = self.record()["attempts"][-1]
        self.assertEqual((12.3, self.now), (last["took"], last["when"]))

    def test_an_answer_after_more_than_an_hour_has_no_time(self):
        self.answer(0, 3601)
        self.assertNotIn("took", self.record()["attempts"][-1])

    def test_a_question_served_before_times_were_kept_has_none(self):
        q = self.post("study", lesson="winds", kind="quiz", topic=0, at=8)
        with self.records.edit(self.c.get_cookie(COOKIE).value) as data:
            del data["pending"][q["id"]]["shown"]
        self.now += 5
        self.post("check", id=q["id"], choice=BANK["winds.0.quiz"]["answer"])
        self.assertNotIn("took", self.record()["attempts"][-1])

    def test_with_activity_off_no_time_is_kept_and_earlier_times_are_cleared(self):
        self.answer(0, 10)
        self.assertIn("took", self.record()["attempts"][-1])
        self.switch(False)
        self.assertFalse([a for a in self.record()["attempts"] if "took" in a])
        self.answer(1, 10)
        self.assertNotIn("took", self.record()["attempts"][-1])

    def test_a_question_open_while_activity_was_off_is_never_timed(self):
        ask = lambda topic: self.post("study", lesson="winds", kind="quiz", topic=topic,
                                      at=learner.LESSONS["winds"]["chapters"][topic]["end"])
        before = ask(0)                      # served with activity on, then switched off
        self.switch(False)
        during = ask(1)                      # served with activity off
        self.assertFalse([t for t in self.record()["pending"].values() if "shown" in t])
        self.switch(True)
        self.now += 9
        for q, topic in ((before, 0), (during, 1)):
            self.post("check", id=q["id"], choice=BANK[f"winds.{topic}.quiz"]["answer"])
            self.assertNotIn("took", self.record()["attempts"][-1])

    def test_a_review_answer_is_timed_too(self):
        state = self.get("state")
        due = state["review"]["due"][0]
        q = self.post("later", lesson=due["lesson"], topic=due["topic"], action="start")
        self.now += 7
        self.post("check", id=q["id"], choice=0)
        last = self.record()["attempts"][-1]
        self.assertEqual(("later", 7.0), (last["kind"], last["took"]))

    def due(self):
        """Three reviews due at once: Ravi's seeded one and two answered a day ago."""
        self.answer(0, 4)
        self.answer(2, 40, right=False)
        self.now += DAY + 60
        return self.get("state")["review"]

    def test_due_reviews_put_a_missed_topic_first_then_the_likeliest_miss(self):
        got = self.due()
        self.assertTrue(got["estimated"])
        keys = [(r["lesson"], r["topic"]) for r in got["due"]]
        self.assertEqual(3, len(keys))
        self.assertEqual(("winds", 2), keys[0])
        data = self.record()
        odds = answers.estimates(data, keys, self.now, reused=learner.reused)
        latest = learner.checks(data)
        self.assertEqual(sorted(keys, key=lambda k: (latest[k]["correct"], round(odds[k], 1))), keys)

    def test_with_activity_off_due_reviews_keep_the_oldest_first_order(self):
        self.due()
        state = self.get("state")
        with mock.patch.object(answers, "estimates", side_effect=AssertionError("no estimate when switched off")):
            got = self.post("profile", name=state["name"], interests=state["interests"], signals=False)["review"]
            self.assertEqual(got, self.get("state")["review"])
        self.assertFalse(got["estimated"])
        self.assertEqual(("winds", 2), (got["due"][0]["lesson"], got["due"][0]["topic"]))
        when = {(a["lesson"], a["topic"]): a.get("when") for a in self.record()["attempts"] if a["kind"] == "practice"}
        rest = [when[r["lesson"], r["topic"]] for r in got["due"][1:]]
        self.assertEqual(2, len(rest))
        self.assertEqual(sorted(rest), rest)

    def test_one_due_review_needs_no_estimate(self):
        with mock.patch.object(answers, "estimates", side_effect=AssertionError("one review has no order")):
            got = self.get("state")["review"]
        self.assertEqual((1, False), (len(got["due"]), got["estimated"]))

    def test_the_order_follows_the_estimate(self):
        """The rule itself, with a fixed estimate: missed first, then lowest chance, then oldest."""
        attempts = [attempt("winds", i, i != 1, when=1000.0 + i) for i in range(3)] + [
            attempt("rain", 0, True, when=900.0)]
        data = dict(attempts=attempts, signals=True)
        lessons = {lid: learner.LESSONS[lid] for lid in ("winds", "rain")}
        odds = {("winds", 0): .52, ("winds", 1): .9, ("winds", 2): .31, ("rain", 0): .49}
        order = lambda got: [(r["lesson"], r["topic"]) for r in got["due"]]
        with mock.patch.object(answers, "estimates", return_value=odds):
            got = learner.due_first(data, data, 1000.0 + 2 * DAY, lessons, learner.checks(data))
        # .52 and .49 are the same to the nearest tenth, so the older of the two goes first.
        self.assertEqual([("winds", 1), ("winds", 2), ("rain", 0), ("winds", 0)], order(got))
        plain = learner.due_first(dict(data, signals=False), data, 1000.0 + 2 * DAY, lessons, learner.checks(data))
        self.assertEqual([("winds", 1), ("rain", 0), ("winds", 0), ("winds", 2)], order(plain))
        self.assertEqual(order(plain), order(review.summary(data, 1000.0 + 2 * DAY, lessons, learner.checks(data))))
        self.assertEqual((True, False), (got["estimated"], plain["estimated"]))

    def test_the_teacher_sees_an_estimate_made_from_the_student_s_own_answers_alone(self):
        self.answer(0, 6)
        self.post("teacher/enter", code="246810")
        with mock.patch.object(answers, "estimates", wraps=answers.estimates) as spy:
            ravi = self.get("teacher/student/ravi")
        # The three simulated classmates are made up. Their answers never reach the estimate.
        self.assertEqual(5, len(self.get("teacher/class")["students"]))
        self.assertEqual((3, {"reused"}), (len(spy.call_args.args), set(spy.call_args.kwargs)))
        self.assertEqual("Ravi", spy.call_args.args[0]["name"])
        topics = {(a["lesson"], a["topic"]) for a in ravi["attempts"]}
        rows = ravi["estimate"]["topics"]
        self.assertEqual(topics, {(r["lesson"], r["topic"]) for r in rows})
        self.assertTrue(all(type(r["inTen"]) is int and 1 <= r["inTen"] <= 9 for r in rows))
        self.assertEqual(sorted(r["inTen"] for r in rows), [r["inTen"] for r in rows])
        self.assertTrue(all(r["title"] for r in rows))
        # The page says how many answers the estimate rests on.
        self.assertEqual(len(ravi["attempts"]), ravi["estimate"]["answers"])

    def test_the_teacher_sees_no_estimate_for_a_student_who_switched_activity_off(self):
        self.switch(False)
        self.post("teacher/enter", code="246810")
        with mock.patch.object(answers, "estimates", side_effect=AssertionError("no estimate when switched off")):
            self.assertIsNone(self.get("teacher/student/ravi")["estimate"])


if __name__ == "__main__":
    unittest.main()
