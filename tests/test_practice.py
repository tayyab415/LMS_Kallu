"""The optional example reviewer must never see the answer it is checking."""
import unittest
from copy import deepcopy

from learning import practice
from learning.learner import LESSONS
from learning.server import BANK, RECHECKS


class Recording:
    def __init__(self,response):
        self.response=response
        self.calls=[]
    def request(self,prompt,payload,schema,**kwargs):
        self.calls.append(deepcopy(payload))
        return self.response,{}


class CheckPractice(unittest.TestCase):
    def setUp(self):
        self.lesson=LESSONS["contours"]
        self.ch=self.lesson["chapters"][1]
        self.example=deepcopy(RECHECKS["contours.1.quiz"])
        self.vote={"clear":True,"application":True,"first":"wrong","second":"wrong","third":"right",
                   "feedback":"Two steps downhill take you from 40 to 20 metres. Adding would take you uphill."}

    def test_solver_is_blind_to_all_answer_fields(self):
        engine=Recording(self.vote)
        chosen=practice.screen(self.ch,"quiz",self.example,engine)
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen["explanation"],self.vote["feedback"])
        self.assertEqual(set(engine.calls[0]),{"section","question","choices"})
        self.assertEqual(set(engine.calls[0]["section"]),{"title","text","visual"})
        self.assertNotIn(self.example["explanation"],str(engine.calls[0]))
        self.assertNotEqual(chosen["explanation"],self.example["explanation"])

    def test_uncertain_multiple_wrong_and_unjustified_votes_fail_closed(self):
        for changes in [{"first":"right"},{"second":"unclear"},{"third":"wrong"},{"clear":False},
                        {"third":"wrong","second":"right"},{"application":False},{"clear":1},
                        {"feedback":"<a href=bad>Check here</a>"},{"feedback":"Read https://bad.test"},
                        {"feedback":"again "*37},{"feedback":None},{"extra":True}]:
            self.assertIsNone(practice.screen(self.ch,"quiz",self.example,Recording(self.vote|changes)),changes)
        for bad in ([],{},None,True):
            self.assertIsNone(practice.screen(self.ch,"quiz",self.example,Recording(bad)))

    def test_copied_from_outside_the_lesson_no_provider_call(self):
        engine=Recording(self.vote)
        self.example["quote"]="Invented quote outside this section."
        self.assertIsNone(practice.screen(self.ch,"quiz",self.example,engine))
        self.assertFalse(engine.calls)

    def test_negative_selection_rejected_before_solver(self):
        engine=Recording(self.vote)
        for question in ("Which claim should you avoid making about sunlight?",
                         "Which option is NOT true?", "Which plan shouldn’t you pick?",
                         "All choices work except which one?", "Which claim is false?"):
            item=self.example | {"question":question}
            self.assertIsNone(practice.screen(self.ch,"quiz",item,engine))
        self.assertFalse(engine.calls)

    def test_early_or_malformed_topic_never_sent(self):
        engine=Recording(self.vote)
        at=self.ch["end"]
        for when,idx in [(at-.001,1),(at,2),(at,-1),(at,True),(at,1.0)]:
            self.assertIsNone(practice.extra(self.lesson,when,idx,"quiz",engine))
        self.assertFalse(engine.calls)

    def test_replay_needs_each_criterion(self):
        item=BANK["contours.1.explain"]
        vote={k:True for k in ("accurate","consistent","adds_insight","clear")}
        engine=Recording(vote)
        self.assertEqual(item,practice.screen(self.ch,"explain",item,engine))
        self.assertEqual(set(engine.calls[0]),{"section","steps"})
        for field in vote:
            for value in (0,False,1,"yes"):
                self.assertIsNone(practice.screen(self.ch,"explain",item,Recording(vote|{field:value})))

    def test_too_long_captions_save_the_second_request(self):
        engine=Recording({})
        item=deepcopy(BANK["contours.1.explain"])
        item["steps"][1]="word "*16
        self.assertIsNone(practice.screen(self.ch,"explain",item,engine))
        self.assertFalse(engine.calls)
