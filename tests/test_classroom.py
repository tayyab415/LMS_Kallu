"""A whole class at once: mock students checked from the teacher's side, mock teachers from the students'.

The first half fills a class with simulated classmates and checks that the teacher reads the
same numbers each student is shown. The second half lets scripted students and a scripted
teacher act in a random order through the HTTP API and checks, after every step, that no
student is served or credited for anything the teacher has not approved as it stands.
"""
from collections import Counter
from pathlib import Path
import random
import tempfile
import unittest

from learning import learner, mockclass, teacher
from learning.server import COOKIE, create_app
from tests.test_teacher import BANNED, keys

DAY = 24 * 60 * 60
CODE = "246810"
# Refusals a student can meet in normal use. Anything else, or any 5xx, fails the run.
EXPECTED = {"not_reached", "no_practice", "save_first", "item_withdrawn", "review_closed", "invalid"}


class Clock:
    def __init__(self):
        self.now = 1_800_000_000.0

    def __call__(self):
        return self.now


def make(case, classmates=0):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    case.clock = Clock()
    case.app = create_app(Path(tmp.name), finder=None, teacher_code=CODE, clock=case.clock,
                          classmates=classmates)
    # A server error should stop the test with its traceback, not hide in a 500.
    case.app.config["PROPAGATE_EXCEPTIONS"] = True
    return case.app.test_client()


def enter(client):
    assert client.post("/api/teacher/enter", json={"code": CODE}).status_code == 200


class Classmates(unittest.TestCase):
    SIZE = 10

    def setUp(self):
        self.c = make(self, self.SIZE)
        enter(self.c)
        self.view = self.c.get("/api/teacher/class").json
        self.base = self.c.get_cookie(COOKIE).value

    def as_student(self, pid):
        """A second browser tab holding that student's own row. Only the two real students have one."""
        tab = self.app.test_client()
        tab.set_cookie(COOKIE, self.base if pid == "asha" else f"{self.base}~{pid}")
        return tab

    def shown_to(self, pid):
        """What that student's own dashboard holds.

        The two real students are asked through their own sessions. A simulated classmate has no
        session to ask, so the learner view is worked out from the stored record.
        """
        if pid in learner.SAMPLES:
            return self.as_student(pid).get("/api/state").json
        record = self.app.extensions["records"].get(f"{self.base}~{pid}")
        return learner.dashboard(record, self.clock(), self.app.extensions["staff"].content.single)

    def test_the_class_is_two_students_and_their_simulated_classmates(self):
        students = self.view["students"]
        self.assertEqual(["asha", "ravi", *map(mockclass.slug, range(self.SIZE))], [s["id"] for s in students])
        self.assertEqual([False, False] + [True] * self.SIZE, [s["simulated"] for s in students])
        self.assertEqual(len(students), len({s["name"].split()[0].casefold() for s in students}))
        self.assertNotIn(self.base, str(self.view))
        # Different habits give different pictures: some have missed topics, some have not started.
        self.assertTrue(any(s["revisit"] for s in students[2:]))
        self.assertTrue(any(s["lastActive"] is None for s in students[2:]))
        self.assertTrue(any(s["own"]["total"] for s in students[2:]))

    def test_a_classmate_is_the_same_on_every_run(self):
        for index in range(self.SIZE):
            self.assertEqual(mockclass.build(index, 2e9), mockclass.build(index, 2e9))
        self.assertEqual(self.view, self.c.get("/api/teacher/class").json)

    def test_the_teacher_reads_the_numbers_each_student_is_shown(self):
        for card in self.view["students"]:
            with self.subTest(student=card["id"]):
                own = self.shown_to(card["id"])
                self.assertFalse(keys(own) & BANNED)
                self.assertEqual(own["summary"], dict(helped=card["helped"], own=card["own"]))
                self.assertEqual([(r["lesson"], r["topic"]) for r in own["review"]["open"]],
                                 [(r["lesson"], r["topic"]) for r in card["revisit"]])
                enrolled = [c for c in own["courses"] if c["enrolled"]]
                self.assertEqual([(c["id"], c["viewed"]) for c in enrolled],
                                 [(c["id"], c["viewed"]) for c in card["enrolled"]])
                self.assertEqual(sum(l["watched"] for c in enrolled for l in c["lessons"]),
                                 card["lessons"]["watched"])

    def test_the_topic_table_adds_up_from_the_students_own_answers(self):
        attempted, wrong, answers = Counter(), Counter(), Counter()
        for card in self.view["students"]:
            detail = self.c.get(f"/api/teacher/student/{card['id']}").json
            attempted.update({(a["lesson"], a["topic"]) for a in detail["attempts"]})
            for a in detail["attempts"]:
                answers[a["lesson"]] += a["kind"] != "entry"
                if not a["correct"] and a["choice"] is not None and a["kind"] != "entry":
                    # Counted by the words chosen, so an older wording is never added to a newer one.
                    wrong[a["lesson"], a["topic"], a["choice"], a["choiceText"]] += 1
        rows = {(r["lesson"], r["topic"]): r for r in self.view["topics"]}
        self.assertEqual(dict(attempted), {key: r["attempted"] for key, r in rows.items()})
        for (lid, topic), row in rows.items():
            self.assertLessEqual(row["passed"] + row["missed"], row["attempted"])
            most = max((n for (l, t, _, _), n in wrong.items() if (l, t) == (lid, topic)), default=0)
            self.assertEqual(most, row["commonWrong"]["count"] if row["commonWrong"] else 0)
        # The question page counts every answer once, under the question it was given to.
        for lid in sorted({lid for lid, _ in rows}):
            page = self.c.get(f"/api/teacher/questions?lesson={lid}").json
            stats = [item["stats"] for ch in page["chapters"] for item in ch["items"]]
            self.assertEqual(answers[lid], sum(s["answered"] for s in stats))
            self.assertTrue(all(sum(s["byChoice"]) + s["earlierWording"] == s["answered"] >= s["correct"]
                                for s in stats))

    def test_a_student_cannot_open_or_see_a_classmate(self):
        tab = self.as_student("asha")
        state = tab.get("/api/state").json
        self.assertEqual(["asha", "ravi"], [p["id"] for p in state["personas"]])
        self.assertEqual(400, tab.post("/api/persona", json={"id": "m01"}).status_code)
        names = [s["name"] for s in self.view["students"][2:]]
        self.assertFalse([name for name in names if name in str(state)])
        self.assertEqual(403, tab.get("/api/teacher/class").status_code)

    def test_a_classmates_row_is_not_a_learner_session(self):
        records = self.app.extensions["records"]
        meera = f"{self.base}~m01"
        before = records.get(meera)
        self.assertEqual("Meera", before["name"].split()[0])
        for suffix in ("m01", "m10", "asha", "ravi~m01", "m01~ravi", ""):
            with self.subTest(suffix=suffix):
                tab = self.app.test_client()
                tab.set_cookie(COOKIE, f"{self.base}~{suffix}")
                # Not a session: nothing can be written with it,
                for route, payload in (("profile", dict(name="Changed", signals=True, interests=[])),
                                       ("language", dict(lang="hi")), ("reset", dict(confirm=True)),
                                       ("view", dict(lesson="phases", position=1, ranges=[[0, 1]]))):
                    reply = tab.post("/api/" + route, json=payload)
                    self.assertEqual((400, "session_missing"), (reply.status_code, reply.json["code"]), route)
                # and reading starts a brand-new student in a brand-new browser session.
                state = tab.get("/api/state").json
                self.assertNotIn("Meera", str(state))
                self.assertNotIn(self.base, tab.get_cookie(COOKIE).value)
        self.assertEqual(before, records.get(meera))
        self.assertEqual(self.view, self.c.get("/api/teacher/class").json)

    def test_attendance_is_matched_across_the_whole_class(self):
        made = self.c.post("/api/teacher/sessions", json=dict(
            title="Revision", course="sky", start="2027-01-11T10:00", minutes=45, provider="zoom")).json
        self.assertEqual(2 + self.SIZE, made["attendance"]["roster"])
        names = [s["name"] for s in self.view["students"]]
        # Zoom's report: someone rejoined, someone was renamed, and one guest is not in the class.
        lines = ["Name (Original Name),Join Time,Leave Time,Duration (Minutes)"]
        lines += [f"{name},10:00,10:45,45" for name in names[:-2]]
        lines += [f"{names[0]},10:50,10:55,5", f"Front row ({names[-2]}),10:01,10:40,39", "Guest speaker,10:00,10:45,45"]
        done = self.c.post(f"/api/teacher/sessions/{made['id']}/attendance",
                           json=dict(provider="zoom", csv="\n".join(lines))).json
        self.assertEqual(["Guest speaker"], done["unmatched"])
        by = {p["student"]: p["minutes"] for p in done["matched"]}
        self.assertEqual({s["id"] for s in self.view["students"][:-1]}, set(by))
        self.assertEqual((50, 39), (by["asha"], by[self.view["students"][-2]["id"]]))
        listed = self.c.get("/api/teacher/sessions").json["sessions"][0]["attendance"]
        self.assertEqual((1 + self.SIZE, 1), (listed["present"], listed["unmatched"]))

    def test_another_browser_has_its_own_class_and_classes(self):
        self.c.post("/api/teacher/sessions", json=dict(
            title="Ours", course="sky", start="2027-01-11T10:00", minutes=30, provider="meet"))
        other = self.app.test_client()
        enter(other)
        theirs = other.get("/api/teacher/class").json
        self.assertEqual([s["id"] for s in self.view["students"]], [s["id"] for s in theirs["students"]])
        self.assertNotEqual(self.base, other.get_cookie(COOKIE).value)
        self.assertEqual([], theirs["sessions"])
        self.assertEqual(1, len(self.c.get("/api/teacher/class").json["sessions"]))


class Interleaved(unittest.TestCase):
    """Two students and one teacher act in a random order. Checked after every step."""
    STEPS = 200

    def setUp(self):
        self.c = make(self)
        enter(self.c)
        self.c.get("/api/state")  # the browser's own learner session
        self.content = self.app.extensions["staff"].content
        films = [learner.COURSES[c] for c in ("sky", "weather")]
        talks = [c for c in learner.CATALOG if any(learner.external(l) for l in c["lessons"])][:1]
        self.courses = films + talks
        self.lessons = [l for c in self.courses for l in c["lessons"]][:8]
        self.seen = Counter()

    def call(self, method, route, **payload):
        r = getattr(self.c, method)("/api/" + route, **({"json": payload} if method == "post" else {}))
        self.assertLess(r.status_code, 500, (route, payload, r.json))
        if r.status_code != 200:
            self.assertEqual(400, r.status_code, (route, payload, r.json))
            self.assertIn(r.json["code"], EXPECTED, (route, payload))
            self.seen[r.json["code"]] += 1
        return r

    def become(self, student):
        r = self.c.post("/api/persona", json={"id": student["id"]})
        self.assertEqual(200, r.status_code, r.json)

    def start(self, pid):
        student = dict(id=pid, reached=Counter(), pending=None, log=[], current={})
        self.become(student)
        self.call("post", "reset", confirm=True)
        self.call("post", "language", lang="en")
        for course in self.courses:
            self.call("post", "path", course=course["id"], budget=None, answers={})
        return student

    def served(self, student, lid, topic, kind, q):
        """A question has just been shown. It must be the teacher's approved wording as it stands."""
        key = f"{lid}.{topic}.{kind}"
        item, status, _ = self.content.look(key)
        self.assertEqual("approved", status, key)
        self.assertEqual((item["question"], item["choices"]), (q["question"], q["choices"]), key)
        self.assertNotIn("answer", q)
        student["pending"] = dict(id=q["id"], key=key, lesson=lid, topic=topic, answer=item["answer"],
                                  stamp=self.content.stamp(key), review=kind == "review")
        self.seen["served " + kind] += 1

    def student_step(self, student, rng):
        self.become(student)
        lesson = rng.choice(self.lessons)
        lid, pending = lesson["id"], student["pending"]
        act = rng.choice(["watch", "watch", "quiz", "quiz", "answer", "answer", "explain", "review", "finish"])
        if act == "watch":
            position = min(learner.length(lesson), student["reached"][lid] + rng.choice([4, 9, 60, 400]))
            saved = self.call("post", "view", lesson=lid, position=position, ranges=[[0, position]])
            if saved.status_code == 200:
                student["reached"][lid] = position
        elif act == "quiz":
            more = {} if rng.random() < .5 else {"topic": rng.randrange(len(lesson["chapters"]))}
            r = self.call("post", "study", lesson=lid, kind="quiz", at=student["reached"][lid], **more)
            if r.status_code == 200:
                self.served(student, lid, r.json["topic"], "recheck" if r.json["followUp"] else "quiz", r.json)
        elif act == "explain":
            topic = rng.randrange(len(lesson["chapters"]))
            r = self.call("post", "study", lesson=lid, kind="explain", at=student["reached"][lid], topic=topic)
            if r.status_code == 200:
                self.assertTrue(self.content.approved(f"{lid}.{topic}.explain"))
                self.assertTrue(r.json["steps"])
                self.seen["explained"] += 1
        elif act == "review":
            self.clock.now += rng.choice([0, DAY, 2 * DAY])
            due = self.call("get", "state").json["review"]["due"]
            if due:
                row = rng.choice(due)
                self.assertTrue(self.content.approved(f"{row['lesson']}.{row['topic']}.review"))
                if rng.random() < .4:
                    self.call("post", "later", lesson=row["lesson"], topic=row["topic"], action="hint")
                r = self.call("post", "later", lesson=row["lesson"], topic=row["topic"], action="start")
                if r.status_code == 200:
                    self.served(student, row["lesson"], row["topic"], "review", r.json)
                    student["pending"]["hint"] = r.json["hint"] is not None
        elif act == "finish":
            state = self.call("get", "state").json
            for check in (ch | {"lesson": l["id"]} for c in state["courses"] for l in c["lessons"]
                          for ch in l["checks"] if ch["canFinish"]):
                r = self.call("post", "review", lesson=check["lesson"], topic=check["topic"])
                if r.status_code == 200:
                    student["current"].pop((check["lesson"], check["topic"]), None)
                    self.seen["closed"] += 1
                break
        elif pending:
            student["pending"] = None
            choice = pending["answer"] if rng.random() < .55 else (pending["answer"] + 1) % 3
            unchanged = self.content.stamp(pending["key"]) == pending["stamp"]
            r = self.c.post("/api/check", json=dict(id=pending["id"], choice=choice))
            if not unchanged:
                # The teacher rejected or reworded it after it was shown: no answer is taken.
                self.assertEqual((400, "item_withdrawn"), (r.status_code, r.json.get("code")), pending)
                self.seen["withdrawn"] += 1
            elif r.status_code == 400:
                # A next-day review can close while its question is open, when the clock moves on.
                self.assertTrue(pending["review"] and r.json["code"] == "review_closed", (pending, r.json))
            else:
                self.assertEqual(200, r.status_code, r.json)
                self.assertEqual((choice == pending["answer"], pending["answer"]), (r.json["correct"], r.json["answer"]))
                if r.json["counts"]:
                    helped = not pending["review"] or r.json["hintUsed"]
                    student["log"].append((pending["lesson"], pending["topic"], r.json["correct"]))
                    student["current"][pending["lesson"], pending["topic"]] = (r.json["correct"], helped)
                    self.seen["counted"] += 1
        state = self.call("get", "state").json
        self.assertFalse(keys(state) & BANNED)
        saved = self.content.saved()
        for l in (l for c in state["courses"] for l in c["lessons"]):
            self.assertEqual(self.content.sections(learner.LESSONS[l["id"]], saved), l["sections"], l["id"])

    def teacher_step(self, students, rng):
        lesson = rng.choice(self.lessons)
        key = f"{lesson['id']}.{rng.randrange(len(lesson['chapters']))}.{rng.choice(list(teacher.KINDS))}"
        open_now = [s["pending"]["key"] for s in students if s["pending"]]
        if open_now and rng.random() < .4:
            # The awkward moment: the teacher changes a question a student is looking at.
            key = rng.choice(open_now)
        action = rng.choice(["approve", "reject", "reject", "edit"])
        more = dict(changes={"question": f"Reworded {rng.randrange(10**6)}: which is right?"}) if action == "edit" else {}
        r = self.c.post("/api/teacher/review", json=dict(key=key, action=action, **more))
        if r.status_code == 403:
            # A sign-in lasts one working day, and the students' reviews have moved the clock on.
            enter(self.c)
            self.seen["signed in again"] += 1
            r = self.c.post("/api/teacher/review", json=dict(key=key, action=action, **more))
        # An explanation has no question to edit, so that edit is refused.
        self.assertIn(r.status_code, (200, 400), (key, action, r.json))
        if r.status_code == 200:
            self.assertEqual({"approve": "approved", "reject": "rejected"}.get(action, r.json["status"]),
                             r.json["status"])
            self.seen["teacher " + action] += 1

    def check_teacher_view(self, students):
        enter(self.c)
        view = self.c.get("/api/teacher/class").json
        for student, card in zip(students, view["students"]):
            detail = self.c.get(f"/api/teacher/student/{card['id']}").json
            # Every counted answer reached the teacher, in order, and nothing else did.
            self.assertEqual(student["log"], [(a["lesson"], a["topic"], a["correct"]) for a in detail["attempts"]])
            tally = {k: dict(passed=0, total=0) for k in ("helped", "own")}
            for correct, helped in student["current"].values():
                row = tally["helped" if helped else "own"]
                row["total"] += 1
                row["passed"] += correct
            self.assertEqual(tally, dict(helped=card["helped"], own=card["own"]), card["id"])
            self.become(student)
            self.assertEqual(self.call("get", "state").json["summary"], tally)

    def test_random_orders_of_students_and_teacher(self):
        for seed in (11, 23):
            with self.subTest(seed=seed):
                rng = random.Random(seed)
                students = [self.start("asha"), self.start("ravi")]
                for _ in range(self.STEPS):
                    if rng.random() < .22:
                        self.teacher_step(students, rng)
                    else:
                        self.student_step(rng.choice(students), rng)
                self.check_teacher_view(students)
        # The run has to have met the cases it is here for.
        for outcome in ("served quiz", "served recheck", "served review", "counted", "withdrawn",
                        "no_practice", "explained", "closed", "teacher edit", "teacher reject"):
            self.assertGreater(self.seen[outcome], 0, (outcome, dict(self.seen)))


class TeacherAndStudentEdges(unittest.TestCase):
    """Single cases the random run reaches only sometimes."""

    def setUp(self):
        self.c = make(self)
        self.c.get("/api/state")
        enter(self.c)
        self.assertEqual(200, self.c.post("/api/persona", json={"id": "ravi"}).status_code)
        self.records = self.app.extensions["records"]

    def post(self, route, status=200, **payload):
        r = self.c.post("/api/" + route, json=payload)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def test_a_withdrawn_first_question_still_leads_to_its_approved_follow_up(self):
        ask = dict(lesson="winds", kind="quiz", at=8)
        first = self.post("study", topic=0, **ask)
        key = self.app.extensions["staff"].content.look("winds.0.quiz")[0]["answer"]
        self.assertFalse(self.post("check", id=first["id"], choice=(key + 1) % 3)["correct"])
        self.post("teacher/review", key="winds.0.quiz", action="reject")
        # Asked for by section, and when Orbit picks the section itself.
        for more in (dict(topic=0), {}):
            again = self.post("study", **ask, **more)
            self.assertEqual((0, True, True), (again["topic"], again["followUp"], again["counts"]))
        answer = self.app.extensions["staff"].content.look("winds.0.recheck")[0]["answer"]
        done = self.post("check", id=again["id"], choice=answer)
        self.assertEqual((True, True), (done["correct"], done["counts"]))
        # With the follow-up withdrawn too, nothing is left to serve for that section.
        self.post("teacher/review", key="winds.0.recheck", action="reject")
        self.assertEqual("no_practice", self.post("study", 400, topic=0, **ask)["code"])

    def test_an_approval_does_not_cover_different_evidence(self):
        item = dict(topic=0, question="Q?", choices=["a", "b", "c"], answer=1, explanation="Because.",
                    quote="The first wording.", origin="ai-draft")
        content = teacher.Content(self.records, {"talk.0.quiz": item})
        self.assertEqual("draft", content.look("talk.0.quiz")[1])
        content.decide("talk.0.quiz", "approve", None, None, self.clock())
        self.assertTrue(content.approved("talk.0.quiz"))
        item["quote"] = "Rebuilt from another moment."
        self.assertEqual("draft", content.look("talk.0.quiz")[1])
        self.assertIsNone(content.stamp("talk.0.quiz"))

    def test_watching_a_finished_lesson_again_is_one_visit(self):
        token = self.c.get_cookie(COOKIE).value
        visits = lambda: [(e["lesson"], e.get("when")) for e in self.records.get(token)["activity"]
                          if e["type"] == "watch"]
        before = visits()
        self.assertEqual("clouds", before[-1][0])
        # Ravi has watched all of "winds". Playing it again adds no time, and is still a visit.
        self.clock.now += 60
        saved = self.post("view", lesson="winds", position=6, ranges=[[0, 6]], play="again", n=1)
        self.assertEqual(learner.LESSONS["winds"]["duration"], saved["seconds"])
        self.assertEqual(before + [("winds", int(self.clock.now))], visits())
        # The same save again, more of the same lesson, and a seek with nothing played add none.
        self.post("view", lesson="winds", position=6, ranges=[[0, 6]], play="again", n=1)
        self.post("view", lesson="winds", position=9, ranges=[[0, 9]], play="again", n=2)
        self.post("view", lesson="baseline", position=12, ranges=[], play="seek", n=1)
        self.assertEqual(len(before) + 1, len(visits()))


if __name__ == "__main__":
    unittest.main()
