"""The independent audit of the combined branch: one test per finding fixed on the server."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from learning import learner, live, nextstep, teacher
from learning.materials import BANK
from learning.server import COOKIE, create_app

SHOWN = "X-Orbit-Shown"
DRAFT = dict(question="Old?", choices=["a", "b", "c"], answer=1, explanation="E", quote="q", topic=0,
             origin="ai-draft")


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = 1_800_000_000.0
        self.app = create_app(Path(tmp.name), finder=None, teacher_code="246810", clock=lambda: self.now)
        self.records = self.app.extensions["records"]
        self.content = self.app.extensions["staff"].content
        self.c = self.app.test_client()
        self.c.get("/api/state")

    def send(self, method, route, status, payload=None, shown=None):
        r = self.c.open("/api/" + route, method=method, json=payload,
                        headers={SHOWN: shown} if shown else None)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def get(self, route, status=200):
        return self.send("GET", route, status)

    def post(self, route, status=200, shown=None, **payload):
        return self.send("POST", route, status, payload, shown)

    def token(self):
        return self.c.get_cookie(COOKIE).value

    def record(self):
        return self.records.get(self.token())

    def ravi(self, lang="en"):
        """Ravi has watched winds in full."""
        self.post("persona", id="ravi")
        return self.post("language", lang=lang)

    def quiz(self, status=200, **more):
        return self.post("study", status, **dict(dict(lesson="winds", kind="quiz", topic=0, at=8), **more))

    def wrong(self, key="winds.0.quiz"):
        return (BANK[key]["answer"] + 1) % 3

    def staff(self):
        self.post("teacher/enter", code="246810")

    # Finding 2: the question and its stamp come from one read.
    def refused(self, key, action, before, task):
        self.assertEqual("approved" if action == "edit" else "rejected", self.content.look(key)[1])
        closed = self.post("check", 400, id=task["id"], choice=BANK["winds.0.quiz"]["answer"])
        self.assertEqual("item_withdrawn", closed["code"])
        self.assertEqual(before, self.record()["attempts"])
        # Once refused it is closed for good, even if the teacher approves the same words again.
        self.assertNotIn(task["id"], self.record()["pending"])
        if action == "reject":
            self.content.decide(key, "approve", None, None, self.now)
        again = self.post("check", 400, id=task["id"], choice=BANK["winds.0.quiz"]["answer"])
        self.assertEqual("check_closed", again["code"])
        self.assertEqual(before, self.record()["attempts"])

    def decided_while_read(self, key, action, changes):
        """The teacher's decision lands as soon as the question has been read for this learner.

        The request reads the first question inside a write to the learner's record, so the
        earliest moment is the end of that write.
        """
        real, writes = self.records.edit, []

        @contextmanager
        def edit(token, **more):
            writes.append(token)
            with real(token, **more) as data:
                yield data
            if len(writes) == 1:
                self.content.decide(key, action, changes, None, self.now)
        self.records.edit = edit
        before = self.record()["attempts"]
        task = self.quiz()
        self.records.edit = real
        self.assertEqual(2, len(writes))
        self.refused(key, action, before, task)

    def test_a_question_rejected_while_it_is_read_earns_nothing(self):
        self.ravi()
        self.decided_while_read("winds.0.quiz", "reject", None)

    def test_a_question_reworded_while_it_is_read_earns_nothing(self):
        self.ravi()
        self.decided_while_read("winds.0.quiz", "edit", dict(question="Reworded?"))

    def test_a_follow_up_rejected_while_it_is_read_earns_nothing(self):
        self.ravi()
        self.post("check", id=self.quiz()["id"], choice=self.wrong())
        # The follow-up is read between the two writes. The rejection lands right after that read.
        key, real, before = "winds.0.recheck", self.content.look, self.record()["attempts"]
        write, writing = self.records.edit, []

        @contextmanager
        def edit(token, **more):
            writing.append(token)
            with write(token, **more) as data:
                yield data
            writing.pop()

        def look(*args):
            found = real(*args)
            if args[0] == key and not writing:
                self.content.look = real
                self.content.decide(key, "reject", None, None, self.now)
            return found
        self.records.edit, self.content.look = edit, look
        task = self.quiz()
        self.records.edit = write
        self.assertTrue(task["followUp"])
        self.refused(key, "reject", before, task)

    # Finding 3: decisions saved before the evidence quote was covered still hold.
    def test_an_earlier_decision_survives_the_upgrade(self):
        key, legacy = "talk.0.quiz", teacher.fingerprint(DRAFT, teacher.REVIEWED[:-1])
        self.assertNotEqual(legacy, teacher.fingerprint(DRAFT))
        content = teacher.Content(self.records, {key: DRAFT})
        content.decide(key, "edit", dict(question="Better?"), None, 1)
        content.decide(key, "reject", None, "Wrong", 2)
        stored = lambda: json.loads(teacher.run(self.records, "SELECT changes FROM reviews WHERE key=?", (key,))[0][0])
        old = lambda of: teacher.run(self.records, "UPDATE reviews SET changes=? WHERE key=?", (json.dumps(
            dict(question="Better?", _of=of)), key))
        decided = (dict(DRAFT, question="Better?"), "rejected", dict(question="Better?"))
        # An earlier row is carried over when the app starts, and holds from then on.
        old(legacy)
        content.upgrade()
        self.assertEqual(teacher.fingerprint(DRAFT), stored()["_of"])
        self.assertEqual(decided, content.look(key))
        with self.assertRaises(teacher.InputError):
            content.item("study", key, "en")
        # From then on a rebuilt quote needs a new decision, like any other reviewed part.
        for change in (dict(quote="another moment"), dict(answer=0)):
            rebuilt = teacher.Content(self.records, {key: dict(DRAFT, **change)})
            rebuilt.upgrade()
            self.assertEqual((dict(DRAFT, **change), "draft", {}), rebuilt.look(key), change)
        self.assertEqual(decided, content.look(key))
        # An earlier row is not carried over to an item whose reviewed parts were rebuilt,
        old(legacy)
        rebuilt.upgrade()
        self.assertEqual(legacy, stored()["_of"])
        self.assertEqual("draft", rebuilt.look(key)[1])
        # and it waits, unchanged, for a run that has its item: a lecture pack may be switched off.
        teacher.Content(self.records, {}).upgrade()
        self.assertEqual(legacy, stored()["_of"])
        content.upgrade()
        self.assertEqual(decided, content.look(key))
        # A decision made on some other content is never taken for this one.
        old("0" * 64)
        content.upgrade()
        self.assertEqual((DRAFT, "draft", {}), content.look(key))

    def test_the_app_carries_earlier_decisions_over_when_it_starts(self):
        key = "winds.0.quiz"
        self.content.decide(key, "reject", None, "Wrong", 1)
        legacy = teacher.fingerprint(BANK[key], teacher.REVIEWED[:-1])
        teacher.run(self.records, "UPDATE reviews SET changes=? WHERE key=?", (json.dumps(dict(_of=legacy)), key))
        self.assertEqual("approved", self.content.look(key)[1])  # not read as a decision until carried over
        again = create_app(Path(self.records.database).parent, finder=None, teacher_code="246810")
        self.assertEqual("rejected", again.extensions["staff"].content.look(key)[1])
        self.assertEqual("rejected", self.content.look(key)[1])

    # Finding 4: a question issued before stamps existed cannot earn credit unchecked.
    def issued_earlier(self, **change):
        self.ravi()
        task = self.quiz()
        with self.records.edit(self.token()) as data:
            saved = data["pending"][task["id"]]
            for field in ("key", "stamp"):
                saved.pop(field)
            saved.update(change)
        return task

    def test_a_question_issued_before_the_upgrade_earns_nothing(self):
        for change in (dict(), dict(counts=False, variant=2), dict(key="winds.0.quiz")):
            with self.subTest(change=change):
                self.setUp()
                task = self.issued_earlier(**change)
                before = self.record()["attempts"]
                closed = self.post("check", 400, id=task["id"], choice=BANK["winds.0.quiz"]["answer"])
                self.assertEqual("item_withdrawn", closed["code"])
                self.assertEqual(before, self.record()["attempts"])
                self.assertEqual({}, self.record()["pending"])

    def test_extra_practice_issued_before_the_upgrade_still_closes(self):
        task = self.issued_earlier(counts=False)
        before = self.record()["attempts"]
        done = self.post("check", id=task["id"], choice=BANK["winds.0.quiz"]["answer"])
        self.assertEqual((True, False), (done["correct"], done["counts"]))
        self.assertEqual(before, self.record()["attempts"])

    # Finding 5: the record a tab is showing is checked again inside the write.
    def test_a_start_fresh_that_lands_mid_request_is_not_overwritten(self):
        shown = self.get("state")["shown"]
        real = self.records.edit

        def racing(token, **more):
            # Another tab starts this student afresh after this request's first check.
            self.records.edit = real
            with real(token) as data:
                data["epoch"] = "started-afresh"
            return real(token, **more)
        for route, payload in (("language", dict(lang="hi")),
                               ("profile", dict(name="Changed", signals=True, interests=[])),
                               ("view", dict(lesson="phases", position=4, ranges=[[0, 4]])),
                               ("reset", dict(confirm=True))):
            with self.subTest(route=route):
                self.records.edit = real
                with real(self.token()) as data:
                    data["epoch"] = "as-shown"
                shown = self.get("state")["shown"]
                before = self.record()
                self.records.edit = racing
                refused = self.post(route, 409, shown, **payload)
                self.assertEqual("persona_changed", refused["code"])
                self.assertEqual(dict(before, epoch="started-afresh"), self.record())
        self.records.edit = real

    def test_a_tab_left_behind_cannot_restore_the_sample(self):
        old = self.get("state")["shown"]
        self.post("reset", confirm=True)
        cleared = self.record()
        refused = self.post("persona", 409, old, id="asha", restore=True)
        self.assertEqual("persona_changed", refused["code"])
        self.assertEqual(cleared, self.record())
        now = self.get("state")["shown"]
        self.assertNotEqual(old, now)
        self.assertTrue(self.post("persona", 200, now, id="asha", restore=True)["sample"])
        # A tab still showing Asha cannot restore Ravi over the top of his own work either.
        asha = self.get("state")["shown"]
        self.ravi("hi")
        ravi = self.record()
        self.assertEqual("persona_changed", self.post("persona", 409, asha, id="ravi", restore=True)["code"])
        self.assertEqual(ravi, self.record())

    def test_a_tab_left_behind_cannot_restore_the_other_student_mid_request(self):
        self.ravi()
        self.post("reset", confirm=True)
        self.post("profile", name="Keep this", signals=True, interests=[])
        ravi = self.token()
        self.post("persona", id="asha")
        shown, real = self.get("state")["shown"], self.records.edit

        def racing(token, **more):
            # Asha is started afresh in another tab after this request's first check.
            self.records.edit = real
            with real(self.token()) as data:
                data["epoch"] = "started-afresh"
            return real(token, **more)
        self.records.edit = racing
        refused = self.post("persona", 409, shown, id="ravi", restore=True)
        self.records.edit = real
        self.assertEqual("persona_changed", refused["code"])
        self.assertEqual("Keep this", self.records.get(ravi)["name"])
        # The tab's current view can still restore him.
        self.assertTrue(self.post("persona", 200, self.get("state")["shown"], id="ravi", restore=True)["sample"])

    # Finding 7: two decisions made at once land one after the other.
    def test_an_edit_made_at_once_cannot_bring_back_a_rejected_item(self):
        key = "talk.0.quiz"
        content = teacher.Content(self.records, {key: DRAFT})
        content.decide(key, "approve", None, None, 1)
        reading, real = threading.Event(), content.look

        def slow(*args):
            found = real(*args)
            if threading.current_thread().name == "edit":
                # The edit has read "approved" and has not written yet.
                reading.set()
                time.sleep(.3)
            return found
        content.look = slow
        edit = threading.Thread(name="edit", target=content.decide,
                                args=(key, "edit", dict(question="Better?"), None, 2))
        edit.start()
        self.assertTrue(reading.wait(5))
        content.decide(key, "reject", None, "Wrong", 3)
        edit.join(5)
        content.look = real
        self.assertEqual((dict(DRAFT, question="Better?"), "rejected", dict(question="Better?")), content.look(key))

    # Finding 11: a hidden course can outlive the catalogue it came from.
    def test_a_hidden_course_that_no_longer_exists_is_dropped(self):
        with self.records.edit(self.token()) as data:
            data["hidden"] = ["maps", "coding"]
        state = self.get("state")
        self.assertEqual(["maps"], state["hidden"])
        self.assertTrue(all(any(c["id"] == cid for c in state["courses"]) for cid in state["hidden"]))

    # Finding 12: answers are counted under the wording they were given to.
    def test_answers_to_an_earlier_wording_are_counted_apart(self):
        self.ravi()
        self.staff()
        row = lambda: next((t for t in self.get("teacher/class")["topics"]
                            if (t["lesson"], t["topic"]) == ("winds", 0)), None)
        item = lambda: next(i for i in self.get("teacher/questions?lesson=winds")["chapters"][0]["items"]
                            if i["kind"] == "quiz")
        self.assertIsNone(row())
        self.assertEqual(dict(answered=0, correct=0, byChoice=[0, 0, 0], earlierWording=0), item()["stats"])
        choice = self.wrong()
        self.post("check", id=self.quiz()["id"], choice=choice)
        # The teacher rewords the choices. The answer above keeps the words it was given to.
        said = BANK["winds.0.quiz"]["choices"][choice]
        self.post("teacher/review", key="winds.0.quiz", action="edit", changes=dict(choices=["One", "Two", "Three"]))
        self.assertEqual(dict(choice=choice, count=1, text=said), row()["commonWrong"])
        self.assertEqual(dict(answered=1, correct=0, byChoice=[0, 0, 0], earlierWording=1), item()["stats"])
        # A second student picks the same position under the new words: another answer, not the same one.
        with self.records.edit(self.token()) as data:
            first = next(a for a in data["attempts"] if a.get("choiceText") == said)
            data["attempts"].append(dict(first, choiceText=["One", "Two", "Three"][choice],
                                         asked=teacher.asked(self.content.look("winds.0.quiz")[0])))
        self.assertEqual(1, row()["commonWrong"]["count"])
        counted = [0, 0, 0]
        counted[choice] = 1
        self.assertEqual(dict(answered=2, correct=0, byChoice=counted, earlierWording=1), item()["stats"])

    def test_a_reworded_question_counts_its_earlier_answers_apart(self):
        self.ravi()
        self.staff()
        item = lambda: next(i for i in self.get("teacher/questions?lesson=winds")["chapters"][0]["items"]
                            if i["kind"] == "quiz")
        choice = self.wrong()
        self.post("check", id=self.quiz()["id"], choice=choice)
        counted = [0, 0, 0]
        counted[choice] = 1
        self.assertEqual(dict(answered=1, correct=0, byChoice=counted, earlierWording=0), item()["stats"])
        # Only the question changes. The choices read the same, but it is another question now.
        self.post("teacher/review", key="winds.0.quiz", action="edit", changes=dict(question="Reworded?"))
        self.assertEqual(dict(answered=1, correct=0, byChoice=[0, 0, 0], earlierWording=1), item()["stats"])
        # A reworded explanation is not what the learner answered: the answer stays in the bars.
        self.setUp()
        self.ravi()
        self.staff()
        self.post("check", id=self.quiz()["id"], choice=choice)
        self.post("teacher/review", key="winds.0.quiz", action="edit", changes=dict(explanation="Because."))
        self.assertEqual(dict(answered=1, correct=0, byChoice=counted, earlierWording=0), item()["stats"])

    def test_teacher_counts_come_from_one_read_of_the_decisions(self):
        self.ravi()
        self.staff()
        self.post("check", id=self.quiz()["id"], choice=self.wrong())
        real, calls = self.content.look, []

        def look(key, saved=None):
            calls.append(saved is not None)
            return real(key, saved)
        self.content.look = look
        self.get("teacher/questions?lesson=winds")
        self.content.look = real
        # Each lookup uses the snapshot read at the start, so an edit cannot land between two of them.
        self.assertGreater(len(calls), 8)
        self.assertTrue(all(calls), calls.count(False))

    # Finding 14: the order skips the courses the dashboard's list does not show.
    def test_a_library_course_takes_no_place_in_the_order(self):
        data = self.record()
        courses = learner.dashboard(data, self.now)["courses"]
        joined = [c for c in courses if c["enrolled"]]
        self.assertGreaterEqual(len(joined), 2)
        usual = nextstep.ranked(data, courses, self.now)
        self.assertTrue(usual[0])
        lecture = dict(joined[0], id="coding", kind="lecture", path=["loops"])
        self.assertEqual(usual, nextstep.ranked(data, courses + [lecture], self.now))
        # With one course of the films left, there is nothing to put in order.
        self.assertEqual(([], None), nextstep.ranked(data, joined[:1] + [lecture], self.now))

    # Finding 15: a visit to a YouTube lecture is a played stretch inside a listed section.
    def visits(self, lid):
        return [e for e in self.record()["activity"] if (e["type"], e["lesson"]) == ("watch", lid)]

    def test_a_lecture_intro_is_not_a_visit(self):
        lesson = learner.LESSONS["lt-basics"]
        opens = lesson["chapters"][0]["start"]
        self.assertGreater(opens, 30)
        self.post("path", course="laplace", budget=None, answers={})
        saved = self.post("view", lesson="lt-basics", position=30, ranges=[[0, 30]])
        self.assertEqual(0, saved["seconds"])
        self.assertEqual([], self.visits("lt-basics"))
        saved = self.post("view", lesson="lt-basics", position=opens + 20, ranges=[[opens, opens + 20]])
        self.assertEqual(20, saved["seconds"])
        self.assertEqual(1, len(self.visits("lt-basics")))

    def test_a_save_that_arrives_twice_or_late_changes_nothing(self):
        self.post("reset", confirm=True)
        for course in ("laplace", "sky"):
            self.post("path", course=course, budget=None, answers={})
        opens = learner.LESSONS["lt-basics"]["chapters"][0]["start"]
        for lid, start, other in (("lt-basics", opens, "phases"), ("rotation", 0, "eclipse")):
            with self.subTest(lesson=lid):
                first = dict(lesson=lid, position=start + 7, ranges=[[start, start + 7]], play="one", n=1,
                             events=[dict(type="pause", value=start + 7)])
                self.assertEqual(7, self.post("view", **first)["seconds"])
                grown = self.post("view", lesson=lid, position=start + 9, ranges=[[start, start + 9]], play="one", n=2)
                self.assertEqual((start + 9, 9), (grown["position"], grown["seconds"]))
                self.post("view", lesson=other, position=6, ranges=[[0, 6]], play="other", n=1)
                before = self.record()
                # The first save again, late. Nothing moves: not the resume point, not the visits.
                late = self.post("view", **first)
                self.assertEqual((start + 9, 9), (late["position"], late["seconds"]))
                self.assertEqual(before, self.record())
                # The learner comes back and plays the very same seven seconds: a visit.
                count = len(self.visits(lid))
                self.post("view", **dict(first, play="two", events=[dict(type="replay", value=start)]))
                self.assertEqual(count + 1, len(self.visits(lid)))
                self.assertEqual(["watch", "replay"], [e["type"] for e in self.record()["activity"][-2:]])
                # So is the same stretch again later in the same opening.
                self.post("view", lesson=other, position=6, ranges=[[0, 6]], play="other", n=2)
                self.post("view", **dict(first, n=3, events=[]))
                self.assertEqual(count + 2, len(self.visits(lid)))
        # The numbers of the last few openings are kept, not every one ever seen.
        for i in range(8):
            self.post("view", lesson="phases", position=3, ranges=[], play=f"p{i}", n=1)
        self.assertEqual({f"p{i}": 1 for i in range(4, 8)}, self.record()["progress"]["phases"]["saves"])
        for bad in (dict(play="one"), dict(n=1), dict(play="", n=1), dict(play="x" * 41, n=1), dict(play="one", n=0),
                    dict(play="one", n=True), dict(play=1, n=1), dict(play="one", n=1.5)):
            self.post("view", 400, lesson="phases", position=3, ranges=[], **bad)
        # A player that sends no numbers is taken at its word, as before.
        self.assertEqual(3, self.post("view", lesson="phases", position=3, ranges=[[0, 3]])["position"])

    # Finding 17: only an item the teacher edited is called edited.
    def test_only_an_edited_item_is_called_edited(self):
        self.ravi("hi")
        task = self.quiz()
        self.assertEqual(("hi", False), (task["lang"], task["edited"]))
        done = self.post("check", id=task["id"], choice=BANK["winds.0.quiz"]["answer"])
        self.assertEqual(("hi", False), (done["lang"], done["edited"]))
        help_ = self.post("study", lesson="winds", kind="explain", topic=0, at=8, video=False)
        self.assertEqual(("hi", False), (help_["lang"], help_["edited"]))
        self.setUp()
        self.ravi("hi")
        self.staff()
        self.post("teacher/review", key="winds.0.quiz", action="edit", changes=dict(question="Reworded?"))
        task = self.quiz()
        self.assertEqual(("Reworded?", "en", True), (task["question"], task["lang"], task["edited"]))
        done = self.post("check", id=task["id"], choice=BANK["winds.0.quiz"]["answer"])
        self.assertEqual(("en", True, True), (done["lang"], done["edited"], done["counts"]))

    # Finding 8: the teacher's replay needs to know where a lecture plays from.
    def test_the_teacher_is_told_where_a_lecture_plays_from(self):
        self.staff()
        lecture = self.get("teacher/questions?lesson=lt-basics")["lesson"]
        self.assertEqual(("youtube", learner.LESSONS["lt-basics"]["source"]["video"]),
                         (lecture["source"]["kind"], lecture["source"]["video"]))
        self.assertIsNone(self.get("teacher/questions?lesson=winds")["lesson"]["source"])

    # Review of the pull request: a class just booked has the shape of one read back later.
    def test_a_booked_class_comes_back_whole(self):
        self.staff()
        booked = self.post("teacher/sessions", title="Class", course="maps", start="2027-01-20T10:00",
                           minutes=45, provider="zoom")
        self.assertEqual(dict(present=0, roster=2, unmatched=0, rows=[]), booked["attendance"])
        self.assertEqual([booked], self.get("teacher/sessions")["sessions"])
        self.assertEqual([booked], self.get("teacher/class")["sessions"])

    # Second audit: attendance names.
    def test_a_different_surname_is_a_different_person(self):
        def matched(report, roster):
            people = [dict(name=name) for name in report]
            live.match(people, roster)
            return [p["student"] for p in people]
        self.assertEqual([None], matched(["Asha Kapoor"], dict(a="Asha Rao")))
        self.assertEqual(["a"], matched(["Asha"], dict(a="Asha Rao")))
        self.assertEqual(["a"], matched(["Asha Rao"], dict(a="Asha")))
        self.assertEqual(["a"], matched(["asha  RAO"], dict(a="Asha Rao", b="Asha Kapoor")))
        self.assertEqual([None], matched(["Asha"], dict(a="Asha Rao", b="Asha Kapoor")))
        self.assertEqual(["a"], matched(["Ash (Asha Rao)"], dict(a="Asha Rao")))

    def test_two_people_with_one_display_name_stay_two(self):
        head = "Name (Original Name),User Email,Join Time,Leave Time,Duration (Minutes)\n"
        two = live.parse("zoom", head + "Ravi,r1@example.org,10:00,10:02,2\nRavi,r2@example.org,10:00,10:31,31\n")
        self.assertEqual([("Ravi", 2), ("Ravi", 31)], [(p["name"], p["minutes"]) for p in two])
        live.match(two, dict(ravi="Ravi", asha="Asha"))
        self.assertEqual([None, None], [p["student"] for p in two])
        # Nor does a third person with that first name become the student the two could not be.
        three = two + [dict(name="Ravi Kumar")]
        live.match(three, dict(ravi="Ravi", asha="Asha"))
        self.assertEqual([None, None, None], [p["student"] for p in three])
        alone = [dict(name="Ravi Kumar")]
        live.match(alone, dict(ravi="Ravi"))
        self.assertEqual(["ravi"], [p["student"] for p in alone])
        # One person who left and came back is still one row.
        one = live.parse("zoom", head + "Ravi,r1@example.org,10:00,10:02,2\nRavi,R1@example.org,10:05,10:36,31\n")
        self.assertEqual([("Ravi", 33)], [(p["name"], p["minutes"]) for p in one])
        self.assertTrue(all("email" not in str(sorted(p)) for p in two + one))

    def test_a_numbered_name_does_not_end_the_teams_table(self):
        head = "1. Summary\nMeeting title,Class\n\n2. Participants\nName,First Join,Last Leave,In-Meeting Duration\n"
        rows = "Asha,10:00,10:40,40m\n1. Ravi\nMeera,10:00,10:30,30m\n"
        names = lambda text: [(p["name"], p["minutes"]) for p in live.parse("teams", text)]
        self.assertEqual([("Asha", 40), ("1. Ravi", 0), ("Meera", 30)], names(head + rows))
        # A real section heading still ends it: its own header row follows.
        after = "\n3. In-Meeting Activities\nName,Join Time,Leave Time,Duration\nAsha,10:00,10:40,40m\n"
        self.assertEqual([("Asha", 40), ("1. Ravi", 0), ("Meera", 30)], names(head + rows + after))

    # Second audit: saved progress is kept under shipped ids, so they are never free for a lecture pack.
    def test_shipped_ids_stay_reserved_when_the_lectures_are_off(self):
        shipped = json.loads(learner.LECTURES_FILE.read_text())
        ids = {i for c in shipped for i in (c["id"], *(l["id"] for l in c["lessons"]))}
        self.assertEqual(14, len(ids))
        self.assertTrue(ids | set(learner.COURSES) | set(learner.LESSONS) <= learner.RESERVED)
        code = ("from learning import learner; "
                "print('laplace' in learner.RESERVED, 'lt-basics' in learner.RESERVED, 'lt-basics' in learner.LESSONS)")
        off = subprocess.run([sys.executable, "-B", "-c", code], cwd=Path(__file__).resolve().parents[1],
                             env=dict(os.environ, ORBIT_LECTURES="off"), capture_output=True, text=True)
        self.assertEqual("True True False", off.stdout.strip(), off.stderr)

    # Second audit: a long viewing is one visit, and the time away is counted from its latest save.
    def test_time_away_is_counted_from_the_latest_save(self):
        seen = []
        real = nextstep.session.rank_visits

        def rank_visits(stream, h, times, candidates, first, second, now, width=24):
            seen.append((list(h), list(times), now))
            return real(stream, h, times, candidates, first, second, now, width)
        self.addCleanup(setattr, nextstep.session, "rank_visits", real)
        nextstep.session.rank_visits = rank_visits
        start = self.now
        for at, lid, position in ((10, "prism", 5), (20, "contours", 5), (30, "phases", 10), (700, "phases", 25)):
            self.now = start + at
            self.post("view", lesson=lid, position=position, ranges=[[position - 5, position]])
        self.now = start + 701
        state = self.get("state")
        self.assertEqual("session", state["nextCoursesBy"])
        history, times, clock = seen[-1]
        self.assertEqual((["prism", "contours", "phases"], [start + 10, start + 20, start + 30]),
                         (history, [float(t) for t in times]))
        # One second after the last save, not 671 seconds after the visit began.
        self.assertEqual(1, clock - times[-1])


if __name__ == "__main__":
    unittest.main()
