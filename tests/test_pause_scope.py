"""Synthetic confidence and boundary tests, independent of study recordings."""
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from math import inf, nextafter

import numpy as np
from evals.pause import data,decision,run,scoring,study
from learning import retrieval,segments


class Scope(unittest.TestCase):
    def setUp(self):
        self.d = retrieval.Collection(
            [segments.Segment("a",0,5,10,"within"),segments.Segment("a",8,40,55,"after"),
             segments.Segment("b",0,5,9,"other")],{"gemma":[[.4,.6],[1.,0.],[.8,.2]]})
        self.t = dict(id="x",request=0,case="after",lesson="a",language="hi",at=10,target=[3,6])

    def test_visibility_precedes_even_relative_scores(self):
        with patch.object(retrieval.View,"cosine",autospec=True,side_effect=retrieval.View.cosine) as real:
            result=decision.retrieve(self.d,[1,0],"a",nextafter(55.,-inf))
        self.assertEqual(len(real.call_args.args[0].items),1)
        self.assertEqual(result.features[1:],[0.,0.,0.,0.])
        self.assertEqual(result.hits[0].passage.text,"within")
        self.assertEqual(decision.retrieve(self.d,[1,0],"a",55).hits[0].passage.text,"after")

    def test_before_first_cue(self):
        result=decision.retrieve(self.d,[1,0],"a",9.99)
        for rule in decision.CONTROLS+decision.RULES:
            self.assertEqual(decision.options(result,rule),([],[]))
        self.assertEqual(decision.retrieve(self.d,[1,0],"bad",50).hits,[])

    def test_all_arms_use_the_same_order_except_recency(self):
        result=decision.retrieve(self.d,[0,1],"a",55)
        self.assertNotEqual(result.hits[0],result.recent[0])
        for name in decision.RULES:
            hits,conf=decision.options(result,name,{"weights":[0.]*5,"intercept":.5})
            self.assertEqual(hits,result.hits)
            if name!="individual":
                self.assertEqual(conf[0],conf[1])

    def test_full_cue_required(self):
        hit=decision.retrieve(self.d,[1,0],"a",10).hits[0]
        self.assertTrue(scoring.relevant(self.t,hit))
        self.assertFalse(scoring.relevant(dict(self.t,target=[8,11]),hit))
        self.assertFalse(scoring.relevant(dict(self.t,lesson="b"),hit))
        self.assertFalse(scoring.relevant(dict(self.t,target=None),hit))

    def test_recency_can_have_more_hits_than_similarity(self):
        # The strongest match suppresses its neighbours. Starting at the end keeps both edges.
        items=[segments.Segment("a",t-5,t,t+5,"candidate") for t in (10,30,50)]
        index=retrieval.Collection(items,{"gemma":[[0.,1.],[1.,0.],[0.,1.]]})
        result=decision.retrieve(index,[1.,0.],"a",60)
        self.assertEqual(len(result.hits),1)
        hits,conf=decision.options(result,"recent")
        self.assertEqual([x.passage.at for x in hits],[50,10])
        self.assertEqual(conf,[1.,1.])

    def test_future_result_cannot_be_serialized(self):
        result=decision.retrieve(self.d,[1,0],"a",55)
        with self.assertRaises(ValueError):
            study.row_for(self.t,result,"peak",None)

    def test_paired_questions_use_same_vector_and_delay_once(self):
        rows=[dict(id=str(i),lesson="a",q="private",cue=i+1,first=i+1,language="en") for i in range(4)]
        v={"a":{"horizon":900,"cues":[dict(start=190+i,end=192+i,text="a") for i in range(5)]}}
        ts=list(data.trials(rows,v))
        self.assertEqual({r["id"]:r["at"] for r in ts},
                         {r["id"]:r["at"] for r in data.trials(rows[::-1],v)})
        self.assertEqual({r["at"]-r["target"][1] for r in ts if r["target"]},{60,120,180,240})
        for a,b in zip(ts[::2],ts[1::2]):
            self.assertEqual(a["request"],b["request"])
            self.assertLess(a["at"],b["target"][0])
            self.assertNotIn("q",a)

    def test_complete_thresholds_required_before_opening(self):
        params=dict(selected="difference",minimum={**decision.settings(),**dict.fromkeys(decision.RULES,.3)},
                    learner=dict(weights=[0.]*5,intercept=.1))
        study.settings_valid("test",params)
        for missing in [None,dict(params,selected="invalid"),dict(params,minimum={}),
                        dict(params,minimum=dict(params["minimum"],difference=False))]:
            with patch.object(data,"records",side_effect=AssertionError("Tried to open a test file")):
                with self.assertRaises(ValueError):
                    study.run("test",missing)

    def test_confirmation_before_read(self):
        with self.assertRaises(ValueError):
            run.main(SimpleNamespace(action="test",confirm_holdout=False))


class Statistics(unittest.TestCase):
    def test_scan_matches_enumeration(self):
        rng=np.random.default_rng(122)
        for _ in range(100):
            rows=[]
            for i,phase in enumerate(["after"]*12+["before"]*12+["absent"]*6):
                scores=sorted((rng.integers(-10,10,size=i%4)/10).tolist(), reverse=True)
                rows.append(dict(id=i,lesson="a",language="en",case=phase,scores=scores,
                                 relevant=[phase=="after" and rng.integers(0,5)==1 for _ in scores]))
            def quality(t):
                return scoring.preference(scoring.score(scoring.decide(rows,t)))
            self.assertEqual(quality(scoring.scan(rows)),max(quality(t/10) for t in range(-10,11)))

    def test_recording_folds_exclude_all_related_questions(self):
        train=[(k,[float(v)]*5,v%2==0) for k in "abcd" for v in range(12)]
        ref,_=decision.folds(train)
        changed=[(k,x,not y if k=="a" else y) for k,x,y in train]
        other,_=decision.folds(changed)
        self.assertEqual(other["a"],ref["a"])
        self.assertNotEqual(other["b"],ref["b"])
        self.assertEqual(ref["a"]["rows"],36)

    def test_equal_weight_to_both_negative_groups(self):
        trials=([dict(case="before",shown=True)]*12+[dict(case="absent",shown=False)]*6+
                [dict(case="after",shown=True,hit=True,first=False)]*12)
        self.assertEqual(scoring.score(trials)["utility"],.75)

    def test_two_point_preference(self):
        methods={x:dict(overall=dict(hit=10,utility=.60,early_suggestions=3,absent_suggestions=5))
                 for x in decision.RULES}
        methods["learned"]["overall"]["utility"]=.62
        self.assertEqual(scoring.choose(methods),"individual")
        methods["learned"]["overall"]["utility"]=.621
        self.assertEqual(scoring.choose(methods),"learned")
