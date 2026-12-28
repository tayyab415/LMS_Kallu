"""Hindi is served field by field from optional sidecars, with English filling every gap."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from learning import clips, learner, materials, teacher
from learning.materials import BANK, FEEDBACK, LATER, RECHECKS
from learning.server import create_app

L=learner.LESSONS["phases"]
FIXTURES={
    "catalog":{"courses":{"sky":{"title":"आकाश","description":"आकाश का वर्णन"}},
               "lessons":{"phases":{
                   "title":"चंद्रमा की कलाएँ",
                   "chapters":[{"title":"पहला भाग","text":"पहला पाठ","visual":"पहला चित्र"},
                               {"title":"दूसरा भाग","text":7,"visual":""}],
                   "diagnostic":{"question":"प्रश्न?","choices":["क","ख"],"explanation":"कारण"}}}},
    "study":{"phases.0.quiz":{"question":"अभ्यास?","choices":["क","ख","ग"],"explanation":"व्याख्या",
                              "quote":"पहला पाठ","answer":2,"topic":2},
             "phases.0.explain":{"steps":["एक","दो","तीन"],"quote":"पहला पाठ"},
             "phases.1.explain":{"steps":["एक","दो"]}},
    "recheck":{"phases.0.quiz":{"question":"दोबारा?"}},
    "later":{"phases.0.quiz":{"question":"बाद में?","choices":["क","ख","ग"]}},
    "feedback":{"phases.0.quiz":[["अ","आ","इ"],[None,None,None]]},
}


class Language(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.sidecars=self.home/"hi"
        self.sidecars.mkdir()
        for name,value in FIXTURES.items():
            (self.sidecars/(name+".hi.json")).write_text(json.dumps(value),encoding="utf-8")
        materials.load_hindi(self.sidecars)
        self.addCleanup(materials.load_hindi)
        # These translations count as checked against the English they stand for.
        checked=patch.object(materials,"TRANSLATED",teacher.translations())
        checked.start()
        self.addCleanup(checked.stop)
        self.now=1_800_000_000
        self.app=create_app(self.home/"store",clock=lambda:self.now,finder=None)
        self.c=self.app.test_client()
        self.english=self.c.get("/api/state").json
        self.post("view",lesson="phases",position=L["duration"],ranges=[])

    def post(self,route,status=200,**payload):
        response=self.c.post("/api/"+route,json=payload)
        self.assertEqual(response.status_code,status,(route,response.json))
        return response.json

    def lesson(self,state):
        return next(l for c in state["courses"] for l in c["lessons"] if l["id"]=="phases")

    def test_language_switch_and_dashboard(self):
        for bad in ({},{"lang":"fr"},{"lang":1},{"lang":["hi"]}):
            self.post("language",400,**bad)
        self.assertEqual("en",self.english["lang"])
        hi=self.post("language",lang="hi")
        self.assertEqual("hi",hi["lang"])
        self.assertEqual(hi,self.c.get("/api/state").json)
        sky=next(c for c in hi["courses"] if c["id"]=="sky")
        self.assertEqual(("आकाश","आकाश का वर्णन"),(sky["title"],sky["description"]))
        lesson,chapters=self.lesson(hi),self.lesson(hi)["chapters"]
        self.assertEqual("चंद्रमा की कलाएँ",lesson["title"])
        self.assertEqual({"title":"पहला भाग","text":"पहला पाठ","visual":"पहला चित्र","start":0,"end":10},chapters[0])
        # A wrong type, an empty string and a missing chapter each fall back on their own.
        source=L["chapters"]
        self.assertEqual(("दूसरा भाग",source[1]["text"],source[1]["visual"]),
                         tuple(chapters[1][k] for k in ("title","text","visual")))
        self.assertEqual(source[2]["title"],chapters[2]["title"])
        # Everything without a translation, and all routing, matches English.
        other=lambda s:[c for c in s["courses"] if c["id"]!="sky"]
        self.assertEqual(other(self.c.get("/api/state").json),other(hi))
        self.assertEqual(self.english["picks"],hi["picks"])
        back=self.post("language",lang="en")
        self.assertEqual(self.lesson(back)["title"],L["title"])

    def test_entry_questions(self):
        english=self.c.get("/api/entry/sky").json
        self.post("language",lang="hi")
        hindi=self.c.get("/api/entry/sky").json
        row=next(r for r in hindi if r["id"]=="phases")
        # Two choices cannot replace three, so the English choices stay with the Hindi question.
        self.assertEqual(("चंद्रमा की कलाएँ","प्रश्न?",L["diagnostic"]["choices"]),
                         (row["title"],row["question"],row["choices"]))
        self.assertEqual([r for r in english if r["id"]!="phases"],[r for r in hindi if r["id"]!="phases"])
        result=self.post("path",course="sky",answers={"phases":L["diagnostic"]["answer"]},
                         seen={"phases":row["stamp"]})["results"][0]
        self.assertEqual((True,"कारण"),(result["correct"],result["explanation"]))

    def test_practice_feedback_and_recheck(self):
        self.post("language",lang="hi")
        key=BANK["phases.0.quiz"]["answer"]
        task=self.post("study",lesson="phases",topic=0,kind="quiz",at=L["duration"])
        self.assertEqual(("अभ्यास?",["क","ख","ग"],"पहला भाग"),(task["question"],task["choices"],task["title"]))
        wrong=(key+1)%3
        result=self.post("check",id=task["id"],choice=wrong)
        # The sidecar's own answer and topic fields are ignored.
        self.assertEqual((False,key,"व्याख्या","पहला पाठ",FIXTURES["feedback"]["phases.0.quiz"][0][wrong]),
                         tuple(result[k] for k in ("correct","answer","explanation","quote","choiceFeedback")))
        self.assertEqual("hi",result["state"]["lang"])
        self.assertEqual("पहला भाग",result["state"]["review"]["open"][0]["title"])
        again=self.post("study",lesson="phases",topic=0,kind="quiz",at=L["duration"])
        source=RECHECKS["phases.0.quiz"]
        self.assertEqual((True,"दोबारा?",source["choices"]),(again["followUp"],again["question"],again["choices"]))
        miss=(source["answer"]+1)%3
        result=self.post("check",id=again["id"],choice=miss)
        self.assertEqual((source["answer"],source["explanation"],FEEDBACK["phases.0.quiz"][1][miss]),
                         (result["answer"],result["explanation"],result["choiceFeedback"]))
        # An untranslated item is English throughout.
        task=self.post("study",lesson="phases",topic=1,kind="quiz",at=L["duration"])
        self.assertEqual(BANK["phases.1.quiz"]["question"],task["question"])
        self.assertTrue(self.post("check",id=task["id"],choice=BANK["phases.1.quiz"]["answer"])["correct"])

    def test_review_items(self):
        task=self.post("study",lesson="phases",topic=0,kind="quiz",at=L["duration"])
        self.post("check",id=task["id"],choice=BANK["phases.0.quiz"]["answer"])
        self.now+=25*60*60
        self.post("language",lang="hi")
        where=dict(lesson="phases",topic=0)
        self.assertEqual("पहला पाठ",self.post("later",**where,action="hint")["text"])
        item=self.post("later",**where)
        self.assertEqual(("बाद में?",["क","ख","ग"],"पहला भाग","पहला पाठ"),
                         tuple(item[k] for k in ("question","choices","title","hint")))
        result=self.post("check",id=item["id"],choice=LATER["phases.0.quiz"]["answer"])
        self.assertEqual((True,LATER["phases.0.quiz"]["explanation"]),(result["correct"],result["explanation"]))

    def test_hindi_explanations_skip_the_clip(self):
        where=dict(lesson="phases",kind="explain",at=L["duration"])
        self.post("language",lang="hi")
        with patch.object(clips,"clip") as render:
            first=self.post("study",topic=0,**where)
            second=self.post("study",topic=1,**where)
            render.assert_not_called()
        self.assertEqual((["एक","दो","तीन"],"पहला पाठ","पहला चित्र","पहला भाग",None),
                         tuple(first[k] for k in ("steps","quote","visual","title","video")))
        source=BANK["phases.1.explain"]
        self.assertEqual((source["steps"],source["quote"]),(second["steps"],second["quote"]))

    def test_missing_or_broken_sidecars_leave_english(self):
        (self.sidecars/"catalog.hi.json").write_text("{not json")
        (self.sidecars/"study.hi.json").write_text("[]")
        (self.sidecars/"feedback.hi.json").unlink()
        materials.load_hindi(self.sidecars)
        hi=self.post("language",lang="hi")
        # The student list now says this student reads Hindi; nothing else changes.
        self.assertEqual("hi",hi["personas"][0]["lang"])
        self.assertEqual({**self.english,"lang":"hi","resume":hi["resume"],"personas":hi["personas"]},
                         {**hi,"courses":self.english["courses"]})
        self.assertEqual([c["reason"] for c in self.english["courses"]],[c["reason"] for c in hi["courses"]])
        self.assertEqual(self.lesson(hi)["chapters"],self.lesson(self.english)["chapters"])
        task=self.post("study",lesson="phases",topic=0,kind="quiz",at=L["duration"])
        self.assertEqual(BANK["phases.0.quiz"]["question"],task["question"])
        wrong=(BANK["phases.0.quiz"]["answer"]+1)%3
        self.assertEqual(FEEDBACK["phases.0.quiz"][0][wrong],
                         self.post("check",id=task["id"],choice=wrong)["choiceFeedback"])

    def test_hindi_captions_are_served_only_for_known_lessons(self):
        media=self.home/"media"
        media.mkdir()
        (media/"phases.hi.vtt").write_text("WEBVTT\n\n00:00.000 --> 00:02.000\nनमस्ते\n",encoding="utf-8")
        (media/"phases.vtt").write_text("WEBVTT\n")
        (media/"secret.hi.vtt").write_text("WEBVTT\n")
        with patch("learning.server.ROOT",self.home):
            with self.c.get("/media/phases.hi.vtt") as reply:
                self.assertEqual((200,"text/vtt"),(reply.status_code,reply.mimetype))
                self.assertIn("नमस्ते",reply.get_data(as_text=True))
            with self.c.get("/media/phases.vtt") as reply:
                self.assertEqual(200,reply.status_code)
            for path in ("rotation.hi.vtt","secret.hi.vtt","phases.hi.mp4","phases.en.vtt","phases.hi.hi.vtt"):
                with self.c.get("/media/"+path) as reply:
                    self.assertEqual(404,reply.status_code,path)


if __name__=="__main__":
    unittest.main()
