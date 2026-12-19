"""Offline controls for the pairwise timing and rejection experiment."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

import numpy as np

from evals.pause import scoring
from evals.relevance import assess, pairs
from learning.retrieval import Collection
from learning.segments import Segment


def trial(i, case, lesson="a"):
    return dict(id=f"{lesson}-{i}",case=case,lesson=lesson,language="en",at=140,
                target=[38,48] if case=="after" else None)


def fake():
    return dict(periods=[[0,12,27],[34,39,46],[75,83,91],[37,45,50]],
                cosine=[.9,.8,.7,.6],logit=[.1,.1,.3,.5])


class RerankerTests(TestCase):
    def test_scope_precedes_both_models(self):
        index=Collection([Segment("a",s,s+5,s+10,str(s)) for s in (0,36,72,108)]
                         + [Segment("b",0,5,10,"another")],{"gemma":np.ones((5,2))})
        hits=pairs.shortlist(index,[1,1],"a",45.999)
        scorer=Mock()
        scorer.logits.return_value=([0.],0)
        result=pairs.compare(scorer,"where",hits)
        scorer.logits.assert_called_once_with("where",["0"])
        self.assertEqual(result["periods"],[[0,5,10]])
        self.assertEqual(len(pairs.shortlist(index,[1,1],"a",46)),2)
        self.assertFalse(pairs.shortlist(index,[1,1],"a",9.99))
        for lid,at in ((None,45),("a",None),("a",-1),("a",float("nan"))):
            with self.assertRaises(ValueError):
                pairs.shortlist(index,[1,1],lid,at)

    def test_entire_cue_and_cutoff_not_just_centre(self):
        original=trial(1,"after")
        cos=assess.row(original,fake(),"cosine")
        self.assertFalse(any(cos["relevant"]))
        ranked=assess.row(original,fake(),"pair")
        self.assertEqual(ranked["relevant"],[True,False,False])
        self.assertTrue(scoring.decide([ranked],.5)[0]["first"])
        self.assertFalse(scoring.decide([ranked],.500001)[0]["shown"])
        self.assertFalse(scoring.decide([assess.row(original,fake(),"reverse")],.5)[0]["hit"])
        with self.assertRaises(ValueError):
            assess.row(dict(original,at=50),fake(),"pair")

    def test_malformed_scores_blocked(self):
        for xs in ([],[1,2,3,float("nan")],[0,float("inf"),0,0]):
            with self.assertRaises(ValueError):
                assess.row(trial(1,"after"),dict(fake(),logit=xs),"pair")
        with self.assertRaises(ValueError):
            pairs.compare(Mock(logits=Mock(return_value=([1],0))),"q",[])

    def test_training_cases_do_not_include_evaluated_recording(self):
        events=[assess.row(trial(i,c,lid),fake(),"pair")
                for lid in ("gp1","gp2","tb1","tb2")
                for i in range(2) for c in ("before","after","absent")]
        before = scoring.decide(events,.1)
        wanted = assess.out_of_fold(events,before)["gp1"]
        mutated = deepcopy(events)
        for r in mutated:
            if r["lesson"]=="gp1":
                r["relevant"]=[False]*3
                r["scores"]=[10.]*3
        got = assess.out_of_fold(mutated,scoring.decide(mutated,.1))["gp1"]
        self.assertEqual(got,wanted)
        self.assertEqual(wanted["attainable"],6)
        self.assertEqual(wanted["floor"],5)
        self.assertEqual(wanted["minimum"],.5)
        self.assertEqual(assess.choose(mutated,before)["shortfall"],1)

    def test_silence_cannot_be_selected_at_the_cost_of_all_hits(self):
        events=[assess.row(trial(i,c),fake(),"pair")
                for i in range(5) for c in ("before","after","absent")]
        for row in events:
            if row["case"]=="after":
                row["scores"]=[-1.]*3
        chosen = assess.choose(events,scoring.decide(events,-2.))
        self.assertEqual(chosen["minimum"],-1.)
        self.assertEqual(chosen["floor"],4)

    def test_missing_locked_cutoff_cannot_silently_trigger_fitting(self):
        valid={"minimum":1.5}
        for x in (None,False,True,"0",float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                assess.validate({"cosine":valid,"pair":{"minimum":x}})
        for x in (None,{},{"pair":valid}):
            with self.assertRaises(ValueError):
                assess.validate(x)
