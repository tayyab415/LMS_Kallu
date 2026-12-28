"""A lecture pack wired into one app: listing, files, teacher-gated practice, search and long viewing."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from learning import learner, lectures, teacher
from learning.server import COOKIE, create_app

BANNED = {"attempts","activity","ranges","vectors","pending","skill_vectors","diagnostic","model",
          "benchmark","answer","mastery"}
CUES = [(1, 3, "A loop repeats a block of code."),
        (100, 110, "The while loop checks its condition first."),
        (2000, 2010, "A for loop counts with a variable."),
        (3500, 3510, "Recursion calls the function again.")]


def keys(value):
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys(v)}
    return {k for v in value for k in keys(v)} if isinstance(value, list) else set()


def stamp(s):
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}.000"


class LectureApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        cls.film = False
        if shutil.which("ffmpeg"):
            made = subprocess.run(
                ["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=5",
                 "-t", "4", "-pix_fmt", "yuv420p", str(cls.folder / "loops.mp4")], capture_output=True)
            cls.film = made.returncode == 0
        if not cls.film:
            (cls.folder / "loops.mp4").write_bytes(bytes(range(256)) * 8)
        (cls.folder / "loops.vtt").write_text("WEBVTT\n\n" + "\n\n".join(
            f"{stamp(a)} --> {stamp(b)}\n{text}" for a, b, text in CUES) + "\n")
        (cls.folder / "private.vtt").write_text("unlisted")
        # The film is four seconds, so the first section's still exists; the lesson is an hour.
        lesson = dict(id="loops", title="Loops", summary="Repeating work", skill="loops", requires=[],
                      duration=3600, media="loops.mp4", credit="Fixture lecture. CC BY-NC-SA 4.0.",
                      captions={"en": "loops.vtt"},
                      chapters=[dict(title="Introduction", text="What a loop is", visual="", start=0, end=4),
                                dict(title="While", text="Condition first", visual="", start=4, end=1800),
                                dict(title="For and recursion", text="Counting", visual="", start=1800,
                                     end=3600)])
        items = {}
        for i, quote in enumerate((CUES[0][2], CUES[1][2], CUES[2][2])):
            base = dict(topic=i, quote=quote, origin="ai-draft")
            items[f"loops.{i}.quiz"] = dict(**base, question=f"Question {i}?", answer=1,
                                            choices=["Never", "Each pass", "Once"], explanation="Because.")
            items[f"loops.{i}.explain"] = dict(**base, steps=["See", "Think", "Do"])
        course = dict(id="coding", title="Coding", description="Programs", skills=[],
                      source=dict(name="Local", licence="CC BY-NC-SA 4.0", url="https://example.org"),
                      lessons=[lesson])
        (cls.folder / "pack.json").write_text(json.dumps(dict(version=1, courses=[course], items=items)))
        # Word search only: the optional local encoder is slow to load and is tested elsewhere.
        encoder = patch.object(lectures, "local_encoder", return_value=None)
        encoder.start()
        cls.addClassCleanup(encoder.stop)
        cls.pack = lectures.load(cls.folder)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = 1_800_000_000.0
        self.app = create_app(Path(tmp.name), finder=None, teacher_code="246810", lectures=self.pack,
                              clock=lambda: self.now)
        self.c = self.app.test_client()

    def get(self, route, status=200):
        r = self.c.get("/api/" + route)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def post(self, route, status=200, **payload):
        r = self.c.post("/api/" + route, json=payload)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def enrol(self, position=0):
        self.get("state")
        state = self.post("path", course="coding", budget=None, answers={})["state"]
        if position:
            self.post("view", lesson="loops", position=position, ranges=[[0, position]])
        return state

    def review(self, key, action="approve", status=200, **more):
        if not self.c.get_cookie(teacher.COOKIE):
            self.post("teacher/enter", code="246810")
        return self.post("teacher/review", status, key=key, action=action, **more)

    def test_listed_as_lecture_and_never_recommended(self):
        state = self.get("state")
        self.assertFalse(keys(state) & BANNED)
        self.assertEqual(len(learner.CATALOG) + 1, len(state["courses"]))
        course = state["courses"][-1]
        self.assertEqual(("coding", "lecture", False, ""),
                         (course["id"], course["kind"], course["enrolled"], course["reason"]))
        self.assertEqual(dict(name="Local", licence="CC BY-NC-SA 4.0", url="https://example.org"),
                         course["source"])
        lesson = course["lessons"][0]
        self.assertEqual(("/lectures/loops/loops.mp4", {"en": "/lectures/loops/loops.vtt"},
                          "Fixture lecture. CC BY-NC-SA 4.0.", 3600),
                         (lesson["media"], lesson["captions"], lesson["credit"], lesson["duration"]))
        self.assertEqual([0, 4, 1800], [ch["start"] for ch in lesson["chapters"]])
        self.assertTrue(all("kind" not in c and "media" not in c["lessons"][0] for c in state["courses"][:6]))
        self.assertNotIn("coding", state["picks"])
        self.assertEqual([], self.get("entry/coding"))
        # Entry answers belong to the short courses only.
        self.post("path", 400, course="coding", budget=None, answers={"loops": 1})
        state = self.enrol(3600)
        self.assertEqual((["loops"], ["loops"], True), (state["courses"][-1]["path"],
                         state["courses"][-1]["fullPath"], state["courses"][-1]["enrolled"]))
        state = self.get("state")
        self.assertEqual(([], 100, "loops"), (state["courses"][-1]["path"], state["courses"][-1]["viewed"],
                                              state["resume"]))
        self.assertNotIn("coding", state["picks"])

    def test_library_stays_in_its_own_app(self):
        self.enrol(200)
        cookie = self.c.get_cookie(COOKIE).value
        self.assertEqual((), learner.EXTRA.get())
        self.assertNotIn("loops", learner.LESSONS)
        with tempfile.TemporaryDirectory() as tmp:
            plain = create_app(Path(tmp), finder=None).test_client()
            self.assertEqual(len(learner.CATALOG), len(plain.get("/api/state").json["courses"]))
            self.assertEqual(404, plain.get("/lectures/loops/loops.mp4").status_code)
            self.assertEqual(400, plain.post("/api/view", json=dict(
                lesson="loops", position=1, ranges=[])).status_code)
        # The same record opened without the library (--no-lectures) still loads.
        plain = create_app(self.app.extensions["records"].database.parent, finder=None,
                           teacher_code="246810").test_client()
        plain.set_cookie(COOKIE, cookie)
        state = plain.get("/api/state").json
        self.assertEqual((len(learner.CATALOG), ""), (len(state["courses"]), state["resume"]))
        plain.post("/api/teacher/enter", json={"code": "246810"})
        self.assertEqual(200, plain.get("/api/teacher/class").status_code)
        self.assertEqual(200, plain.get("/api/teacher/student/asha").status_code)

    def test_only_listed_files_with_byte_ranges(self):
        data = (self.folder / "loops.mp4").read_bytes()
        whole = self.c.get("/lectures/loops/loops.mp4")
        self.assertEqual((200, "video/mp4", data), (whole.status_code, whole.mimetype, whole.data))
        part = self.c.get("/lectures/loops/loops.mp4", headers={"Range": "bytes=10-19"})
        self.assertEqual((206, data[10:20], f"bytes 10-19/{len(data)}"),
                         (part.status_code, part.data, part.headers["Content-Range"]))
        captions = self.c.get("/lectures/loops/loops.vtt")
        self.assertEqual((200, "text/vtt"), (captions.status_code, captions.mimetype))
        self.assertIn("default-src 'self'", captions.headers["Content-Security-Policy"])
        for path in ("/lectures/loops/pack.json", "/lectures/loops/private.vtt", "/lectures/phases/loops.mp4",
                     "/lectures/loops/..%2Floops.mp4", "/lectures/loops/%2e%2e/loops.mp4",
                     "/lectures/other/loops.mp4", "/lectures/loops/", "/media/loops.mp4"):
            self.assertEqual(404, self.c.get(path).status_code, path)

    def test_practice_waits_for_the_teacher(self):
        self.enrol(2000)
        ask = dict(lesson="loops", kind="quiz", topic=1, at=2000)
        for kind in ("quiz", "explain"):
            self.assertEqual("There's no practice for this part yet.",
                             self.post("study", 400, **dict(ask, kind=kind))["error"])
        listed = self.review("loops.1.quiz", "edit", changes={"question": "When is the condition checked?"})
        self.assertEqual(("draft", "ai-draft", True), (listed["status"], listed["origin"], listed["edited"]))
        self.post("study", 400, **ask)
        page = self.get("teacher/questions?lesson=loops")
        self.assertEqual(("coding", 3600), (page["lesson"]["course"], page["lesson"]["duration"]))
        self.assertEqual([["quiz", "explain"]] * 3, [[i["kind"] for i in ch["items"]] for ch in page["chapters"]])
        self.assertEqual({"draft"}, {i["status"] for ch in page["chapters"] for i in ch["items"]})
        self.assertEqual(1, page["chapters"][1]["items"][0]["answer"])
        self.assertEqual("approved", self.review("loops.1.quiz")["status"])
        q = self.post("study", **ask)
        self.assertEqual(("When is the condition checked?", ["Never", "Each pass", "Once"], True, False, False),
                         (q["question"], q["choices"], q["counts"], q["live"], q["canCreate"]))
        self.assertNotIn("answer", q)
        # Its neighbour is still a draft.
        self.post("study", 400, **dict(ask, topic=0))
        done = self.post("check", id=q["id"], choice=0)
        self.assertEqual((False, 1, None, True, CUES[1][2]),
                         (done["correct"], done["answer"], done["choiceFeedback"], done["counts"], done["quote"]))
        self.assertEqual(dict(lesson="loops", start=4, end=1800), done["evidence"])
        # A lecture section has one question, so a miss can be closed after it.
        self.assertEqual([dict(topic=1, correct=False, kind="practice", helped=True, canFinish=True, single=True)],
                         done["state"]["courses"][-1]["lessons"][0]["checks"])
        self.assertNotIn("coding", done["state"]["picks"])
        # One question per section: asking again repeats it without credit.
        again = self.post("study", **ask)
        self.assertEqual(("When is the condition checked?", False, False),
                         (again["question"], again["counts"], again["followUp"]))
        self.assertFalse(self.post("check", id=again["id"], choice=1)["counts"])
        # The next day the same approved question is the review.
        self.now += 25 * 60 * 60
        due = self.get("state")["review"]["due"]
        self.assertEqual([("loops", 1, "While")], [(r["lesson"], r["topic"], r["title"]) for r in due])
        later = self.post("later", lesson="loops", topic=1)
        self.assertEqual("When is the condition checked?", later["question"])
        self.assertTrue(self.post("check", id=later["id"], choice=1)["correct"])
        # A teacher sign-in lasts eight hours, so yesterday's has ended.
        self.get("teacher/student/asha", 403)
        self.post("teacher/enter", code="246810")
        student = self.get("teacher/student/asha")
        mine = [a for a in student["attempts"] if a["lesson"] == "loops"]
        self.assertEqual([("practice", "Never", "Each pass"), ("review", "Each pass", "Each pass")],
                         [(a["kind"], a["choiceText"], a["correctText"]) for a in mine])
        self.assertEqual("", next(c for c in student["courses"] if c["id"] == "coding")["learnerReason"])
        self.assertEqual(200, self.c.get("/api/teacher/class").status_code)
        # A rejected item is withdrawn from learners again.
        self.review("loops.1.quiz", "reject")
        self.post("study", 400, **ask)

    def reopened(self, lectures=None):
        """The same records and browser in an app started with another lecture library, or none."""
        app = create_app(self.app.extensions["records"].database.parent, finder=None, teacher_code="246810",
                         lectures=lectures, clock=lambda: self.now)
        client = app.test_client()
        client.set_cookie(COOKIE, self.c.get_cookie(COOKIE).value)
        self.assertEqual(200, client.post("/api/teacher/enter", json={"code": "246810"}).status_code)
        return client

    def test_b1_classes_for_a_missing_library_do_not_break_the_teacher_view(self):
        self.enrol()
        self.post("teacher/enter", code="246810")
        new = dict(title="Class", start="2027-06-01T10:00", minutes=45, provider="zoom")
        coding = self.post("teacher/sessions", course="coding", **new)
        maps = self.post("teacher/sessions", course="maps", **new)
        self.post(f"teacher/sessions/{maps['id']}/recording", lesson="loops")
        c = self.reopened()
        for route in ("class", "sessions"):
            listed = c.get("/api/teacher/" + route)
            self.assertEqual(200, listed.status_code, route)
            self.assertEqual([(maps["id"], None)], [(x["id"], x["recordingLesson"]) for x in listed.json["sessions"]])
        self.assertEqual(200, c.post("/api/teacher/sessions", json=dict(new, course="maps")).status_code)
        self.assertEqual(400, c.get(f"/api/teacher/sessions/{coding['id']}/invite.ics").status_code)
        self.assertEqual(200, c.get("/api/state").status_code)
        # With the library back, the class and the recording are too.
        self.assertEqual({coding["id"]: None, maps["id"]: "loops"}, {
            x["id"]: x["recordingLesson"] for x in self.get("teacher/sessions")["sessions"] if x["id"] in (
                coding["id"], maps["id"])})

    def test_b3_an_answer_on_a_removed_section_is_skipped(self):
        self.enrol(3600)
        self.review("loops.2.quiz")
        q = self.post("study", lesson="loops", kind="quiz", topic=2, at=3600)
        self.assertFalse(self.post("check", id=q["id"], choice=0)["correct"])
        # The lecture is rebuilt with two sections instead of three.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        shorter = Path(tmp.name) / "pack"
        shutil.copytree(self.folder, shorter)
        pack = json.loads((shorter / "pack.json").read_text())
        chapters = pack["courses"][0]["lessons"][0]["chapters"]
        chapters[1]["end"] = 3600
        del chapters[2], pack["items"]["loops.2.quiz"], pack["items"]["loops.2.explain"]
        (shorter / "pack.json").write_text(json.dumps(pack))
        c = self.reopened(lectures.load(shorter))
        state = c.get("/api/state")
        self.assertEqual(200, state.status_code)
        lesson = state.json["courses"][-1]["lessons"][0]
        self.assertEqual(([], None, None, ["prism"]), (lesson["checks"], lesson["result"], lesson["reviewTopic"],
                                                       [r["lesson"] for r in state.json["review"]["open"]]))
        self.assertEqual(200, c.get("/api/teacher/class").status_code)
        detail = c.get("/api/teacher/student/asha")
        self.assertEqual((200, []), (detail.status_code, [a for a in detail.json["attempts"] if a["lesson"] == "loops"]))

    def test_b4_a_missed_lecture_question_can_be_closed(self):
        self.enrol(3600)
        self.review("loops.1.quiz")
        ask = dict(lesson="loops", kind="quiz", topic=1, at=3600)
        first = self.post("study", **ask)
        self.assertTrue(first["single"])
        done = self.post("check", id=first["id"], choice=0)
        self.assertEqual((False, True, False), (done["correct"], done["counts"], done["canRetry"]))
        self.assertEqual([dict(topic=1, correct=False, kind="practice", helped=True, canFinish=True, single=True)],
                         done["state"]["courses"][-1]["lessons"][0]["checks"])
        self.assertEqual(["loops", "prism"], [r["lesson"] for r in done["state"]["review"]["open"]])
        closed = self.post("review", lesson="loops", topic=1)
        self.assertEqual(["prism"], [r["lesson"] for r in closed["review"]["open"]])
        self.assertIsNone(closed["courses"][-1]["lessons"][0]["result"])
        self.post("review", 400, lesson="loops", topic=1)  # nothing left to close
        self.post("review", 400, lesson="loops", topic=0)  # never answered

    def test_a_lecture_review_is_counted_with_its_question(self):
        # A lecture section has one question. Answered again as a review, it is the same item.
        self.enrol(3600)
        self.review("loops.1.quiz")
        first = self.post("study", lesson="loops", kind="quiz", topic=1, at=3600)
        self.assertTrue(self.post("check", id=first["id"], choice=1)["correct"])
        self.now += 24 * 60 * 60
        again = self.post("later", lesson="loops", topic=1)
        self.assertFalse(self.post("check", id=again["id"], choice=0)["correct"])
        self.post("teacher/enter", code="246810")
        items = {i["key"]: i["stats"] for ch in self.get("teacher/questions?lesson=loops")["chapters"]
                 for i in ch["items"]}
        self.assertEqual(dict(answered=2, correct=1, byChoice=[1, 1, 0], earlierWording=0), items["loops.1.quiz"])
        topic = next(t for t in self.get("teacher/class")["topics"] if t["lesson"] == "loops")
        self.assertEqual(dict(choice=0, count=1, text="Never"), topic["commonWrong"])
        shown = [(a["kind"], a["choiceText"], a["correctText"])
                 for a in self.get("teacher/student/asha")["attempts"] if a["lesson"] == "loops"]
        self.assertEqual([("practice", "Each pass", "Each pass"), ("review", "Never", "Each pass")], shown)

    def test_b12_state_says_what_each_section_offers(self):
        lesson = lambda: self.get("state")["courses"][-1]["lessons"][0]
        self.assertEqual([dict(quiz=False, explain=False)] * 3, lesson()["sections"])
        self.review("loops.1.quiz")
        self.review("loops.2.explain")
        self.assertEqual([dict(quiz=False, explain=False), dict(quiz=True, explain=False),
                          dict(quiz=False, explain=True)], lesson()["sections"])
        self.review("loops.1.quiz", "reject")
        self.assertFalse(lesson()["sections"][1]["quiz"])
        state = self.get("state")
        self.assertNotIn("Question 1?", json.dumps(state))
        self.assertFalse(keys(state) & BANNED)
        self.assertEqual([dict(quiz=True, explain=True)] * 3, state["courses"][0]["lessons"][0]["sections"])

    def test_hindi_learner_gets_the_english_lecture(self):
        self.enrol(2000)
        self.review("loops.1.quiz")
        self.post("language", lang="hi")
        self.assertEqual("Loops", self.get("state")["courses"][-1]["lessons"][0]["title"])
        self.assertEqual("Question 1?", self.post("study", lesson="loops", kind="quiz", topic=1, at=2000)["question"])

    def test_explanation_is_cards_and_a_frame(self):
        self.enrol(100)
        self.review("loops.0.explain")
        card = self.post("study", lesson="loops", kind="explain", topic=0, at=100)
        self.assertEqual((None, ["See", "Think", "Do"], CUES[0][2], "Introduction", 0, 4, ""),
                         tuple(card[k] for k in ("video", "steps", "quote", "title", "start", "end", "visual")))
        self.assertFalse(card["canCreate"])
        if not self.film:
            self.assertIsNone(card["image"])
            self.skipTest("ffmpeg is needed for the still frame")
        self.assertRegex(card["image"], r"^/clips/[a-f0-9]{64}\.jpg$")
        image = self.c.get(card["image"])
        self.assertEqual((200, "image/jpeg", b"\xff\xd8"), (image.status_code, image.mimetype, image.data[:2]))

    def test_search_stops_at_the_pause(self):
        self.enrol(1000)
        find = lambda status=200, **p: self.post("find", status, q="loop", lesson="loops", **p)
        early = find(at=1000)
        self.assertTrue(early["available"] and early["hits"])
        for hit in early["hits"]:
            self.assertEqual({"lesson", "topic", "start", "end", "text", "lang"}, set(hit))
            self.assertLessEqual(hit["end"], 1000)
            self.assertEqual("loops", hit["lesson"])
            self.assertIn(hit["topic"], (0, 1))
        self.assertNotIn("for loop", json.dumps(early))
        # A question in Roman-script Hindi is matched on its English words.
        self.assertEqual(early["hits"], self.post("find", q="loop kya hota hai", lesson="loops", at=1000)["hits"])
        self.assertEqual([], find(at=0)["hits"])
        # Asking past the saved position is refused; having watched on, the later passage appears.
        find(400, at=2500)
        self.post("view", lesson="loops", position=2500, ranges=[])
        late = find(at=2500)["hits"]
        self.assertTrue(any("for loop" in h["text"] and h["topic"] == 2 for h in late))
        self.assertTrue(all(h["end"] <= 2500 for h in late))
        self.assertTrue(all(h["end"] <= 1000 for h in find(at=1000)["hits"]))

    def test_an_hour_of_saves_keeps_every_second(self):
        self.enrol()
        self.post("view", lesson="loops", position=5, ranges=[[0, 5]], events=[dict(type="pause", value=5)])
        for start in range(5, 3600, 5):
            saved = self.post("view", lesson="loops", position=start + 5, ranges=[[start, start + 5]])
        self.assertEqual((3600, 3600, True, []),
                         (saved["seconds"], saved["position"], saved["watched"], saved["path"]))
        record = self.app.extensions["records"].get(self.c.get_cookie(COOKIE).value)
        self.assertEqual([[0, 3600]], record["progress"]["loops"]["ranges"])
        mine = [(e["type"], e["value"]) for e in record["activity"] if e["lesson"] == "loops"]
        # One running watch total, so the pause is still there for choosing a practice topic.
        self.assertEqual([("watch", 5), ("pause", 5), ("watch", 3600)], mine)
        self.assertTrue(any(e["lesson"] != "loops" for e in record["activity"]))


if __name__ == "__main__":
    unittest.main()
