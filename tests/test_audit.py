"""The independent audit of the combined branch: one test per finding fixed on the server."""
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import sqlite3
import threading
import time
import unittest
from unittest import mock

from learning import learner, live, materials, nextstep, teacher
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

    def version(self, student):
        return next(p.get("version") for p in self.get("state")["personas"] if p["id"] == student)

    def restore(self, student, status=200, shown=None, was=None):
        """As the page does it: say which student is on screen and what is saved for each one restored."""
        return self.post("persona", status, shown or self.get("state")["shown"], id=student, restore=True,
                         was=was or {student: self.version(student)})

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

    # Finding 3, and both later audits: a decision saved before the evidence quote was part of
    # its mark. Only a shipped item's approval is carried over, tied to what shipped then.
    def earlier(self, key, status, **changes):
        """Leave the row as the first teacher release wrote it: a mark with no quote in it."""
        src = self.content.source(key) or DRAFT
        teacher.run(self.records, "INSERT OR REPLACE INTO reviews VALUES (?,?,?,?,?)",
                    (key, status, json.dumps(changes), "", 1))
        return teacher.before_quotes(src)

    def stored(self, key):
        return json.loads(teacher.run(self.records, "SELECT changes FROM reviews WHERE key=?", (key,))[0][0])

    def test_an_earlier_approval_of_a_lecture_draft_needs_a_second_look(self):
        key, legacy = "talk.0.quiz", teacher.before_quotes(DRAFT)
        self.assertNotEqual(legacy, teacher.fingerprint(DRAFT))
        # A lecture pack can be rebuilt on disk, so nothing shows which quote the teacher saw.
        for quote in ("q", "another moment"):
            for mark in (dict(_of=legacy), {}):
                with self.subTest(quote=quote, mark=mark):
                    item = dict(DRAFT, quote=quote)
                    content = teacher.Content(self.records, {key: item})
                    self.earlier(key, "approved", question="Better?", **mark)
                    content.upgrade()
                    self.assertEqual(mark, {k: v for k, v in self.stored(key).items() if k == "_of"})
                    # The teacher's wording is kept on the draft, and no learner is served it.
                    self.assertEqual((dict(item, question="Better?"), "draft", dict(question="Better?")),
                                     content.look(key))
                    self.assertIsNone(content.stamp(key))
                    with self.assertRaises(teacher.InputError):
                        content.item("study", key, "en")
                    # Approved again, it holds for this quote and no other.
                    content.decide(key, "approve", None, None, 2)
                    self.assertEqual("Better?", content.item("study", key, "en")["question"])
                    other = teacher.Content(self.records, {key: dict(item, quote="a third moment")})
                    self.assertEqual("draft", other.look(key)[1])
        # A rejection still holds, quote or no quote: nothing is served either way.
        for quote in ("q", "another moment"):
            for mark in (dict(_of=legacy), {}):
                content = teacher.Content(self.records, {key: dict(DRAFT, quote=quote)})
                self.earlier(key, "rejected", **mark)
                content.upgrade()
                self.assertEqual("rejected", content.look(key)[1], (quote, mark))
        # A decision made on other content altogether is never taken for this one.
        content = teacher.Content(self.records, {key: DRAFT})
        self.earlier(key, "rejected", _of="0" * 64)
        self.assertEqual((DRAFT, "draft", {}), content.look(key))
        # That holds for a shipped question too: once decided on, a changed one is not served
        # until the teacher has seen it, whether they had approved or rejected the old one.
        for status in ("approved", "rejected"):
            self.earlier("winds.0.quiz", status, _of="0" * 64)
            self.assertEqual((BANK["winds.0.quiz"], "draft", {}), self.content.look("winds.0.quiz"))
            self.ravi()
            self.assertEqual("no_practice", self.quiz(400)["code"])
        self.content.decide("winds.0.quiz", "approve", None, None, 3)
        self.assertEqual(BANK["winds.0.quiz"]["question"], self.quiz()["question"])
        self.earlier(key, "approved", _of=teacher.before_quotes(dict(DRAFT, answer=0)))
        self.assertEqual((DRAFT, "draft", {}), content.look(key))

    def test_the_app_carries_an_earlier_decision_on_a_shipped_question_over_when_it_starts(self):
        key, home = "winds.0.quiz", Path(self.records.database).parent
        start = lambda: create_app(home, finder=None, teacher_code="246810").extensions["staff"].content
        legacy = self.earlier(key, "approved", question="Better?")
        teacher.run(self.records, "UPDATE reviews SET changes=? WHERE key=?",
                    (json.dumps(dict(question="Better?", _of=legacy)), key))
        # Until it is carried over the question is withheld, not served unseen.
        self.assertEqual("draft", self.content.look(key)[1])
        # A start that finds the database busy leaves it for the next one.
        connect, busy = sqlite3.connect, sqlite3.connect(self.records.database)
        self.addCleanup(busy.close)
        busy.execute("BEGIN IMMEDIATE")
        with mock.patch.object(sqlite3, "connect", lambda path, timeout=5: connect(path, timeout=.05)):
            with self.assertLogs("learning.teacher", "WARNING"):
                self.content.upgrade()
        busy.rollback()
        self.assertEqual((legacy, "draft"), (self.stored(key)["_of"], self.content.look(key)[1]))
        again = start()
        self.assertEqual(teacher.SHIPPED[key], self.stored(key)["_of"])
        self.assertEqual(("approved", dict(question="Better?")), again.look(key)[1:])
        self.assertEqual("Better?", again.item("study", key, "en")["question"])
        start()
        self.assertEqual(("approved", dict(question="Better?")), self.content.look(key)[1:])
        # It is tied to the question as it shipped then. Should a later release change the quote,
        # the earlier decision is not stretched to cover it, before or after the carry-over.
        changed = dict(BANK[key], quote="A later release quotes another moment.")
        for carried in (False, True):
            teacher.run(self.records, "UPDATE reviews SET changes=? WHERE key=?", (json.dumps(
                dict(question="Better?", _of=teacher.SHIPPED[key] if carried else legacy)), key))
            with mock.patch.dict(BANK, {key: changed}):
                later = start()
                self.assertEqual(teacher.SHIPPED[key], self.stored(key)["_of"])
                # A teacher had this question in hand, so the changed one waits for them.
                self.assertEqual((changed, "draft", {}), later.look(key), carried)
                self.assertIsNone(later.stamp(key))

    def test_the_list_of_shipped_questions_is_frozen(self):
        # One entry per shipped item, as it stood in the first teacher release. If a question
        # changes later, this file must not follow it: that is what makes old approvals lapse.
        keys = {f"{k.rsplit('.', 1)[0]}.{kind}" for kind, (bank, suffix) in teacher.KINDS.items()
                for k in bank if k.endswith("." + suffix)}
        self.assertEqual(keys, set(teacher.SHIPPED))
        frozen = (learner.ROOT / "content" / "reviewed.json").read_bytes()
        self.assertEqual("5875a24ee89d2b93f8e2ea6c0ed9495d5b6a9b0efef6aee834c64e752edd906f", hashlib.sha256(frozen).hexdigest())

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
        old, was = self.get("state")["shown"], dict(asha=self.version("asha"))
        self.post("reset", confirm=True)
        cleared = self.record()
        # A page showing another record is told so. A page showing this one, with an older
        # reading of what is saved, is told that something was saved since.
        for stale, code in ((dict(shown=old), "persona_changed"), (dict(was=was), "samples_changed"),
                            (dict(shown=old, was=was), "persona_changed")):
            refused = self.restore("asha", 409, **stale)
            self.assertEqual(code, refused["code"])
            self.assertEqual(cleared, self.record())
        # Nor does a restore that leaves out what it replaces, or which student is on screen.
        now = self.get("state")["shown"]
        self.assertNotEqual(old, now)
        current = dict(asha=self.version("asha"))
        for missing in (None, {}, dict(ravi=None), dict(asha=1), dict(current, nobody=None), "x"):
            self.post("persona", 400, now, id="asha", restore=True, was=missing)
        self.post("persona", 409, id="asha", restore=True, was=current)
        # Ravi has no row yet. Saying so restores him too; claiming a saved version for him does not.
        self.assertIsNone(self.version("ravi"))
        self.post("persona", 409, now, id="asha", restore=True, was=dict(current, ravi="0" * 16))
        self.assertEqual(cleared, self.record())
        self.assertIsNone(self.version("ravi"))
        both = self.post("persona", 200, now, id="asha", restore=True, was=dict(current, ravi=None))
        self.assertEqual([True, True], [p["sample"] for p in both["personas"]])
        self.assertTrue(all(p["version"] for p in both["personas"]))
        # Once he has a row, "nothing saved yet" is out of date.
        self.post("persona", 409, self.get("state")["shown"], id="asha", restore=True,
                  was=dict(asha=self.version("asha"), ravi=None))
        # A tab still showing Asha cannot restore Ravi over the top of his own work either.
        asha = self.get("state")["shown"]
        self.ravi("hi")
        ravi = self.record()
        self.assertEqual("persona_changed", self.restore("ravi", 409, shown=asha)["code"])
        self.assertEqual(ravi, self.record())

    def test_a_restore_is_refused_when_either_student_changed_mid_request(self):
        self.ravi()
        self.post("reset", confirm=True)
        self.post("profile", name="Keep this", signals=True, interests=[])
        ravi = self.token()
        self.post("persona", id="asha")
        asha, real = self.token(), self.records.edit

        def fresh_start():
            with real(asha) as data:
                data["epoch"] = "started-afresh"

        def a_save():
            with real(ravi) as data:
                data["name"] = "Just saved"
        def her_save():
            with real(asha) as data:
                data["name"] = "Hers, just saved"
        # The page restores both students in one request. Whatever lands in another tab after it
        # read them, on either student, refuses the whole of it: neither record is replaced.
        replace = self.records.replace
        for change, names, code in ((fresh_start, ("Asha", "Keep this"), "persona_changed"),
                                    (a_save, ("Asha", "Just saved"), "samples_changed"),
                                    (her_save, ("Hers, just saved", "Just saved"), "samples_changed")):
            with self.subTest(change=change.__name__):
                shown = self.get("state")["shown"]
                was = dict(asha=self.version("asha"), ravi=self.version("ravi"))

                def racing(fresh, guard):
                    self.records.replace = replace
                    change()
                    return replace(fresh, guard)
                self.records.replace = racing
                refused = self.restore("asha", 409, shown, was)
                self.records.replace = replace
                self.assertEqual(code, refused["code"])
                self.assertEqual(names, (self.records.get(asha)["name"], self.records.get(ravi)["name"]))
        # Any save changes the mark, so the page reads it again just before it asks.
        self.assertNotEqual(was, dict(asha=self.version("asha"), ravi=self.version("ravi")))
        with real(asha) as data:
            data["epoch"] = "as-shown"
        back = self.restore("asha", was=dict(asha=self.version("asha"), ravi=self.version("ravi")))
        self.assertEqual([("Asha", True), ("Ravi", True)], [(p["name"], p["sample"]) for p in back["personas"]])
        self.assertEqual(4, len(self.records.get(asha)["attempts"]))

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

    def test_sample_answers_record_the_wording_they_were_given_to(self):
        from learning import mockclass
        records = [learner.new_record(s) for s in learner.SAMPLES]
        records += [mockclass.build(i, self.now) for i in range(6)]
        chosen = [a for data in records for a in data["attempts"] if "choice" in a]
        self.assertGreater(len(chosen), 20)
        self.assertEqual([], [a for a in chosen if not a.get("asked")])
        # So rewording a question moves the class's earlier answers out of its bars.
        self.staff()
        item = lambda: next(i for i in self.get("teacher/questions?lesson=prism")["chapters"][1]["items"]
                            if i["kind"] == "quiz")["stats"]
        before = item()
        self.assertGreater(before["answered"], 0)
        self.assertEqual(0, before["earlierWording"])
        self.post("teacher/review", key="prism.1.quiz", action="edit", changes=dict(question="Reworded?"))
        self.assertEqual(dict(before, byChoice=[0, 0, 0], earlierWording=before["answered"]), item())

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
        for i in range(12):
            self.post("view", lesson="phases", position=3, ranges=[], play=f"p{i}", n=1)
        self.assertEqual({f"p{i}": 1 for i in range(4, 12)}, self.record()["progress"]["phases"]["saves"])
        self.assertEqual(8, learner.SAVES)
        for bad in (dict(play="one"), dict(n=1), dict(play="", n=1), dict(play="x" * 41, n=1), dict(play="one", n=0),
                    dict(play="one", n=True), dict(play=1, n=1), dict(play="one", n=1.5), dict(play="a b", n=1),
                    dict(play="\ud800", n=1), dict(play="é", n=1)):
            self.post("view", 400, lesson="phases", position=3, ranges=[], **bad)

    def test_a_late_save_keeps_its_watch_time_and_nothing_else(self):
        self.post("reset", confirm=True)
        self.post("path", course="sky", budget=None, answers={})
        # The second half arrives first.
        self.post("view", lesson="rotation", position=10, ranges=[[5, 10]], play="one", n=2,
                  events=[dict(type="pause", value=10)])
        before = self.record()
        late = self.post("view", lesson="rotation", position=5, ranges=[[0, 5]], play="one", n=1,
                         events=[dict(type="pause", value=5)])
        self.assertEqual((10, 10), (late["position"], late["seconds"]))
        after = self.record()
        self.assertEqual([[0, 10]], after["progress"]["rotation"]["ranges"])
        self.assertEqual(before["activity"], after["activity"])
        self.assertEqual(before["progress"]["rotation"]["saves"], after["progress"]["rotation"]["saves"])
        # Twice more changes nothing at all.
        self.post("view", lesson="rotation", position=5, ranges=[[0, 5]], play="one", n=1)
        self.assertEqual(after, self.record())

    def test_a_save_with_no_number_is_a_visit_only_with_new_time(self):
        self.post("reset", confirm=True)
        self.post("path", course="sky", budget=None, answers={})
        first = dict(lesson="rotation", position=5, ranges=[[0, 5]])
        self.assertEqual((5, 5), tuple(self.post("view", **first)[k] for k in ("position", "seconds")))
        self.post("view", lesson="eclipse", position=5, ranges=[[0, 5]])
        self.assertEqual(["rotation", "eclipse"], [e["lesson"] for e in self.record()["activity"]])
        # The same unnumbered save again cannot be told from a copy that arrived late.
        self.post("view", **first)
        self.assertEqual(["rotation", "eclipse"], [e["lesson"] for e in self.record()["activity"]])
        # With a number it is the learner back at the lesson.
        self.post("view", **first, play="back", n=1)
        self.assertEqual(["rotation", "eclipse", "rotation"], [e["lesson"] for e in self.record()["activity"]])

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

    def test_people_are_told_apart_by_the_first_identity_the_report_fills_in(self):
        head = ("1. Summary\nMeeting title,Class\n\n2. Participants\n"
                "Name,First Join,Last Leave,In-Meeting Duration,Email,Participant ID (UPN)\n")
        rows = "Ravi,10:00,10:05,5m,,r1@example.org\nRavi,10:00,10:02,2m,,r2@example.org\n1. Ajay\n"
        people = live.parse("teams", head + rows)
        # Two people, not one with seven minutes. The last line is a person with no duration.
        self.assertEqual([("Ravi", 5), ("Ravi", 2), ("1. Ajay", 0)], [(p["name"], p["minutes"]) for p in people])
        live.match(people, dict(ravi="Ravi", asha="Asha"))
        self.assertEqual([None, None, None], [p["student"] for p in people])
        self.assertNotIn("example.org", json.dumps(people))
        # The next section's heading still ends the table, with or without anything under it.
        self.assertEqual(3, len(live.parse("teams", head + rows + "3. In-Meeting Activities\n")))
        # A number does not make a last line a heading, whatever number the participants' own heading has.
        names = lambda text: [p["name"] for p in live.parse("teams", text)]
        self.assertEqual(["Asha", "2. Ajay"], names("1. Summary\nMeeting duration,5\nParticipants\nName,Duration\nAsha,10\n2. Ajay\n"))
        self.assertEqual(["Asha", "3. Ajay"], names("1. Summary\n\n2. Participants\nName,Duration\nAsha,10\n3. Ajay\n"))
        # The report's own heading does, numbered or not, under a numbered heading or not.
        for last in ("3. In-Meeting Activities", "In-Meeting Activities", " 3.  in-meeting activities ,"):
            for own in ("2. Participants", "Participants"):
                self.assertEqual(["Asha"], names(f"1. Summary\n\n{own}\nName,Duration\nAsha,10\n{last}\n"), (own, last))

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
        for n, (at, lid, position) in enumerate(((10, "prism", 5), (20, "contours", 5), (30, "phases", 10),
                                                 (700, "phases", 25)), 1):
            self.now = start + at
            self.post("view", lesson=lid, position=position, ranges=[[position - 5, position]], play=lid, n=n)
        self.now = start + 701
        state = self.get("state")
        self.assertEqual("session", state["nextCoursesBy"])
        history, times, clock = seen[-1]
        self.assertEqual((["prism", "contours", "phases"], [start + 10, start + 20, start + 30]),
                         (history, [float(t) for t in times]))
        # One second after the last save, not 671 seconds after the visit began.
        self.assertEqual(1, clock - times[-1])
        # Much later the learner plays a watched part of that lesson again. No time is added and
        # it is no new visit, but they were here: time away starts again from this moment.
        visits = len(self.record()["activity"])
        self.now = start + 1350
        self.post("view", lesson="phases", position=25, ranges=[[20, 25]], play="later", n=1)
        self.assertEqual(visits, len(self.record()["activity"]))
        self.now = start + 1352
        self.get("state")
        history, times, clock = seen[-1]
        self.assertEqual((["prism", "contours", "phases"], [start + 10, start + 20, start + 30]),
                         (history, [float(t) for t in times]))
        self.assertEqual(2, clock - times[-1])
        # A save with no number, or one with nothing played, does not move it.
        self.now = start + 2000
        self.post("view", lesson="phases", position=25, ranges=[[20, 25]])
        self.post("view", lesson="phases", position=12, ranges=[], play="later", n=2)
        self.now = start + 2001
        self.get("state")
        self.assertEqual(651, seen[-1][2] - seen[-1][1][-1])
        # The player sends a stretch once. A watched part played again in the same opening comes
        # with no stretch at all, only the word that the lesson has played.
        self.post("view", 400, lesson="phases", position=12, ranges=[], play="later", n=3, playing="yes")
        self.post("view", lesson="phases", position=12, ranges=[], playing=True)                     # no number
        self.post("view", lesson="phases", position=12, ranges=[], play="later", n=1, playing=True)  # a late copy
        self.get("state")
        self.assertEqual(651, seen[-1][2] - seen[-1][1][-1])
        self.now = start + 2500
        self.post("view", lesson="phases", position=14, ranges=[], play="later", n=3, playing=True)
        self.assertEqual(visits, len(self.record()["activity"]))
        self.now = start + 2503
        self.get("state")
        self.assertEqual(3, seen[-1][2] - seen[-1][1][-1])
        # It says nothing about a lesson other than the one last watched.
        self.now = start + 3000
        self.post("view", lesson="prism", position=3, ranges=[], play="elsewhere", n=1, playing=True)
        self.assertEqual(visits, len(self.record()["activity"]))
        self.get("state")
        self.assertEqual(500, seen[-1][2] - seen[-1][1][-1])

    # Fifth audit: a switch is saved, so a restore already on its way when it lands is refused.
    def test_a_switch_made_while_a_restore_is_on_its_way_refuses_it(self):
        self.ravi()
        replace = self.records.replace
        base = self.token().split("~")[0]
        keys = dict(asha=base, ravi=base + "~ravi")
        for here, there in (("ravi", "asha"), ("asha", "ravi")):
            with self.subTest(here=here):
                self.post("persona", id=here)
                self.post("profile", name="Worked as " + here, signals=True, interests=[])
                shown = self.get("state")["shown"]
                was = dict(asha=self.version("asha"), ravi=self.version("ravi"))
                other, answers = self.app.test_client(), []
                other.set_cookie(COOKIE, self.token())

                def racing(fresh, guard):
                    # The restore has read its cookie and holds no lock yet. Another tab switches.
                    self.records.replace = replace
                    switch = threading.Thread(target=lambda: answers.append(
                        other.post("/api/persona", json=dict(id=there)).status_code))
                    switch.start()
                    switch.join()
                    return replace(fresh, guard)
                self.records.replace = racing
                refused = self.restore(here, 409, shown, was)
                self.records.replace = replace
                self.assertEqual(("samples_changed", [200]), (refused["code"], answers))
                self.assertEqual("Worked as " + here, self.records.get(keys[here])["name"])
                # The browser is on the student the other tab chose, and nothing was restored.
                self.assertEqual(keys[there], other.get_cookie(COOKIE).value)
                self.assertNotEqual(was[there], self.version(there))
        self.assertEqual(["Worked as asha", "Worked as ravi"], [self.records.get(k)["name"] for k in keys.values()])

    # Fifth audit: the page knows which student it is, also once both were started fresh.
    def test_a_restore_ends_on_the_student_on_screen_after_both_were_started_fresh(self):
        self.post("reset", confirm=True)
        self.post("persona", id="ravi")
        self.post("reset", confirm=True)
        state = self.get("state")
        self.assertEqual(("", [False, False], [False, True]),
                         (state["persona"], [p["sample"] for p in state["personas"]],
                          [p["here"] for p in state["personas"]]))
        here = next(p["id"] for p in state["personas"] if p["here"])
        back = self.restore(here, was={p["id"]: p["version"] for p in state["personas"]})
        self.assertEqual(("ravi", "Ravi", [True, True], [False, True]),
                         (back["persona"], back["name"], [p["sample"] for p in back["personas"]],
                          [p["here"] for p in back["personas"]]))

    # Fifth audit: a translation is read by position, so it counts only as the pair that was checked.
    def test_a_translation_counts_only_with_the_english_it_was_checked_against(self):
        # Every shipped translation is on the list as it is now, so each one is served.
        self.assertEqual(teacher.translations(), materials.TRANSLATED)
        # 216 questions and explanations, 108 sets of notes and the 18 entry questions.
        self.assertEqual(342, len(materials.TRANSLATED))
        key, english, hindi = "winds.0.quiz", BANK["winds.0.quiz"], materials.HI["study"]["winds.0.quiz"]
        wrong = next(i for i in range(3) if i != english["answer"])
        self.ravi("hi")
        asked = self.quiz()
        self.assertEqual(("hi", hindi["choices"]), (asked["lang"], asked["choices"]))
        self.assertEqual(materials.HI["feedback"][key][0][wrong], self.content.note("winds", 0, 0, wrong, "hi"))
        turned = dict(english, choices=english["choices"][::-1], answer=2 - english["answer"])
        # The English choices are rebuilt in another order and the translation is left as it was.
        # Served in Hindi, the old first choice would now be marked as the answer.
        with mock.patch.dict(BANK, {key: turned}):
            asked = self.quiz()
            self.assertEqual(("en", turned["choices"]), (asked["lang"], asked["choices"]))
            self.assertEqual(teacher.FEEDBACK[key][0][wrong], self.content.note("winds", 0, 0, wrong, "hi"))
            marked = self.post("check", id=asked["id"], choice=turned["answer"])
            self.assertTrue(marked["correct"])
        # The translation alone is put in another order.
        with mock.patch.dict(materials.HI["study"], {key: dict(hindi, choices=hindi["choices"][::-1])}):
            self.assertEqual(("en", english["choices"]), tuple(self.content.item("study", key, "hi")[k] for k in ("lang", "choices")))
        with mock.patch.dict(materials.HI["feedback"], {key: [materials.HI["feedback"][key][0][::-1], [None] * 3]}):
            self.assertEqual(teacher.FEEDBACK[key][0][wrong], self.content.note("winds", 0, 0, wrong, "hi"))
        # Both rebuilt together, checked, and the list written again: Hindi is served once more.
        with mock.patch.dict(BANK, {key: turned}), \
                mock.patch.dict(materials.HI["study"], {key: dict(hindi, choices=hindi["choices"][::-1])}), \
                mock.patch.object(materials, "TRANSLATED", teacher.translations()):
            found = self.content.item("study", key, "hi")
            self.assertEqual(("hi", hindi["choices"][::-1], turned["answer"]),
                             (found["lang"], found["choices"], found["answer"]))
        # A translation with no entry on the list is not served, whatever it says.
        with mock.patch.object(materials, "TRANSLATED", {}):
            self.assertEqual("en", self.content.item("study", key, "hi")["lang"])
            self.assertEqual(teacher.FEEDBACK[key][0][wrong], self.content.note("winds", 0, 0, wrong, "hi"))

    # The entry question of a course is marked by the English answer number too.
    def test_an_entry_question_is_translated_only_as_the_checked_pair(self):
        winds = learner.LESSONS["winds"]
        english, hindi = winds["diagnostic"], materials.HI["catalog"]["lessons"]["winds"]["diagnostic"]
        asked = lambda: next(q for q in self.get("entry/weather") if q["id"] == "winds")
        self.post("reset", confirm=True)
        self.post("language", lang="hi")
        self.assertEqual((hindi["question"], hindi["choices"]), (asked()["question"], asked()["choices"]))
        turned = dict(english, choices=english["choices"][::-1], answer=len(english["choices"]) - 1 - english["answer"])
        # Its English choices are rebuilt in another order: the old translation would mark another choice right.
        with mock.patch.dict(winds, diagnostic=turned):
            self.assertEqual((turned["question"], turned["choices"]), (asked()["question"], asked()["choices"]))
            marked = self.post("path", course="weather", budget=None, answers=dict(winds=turned["answer"]),
                               seen=dict(winds=asked()["stamp"]))
            result = next(r for r in marked["results"] if r["lesson"] == "winds")
            self.assertEqual((True, turned["explanation"]), (result["correct"], result["explanation"]))
        # The translation alone is put in another order.
        with mock.patch.dict(materials.HI["catalog"]["lessons"]["winds"],
                             diagnostic=dict(hindi, choices=hindi["choices"][::-1])):
            self.assertEqual(english["choices"], asked()["choices"])
        # Both rebuilt, checked, and the list written again.
        with mock.patch.dict(winds, diagnostic=turned), \
                mock.patch.dict(materials.HI["catalog"]["lessons"]["winds"],
                                diagnostic=dict(hindi, choices=hindi["choices"][::-1])), \
                mock.patch.object(materials, "TRANSLATED", teacher.translations()):
            self.assertEqual(hindi["choices"][::-1], asked()["choices"])
        self.assertEqual(hindi["choices"], asked()["choices"])

    # Sixth audit: an entry answer is a choice number, so it is marked only for the question as read.
    def test_an_entry_answer_counts_only_for_the_question_as_it_was_read(self):
        winds = learner.LESSONS["winds"]
        english = winds["diagnostic"]
        asked = lambda: next(q for q in self.get("entry/weather") if q["id"] == "winds")
        turned = dict(english, choices=english["choices"][::-1], answer=2 - english["answer"])
        for lang in ("en", "hi"):
            for choice in range(3):
                with self.subTest(lang=lang, choice=choice):
                    self.post("reset", confirm=True)
                    self.post("language", lang=lang)
                    read = asked()
                    self.assertNotIn("answer", read)
                    # The course is rebuilt with the choices in another order while the check is open.
                    with mock.patch.dict(winds, diagnostic=turned):
                        refused = self.post("path", 409, course="weather", budget=None,
                                            answers=dict(winds=choice), seen=dict(winds=read["stamp"]))
                        self.assertEqual("entry_changed", refused["code"])
                        # Nothing was marked and the course was not started.
                        self.assertEqual(([], []), (self.record()["attempts"], self.record()["enrolled"]))
                        # Read again, the words chosen before are marked as those words.
                        again = asked()
                        said = english["choices"][choice]
                        marked = self.post("path", course="weather", budget=None,
                                           answers=dict(winds=again["choices"].index(said)),
                                           seen=dict(winds=again["stamp"]))["results"][0]
                        kept = self.record()["attempts"][-1]
                        self.assertEqual((choice == english["answer"], said, english["choices"][english["answer"]]),
                                         (marked["correct"], kept["choiceText"], kept["correctText"]))
        # An answer that does not say which question it was read as is not marked either.
        self.post("reset", confirm=True)
        self.post("language", lang="en")
        for seen in ({}, dict(winds=None), dict(winds="0" * 16), dict(clouds=asked()["stamp"])):
            self.post("path", 409, course="weather", budget=None, answers=dict(winds=0), seen=seen)
        self.post("path", 400, course="weather", budget=None, answers=dict(winds=0), seen=[])
        self.assertEqual(([], []), (self.record()["attempts"], self.record()["enrolled"]))
        # A key corrected under the same choices marks the same words, by the key as it is now.
        read, other = asked(), (english["answer"] + 1) % 3
        with mock.patch.dict(winds, diagnostic=dict(english, answer=other)):
            self.assertEqual(read["stamp"], asked()["stamp"])
            marked = self.post("path", course="weather", budget=None, answers=dict(winds=other),
                               seen=dict(winds=read["stamp"]))["results"][0]
        self.assertEqual((True, english["choices"][other]), (marked["correct"], self.record()["attempts"][-1]["choiceText"]))

    # A Hindi question left open by an earlier build, which served a translation without checking
    # it against its English, is not marked.
    def test_a_hindi_question_is_marked_only_as_the_words_served_now(self):
        key, english, hindi = "winds.0.quiz", BANK["winds.0.quiz"], materials.HI["study"]["winds.0.quiz"]
        turned = dict(english, choices=english["choices"][::-1], answer=2 - english["answer"])
        self.ravi("hi")
        unchecked = mock.patch.object(materials, "checked", lambda key, pair: True)
        # The translation was in another order when the question was read.
        with unchecked, mock.patch.dict(materials.HI["study"], {key: dict(hindi, choices=hindi["choices"][::-1])}):
            asked = self.quiz()
            self.assertEqual(("hi", hindi["choices"][::-1]), (asked["lang"], asked["choices"]))
        before = self.record()["attempts"]
        closed = self.post("check", 400, id=asked["id"], choice=english["answer"])
        self.assertEqual(("item_withdrawn", before, {}),
                         (closed["code"], self.record()["attempts"], self.record()["pending"]))
        # The English was in another order, and still is: the old build read Hindi against it.
        with mock.patch.dict(BANK, {key: turned}):
            with unchecked:
                asked = self.quiz()
                self.assertEqual(("hi", hindi["choices"]), (asked["lang"], asked["choices"]))
            closed = self.post("check", 400, id=asked["id"], choice=turned["answer"])
            self.assertEqual(("item_withdrawn", before), (closed["code"], self.record()["attempts"]))
        # The checked pair, read and answered as it is, is marked.
        asked = self.quiz()
        self.assertEqual(("hi", hindi["choices"]), (asked["lang"], asked["choices"]))
        self.assertTrue(self.post("check", id=asked["id"], choice=english["answer"])["correct"])
        self.assertEqual(len(before) + 1, len(self.record()["attempts"]))

    # A list of checked translations that is missing or unreadable, or text that cannot be
    # written out, leaves English. Nothing stops working.
    def test_bad_translation_data_leaves_english(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual({}, materials._checked_list(Path(tmp)))
            for text in (b"{", b"[]", b"null", b'"x"', b"\xff", b"", b"[" * 100_000 + b"]" * 100_000):
                (Path(tmp) / "translated.json").write_bytes(text)
                self.assertEqual({}, materials._checked_list(Path(tmp)), text)
            (Path(tmp) / "translated.json").write_bytes(b'{"study/a": "b"}')
            self.assertEqual({"study/a": "b"}, materials._checked_list(Path(tmp)))
        key, english, hindi = "winds.0.quiz", BANK["winds.0.quiz"], materials.HI["study"]["winds.0.quiz"]
        self.ravi("hi")
        broken = "\ud800"
        self.assertIsNone(materials.pairing(broken))
        for listed in ({}, {"study/" + key: None, "entry/winds": None, f"feedback/{key}/0": None}):
            with self.subTest(listed=listed), mock.patch.dict(materials.TRANSLATED, listed):
                with mock.patch.dict(materials.HI["study"], {key: dict(hindi, question=broken)}):
                    self.assertNotIn("study/" + key, teacher.translations())
                    asked = self.quiz()
                    self.assertEqual(("en", english["question"]), (asked["lang"], asked["question"]))
                    self.post("check", id=asked["id"], choice=self.wrong())
                entry = materials.HI["catalog"]["lessons"]["winds"]
                with mock.patch.dict(entry, diagnostic=dict(entry["diagnostic"], question=broken)):
                    read = next(q for q in self.get("entry/weather") if q["id"] == "winds")
                    self.assertEqual(learner.LESSONS["winds"]["diagnostic"]["question"], read["question"])
                    self.post("persona", id="asha")
                    self.post("persona", id="ravi")
                notes = materials.HI["feedback"][key]
                wrong = self.wrong()
                with mock.patch.dict(materials.HI["feedback"], {key: [[broken] * 3, notes[1]]}):
                    self.assertEqual(teacher.FEEDBACK[key][0][wrong], self.content.note("winds", 0, 0, wrong, "hi"))
                self.setUp()
                self.ravi("hi")

    # Two tabs go to a student for the first time at once. Whether the row exists is decided
    # under the write lock, so both go through and it is made once.
    def test_two_first_switches_at_once_both_go_through(self):
        edit, other, answers = self.records.edit, self.app.test_client(), []
        other.set_cookie(COOKIE, self.token())

        def racing(token, **how):
            # This switch has found no row for Ravi and holds no lock yet. The other tab's lands first.
            self.records.edit = edit
            first = threading.Thread(target=lambda: answers.append(
                other.post("/api/persona", json=dict(id="ravi")).status_code))
            first.start()
            first.join()
            return edit(token, **how)
        self.records.edit = racing
        state = self.post("persona", id="ravi")
        self.assertEqual(([200], "ravi", 2), (answers, state["persona"], self.record()["switches"]))
        self.assertEqual(len(learner.new_record("ravi")["attempts"]), len(self.record()["attempts"]))

    # A row saved before epochs existed keeps the name its open tabs know it by when another tab
    # switches to it. Starting fresh still gives it a new one.
    def test_a_row_from_before_epochs_keeps_its_name_through_a_switch(self):
        self.ravi()
        with closing(sqlite3.connect(self.records.database)) as db, db:
            saved = json.loads(db.execute("SELECT body FROM learners WHERE id=?", (self.token(),)).fetchone()[0])
            del saved["epoch"]
            db.execute("UPDATE learners SET body=? WHERE id=?", (json.dumps(saved), self.token()))
        shown = self.get("state")["shown"]
        self.post("persona", id="asha")
        self.post("persona", id="ravi")
        self.assertEqual(shown, self.get("state")["shown"])
        self.assertEqual("Still Ravi", self.post("profile", shown=shown, name="Still Ravi", signals=True,
                                                 interests=[])["name"])
        self.assertNotEqual(shown, self.post("reset", confirm=True)["shown"])

    # Eighth audit: a page whose restore got no answer marks the student it shows. A restore that
    # is still on its way then names an older record and is refused.
    def test_a_restore_whose_answer_was_lost_cannot_land_after_the_page_marked_the_record(self):
        self.ravi()
        self.post("profile", name="Worked as Ravi", signals=True, interests=[])
        shown, was = self.get("state")["shown"], dict(asha=self.version("asha"), ravi=self.version("ravi"))
        before, cookie = self.record(), self.token()
        marked = self.post("mark", shown=shown)
        # The same student, the same name for the record, and nothing changed but the mark.
        self.assertEqual((shown, "ravi", "Worked as Ravi"), (marked["shown"], marked["persona"], marked["name"]))
        self.assertEqual(dict(before, switches=before.get("switches", 0) + 1), self.record())
        self.assertEqual("samples_changed", self.restore("ravi", 409, shown, was)["code"])
        self.assertEqual("Worked as Ravi", self.record()["name"])
        # Without the mark the same request restores.
        self.assertEqual("Ravi", self.restore("ravi", 200, shown, dict(was, ravi=self.version("ravi")))["name"])
        self.assertEqual(cookie, self.token())
        # A plain repeat of the student on screen still saves nothing.
        again = self.record()
        self.post("persona", id="ravi")
        self.assertEqual(again, self.record())

    def test_a_mark_is_saved_only_on_the_record_the_page_names_and_never_moves_the_browser(self):
        self.ravi()
        ravi, old = self.token(), self.get("state")["shown"]
        # The page must say which record it means.
        self.assertEqual(400, self.c.post("/api/mark", json={}).status_code)
        # Another tab moved the browser to Asha. A mark sent for Ravi's record is refused, saves
        # nothing on either student and leaves the browser on Asha, whenever its answer arrives.
        self.post("persona", id="asha")
        asha, saved = self.token(), (self.records.get(ravi), self.record())
        r = self.c.post("/api/mark", json={}, headers={SHOWN: old})
        self.assertEqual((409, "persona_changed"), (r.status_code, r.json["code"]))
        self.assertNotIn("Set-Cookie", r.headers)
        self.assertEqual((asha, saved), (self.token(), (self.records.get(ravi), self.record())))
        # An accepted mark sets no cookie either: only a deliberate choice of student does.
        r = self.c.post("/api/mark", json={}, headers={SHOWN: self.get("state")["shown"]})
        self.assertEqual(200, r.status_code)
        self.assertNotIn("Set-Cookie", r.headers)
        # After a restore the record has another name. A mark for the old one is refused and
        # the restored record is left exactly as restored.
        shown = self.get("state")["shown"]
        self.restore("asha")
        fresh = self.record()
        self.assertEqual("persona_changed", self.post("mark", 409, shown)["code"])
        self.assertEqual(fresh, self.record())
        # The old flag on a switch is gone: it is an ordinary repeat of the student on screen.
        self.post("persona", id="asha", touch=True)
        self.assertEqual(fresh, self.record())


if __name__ == "__main__":
    unittest.main()
