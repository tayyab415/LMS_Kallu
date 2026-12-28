"""The review fixes: one test per item on the list, each named for it."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock

from learning import gloss, learner, live, materials, server, teacher
from learning.materials import BANK, LATER, RECHECKS
from learning.server import COOKIE, create_app
from tests.test_teacher import BANNED, keys

DAY = 24 * 60 * 60


class Finder:
    """A stand-in for the chapter search with one fixed result."""

    def search(self, phrase, *, preview=False):
        hit = dict(lesson="clouds", topic=1)
        return [dict(hit, preview=dict(source="speech", text="This change is called condensation."))
                if preview else hit]


class Fixes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.now = 1_800_000_000.0
        self.app = create_app(self.home, finder=Finder(), teacher_code="246810", clock=lambda: self.now)
        self.records = self.app.extensions["records"]
        self.c = self.app.test_client()
        self.c.get("/api/state")

    def send(self, client, method, route, status, payload=None, headers=None):
        r = client.open("/api/" + route, method=method, json=payload, headers=headers)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def get(self, route, status=200):
        return self.send(self.c, "GET", route, status)

    def post(self, route, status=200, **payload):
        return self.send(self.c, "POST", route, status, payload)

    def restore(self, student, status=200):
        """As the page does it: say which student is on screen and what is saved for the one restored."""
        state = self.get("state")
        was = {p["id"]: p.get("version") for p in state["personas"] if p["id"] == student}
        return self.send(self.c, "POST", "persona", status, dict(id=student, restore=True, was=was),
                         {"X-Orbit-Shown": state["shown"]})

    def enter(self, client=None):
        self.send(client or self.c, "POST", "teacher/enter", 200, dict(code="246810"))

    def ravi(self, lang="en"):
        self.post("persona", id="ravi")
        return self.post("language", lang=lang)

    def quiz(self, status=200, **more):
        """Ravi has watched winds in full."""
        return self.post("study", status, **dict(dict(lesson="winds", kind="quiz", topic=0, at=8), **more))

    def miss(self, task, bank=BANK, key="winds.0.quiz"):
        return self.post("check", id=task["id"], choice=(bank[key]["answer"] + 1) % 3)

    def session(self, client=None, **more):
        return self.send(client or self.c, "POST", "teacher/sessions", 200, dict(dict(
            title="Class", course="maps", start="2027-01-20T10:00", minutes=45, provider="zoom"), **more))

    # B2 and B19: a decision belongs to the content it was made on.
    def test_b2_a_rebuilt_item_is_a_draft_again(self):
        draft = dict(question="Old?", choices=["a", "b", "c"], answer=1, explanation="E", quote="q", topic=0,
                     origin="ai-draft")
        first = teacher.Content(self.records, {"talk.0.quiz": draft})
        first.decide("talk.0.quiz", "edit", dict(choices=["x", "y", "z"]), None, 1)
        first.decide("talk.0.quiz", "approve", None, None, 2)
        self.assertEqual(["x", "y", "z"], first.item("study", "talk.0.quiz", "en")["choices"])
        rebuilt = teacher.Content(self.records, {"talk.0.quiz": dict(draft, question="New?", answer=0)})
        self.assertEqual((dict(draft, question="New?", answer=0), "draft", {}), rebuilt.look("talk.0.quiz"))
        with self.assertRaises(teacher.InputError):
            rebuilt.item("study", "talk.0.quiz", "en")
        # The same content again: the decision still holds.
        same = teacher.Content(self.records, {"talk.0.quiz": dict(draft)})
        self.assertEqual("approved", same.look("talk.0.quiz")[1])
        # A row with no mark of what it was decided on approves nothing. It is a draft to look at again.
        teacher.run(self.records, "UPDATE reviews SET changes='{}' WHERE key='talk.0.quiz'")
        self.assertEqual("draft", same.look("talk.0.quiz")[1])
        self.assertEqual("draft", rebuilt.look("talk.0.quiz")[1])

    def test_b19_an_item_changed_after_it_was_shown_earns_nothing(self):
        self.enter()
        self.ravi()
        for action, more in (("reject", {}), ("edit", dict(changes=dict(question="Reworded?")))):
            task = self.quiz()
            self.post("teacher/review", key="winds.0.quiz", action=action, **more)
            refused = self.post("check", 400, id=task["id"], choice=BANK["winds.0.quiz"]["answer"])
            self.assertEqual("item_withdrawn", refused["code"])
            self.post("teacher/review", key="winds.0.quiz", action="approve")
        self.assertEqual(5, len(self.records.get(self.c.get_cookie(COOKIE).value)["attempts"]))
        task = self.quiz()
        self.assertEqual("Reworded?", task["question"])
        self.assertTrue(self.post("check", id=task["id"], choice=BANK["winds.0.quiz"]["answer"])["counts"])

    # B4 and B20: a withdrawn item never blocks the learner.
    def test_b4_one_question_left_lets_a_miss_be_closed(self):
        self.enter()
        self.ravi()
        self.post("teacher/review", key="winds.0.recheck", action="reject")
        done = self.miss(self.quiz())
        self.assertEqual((False, True, False), (done["correct"], done["counts"], done["canRetry"]))
        check = next(l for c in done["state"]["courses"] for l in c["lessons"] if l["id"] == "winds")["checks"]
        self.assertIn(dict(topic=0, correct=False, kind="practice", helped=True, single=True, canFinish=True), check)
        again = self.quiz()
        self.assertEqual((BANK["winds.0.quiz"]["question"], False, False, True),
                         tuple(again[k] for k in ("question", "counts", "followUp", "single")))
        self.assertFalse(self.post("check", id=again["id"], choice=BANK["winds.0.quiz"]["answer"])["counts"])
        closed = self.post("review", lesson="winds", topic=0)
        self.assertNotIn(("winds", 0), [(r["lesson"], r["topic"]) for r in closed["review"]["open"]])
        # With the follow-up there, the usual rule stands: both questions first.
        done = self.miss(self.quiz(topic=2, at=24), key="winds.2.quiz")
        self.assertTrue(done["canRetry"])
        self.post("review", 400, lesson="winds", topic=2)

    def test_b20_rejected_items_are_not_offered(self):
        self.enter()
        state = self.ravi()
        self.assertEqual([("winds", 1)], [(r["lesson"], r["topic"]) for r in state["review"]["due"]])
        self.post("teacher/review", key="winds.1.review", action="reject")
        self.assertEqual([], self.get("state")["review"]["due"])
        self.assertEqual("no_practice", self.post("later", 400, lesson="winds", topic=1)["code"])
        # Practice chosen by the app skips a section whose question is withdrawn.
        auto = dict(lesson="winds", kind="quiz", at=24)
        first = self.post("study", **auto)["topic"]
        self.post("teacher/review", key=f"winds.{first}.quiz", action="reject")
        second = self.post("study", **auto)
        self.assertNotEqual(first, second["topic"])
        self.assertEqual(BANK[f"winds.{second['topic']}.quiz"]["question"], second["question"])
        for i in range(3):
            self.post("teacher/review", key=f"winds.{i}.quiz", action="reject")
        self.assertEqual("no_practice", self.post("study", 400, **auto)["code"])

    # B5: reasons in Hindi.
    def test_b5_recommendation_reasons_are_hindi(self):
        english = {c["id"]: c["reason"] for c in self.ravi()["courses"] if c["reason"]}
        self.assertEqual(3, len(english))
        hindi = self.post("language", lang="hi")
        for c in hindi["courses"]:
            if c["id"] in english:
                self.assertTrue(c["reason"] and not any(ch.isascii() and ch.isalpha() for ch in c["reason"]), c)
        self.assertEqual(english, {c["id"]: c["reason"] for c in self.post("language", lang="en")["courses"]
                                   if c["reason"]})
        text = materials.reason_text
        for sentence in ("Matches your interest in geography.",
                         "Matches your interest in weather. It helps to cover Which way is north? first.",
                         "Covers Which way is north?, which you need for Weather patterns.",
                         "Practise From paper to distance again with a different example.",
                         "Builds on Reading contour lines, which you have shown you know.",
                         "Builds on Reading contour lines, which you have already covered.",
                         "Follows on from Light and colour.", "Start with Which way is north?.",
                         "Close to your interest in Data. You have what you need to start.",
                         "You can start here.", "Teaches How clouds form. It helps to cover A mirror's rule first.",
                         "You have what you need to start."):
            self.assertTrue(text(sentence) and not any(ch.isascii() and ch.isalpha() for ch in text(sentence)), sentence)
        self.assertIn("उत्तर", text("Start with Which way is north?."))
        self.assertEqual("विवरण", text("A sentence the ranker never wrote.", "विवरण"))

    # B6: every refusal a learner can see carries a stable code beside its English text.
    def test_b6_errors_carry_codes(self):
        self.enter()
        self.ravi()
        code = lambda route, status=400, **p: self.post(route, status, **p)["code"]
        self.assertEqual("search_input", code("find", q="a"))
        self.assertEqual("save_first", code("study", lesson="clouds", kind="quiz", topic=0, at=20))
        self.assertEqual("save_first", code("find", q="clouds", lesson="clouds", at=20))
        self.assertEqual("not_reached", code("study", lesson="clouds", kind="quiz", topic=1, at=12))
        self.assertEqual("check_closed", code("check", id="gone", choice=0))
        self.assertEqual("review_closed", code("later", lesson="winds", topic=0))
        self.assertEqual("invalid", code("language", lang="fr"))
        self.post("teacher/review", key="winds.0.quiz", action="reject")
        refused = self.quiz(400)
        self.assertEqual(("no_practice", "There's no practice for this part yet."), (refused["code"], refused["error"]))
        self.assertEqual("edit_choices", code("teacher/review", key="winds.1.quiz", action="edit",
                                              changes=dict(choices=["a", "a", "b"])))
        self.assertEqual("class_course", code("teacher/sessions", title="t", course="none", start="2027-01-01T10:00",
                                              minutes=45, provider="zoom"))
        self.assertEqual("class_missing", code("teacher/sessions/nope/recording", lesson="winds"))
        fresh = self.app.test_client()
        self.assertEqual("session_missing", self.send(fresh, "POST", "persona", 400, dict(id="ravi"))["code"])
        self.assertEqual("teacher_code", self.send(fresh, "GET", "teacher/class", 403)["code"])
        self.assertEqual("wrong_code", self.send(fresh, "POST", "teacher/enter", 403, dict(code="000000"))["code"])
        # A check started before "Start fresh" belongs to the old profile.
        task = self.quiz(topic=1, at=16)
        self.post("reset", confirm=True)
        self.assertEqual("check_closed", code("check", id=task["id"], choice=0))

    # B7: the app's own search reads Roman-script Hindi.
    def test_b7_the_app_search_reads_roman_hindi(self):
        self.assertIs(gloss.Search, server.Library)

    # B8, B18: live classes.
    def test_b8_learners_get_upcoming_classes_then_recordings(self):
        self.enter()
        start = lambda hours: __import__("datetime").datetime.fromtimestamp(self.now + hours * 3600).isoformat(
            timespec="minutes")
        gone = self.session(title="Finished", start=start(-50))
        taped = self.session(title="Recorded", start=start(-30))
        older = self.session(title="Recorded earlier", start=start(-80))
        soon = self.session(title="Tomorrow", start=start(20))
        running = self.session(title="Now", start=start(-.5))
        for s in (taped, older):
            self.post(f"teacher/sessions/{s['id']}/recording", lesson="contours")
        mine = self.get("state")["sessions"]
        self.assertEqual([("Now", False), ("Tomorrow", False), ("Recorded", True), ("Recorded earlier", True)],
                         [(s["title"], s["ended"]) for s in mine])
        self.assertEqual(5, len(self.get("teacher/sessions")["sessions"]))  # the teacher keeps every class
        # Deleting is the teacher's, takes the attendance with it, and reaches the learner.
        self.post(f"teacher/sessions/{soon['id']}/attendance", provider="zoom",
                  csv="Name (original name),Duration (minutes)\nAsha,5\n")
        other = self.app.test_client()
        self.send(other, "DELETE", f"teacher/sessions/{soon['id']}", 403)
        left = self.send(self.c, "DELETE", f"teacher/sessions/{soon['id']}", 200)["sessions"]
        self.assertEqual(4, len(left))
        self.assertNotIn("Tomorrow", [s["title"] for s in self.get("state")["sessions"]])
        self.assertEqual([], teacher.run(self.records, "SELECT * FROM attendance"))
        self.send(self.c, "DELETE", f"teacher/sessions/{soon['id']}", 400)
        self.assertEqual(gone["id"], self.get("teacher/sessions")["sessions"][1]["id"])

    def test_b18_classes_belong_to_one_browser(self):
        self.enter()
        mine = self.session()
        self.post(f"teacher/sessions/{mine['id']}/attendance", provider="zoom",
                  csv="Name (original name),Duration (minutes)\nAsha,5\n")
        other = self.app.test_client()
        self.enter(other)
        self.assertEqual([], self.send(other, "GET", "teacher/sessions", 200)["sessions"])
        self.assertEqual([], self.send(other, "GET", "teacher/class", 200)["sessions"])
        self.assertEqual([], self.send(other, "GET", "state", 200)["sessions"])
        for method, route, payload in (("GET", "invite.ics", None), ("POST", "recording", dict(lesson="scale")),
                                       ("POST", "attendance", dict(provider="zoom", csv="Name,Duration\nAsha,5\n")),
                                       ("DELETE", "", None)):
            r = other.open(f"/api/teacher/sessions/{mine['id']}/{route}".rstrip("/"), method=method, json=payload)
            self.assertEqual(400, r.status_code, route)
        self.assertEqual(1, self.get("teacher/sessions")["sessions"][0]["attendance"]["present"])
        self.assertEqual(1, len(self.get("state")["sessions"]))
        # The stored owner is a hash. The browser's key itself is nowhere in the table.
        base = self.c.get_cookie(COOKIE).value.split("~")[0]
        (owner,), = teacher.run(self.records, "SELECT owner FROM sessions")
        self.assertRegex(owner, r"^[a-f0-9]{64}$")
        self.assertNotIn(base, str(teacher.run(self.records, "SELECT * FROM sessions")))
        # A class saved before owners existed joins the first class a teacher opens, once.
        teacher.run(self.records, "UPDATE sessions SET owner=NULL")
        self.assertEqual(1, len(self.send(other, "GET", "teacher/sessions", 200)["sessions"]))
        self.assertEqual([], self.get("teacher/sessions")["sessions"])

    # B9: the lecture search is loaded at startup too.
    def test_b9_startup_warms_the_lecture_search(self):
        finder, pack = Mock(), Mock()
        pack.courses = [dict(lessons=[dict(id="a", duration=10), dict(id="b", duration=20)])]
        pack.search.side_effect = [RuntimeError("the phrase"), []]
        with self.assertLogs("learning.server", "WARNING") as logs:
            server.warm(finder, pack)
        finder.warm.assert_called_once_with()
        self.assertEqual([(("a", "warm"), dict(until=10, k=1)), (("b", "warm"), dict(until=20, k=1))],
                         [(c.args, c.kwargs) for c in pack.search.call_args_list])
        self.assertNotIn("the phrase", str(logs.output))
        server.warm(Mock())  # no lecture library

    # B10, B11: the teacher sign-in.
    def test_b10_wrong_codes_pause_sign_in(self):
        fresh = self.app.test_client()
        enter = lambda code, status: self.send(fresh, "POST", "teacher/enter", status, dict(code=code))
        for _ in range(8):
            enter("", 403)  # not a guess at a six-digit code
        for guess in range(teacher.TRIES):
            enter(f"{guess:06d}", 403)
        locked = enter("246810", 429)
        self.assertEqual("locked", locked["code"])
        self.assertTrue(0 < locked["wait"] <= teacher.LOCK + 1)
        self.send(fresh, "GET", "teacher/class", 403)
        self.now += teacher.LOCK + 1
        enter("246810", 200)
        # A right code clears the count.
        for guess in range(teacher.TRIES - 1):
            enter(f"{guess:06d}", 403)
        enter("246810", 200)
        for guess in range(teacher.TRIES - 1):
            enter(f"{guess:06d}", 403)
        enter("246810", 200)

    def test_b11_sign_out_and_expiry(self):
        self.enter()
        token = self.c.get_cookie(teacher.COOKIE).value
        self.get("teacher/class")
        self.assertEqual(dict(ok=True), self.post("teacher/leave"))
        self.assertIsNone(self.c.get_cookie(teacher.COOKIE))
        self.c.set_cookie(teacher.COOKIE, token)  # a copied cookie is dead as well
        self.get("teacher/class", 403)
        self.post("teacher/leave")  # signing out twice is harmless
        self.enter()
        self.now += teacher.SHIFT - 1
        self.get("teacher/class")
        self.now += 2
        self.get("teacher/class", 403)

    # B14: one count for "with help" and "on your own".
    def test_b14_learner_and_teacher_share_one_count(self):
        self.enter()
        both = lambda: (self.get("state")["summary"],
                        {k: self.get("teacher/student/ravi")[k] for k in ("helped", "own")})
        self.ravi()
        self.assertEqual((dict(helped=dict(passed=3, total=4), own=dict(passed=1, total=1)),) * 2, both())
        # A miss and its follow-up are one idea: five ideas with help, not six answers.
        self.miss(self.quiz())
        follow = self.quiz()
        self.assertTrue(follow["followUp"])
        self.post("check", id=follow["id"], choice=RECHECKS["winds.0.quiz"]["answer"])
        self.assertEqual((dict(helped=dict(passed=4, total=5), own=dict(passed=1, total=1)),) * 2, both())
        # A next-day review answered after opening its hint was helped. Without the hint it is his own.
        self.post("later", lesson="winds", topic=1, action="hint")
        task = self.post("later", lesson="winds", topic=1)
        self.assertTrue(self.post("check", id=task["id"], choice=LATER["winds.1.quiz"]["answer"])["hintUsed"])
        self.assertEqual((dict(helped=dict(passed=4, total=5), own=dict(passed=1, total=1)),) * 2, both())
        self.now += DAY + 60
        task = self.post("later", lesson="winds", topic=0)
        self.post("check", id=task["id"], choice=LATER["winds.0.quiz"]["answer"])
        self.enter()
        self.assertEqual((dict(helped=dict(passed=3, total=4), own=dict(passed=2, total=2)),) * 2, both())

    # B15: answers keep what was chosen, when, and the wording at the time.
    def test_b15_answers_keep_their_wording(self):
        self.enter()
        self.ravi()
        wrong = (BANK["winds.0.quiz"]["answer"] + 1) % 3
        said = BANK["winds.0.quiz"]["choices"][wrong]
        self.miss(self.quiz())
        read = self.get("entry/sky")
        entry = {l["id"]: 0 for l in read}
        self.post("path", course="sky", budget=None, answers=entry, seen={l["id"]: l["stamp"] for l in read})
        stored = self.records.get(self.c.get_cookie(COOKIE).value)["attempts"][-3:]
        for a in stored:
            q = learner.LESSONS[a["lesson"]]["diagnostic"]
            self.assertEqual(("diagnostic", 0, self.now, q["choices"][0], q["choices"][q["answer"]]),
                             tuple(a[k] for k in ("kind", "choice", "when", "choiceText", "correctText")))
        self.post("teacher/review", key="winds.0.quiz", action="edit", changes=dict(choices=["One", "Two", "Three"]))
        detail = self.get("teacher/student/ravi")
        practice = next(a for a in detail["attempts"] if (a["lesson"], a["topic"]) == ("winds", 0))
        self.assertEqual((said, BANK["winds.0.quiz"]["choices"][BANK["winds.0.quiz"]["answer"]]),
                         (practice["choiceText"], practice["correctText"]))
        self.assertTrue(all(a["choiceText"] and a["correctText"] for a in detail["attempts"]))
        topic = next(t for t in self.get("teacher/class")["topics"] if (t["lesson"], t["topic"]) == ("winds", 0))
        self.assertEqual(said, topic["commonWrong"]["text"])
        self.assertFalse(BANNED & keys(self.get("state")))

    # B16, B17: the sample students.
    def test_b16_a_sample_student_can_be_restored(self):
        seeded = self.ravi("hi")
        blank = self.post("reset", confirm=True)
        self.assertEqual(("", [False]), (blank["persona"], [p["sample"] for p in blank["personas"] if p["id"] == "ravi"]))
        self.assertEqual("", self.post("persona", id="ravi")["persona"])  # switching alone never reseeds
        for bad in ("yes", 1, None):
            self.post("persona", 400, id="ravi", restore=bad)
        back = self.restore("ravi")
        self.assertEqual(("ravi", "Ravi", "hi", True), tuple(back[k] for k in ("persona", "name", "lang", "sample")))
        self.assertEqual(seeded["courses"], back["courses"])
        # Both are samples again, and the page is still the student it restored from.
        self.assertEqual([dict(id="asha", name="Asha", lang="en", sample=True, here=False),
                          dict(id="ravi", name="Ravi", lang="hi", sample=True, here=True)],
                         [{k: v for k, v in p.items() if k != "version"} for p in back["personas"]])
        # A restore that does not say what it replaces is refused.
        self.post("persona", 400, id="ravi", restore=True)
        self.post("persona", 409, id="ravi", restore=True, was=dict(ravi=self.get("state")["personas"][1]["version"]))
        # Restoring the other student from here works too, and moves this tab to her.
        self.post("persona", id="asha")
        self.post("reset", confirm=True)
        self.post("persona", id="ravi")
        self.assertEqual("asha", self.restore("asha")["persona"])
        self.assertEqual(4, len(self.records.get(self.c.get_cookie(COOKIE).value)["attempts"]))

    def test_b17_a_stale_tab_cannot_change_the_other_student(self):
        stale = {"X-Orbit-Shown": self.send(self.c, "GET", "state", 200)["shown"]}
        self.post("persona", id="ravi")  # another tab switched; this one still shows Asha
        refused = self.send(self.c, "POST", "reset", 409, dict(confirm=True), stale)
        self.assertEqual("persona_changed", refused["code"])
        self.send(self.c, "POST", "view", 409, dict(lesson="winds", position=3, ranges=[[0, 3]]), stale)
        ravi = self.records.get(self.c.get_cookie(COOKIE).value)
        self.assertEqual(("ravi", 5), (ravi["persona"], len(ravi["attempts"])))
        # Reading and switching student stay open, so the tab can catch up.
        self.assertEqual("ravi", self.send(self.c, "GET", "state", 200, headers=stale)["persona"])
        caught_up = self.send(self.c, "POST", "persona", 200, dict(id="ravi"), stale)
        self.assertEqual("ravi", caught_up["persona"])
        current = {"X-Orbit-Shown": caught_up["shown"]}
        self.send(self.c, "POST", "view", 200, dict(lesson="winds", position=3, ranges=[[0, 3]]), current)
        fresh = self.send(self.c, "POST", "reset", 200, dict(confirm=True), current)
        self.assertEqual("", fresh["persona"])
        # Starting fresh made a new record, so a page from before it is stale as well.
        self.send(self.c, "POST", "language", 409, dict(lang="hi"), current)
        mine = {"X-Orbit-Shown": fresh["shown"]}
        self.send(self.c, "POST", "language", 200, dict(lang="hi"), mine)
        self.post("language", lang="en")  # a client that sends no header is not refused
        # With both students started fresh, a tab showing one still cannot write to the other.
        self.post("persona", id="asha")
        other = self.post("reset", confirm=True)
        self.assertEqual(("", ""), (other["persona"], fresh["persona"]))
        self.assertNotEqual(other["shown"], fresh["shown"])
        self.send(self.c, "POST", "language", 409, dict(lang="hi"), mine)
        self.assertNotIn(self.c.get_cookie(COOKIE).value, other["shown"])

    # B21, B22: attendance.
    def test_b21_a_shared_first_name_matches_nobody(self):
        people = [dict(name="Asha"), dict(name="Ravi Kumar")]
        live.match(people, dict(a="Asha Rao", b="Asha Mehta", ravi="Ravi"))
        self.assertEqual([None, "ravi"], [p["student"] for p in people])
        people = [dict(name="Asha Verma"), dict(name="Ravi Kumar")]
        live.match(people, dict(asha="Asha", ravi="Ravi"))
        self.assertEqual(["asha", "ravi"], [p["student"] for p in people])

    def test_b22_a_bad_upload_keeps_the_last_good_one(self):
        self.enter()
        s = self.session()
        route = f"teacher/sessions/{s['id']}/attendance"
        head = "Name (original name),Duration (minutes)\n"
        self.post(route, provider="zoom", csv=head + "Asha,5\nRavi,7\n")
        for csv, code in ((head + "Asha," + "9" * 400 + "\n", "attendance_duration"),
                          (head + "Asha,99999999\n", "attendance_duration"),
                          (head + "Asha," + "9" * 400 + "h\n", "attendance_duration"),
                          (head, "attendance_empty"), ("a,b\n1,2\n", "attendance_format")):
            self.assertEqual(code, self.post(route, 400, provider="zoom", csv=csv)["code"])
        self.assertEqual("attendance_input", self.post(route, 400, provider="webex", csv="x")["code"])
        kept = self.get("teacher/sessions")["sessions"][0]["attendance"]
        self.assertEqual((2, [5, 7]), (kept["present"], [r["minutes"] for r in kept["rows"]]))

    def test_b23_the_upload_limit_needs_flask_3_1(self):
        wanted = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text()
        self.assertIn("Flask>=3.1,", wanted)

    # B24, B25: one language per piece of text, and the browser is told which.
    def test_b24_an_edited_item_is_served_whole_in_the_edits_language(self):
        self.enter()
        self.ravi("hi")
        hindi = self.quiz(topic=2, at=24)
        self.assertEqual(("hi", materials.HI["study"]["winds.2.quiz"]["question"]), (hindi["lang"], hindi["question"]))
        self.assertEqual("hi", self.post("study", lesson="winds", kind="explain", topic=2, at=24)["lang"])
        self.post("teacher/review", key="winds.0.quiz", action="edit", changes=dict(question="A reworded question?"))
        mixed = self.quiz()
        self.assertEqual(("en", "A reworded question?", BANK["winds.0.quiz"]["choices"]),
                         (mixed["lang"], mixed["question"], mixed["choices"]))
        done = self.miss(mixed)
        self.assertEqual(("en", BANK["winds.0.quiz"]["explanation"], BANK["winds.0.quiz"]["quote"]),
                         (done["lang"], done["explanation"], done["quote"]))
        from learning.materials import FEEDBACK
        self.assertIn(done["choiceFeedback"], FEEDBACK["winds.0.quiz"][0])  # the English note, not the Hindi one
        self.assertEqual("hi", self.post("check", id=hindi["id"], choice=0)["lang"])

    def test_b25_search_previews_follow_the_learners_language(self):
        english = self.post("find", q="how do clouds form", preview=True)["hits"][0]
        self.assertEqual(dict(source="speech", text="This change is called condensation.", lang="en", summary=False),
                         english["preview"])
        self.ravi("hi")
        hindi = self.post("find", q="बादल कैसे बनते हैं", preview=True)["hits"][0]
        chapter = materials.HI["catalog"]["lessons"]["clouds"]["chapters"][1]
        self.assertEqual(dict(source="speech", text=chapter["text"], lang="hi", summary=True), hindi["preview"])
        self.assertNotIn("preview", self.post("find", q="बादल कैसे बनते हैं")["hits"][0])
        visual = materials.preview_text(learner.LESSONS["clouds"], 1, dict(source="visual", text="x"), "hi")
        self.assertEqual((chapter["visual"], "hi", True), (visual["text"], visual["lang"], visual["summary"]))


if __name__ == "__main__":
    unittest.main()
