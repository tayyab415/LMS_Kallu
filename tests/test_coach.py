"""No model calls. Test early stops, hidden solutions, receipt integrity and panel scoring."""
import unittest
from copy import deepcopy
from pathlib import Path
import tempfile

from evals.transfer import run, verify
from evals.workshop import judge, run as workshop
from learning import coach, provider
from scripts import author

QUOTE="A ticket allows two trips."
LESSON=dict(chapters=[dict(title="Tickets",text=QUOTE,visual="",start=0,end=7,trap="private"),
                      dict(title="Another day",text="Later fact",visual="",start=7,end=12)],
            name="private",activity=["personal"])
QUIZ=dict(quote=QUOTE,question="How many more tickets does he need?",
          choices=["One","Two","Three"],answer=0)
EXAMPLE=dict(quote=QUOTE,case="Four riders each need two trips. Are three tickets enough?")
QUESTION=dict(QUIZ,question="Ray has two tickets for six trips. How many more tickets does he need?")
STEPS=["Four riders each want to take two trips.","They need eight trips in all.",
       "Three tickets cover only six trips, leaving two more."]


def votes(choices):
    return {key:"right" if value=="One" else "wrong" for key,value in choices.items()}


class Fake:
    def __init__(self, *, verdict=None,draft=None):
        self.sent=[]
        self.verdict=verdict or {}
        self.draft=draft

    def request(self,prompt,payload,schema,*,name,tokens):
        self.sent.append(deepcopy(payload))
        if self.draft is not None and len(self.sent)==1:
            return self.draft,{}
        if name.startswith("draft"):
            return dict(drafts=[dict(QUIZ,situation="Ray has two tickets for six trips.")]),{}
        if name=="design":
            return dict(teachable=True,quiz=QUESTION,example=EXAMPLE),{}
        if name=="edit":
            v=votes(payload["quiz"]["choices"]) if payload["quiz"] else {}
            return dict(**v,feedback="Two tickets allow four trips, leaving just two trips for one new ticket.",
                        quiz="sound",captions=STEPS,example="sound")|self.verdict,{}
        tally=dict(**votes(payload["drafts"][0]["choices"]),quality="insight",
                   reason="Four of the six trips are covered.",check="A third ticket covers both remaining trips.")
        return dict(checks=[tally|self.verdict]),{}


class TestTeaching(unittest.TestCase):
    def test_boundary_rejects_bad_index_and_early_help(self):
        mock=Fake()
        for at,i in ((7,True),(7,0.),(7,-1),(7,2),(6.9999,0),(7,1),(float("nan"),0)):
            self.assertFalse(any(author.author(LESSON,at,i,mock).values()))
            self.assertIsNone(coach.extra(LESSON,at,i,"quiz",mock))
        self.assertFalse(mock.sent)

    def test_no_key_no_history_no_future(self):
        for fn in (lambda m:author.author(LESSON,7,0,m)["quiz"],
                   lambda m:coach.extra(LESSON,7,0,"quiz",m)):
            mock=Fake()
            quiz=fn(mock)
            self.assertEqual(quiz["choices"][quiz["answer"]],"One")
            self.assertEqual(len(mock.sent),2)
            self.assertEqual(mock.sent[0],dict(title="Tickets",text=QUOTE,visual=""))
            second=mock.sent[1]
            self.assertEqual(mock.sent[0],second["section"])
            for token in ("answer","trap","personal","private","Later fact","explanation","eight trips"):
                self.assertNotIn(token,str(mock.sent))
            if "example" in second:
                self.assertEqual(second["example"],EXAMPLE)

    def test_disagreement_or_multiple_answers_prevent_publication(self):
        for v in (dict.fromkeys(coach.LABELS,"right"),dict.fromkeys(coach.LABELS,"wrong"),
                  {"second":"unclear"},{"first":True}):
            self.assertIsNone(author.author(LESSON,7,0,Fake(verdict=v))["quiz"])
            self.assertIsNone(coach.extra(LESSON,7,0,"quiz",Fake(verdict=v)))

    def test_malformed_drafts_and_unsupported_quotes(self):
        for bad in ({},{"teachable":False},{"drafts":[]},{"drafts":[None]},[],
                    dict(teachable=True,quiz=QUESTION|{"quote":"Later fact"},example={})):
            m=Fake(draft=bad)
            self.assertFalse(any(author.author(LESSON,7,0,m).values()))
            self.assertEqual(len(m.sent),1)
            self.assertIsNone(coach.extra(LESSON,7,0,"quiz",Fake(draft=bad)))

    def test_injected_feedback_or_long_example_dropped_independently(self):
        response=author.author(LESSON,7,0,Fake(verdict={"feedback":"Visit https://bad.invalid for more."}))
        self.assertIsNone(response["quiz"])
        self.assertTrue(response["explain"])
        for bad in (["https://bad.invalid",*STEPS[1:]], ["bad "*16,*STEPS[1:]], [None],STEPS[:2]):
            output=author.author(LESSON,7,0,Fake(verdict={"captions":bad}))
            self.assertIsNone(output["explain"])
            self.assertTrue(output["quiz"])

    def test_provider_enforces_boundary_before_transport(self):
        wire=workshop.Provider({"x":3},"author/admission",lambda *a:None,None)
        with self.assertRaises(ValueError):
            wire.request("Policy",{"history":[]},{})
        wire.n=1
        with self.assertRaises(ValueError):
            wire.request("Policy",{"section":{"x":3},"example":None,"quiz":{"answer":0}},{})
        with self.assertRaises(ValueError):
            wire.request("Policy",{"section":{"x":3},"example":None,"quiz":None},{},tokens=6100)

    def test_one_request_per_reservation_when_paused(self):
        with tempfile.TemporaryDirectory() as folder:
            journal=run.Journal(Path(folder),1)
            journal.log("requests",{"call":1})
            with self.assertRaises(RuntimeError):
                journal.log("requests",{"call":2})
            journal.failed("Incomplete response")
            self.assertFalse(journal.halt.is_set())
            journal.failed("Incomplete response")
            self.assertTrue(journal.halt.is_set())

    def test_replay_never_refetches_interrupted_request(self):
        with self.assertRaises(provider.ModelError):
            verify.Tape([{"call":1}]).request()
        with self.assertRaises(ValueError):
            verify.Tape([]).request()

    def test_whole_lesson_percentiles_both_sides(self):
        positive={f"test.{i}.1.quiz":i<4 for i in range(8)}
        negative={k:not v for k,v in positive.items()}
        result=judge.paired(dict(author=positive,original=negative),"original")
        self.assertEqual(result["wins"],4)
        self.assertEqual(result["losses"],4)
        self.assertEqual(result["interval_hits"],[-6,6])
        self.assertEqual(result["exact_two_sided"],1)
        with self.assertRaises(ValueError):
            judge.paired(dict(author=positive,original={}),"original")
