"""The staff view: sign-in, this browser's two students, and control of what learners are served."""
from pathlib import Path
import tempfile
import unittest

from learning import teacher
from learning.materials import BANK, RECHECKS
from learning.server import COOKIE, create_app

BANNED = {"attempts","activity","ranges","vectors","pending","skill_vectors","diagnostic","model",
          "benchmark","answer","mastery"}


def keys(value):
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys(v)}
    return {k for v in value for k in keys(v)} if isinstance(value, list) else set()


class Staff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = create_app(Path(tmp.name), finder=None, teacher_code="246810")
        self.c = self.app.test_client()

    def enter(self):
        self.assertEqual(200, self.c.post("/api/teacher/enter", json={"code": "246810"}).status_code)

    def get(self, route, status=200):
        r = self.c.get("/api/" + route)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def post(self, route, status=200, **payload):
        r = self.c.post("/api/" + route, json=payload)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def quiz(self, status=200, **more):
        """Ravi asks for practice on the first part of a lesson he has watched."""
        return self.post("study", status, lesson="winds", kind="quiz", topic=0, at=8, **more)

    def test_sign_in(self):
        for route in ("class", "student/asha", "questions?lesson=phases", "sessions"):
            self.get("teacher/" + route, 403)
        self.post("teacher/review", 403, key="phases.0.quiz", action="reject")
        self.post("teacher/sessions", 403, title="x")
        for wrong in ("246811", "", 246810, None, "2468100"):
            self.post("teacher/enter", 403, code=wrong)
        self.assertIsNone(self.c.get_cookie(teacher.COOKIE))
        self.enter()
        cookie = self.c.get_cookie(teacher.COOKIE)
        self.assertTrue(cookie.http_only)
        self.assertNotIn("246810", cookie.value)
        self.get("teacher/class")
        # The session lives in this server's memory. A made-up or another server's cookie is refused.
        self.c.set_cookie(teacher.COOKIE, "made-up")
        self.get("teacher/class", 403)
        # A random code is six digits; the page is absent until its file exists.
        self.assertRegex(teacher.new_code(), r"^\d{6}$")
        self.assertIn(self.c.get("/teacher").status_code, (200, 404))

    def test_class_is_this_browsers_two_students(self):
        self.enter()
        view = self.get("teacher/class")  # no learner cookie yet: both rows are created
        base = self.c.get_cookie(COOKIE).value
        self.assertNotIn(base, str(view))
        asha, ravi = view["students"]
        self.assertEqual([("asha", "Asha", "en"), ("ravi", "Ravi", "hi")],
                         [(s["id"], s["name"], s["lang"]) for s in view["students"]])
        self.assertEqual(["sky", "maps", "optics"], [c["id"] for c in asha["enrolled"]])
        self.assertEqual((dict(passed=3, total=4),) * 2, (asha["helped"], ravi["helped"]))
        self.assertEqual(dict(passed=0, total=0), asha["own"])
        self.assertEqual((["prism"], ["scale"]), tuple([r["lesson"] for r in s["revisit"]] for s in (asha, ravi)))
        self.assertEqual(("prism", "scale"), (asha["next"]["lesson"], ravi["next"]["lesson"]))
        self.assertTrue(asha["next"]["reason"] and ravi["next"]["reason"])
        self.assertNotEqual(asha["next"]["reason"], ravi["next"]["reason"])
        self.assertEqual(dict(watched=4, total=9), ravi["lessons"])
        self.assertIsNone(asha["lastActive"])
        self.assertTrue(ravi["lastActive"])
        scale = next(t for t in view["topics"] if (t["lesson"], t["topic"]) == ("scale", 1))
        missed = BANK["scale.1.quiz"]["choices"][(BANK["scale.1.quiz"]["answer"] + 1) % 3]
        self.assertEqual((2, 1, 1, missed, 1), (*(scale[k] for k in ("attempted", "passed", "missed")),
                                                scale["commonWrong"]["text"], scale["commonWrong"]["count"]))
        self.assertEqual(dict(passed=1, total=1), ravi["own"])  # his seeded entry question
        self.assertEqual([], view["sessions"])
        # Another browser has its own class and cannot see this one's changes.
        self.post("profile", name="Asha B", interests=[], signals=True)
        self.assertEqual("Asha B", self.get("teacher/class")["students"][0]["name"])
        other = self.app.test_client()
        other.post("/api/teacher/enter", json={"code": "246810"})
        self.assertEqual(["Asha", "Ravi"], [s["name"] for s in other.get("/api/teacher/class").json["students"]])
        self.assertEqual(4, len(self.app.extensions["records"].database and teacher.run(
            self.app.extensions["records"], "SELECT id FROM learners")))

    def test_student_detail_separates_helped_from_own(self):
        self.enter()
        self.get("teacher/class")
        self.post("persona", id="ravi")
        wrong = (BANK["winds.0.quiz"]["answer"] + 1) % 3
        self.post("check", id=self.quiz()["id"], choice=wrong)  # open-book practice
        read = self.c.get("/api/entry/sky").json
        entry = {l["id"]: 0 for l in read}
        self.post("path", course="sky", budget=None, answers=entry,
                  seen={l["id"]: l["stamp"] for l in read})  # unaided entry questions
        detail = self.get("teacher/student/ravi")
        self.assertEqual(5, detail["helped"]["total"])
        self.assertEqual(4, detail["own"]["total"])  # three here and his seeded one
        self.assertEqual(["entry"] * 3, [a["kind"] for a in detail["attempts"][-3:]])
        practice = detail["attempts"][5]  # after four seeded answers and the seeded entry question
        self.assertEqual(("practice", "winds", 0, wrong, False), tuple(
            practice[k] for k in ("kind", "lesson", "topic", "choice", "correct")))
        item = BANK["winds.0.quiz"]
        self.assertEqual((item["choices"][wrong], item["choices"][item["answer"]]),
                         (practice["choiceText"], practice["correctText"]))
        self.assertTrue(practice["when"] and practice["chapterTitle"] and practice["lessonTitle"])
        maps = next(c for c in detail["courses"] if c["id"] == "maps")
        self.assertEqual(("scale", "missed"), (maps["next"]["lesson"], maps["next"]["why"]))
        self.assertTrue(maps["learnerReason"])
        self.assertEqual(["watched", "started", "new"], [l["status"] for l in maps["lessons"]])
        self.assertEqual({"choice": wrong, "text": item["choices"][wrong], "count": 1}, next(
            t for t in self.get("teacher/class")["topics"] if (t["lesson"], t["topic"]) == ("winds", 0))["commonWrong"])
        stats = self.get("teacher/questions?lesson=winds")["chapters"][0]["items"][0]["stats"]
        self.assertEqual((1, 0, 1), (stats["answered"], stats["correct"], stats["byChoice"][wrong]))
        self.get("teacher/student/nobody", 400)
        self.assertNotIn(self.c.get_cookie(COOKIE).value.split("~")[0], str(detail))

    def test_questions_and_review_decide_what_learners_get(self):
        self.enter()
        self.get("teacher/class")
        self.post("persona", id="ravi")
        self.post("language", lang="en")
        view = self.get("teacher/questions?lesson=winds")
        self.assertEqual(("winds", "weather"), (view["lesson"]["id"], view["lesson"]["course"]))
        self.assertEqual([["quiz", "recheck", "review", "explain"]] * 3,
                         [[i["kind"] for i in ch["items"]] for ch in view["chapters"]])
        first = view["chapters"][0]["items"][0]
        source = BANK["winds.0.quiz"]
        self.assertEqual(("winds.0.quiz", "approved", "reviewed", False, source["answer"], source["question"]),
                         tuple(first[k] for k in ("key", "status", "origin", "edited", "answer", "question")))
        self.assertEqual(3, len(first["feedback"]))
        self.assertEqual(3, len(view["chapters"][0]["items"][3]["steps"]))
        self.get("teacher/questions?lesson=nothing", 400)

        # Rejected: the learner gets a plain 400. Approved again: the question is back.
        self.assertEqual("rejected", self.post("teacher/review", key="winds.0.quiz", action="reject",
                                               reason="Ambiguous")["status"])
        self.assertEqual("There's no practice for this part yet.", self.quiz(400)["error"])
        self.assertEqual("approved", self.post("teacher/review", key="winds.0.quiz", action="approve")["status"])
        self.assertEqual(source["question"], self.quiz()["question"])

        # An edit changes the wording, never the answer index.
        choices = ["First new choice", "Second new choice", "Third new choice"]
        edited = self.post("teacher/review", key="winds.0.quiz", action="edit",
                           changes=dict(question="A reworded question?", choices=choices, explanation="Because."))
        self.assertEqual((True, "approved", source["answer"]), (edited["edited"], edited["status"], edited["answer"]))
        task = self.quiz()
        self.assertEqual(("A reworded question?", choices), (task["question"], task["choices"]))
        self.assertNotIn("answer", task)
        result = self.post("check", id=task["id"], choice=(source["answer"] + 1) % 3)
        self.assertEqual((False, source["answer"], "Because.", None), tuple(
            result[k] for k in ("correct", "answer", "explanation", "choiceFeedback")))
        self.assertEqual(RECHECKS["winds.0.quiz"]["question"], self.quiz()["question"])
        for bad in (dict(answer=1), dict(question=""), dict(choices=["a", "b"]), dict(choices=["a", "a", "b"]),
                    dict(question="ok", topic=2), {}, dict(explanation=5)):
            self.post("teacher/review", 400, key="winds.0.quiz", action="edit", changes=bad)
        self.post("teacher/review", 400, key="winds.0.explain", action="edit", changes=dict(question="x"))
        self.post("teacher/review", 400, key="winds.9.quiz", action="approve")
        self.post("teacher/review", 400, key="winds.0.quiz", action="publish")
        self.assertEqual(source["answer"], self.get("teacher/questions?lesson=winds")["chapters"][0]["items"][0]["answer"])
        self.assertEqual(BANK["winds.0.quiz"], source)  # the shared bank is never changed

        # An edit is kept while rejected and through a restart. Hindi does not undo it.
        self.post("teacher/review", key="winds.1.explain", action="reject")
        self.post("study", 400, lesson="winds", kind="explain", topic=1, at=16, video=False)
        again = create_app(self.app.extensions["records"].database.parent, finder=None, teacher_code="1").extensions["staff"]
        self.assertEqual("rejected", again.content.look("winds.1.explain")[1])
        self.assertEqual("A reworded question?", again.content.item("study", "winds.0.quiz", "hi")["question"])
        self.assertFalse(BANNED & keys(self.c.get("/api/state").json))

    def test_draft_items_wait_for_approval(self):
        draft = dict(question="Q?", choices=["a", "b", "c"], answer=2, explanation="E", quote="q", topic=0,
                     origin="ai-draft")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app = create_app(Path(tmp.name), finder=None)
        content = teacher.Content(app.extensions["records"], {"talk.0.quiz": draft})
        self.assertEqual("draft", content.look("talk.0.quiz")[1])
        with self.assertRaises(teacher.InputError):
            content.item("study", "talk.0.quiz", "en")
        content.decide("talk.0.quiz", "edit", dict(question="Better?"), None, 1)
        with self.assertRaises(teacher.InputError):
            content.item("study", "talk.0.quiz", "en")
        content.decide("talk.0.quiz", "approve", None, None, 2)
        self.assertEqual(dict(draft, question="Better?", lang="en", edited=True), content.item("study", "talk.0.quiz", "en"))


if __name__ == "__main__":
    unittest.main()
