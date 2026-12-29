"""Local interaction cases exercise the same server and engine as the learner."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from learning import clips, learner, provider, tutor
from learning.learner import LESSONS, COURSES
from learning.server import BANK, RECHECKS, COOKIE, create_app


class Fake:
    def __init__(self, item=None):
        self.calls = []
        self.item = item
        self.review_unavailable = False

    def request(self, prompt, payload, schema, **kwargs):
        self.calls.append((prompt, payload, schema))
        if self.item is None:
            raise provider.ModelError("unavailable")
        if "section" in payload and self.review_unavailable:
            raise provider.ModelError("Incomplete response")
        if kwargs.get("name") == "solve_example":
            answer = self.item["choices"][self.item["answer"]]
            votes = {key: "right" if option == answer else "wrong"
                     for key,option in zip(("first","second","third"),payload["choices"])}
            return dict(clear=True,application=True,feedback="We see just part of the lit half.",**votes),{}
        if kwargs.get("name") == "check_replay":
            return dict(clear=True,consistent=True,accurate=True,adds_insight=True),{}
        return copy.deepcopy(self.item), {"model":"fake"}


class LearnerTests(unittest.TestCase):
    def test_real_media_coverage_is_a_union(self):
        d=learner.new_record(False)
        lesson=LESSONS["phases"]
        learner.save_view(d,lesson,30,[])
        self.assertEqual(0,d["progress"]["phases"]["seconds"])
        for _ in range(8):
            learner.save_view(d,lesson,17,[[0,4],[1,9],[19,21],[29,30]])
        self.assertEqual(12,d["progress"]["phases"]["seconds"])
        self.assertFalse(learner.watched(d,"phases"))
        learner.save_view(d,lesson,0,[[9,20],[23,29]])
        self.assertEqual(28,d["progress"]["phases"]["seconds"])
        self.assertTrue(learner.watched(d,"phases"))
        self.assertEqual([],d["attempts"])

    def test_only_completed_sections(self):
        for l in LESSONS.values():
            for i,ch in enumerate(l["chapters"]):
                self.assertNotIn(i,tutor.available(l,ch["end"]-.001))
                self.assertIn(i,tutor.available(l,ch["end"]))
                self.assertIsNone(tutor.source(l,ch["end"],True))
                self.assertIsNone(tutor.source(l,ch["end"],-1))
                self.assertIsNone(tutor.source(l,ch["end"],str(i)))

    def test_support_without_grade(self):
        l=LESSONS["phases"]
        events=[dict(type="seek",value=12,lesson="phases")]*30
        self.assertEqual(1,tutor.select_topic(l,22,events,set()))
        events.append(dict(type="replay",value=2,lesson="phases"))
        self.assertEqual(0,tutor.select_topic(l,22,events,set()))
        self.assertEqual(1,tutor.select_topic(l,22,events,{0}))
        self.assertIsNone(tutor.select_topic(l,1,events,set()))
        self.assertEqual(0,tutor.select_topic(l,13,events,{0}))

    def test_changing_interests_changes_the_returning_learners_first_pick(self):
        d = learner.new_record()
        for topic, wanted in (("data","data"), ("photography","camera"), ("weather","weather")):
            learner.set_preferences(d, {"interests":[topic], "name":"Asha", "signals":True})
            self.assertEqual(learner.dashboard(d)["picks"][0], wanted)

    def test_bank_and_all_captions(self):
        self.assertEqual(set(RECHECKS), {key for key in BANK if key.endswith(".quiz")})
        self.assertEqual(len(BANK),2*sum(len(l["chapters"]) for l in LESSONS.values()))
        for lid,l in LESSONS.items():
            for i,ch in enumerate(l["chapters"]):
                key=f"{lid}.{i}.quiz"
                alternate = RECHECKS[key].copy()
                self.assertNotEqual(BANK[key]["question"], alternate["question"])
                self.assertEqual(i, alternate.pop("topic"))
                self.assertTrue(tutor.valid(dict(supported=True,**alternate),"quiz",ch))
                for kind in ("quiz","explain"):
                    out=BANK[f"{lid}.{i}.{kind}"].copy()
                    self.assertEqual(out.pop("topic"),i)
                    self.assertTrue(tutor.valid(dict(supported=True,**out),kind,ch))
                    if kind=="explain":
                        for j,s in enumerate(out["steps"]):
                            self.assertEqual(len(clips.card(j,s)),448*648*3)
                if not learner.external(l):
                    self.assertEqual(ch["start"],l["chapters"][i-1]["end"] if i else 0)
            if not learner.external(l):
                self.assertEqual(l["duration"],l["chapters"][-1]["end"])

    def test_answer_condition_and_budget(self):
        d=learner.new_record(False)
        c=COURSES["sky"]
        learner.set_path(d,c,30,{"rotation":LESSONS["rotation"]["diagnostic"]["answer"]})
        self.assertEqual(learner.path(d,c)["path"],["phases"])
        learner.save_view(d,LESSONS["phases"],30,[[0,29]])
        self.assertEqual(learner.path(d,c)["remaining"],0)
        learner.record_answer(d,LESSONS["phases"],False,"practice")
        self.assertEqual(learner.path(d,c)["path"],[])
        self.assertEqual(learner.path(d,c)["fullPath"][0],"phases")
        learner.set_path(d,c,30,{})
        self.assertEqual(learner.path(d,c)["path"],["phases"])

    def test_context_has_no_later_material(self):
        f=Fake({"supported":False})
        l=LESSONS["phases"]
        for topic in [-1,None,True,1.,1,"0",[]]:
            self.assertIsNone(tutor.generate(l,13,topic,"quiz",f)[0])
        self.assertFalse(f.calls)
        tutor.generate(l,13,0,"quiz",f)
        self.assertEqual(f.calls[0][1],{k:l["chapters"][0][k] for k in ("title","text","visual")})

    def test_correct_practice_does_not_revoke_a_diagnostic_skip(self):
        for lid,lesson in LESSONS.items():
            c=COURSES[learner.PARENT[lid]]
            data=learner.new_record(False)
            learner.set_path(data,c,None,{lid:lesson["diagnostic"]["answer"]})
            before=learner.path(data,c)
            self.assertNotIn(lid,before["path"])
            for i in range(len(lesson["chapters"])):
                learner.record_answer(data,lesson,True,"practice",topic=i)
                self.assertEqual(before,learner.path(data,c),lid)
            learner.record_answer(data,lesson,False,"practice",topic=0)
            self.assertIn(lid,learner.path(data,c)["path"],lid)
            learner.record_answer(data,lesson,True,"practice",topic=2)
            self.assertIn(lid,learner.path(data,c)["path"],lid)

    def test_unsafe_or_off_source_model_answer_rejected(self):
        real=BANK["phases.0.quiz"].copy()
        real.pop("topic")
        real.update(supported=True)
        for changes in [dict(quote="not a source"),dict(answer=True),dict(choices=["a","b","B."]),
                        dict(question="How about foo@fake.org here?"),dict(choices=["<a>","b","c"]),
                        dict(question="Consult https://fake.org.")]:
            f=Fake(real|changes)
            self.assertEqual(tutor.generate(LESSONS["phases"],10,0,"quiz",f)[1]["status"],"invalid")


class AppTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.engine=Fake()
        self.app=create_app(self.folder,self.engine)
        self.app.testing=True
        self.client=self.app.test_client()
        r=self.client.get("/api/state")
        self.assertEqual(r.status_code,200)
        self.state=r.json
        self.token=self.client.get_cookie(COOKIE).value

    def row(self):
        return self.app.extensions["records"].get(self.token)

    def test_evaluators_storage_and_keys_not_served(self):
        paths=["/evals","/evals/recs","/api/eval","/api/tutor","/learning/server.py",
               "/assets/../content/study.json","/assets/%2e%2e/PROGRESS.md","/content/catalog.json",
               "/media/unknown.mp4","/media/phases.wav","/clips/no.mp4","/.local/orbit/learners.sqlite3"]
        for path in paths:
            self.assertEqual(self.client.get(path).status_code,404,path)
        raw=json.dumps(self.state)
        for field in ("attempts","activity","ranges","vectors","pending","skill_vectors","diagnostic",
                      "model","benchmark","evals","OPENAI_API_KEY","answer","mastery"):
            self.assertNotIn('"'+field+'":',raw)

    def test_media_range_and_vtt(self):
        with self.client.get("/media/phases.mp4",headers={"Range":"bytes=17-30"}) as r:
            self.assertEqual(r.status_code,206)
            self.assertEqual(len(r.data),14)
            self.assertTrue(r.headers["Content-Range"].startswith("bytes 17-30/"))
        with self.client.get("/media/phases.vtt") as r:
            self.assertIn("text/vtt",r.content_type)
            self.assertTrue(r.data.startswith(b"WEBVTT"))

    def test_origin_host_cookie(self):
        self.assertTrue(self.client.get_cookie(COOKIE).http_only)
        self.assertEqual(self.client.get_cookie(COOKIE).same_site,"Strict")
        self.assertEqual(self.client.post("/api/reset",json={"confirm":True},headers={"Origin":"https://external.invalid"}).status_code,403)
        self.assertEqual(self.client.get("/api/state",headers={"Host":"evil.test"}).status_code,403)
        self.assertEqual(self.client.post("/api/reset",data="{}").status_code,415)
        self.assertEqual(self.app.test_client().post('/api/reset',json={"confirm":True}).status_code,400)

    def test_private_and_persistent(self):
        b=self.app.test_client()
        profile={"name":"Learner 2","interests":["data"],"signals":False}
        self.client.post("/api/profile",json=profile)
        self.assertEqual(b.get("/api/state").json['name'],"Asha")
        restored=create_app(self.folder).test_client()
        restored.set_cookie(COOKIE,self.token)
        self.assertEqual(restored.get("/api/state").json["name"],"Learner 2")
        self.assertEqual(self.row()["activity"],[])
        self.client.post("/api/view",json={"lesson":"phases","position":19,"ranges":[[18,19]],
                                          "events":[{"type":"transcript","value":10}]})
        self.assertEqual(self.row()["activity"],[])
        self.assertEqual(self.row()["progress"]["phases"]["seconds"],14)
        self.assertEqual(self.client.post("/api/reset",json={}).status_code,400)
        r=self.client.post("/api/reset",json={"confirm":True}).json
        self.assertFalse(r["sample"])
        self.assertFalse(r["signals"])
        self.assertEqual(r["resume"],"")
        self.assertFalse(any(c["enrolled"] for c in r["courses"]))
        self.assertFalse(self.row()["attempts"])

    def test_first_interest_selects_a_course_without_enrolment_or_privacy_changes(self):
        self.client.post("/api/reset",json={"confirm":True})
        self.client.post("/api/profile",json=dict(name="Sam",interests=[],signals=False))
        for topic in learner.TOPICS:
            with self.subTest(topic=topic):
                r=self.client.post("/api/profile",json=dict(interests=[topic,topic]))
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.json["name"],"Sam")
                self.assertFalse(r.json["signals"])
                self.assertEqual(r.json["interests"],[topic])
                self.assertIn(topic,COURSES[r.json["picks"][0]]["skills"])
                self.assertFalse(any(c["enrolled"] for c in r.json["courses"]))
                self.assertFalse(self.row()["attempts"] or self.row()["activity"])
        for bad in [{"interests":["invented"]},{"interests":None},{"interests":["data"],"signals":True}]:
            self.assertEqual(self.client.post("/api/profile",json=bad).status_code,400)
        cleared=self.client.post("/api/profile",json=dict(interests=[])).json
        self.assertFalse(cleared["interests"] or cleared["signals"])

    def test_entry_does_not_give_away_answers(self):
        questions=self.client.get('/api/entry/weather').json
        self.assertEqual(len(questions),3)
        self.assertEqual(set(questions[0]),{"id","title","question","choices","stamp"})
        self.assertEqual(self.client.post("/api/path",json=dict(course="weather",answers={"phases":1})).status_code,400)
        first=questions[0]["id"]
        answer=LESSONS[first]["diagnostic"]["answer"]
        r=self.client.post("/api/path",json=dict(course="weather",budget=30,answers={first:answer},
                                                 seen={first:questions[0]["stamp"]})).json
        self.assertTrue(r["results"][0]["correct"])
        c=next(c for c in r["state"]["courses"] if c["id"]=="weather")
        self.assertTrue(c["enrolled"])
        self.assertNotIn(first,c["path"])
        self.assertEqual(len(c["path"]),1)
        self.assertEqual(len(c["lessons"]),3)

    def test_study_turns(self):
        obj={"lesson":"phases","kind":"quiz","at":13}
        for update in [dict(topic=-1),dict(at=9),dict(at=31),dict(topic=1),dict(topic=True),dict(topic="0"),
                       dict(topic=0.0),dict(kind="other"),dict(lesson="clouds")]:
            self.assertEqual(400,self.client.post("/api/study",json=obj|update).status_code)
        self.assertFalse(self.engine.calls)
        r=self.client.post("/api/study",json=obj).json
        self.assertEqual(0,r["topic"])
        self.assertFalse(r["live"])
        self.assertTrue(r["canCreate"])
        self.assertFalse(self.engine.calls)
        self.assertNotIn("answer",r)
        self.assertNotIn("explanation",r)
        payload={"id":r["id"],"choice":(BANK["phases.0.quiz"]["answer"]+1)%3}
        other=self.app.test_client()
        other.get("/api/state")
        self.assertEqual(other.post("/api/check",json=payload).status_code,400)
        check=self.client.post("/api/check",json=payload).json
        self.assertFalse(check["correct"])
        self.assertTrue(check["counts"])
        self.assertIn(check["quote"],str(LESSONS["phases"]["chapters"][0]))
        self.assertEqual(self.client.post("/api/check",json=payload).status_code,400)
        self.assertEqual(self.row()["attempts"][-1]["kind"],"practice")
        self.assertEqual(sum(a["lesson"]=="phases" for a in self.row()["attempts"]),1)

    def quiz(self, **kwargs):
        r=self.client.post("/api/study", json={"lesson":"phases","kind":"quiz","at":13,**kwargs})
        self.assertEqual(200,r.status_code,r.json)
        return r.json

    def answer(self, q, right):
        bank=RECHECKS if q["followUp"] else BANK
        correct=bank[f"phases.{q['topic']}.quiz"]["answer"]
        r=self.client.post("/api/check", json={"id":q["id"],"choice":correct if right else (correct+1)%3})
        self.assertEqual(200,r.status_code,r.json)
        self.assertEqual(right,r.json["correct"])
        return r.json

    @staticmethod
    def phases(state):
        return next(l for c in state["courses"] for l in c["lessons"] if l["id"]=="phases")

    def test_second_tab_and_failed_generation_cannot_reveal_a_passing_key(self):
        first, duplicate=self.quiz(), self.quiz()
        self.assertTrue(self.answer(first,False)["counts"])
        before=self.row()["attempts"]
        self.assertFalse(self.answer(duplicate,True)["counts"])
        fallback=self.quiz(fresh=True)
        self.assertEqual(fallback["question"],first["question"])
        self.assertFalse(fallback["counts"])
        self.assertFalse(self.answer(fallback,True)["counts"])
        self.assertEqual(before,self.row()["attempts"])
        alternate=self.quiz()
        self.assertTrue(alternate["followUp"] and alternate["counts"])
        self.assertNotEqual(first["question"],alternate["question"])
        lesson=self.phases(self.answer(alternate,True)["state"])
        self.assertTrue(lesson["result"])
        self.assertIsNone(lesson["reviewTopic"])
        self.assertFalse(self.quiz()["counts"])

    def test_fallback_before_first_check_no_copy_credit(self):
        pending=self.quiz()
        self.assertFalse(self.answer(self.quiz(fresh=True),True)["counts"])
        self.assertFalse(self.answer(pending,True)["counts"])
        self.assertTrue(self.quiz()["followUp"])

    def test_first_success_never_creates_a_second_mandatory_test(self):
        self.answer(self.quiz(),True)
        repeat=self.quiz()
        self.assertFalse(repeat["counts"] or repeat["followUp"])
        self.assertTrue(self.phases(self.answer(repeat,False)["state"])["result"])

    def test_another_topic_cannot_clear_a_miss(self):
        self.answer(self.quiz(),False)
        self.client.post("/api/view",json=dict(lesson="phases",position=30,ranges=[[0,30]]))
        result=self.answer(self.quiz(at=30,topic=1),True)
        lesson=self.phases(result["state"])
        self.assertFalse(lesson["result"])
        self.assertEqual(0,lesson["reviewTopic"])
        self.assertEqual([False,True],[x["correct"] for x in lesson["checks"]])
        course=next(c for c in result["state"]["courses"] if c["id"]=="sky")
        self.assertEqual("phases",course["fullPath"][0])
        follow=self.quiz(at=30)
        self.assertEqual(0,follow["topic"])
        corrected=self.answer(follow,True)
        self.assertTrue(self.phases(corrected["state"])["result"])

    def test_review_requires_both_questions_and_viewing_and_awards_no_pass(self):
        params=dict(lesson="phases",topic=0)
        self.answer(self.quiz(),False)
        self.assertEqual(400,self.client.post("/api/review",json=params).status_code)
        self.answer(self.quiz(),False)
        self.assertEqual(400,self.client.post("/api/review",json=params).status_code)
        self.client.post("/api/view",json=dict(lesson="phases",position=30,ranges=[[0,30]]))
        self.assertFalse(self.phases(self.client.get("/api/state").json)["result"])
        r=self.client.post("/api/review",json=params)
        self.assertEqual(200,r.status_code)
        self.assertIsNone(self.phases(r.json)["result"])
        self.assertFalse(self.phases(r.json)["checks"])
        self.assertFalse(self.quiz()["counts"])
        self.assertEqual(400,self.client.post("/api/review",json=params).status_code)

    def test_study_must_reach_pause_and_skimming_earns_no_watch_time(self):
        obj=dict(lesson="phases",kind="quiz",topic=2,at=30)
        self.assertEqual(400,self.client.post("/api/study",json=obj).status_code)
        for position in (30,0):
            r=self.client.post("/api/view",json=dict(lesson="phases",position=position,ranges=[]))
            self.assertFalse(r.json["watched"])
            self.assertEqual(13,r.json["seconds"])
        self.assertEqual(200,self.client.post("/api/study",json=obj).status_code)
        self.assertEqual(400,self.client.post("/api/study",json=obj|dict(at=29)).status_code)

    def test_repeated_entry_results_do_not_erase_a_miss(self):
        answer=LESSONS["phases"]["diagnostic"]["answer"]
        seen={q["id"]:q["stamp"] for q in self.client.get("/api/entry/sky").json}
        def enter(option):
            return self.client.post("/api/path",json=dict(course="sky",answers={"phases":option},seen=seen)).json
        self.assertTrue(enter((answer+1)%3)["results"][0]["counts"])
        repeated=enter(answer)
        self.assertFalse(repeated["results"][0]["counts"])
        self.assertFalse(self.phases(repeated["state"])["result"])

    def test_live_item_checked_using_shuffled_order(self):
        self.engine.item={k:v for k,v in BANK["phases.0.quiz"].items() if k!="topic"}
        self.engine.item["supported"]=True
        obj={"lesson":"phases","kind":"quiz","at":13,"fresh":True}
        before=self.row()["attempts"]
        quiz=self.client.post("/api/study",json=obj).json
        self.assertTrue(quiz["live"])
        correct=self.engine.item["choices"][self.engine.item["answer"]]
        result=self.client.post("/api/check",json={"id":quiz["id"],"choice":quiz["choices"].index(correct)})
        self.assertTrue(result.json["correct"])
        self.assertEqual(len(self.engine.calls),2)
        self.assertEqual(set(self.engine.calls[1][1]),{"section","question","choices"})
        self.assertEqual(result.json["explanation"],"We see just part of the lit half.")
        self.assertFalse(result.json["counts"])
        self.assertEqual(before,self.row()["attempts"])

    def test_no_credit_if_review_fails_after_successful_generation(self):
        before=self.row()["attempts"]
        self.engine.item={k:v for k,v in BANK["phases.0.quiz"].items() if k!="topic"}
        self.engine.item.update(supported=True,question="Which portion of the Moon is still present?")
        self.engine.review_unavailable=True
        q=self.quiz(fresh=True)
        self.assertEqual(len(self.engine.calls),2)
        self.assertEqual(q["question"],BANK["phases.0.quiz"]["question"])
        self.assertFalse(q["live"] or q["canCreate"] or q["counts"])
        self.assertFalse(self.answer(q,True)["counts"])
        self.assertEqual(before,self.row()["attempts"])

    def test_live_replay_is_checked_and_only_the_selected_section_is_sent(self):
        obj=dict(lesson="phases",kind="explain",at=13,topic=0,fresh=True)
        self.engine.item={k:v for k,v in BANK["phases.0.explain"].items() if k!="topic"}
        self.engine.item["supported"]=True
        # A new list: the bank's own steps are shared by every test in the process.
        self.engine.item["steps"]=["Look at the narrow bright curve we see from Earth.",*self.engine.item["steps"][1:]]
        with patch("learning.clips.clip",return_value="0"*64):
            r=self.client.post("/api/study",json=obj).json
            self.assertTrue(r["live"])
            self.assertEqual(r["steps"],self.engine.item["steps"])
            self.assertEqual(len(self.engine.calls),2)
            self.assertEqual(self.engine.calls[1][1],{"section":self.engine.calls[0][1],"steps":r["steps"]})
            self.engine.review_unavailable=True
            r=self.client.post("/api/study",json=obj).json
            self.assertFalse(r["live"] or r["canCreate"])
            self.assertEqual(r["steps"],BANK["phases.0.explain"]["steps"])

    def test_generation_unavailable_falls_back_explicitly(self):
        obj={"lesson":"phases","kind":"quiz","at":13}
        for bad in [0,"true",{},None]:
            self.assertEqual(self.client.post("/api/study",json=obj|{"fresh":bad}).status_code,400)
        self.assertEqual(self.engine.calls,[])
        quiz=self.client.post("/api/study",json=obj|{"fresh":True}).json
        self.assertEqual(quiz["question"], BANK["phases.0.quiz"]["question"])
        self.assertFalse(quiz["live"])
        self.assertFalse(quiz["canCreate"])
        self.assertEqual(len(self.engine.calls),1)

    def test_explanation_cannot_shift_to_future(self):
        with patch("learning.clips.clip",side_effect=FileNotFoundError()):
            obj=dict(lesson="phases",kind="explain",at=13,topic=0,fresh=True)
            r=self.client.post("/api/study",json=obj).json
            self.assertIsNone(r["video"])
            self.assertEqual(len(r["steps"]),3)
            self.assertEqual(r["topic"],0)
            self.assertEqual(self.client.post("/api/study",json=obj|{"topic":1}).status_code,400)
            self.assertEqual(len(self.engine.calls),1)

    def test_malformed_view_rolls_back(self):
        start=self.row()
        base={"lesson":"phases","position":30,"ranges":[[20,29]]}
        for patch_ in ({"position":True},{"ranges":[["a",4]]},{"ranges":[[-1,4]]},{"ranges":[[14,3]]},
                       {"events":[{"type":[],"value":1}]},{"events":[{"type":"watch","value":1}]},
                       {"lesson":[]},{"position":10**400},{"ranges":[[2,31]]}):
            r=self.client.post("/api/view",json=base|patch_)
            self.assertEqual(r.status_code,400,patch_)
        self.assertEqual(start,self.row())

    def test_no_overwrite_when_two_tabs_save(self):
        def send(i):
            client=self.app.test_client()
            client.set_cookie(COOKIE,self.token)
            return client.post("/api/view",json=dict(lesson="phases",position=i+1,ranges=[[i,i+1]])).status_code
        with ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(list(pool.map(send,range(13,30))),[200]*17)
        self.assertEqual(self.row()["progress"]["phases"]["seconds"],30)
