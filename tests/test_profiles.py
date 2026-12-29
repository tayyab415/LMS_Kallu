"""Learning history, time boundaries and isolated, reversible learner controls."""
import copy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock

from learning import learner, provider, review
from learning.materials import BANK, FEEDBACK, RECHECKS, LATER
from learning.server import COOKIE, create_app
from learning.storage import Records


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.now=1_800_000_000
        self.finder=Mock()
        self.app=create_app(self.home,clock=lambda:self.now,finder=self.finder)
        self.app.testing=True
        self.db=self.app.extensions["records"]
        self.c=self.app.test_client()
        self.sample=self.state()
        self.token=self.c.get_cookie(COOKIE).value
        self.context={"lesson":"phases","topic":0}
        self.key="phases.0.quiz"
        self.duration=learner.LESSONS["phases"]["duration"]
        self.post("reset",confirm=True)
        self.post("path",course="sky")
        self.post("view",lesson="phases",position=self.duration,ranges=[[0,self.duration]])

    def post(self,route,status=200,**payload):
        response=self.c.post("/api/"+route,json=payload)
        self.assertEqual(response.status_code,status,(route,response.json))
        return response.json

    def state(self):
        return self.c.get("/api/state").json

    def record(self):
        return self.db.get(self.token)

    def question(self,topic=0):
        return self.post("study",lesson="phases",topic=topic,kind="quiz",at=self.duration)

    def mark(self,item,key,right=True):
        return self.post("check",choice=(key+int(not right))%3,id=item["id"])

    def first(self,right=True):
        return self.mark(self.question(),BANK[self.key]["answer"],right)

    def test_scheduler_requires_a_dated_answer_not_a_heartbeat_or_open_draft(self):
        self.assertFalse(self.sample["review"]["due"])
        draft=self.question()
        self.now+=30*review.DELAY
        self.assertEqual([],self.state()["review"]["due"])
        self.mark(draft,BANK[self.key]["answer"])
        self.now+=review.DELAY-.01
        self.assertEqual([],self.state()["review"]["due"])
        for act in ("start","snooze","hint"):
            self.post("later",400,action=act,**self.context)
        self.now+=.01
        self.assertEqual([0],[v["topic"] for v in self.state()["review"]["due"]])
        self.now+=1
        q=self.post("later",**self.context)
        self.assertTrue(q["counts"])
        self.assertIsNone(q["hint"])
        self.assertEqual(LATER[self.key]["question"],q["question"])
        self.assertNotIn(q["question"],[draft["question"],RECHECKS[self.key]["question"]])
        self.assertFalse({"answer","quote","explanation","when","choiceFeedback"} & q.keys())
        self.assertEqual(1,len(self.record()["attempts"]))
        self.assertEqual(0,self.state()["review"]["results"]["later"]["total"])

    def test_later_pass_clears_only_the_missed_topic_and_is_never_a_diagnostic(self):
        miss=self.first(False)
        other=self.mark(self.question(1),BANK["phases.1.quiz"]["answer"],False)
        self.assertEqual(2,len(other["state"]["review"]["open"]))
        self.now+=review.DELAY
        r=self.mark(self.post("later",**self.context),LATER[self.key]["answer"])
        self.assertTrue(r["counts"] and r["correct"])
        self.assertEqual(1,r["state"]["review"]["open"][0]["topic"])
        self.assertEqual([1],[p["topic"] for p in r["state"]["review"]["due"]])
        self.assertEqual("later",self.record()["attempts"][-1]["kind"])
        self.assertFalse(r["hintUsed"])
        self.assertTrue(miss["choiceFeedback"])
        self.assertIn("phases",next(c for c in r["state"]["courses"] if c["id"]=="sky")["fullPath"])

    def test_hint_survives_another_tab_without_becoming_a_correct_answer(self):
        self.post("profile",signals=False,name="M",interests=[])
        self.first()
        self.now+=review.DELAY
        a=self.post("later",**self.context)
        hinted=self.post("later",**self.context,action="hint")
        b=self.post("later",**self.context)
        self.assertEqual(hinted["text"],b["hint"])
        self.assertNotIn("answer",hinted)
        self.assertEqual(1,len(self.record()["attempts"]))
        result=self.mark(a,LATER[self.key]["answer"],False)
        self.assertTrue(result["hintUsed"])
        report=result["state"]["review"]
        self.assertEqual(1,report["hints"])
        self.assertEqual({"correct":0,"total":1},report["results"]["later"])
        self.assertEqual(0,report["open"][0]["topic"])
        self.assertEqual([],self.record()["activity"])
        self.post("check",400,id=b["id"],choice=0)
        self.assertEqual(2,len(self.record()["attempts"]))
        retry=self.question()
        self.assertTrue(retry["counts"] and retry["followUp"])
        done=self.mark(retry,RECHECKS[self.key]["answer"])
        self.assertFalse(done["state"]["review"]["open"])
        self.now+=30*review.DELAY
        self.assertEqual([],self.state()["review"]["due"])
        self.assertEqual({"correct":1,"total":1},self.state()["review"]["results"]["retry"])

    def test_snooze_invalidates_in_flight_question_and_keeps_a_requested_hint(self):
        self.first()
        self.now+=review.DELAY
        q=self.post("later",**self.context)
        self.post("later",action="hint",**self.context)
        state=self.post("later",action="snooze",**self.context)
        self.assertFalse(state["review"]["due"])
        self.now+=review.DELAY-1
        self.post("later",400,**self.context)
        self.now+=1
        self.post("check",400,id=q["id"],choice=0)
        current=self.post("later",**self.context)
        self.assertTrue(current["hint"])
        self.assertTrue(self.mark(current,LATER[self.key]["answer"])["hintUsed"])

    def test_later_review_reschedules_from_the_latest_new_attempt_and_misses_come_first(self):
        self.mark(self.question(1),BANK["phases.1.quiz"]["answer"])
        self.now+=1
        self.first(False)
        self.now+=review.DELAY
        self.assertEqual([0,1],[x["topic"] for x in self.state()["review"]["due"]])
        old=self.post("later",**self.context)
        self.mark(self.question(),RECHECKS[self.key]["answer"],False)
        self.assertEqual([1],[x["topic"] for x in self.state()["review"]["due"]])
        self.now+=review.DELAY
        self.post("check",400,id=old["id"],choice=1)
        self.post("review",**self.context)
        self.assertEqual([1],[x["topic"] for x in self.state()["review"]["due"]])
        self.assertFalse(self.state()["review"]["open"])
        self.assertEqual(0,self.state()["review"]["results"]["retry"]["correct"])

    def test_unearned_repeat_and_invalid_inputs_do_not_add_history(self):
        self.first()
        self.now+=100
        repeat=self.question()
        self.assertFalse(repeat["counts"])
        self.assertFalse(self.mark(repeat,BANK[self.key]["answer"],False)["counts"])
        self.now+=review.DELAY-100
        for data in ({"topic":True},{"topic":-1},{"topic":"0"},{"topic":3},{"action":[]},{"action":"score"},
                     {"lesson":"mixing"},{"lesson":None}):
            self.post("later",400,**(self.context|data))
        self.assertEqual(1,len(self.record()["attempts"]))
        self.assertTrue(self.state()["review"]["due"])
        self.assertFalse(self.state()["review"]["open"])

    def test_single_submit_across_simultaneous_requests(self):
        self.first()
        self.now+=review.DELAY
        pending=[self.post("later",**self.context)["id"] for _ in range(4)]
        def submit(nonce):
            c=self.app.test_client()
            c.set_cookie(COOKIE,self.token)
            return c.post("/api/check",json={"id":nonce,"choice":1}).status_code
        with ThreadPoolExecutor(4) as pool:
            self.assertCountEqual([200,400,400,400],list(pool.map(submit,pending)))
        self.assertEqual(2,len(self.record()["attempts"]))

    def test_every_note_matches_the_served_key_and_each_later_item_is_new(self):
        self.assertEqual(set(FEEDBACK),set(RECHECKS))
        self.assertEqual(set(LATER),set(RECHECKS))
        for key in RECHECKS:
            self.assertEqual(3,len({b[key]["question"] for b in (BANK,RECHECKS,LATER)}))
            for version,bank in enumerate((BANK,RECHECKS)):
                notes=FEEDBACK[key][version]
                self.assertEqual(3,len(set(notes)))
                self.assertIsNone(notes[bank[key]["answer"]])
                self.assertTrue(all(8<=len(n.split())<=22 for n in notes if n))
        before=self.first(False)
        a=BANK[self.key]["answer"]
        self.assertEqual(FEEDBACK[self.key][0][(a+1)%3],before["choiceFeedback"])
        self.assertEqual(dict(lesson="phases",start=0,end=learner.LESSONS["phases"]["chapters"][0]["end"]),
                         before["evidence"])

    def test_hidden_is_reversible_idempotent_and_doesnt_disable_enrolment(self):
        old=self.state()
        key=old["picks"][0]
        for _ in range(2):
            current=self.post("suggestion",course=key,hidden=True)
            self.assertNotIn(key,current["picks"])
            self.assertEqual([key],current["hidden"])
            self.assertEqual(len(learner.CATALOG),len(current["courses"]))
        self.assertEqual(old["picks"],self.post("suggestion",course=key,hidden=False)["picks"])
        for bad in (1,"true",None):
            self.post("suggestion",400,course=key,hidden=bad)
        self.post("suggestion",course=key,hidden=True)
        joined=self.post("path",course=key)["state"]
        self.assertNotIn(key,joined["hidden"])
        self.post("suggestion",400,course=key,hidden=True)
        self.assertNotIn(key,self.state()["picks"])

    def test_local_lookup_does_not_store_or_log_a_search_as_progress(self):
        self.finder.search.return_value=[dict(lesson="phases",topic=0)]
        start=self.record()
        for phrase in ("चित्र में वक्र कहाँ है?", "क्‍षेत्र का चित्र", "why does it blur"):
            res=self.post("find",q=phrase)
            self.assertTrue(res["available"])
            self.assertEqual(self.finder.search.return_value,res["hits"])
        for bad in (0,None,"a"," ","a"*181,["wrong"],"hi\u0000there"):
            self.post("find",400,q=bad)
        self.assertEqual(3,self.finder.search.call_count)
        self.finder.search.return_value=None
        self.assertEqual({"hits":[],"available":False},self.post("find",q="my sentence"))
        self.assertEqual(start,self.record())

    def test_in_flight_model_cannot_restore_a_cleared_profile_or_lock_storage(self):
        called, release=Event(),Event()
        class Slow:
            def request(self,*args,**kwargs):
                called.set()
                if not release.wait(4):
                    raise AssertionError("profile reset blocked by provider call")
                raise provider.ModelError("unavailable")
        app=create_app(self.home,Slow())
        def study():
            other=app.test_client()
            other.set_cookie(COOKIE,self.token)
            return other.post("/api/study",json=dict(self.context,at=self.duration,kind="quiz",fresh=True))
        with ThreadPoolExecutor(1) as pool:
            result=pool.submit(study)
            try:
                self.assertTrue(called.wait(2))
                self.post("reset",confirm=True)
                self.post("path",course="sky")
            finally:
                release.set()
            self.assertEqual(400,result.result().status_code)
        self.assertEqual({},self.record()["pending"])
        self.assertEqual([],self.record()["attempts"])

    def test_reset_deletes_every_answer_and_pending_hint_but_preserves_opt_out(self):
        self.post("profile",name="Anya",signals=False,interests=[])
        self.first(False)
        self.now+=review.DELAY
        q=self.post("later",**self.context)
        self.post("later",action="hint",**self.context)
        self.post("reset",confirm=True)
        self.post("check",400,id=q["id"],choice=1)
        reopened=Records(self.home).get(self.token)
        self.assertFalse(reopened["signals"])
        self.assertFalse(reopened["attempts"])
        self.assertFalse(reopened.get("hints"))
        self.assertFalse(reopened["pending"])
        with sqlite3.connect(self.db.database) as db:
            self.assertEqual(0,db.execute("SELECT COUNT(*) FROM answers WHERE learner=?",(self.token,)).fetchone()[0])

    def test_migration_is_lossless_lazy_and_atomic_even_with_old_epoch(self):
        for epoch in (None,"known"):
            token="older"+str(epoch)
            d=learner.new_record()
            if epoch:
                d["epoch"]=epoch
            d["attempts"][0].pop("topic")
            d["attempts"][1]["dismissed"]=True
            with sqlite3.connect(self.db.database) as db:
                db.execute("INSERT INTO learners VALUES (?,?)",(token,json.dumps(d)))
            self.assertEqual(d,self.db.get(token))
            with self.assertRaises(ValueError), self.db.edit(token) as mutable:
                mutable["attempts"].clear()
                raise ValueError()
            self.assertEqual(d,self.db.get(token))
            with self.db.edit(token):
                pass
            with sqlite3.connect(self.db.database) as db:
                body=db.execute("SELECT body FROM learners WHERE id=?",(token,)).fetchone()[0]
                self.assertNotIn("attempts",json.loads(body))
                count=db.execute("SELECT COUNT(*) FROM answers WHERE learner=?",(token,)).fetchone()[0]
                self.assertEqual(len(d["attempts"]),count)
            record=Records(self.home).get(token)
            self.assertEqual(learner.dashboard(d),learner.dashboard(record))
            self.assertFalse(learner.dashboard(record,self.now+10**9)["review"]["due"])

    def test_playback_leaves_durable_answers_in_place_and_history_is_capped(self):
        self.first()
        old=self.record()["attempts"]
        with sqlite3.connect(self.db.database) as db:
            for event in ("INSERT","UPDATE","DELETE"):
                db.execute(f"CREATE TRIGGER guard{event} BEFORE {event} ON answers "
                           "BEGIN SELECT RAISE(FAIL,'answers touched during playback'); END")
        for i in range(10):
            self.post("view",lesson="phases",position=i,ranges=[],
                      events=[dict(type="replay",value=j) for j in range(30)])
        self.assertEqual(240,len(self.record()["activity"]))
        self.assertEqual(old,self.record()["attempts"])
        # The app adds live classes and, per section, whether approved practice exists.
        state=self.state()
        for course in state["courses"]:
            for lesson in course["lessons"]:
                self.assertEqual([dict(quiz=True,explain=True)]*3,lesson.pop("sections"))
        # "Start fresh" replaced the sample student in this row, and the student list says so.
        self.assertEqual([False,True],[p.pop("sample") for p in state["personas"]])
        # Each student with a saved row carries a mark of everything saved for them.
        for p in state["personas"]:
            self.assertRegex(p.pop("version",""),r"^([0-9a-f]{16})?$")
        # And the list says which of the two this page is.
        self.assertEqual([True,False],[p.pop("here") for p in state["personas"]])
        # It also carries the mark a tab sends back to prove which student it is showing.
        self.assertRegex(state.pop("shown"),r"^[0-9a-f]{16}$")
        # And what the tutor can do on this server: with no service connected, the course's own words only.
        self.assertEqual(dict(ai=False,voice=False,beyond=True),state.pop("ask"))
        self.assertEqual(0,state.pop("archive"))
        expected=dict(learner.dashboard(Records(self.home).get(self.token),self.now),sessions=[])
        for p in expected["personas"]:
            del p["sample"]
        self.assertEqual(state,expected)
        # Switching activity off is not playback: it also clears how long each answer took,
        # which is kept with the answer.
        self.assertTrue(any("took" in a for a in old))
        with sqlite3.connect(self.db.database) as db:
            for event in ("INSERT","UPDATE","DELETE"):
                db.execute(f"DROP TRIGGER guard{event}")
        self.post("profile",signals=False,name="",interests=[])
        self.assertEqual([],self.record()["activity"])
        self.assertEqual([{k:v for k,v in a.items() if k!="took"} for a in old],self.record()["attempts"])
