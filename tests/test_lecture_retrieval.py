"""No held-out lectures, real probes, weights or network. Faults are planted in made-up rows."""
from __future__ import annotations

from copy import deepcopy
import itertools
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import numpy as np

from learning import retrieval,segments
from evals.lecture import board, controls, intent, methods, metrics, run, study


class Measures(unittest.TestCase):
    def test_hit_is_distinct_from_containing_the_frame_and_from_finding_the_video(self):
        row=dict(target=("lecture",51,45,65),top=[["wrong",50,40,60,1.],
                                                ["lecture",24,6,42,.9],
                                                ["lecture",70,52,88,.7]])
        m=metrics.measures(row,.7)
        self.assertEqual((m["first"],m["hit"],m["video"],m["within15"],m["section"],m["covers"],m["rr"]),
                         (0,1,1,0,0,0,.5))
        self.assertEqual(metrics.measures(row,.95)["hit"],0)
        row["top"][1][1]=21
        self.assertEqual(metrics.measures(row,.9)["hit"],1)
        row["top"][1][1]=20.999
        self.assertEqual(metrics.measures(row,.9)["hit"],0)
        row["top"][1][1:4]=51,51,52
        self.assertEqual(metrics.measures(row,.9)["covers"],1)

    def test_threshold_global_optimum_against_brute_force(self):
        rng=np.random.default_rng(712)
        for _ in range(14):
            parts=[]
            for i in range(16):
                v=sorted(rng.integers(0,12,size=3).tolist(),reverse=True)
                parts.append(dict(target=("a",20,0,40) if i<12 else None,
                                  top=[[k,20,0,40,t/15] for k,t in zip(rng.permutation(list("abc")),v)]))
            def key(t):
                result=metrics.total(parts,t)
                return (round(metrics.balanced(result),10),result["hit"],-result["suggested"])
            self.assertEqual(key(metrics.tune(parts)),max(key(t/15) for t in range(13)))

    def test_reject_all_boundary_has_the_same_meaning_in_float32_and_live_search(self):
        v=retrieval.Collection([segments.Segment("a",0,1,2,"yes")],{"gemma":[[1,0]]}).select()
        threshold=metrics.tune([dict(target=None,top=[["a",1,0,2,.75]]),
                                dict(target=("b",1,0,2),top=[["a",1,0,2,.75]])])
        self.assertGreater(threshold,.75)
        self.assertEqual(v.rank(np.array([.75],np.float32),minimum=threshold),[])
        self.assertEqual(len(v.rank(np.array([.75],np.float32),minimum=.75)),1)

    def test_resampling_is_paired_and_clustered(self):
        base=[dict(id=str(i),target=(str(i//3),3,0,8),top=[]) for i in range(6)]
        b=deepcopy(base)
        for row in b[:3]:
            row["top"]=[["0",3,0,8,1]]
        self.assertEqual(metrics.paired(base,b,.5,.5),
                         dict(recordings=2,known=6,wins=3,losses=0,delta=.5,interval=[0.,1.]))
        with self.assertRaises(ValueError):
            metrics.paired(base,b[::-1],.5,.5)

    def test_freeze_rejects_changes_and_double_use_before_input_access(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            with mock.patch.object(run,"LOCK",p/"lock"),mock.patch.object(run,"START",p/"start"),\
                 mock.patch.object(run,"RESULTS",p),mock.patch.object(study,"evaluate") as calculate:
                with self.assertRaises(ValueError):
                    run.assess(True)
                with self.assertRaises(ValueError):
                    run.assess(False)
                run.write(p/"lock",dict(files={}))
                with mock.patch.object(run,"fingerprint",return_value={"changed":"x"}):
                    with self.assertRaises(ValueError):
                        run.validate_lock()
                (p/"start").touch()
                for f in (run.dev,run.freeze,lambda:run.assess(True)):
                    with self.assertRaises(ValueError):
                        f()
                calculate.assert_not_called()


class Isolation(unittest.TestCase):
    def setUp(self):
        self.items=[segments.Segment(k,x,x+10,x+20,k+str(x))
                    for k in "abcd" for x in (0,12,24,36,48,60)]
        self.rows=[dict(id=k+t,lesson=k,at=26,kind=t) for k in "abc" for t in ("en","visual")]
        self.rows.append(dict(id="absent",at=None,lesson=None,kind="unknown"))
        rng=np.random.default_rng(765)
        self.view=retrieval.Collection(self.items,{k:rng.normal(size=(len(self.items),4))
                                                 for k in ("gemma","frame","e5")}).select()
        self.scores={k:rng.normal(size=(len(self.rows),len(self.items))).astype(np.float32)
                     for k in ("gemma","frame","e5")}

    def test_withheld_documents_and_questions_cannot_change_training_pairs(self):
        x,y=methods.fit_pairs(self.view,self.scores,self.rows,list("abc"),"b")
        changed=deepcopy(self.scores)
        for scores in changed.values():
            scores[:,[s.lesson in ("b","d") for s in self.items]]=200
            scores[[r["lesson"]=="b" for r in self.rows]]=300
        modified=deepcopy(self.rows)
        for r in modified:
            if r["lesson"]=="b":
                r["at"]=999
        a,b=methods.fit_pairs(self.view,changed,modified,list("abc"),"b")
        np.testing.assert_array_equal(x,a)
        np.testing.assert_array_equal(y,b)
        self.assertLess(x.max(),50)

    def test_fold_identity_and_every_development_prediction_replays(self):
        labels=list("abc")
        keys=lambda rows:{r["id"]:methods.fold_key(r,labels) for r in rows}
        self.assertEqual(keys(self.rows),keys(self.rows[::-1]))
        model,held=methods.train(self.view,self.scores,self.rows)
        for i,r in enumerate(self.rows):
            fitted=methods.fitted(model,r,"dev")
            self.assertIs(fitted,model["held"][keys([r])[r["id"]]])
            self.assertIs(methods.fitted(model,r,"test"),model["full"])
            scores={k:v[i:i+1] for k,v in self.scores.items()}
            alone=methods.learned(fitted,methods.features(self.view,scores))
            np.testing.assert_allclose(held[i],alone[0],atol=1e-10)

    def test_missing_frame_cannot_outrank_a_negative_score_or_contribute_to_a_blend(self):
        collection=retrieval.Collection(self.items[:2],{"gemma":[[-1,0],[0,1]],
              "frame":[[-1,0],[0,0]],"board":[[-1,0],[0,1]],"titled":[[-1,0],[0,1]]})
        view=collection.select()
        results=study.single(view,{"gemma":[1,0]},"frame",None)
        self.assertEqual([m.passage for m in results],[self.items[0]])
        matrix=methods.extra(view,[0,-1])
        self.assertEqual(matrix["frame-maximum"][0,1],-1)
        self.assertEqual(matrix["frame-quarter"][0,1],-1)

    def test_a_decoy_keeps_language_but_changes_the_recording(self):
        swapped=controls.decoys(self.rows)
        self.assertEqual(len(swapped),6)
        for i,j in swapped.items():
            self.assertNotEqual(self.rows[i]["lesson"],self.rows[j]["lesson"])
            self.assertEqual(self.rows[i]["kind"],self.rows[j]["kind"])

    def test_intent_has_no_target_or_topic_features(self):
        x=np.random.default_rng(81).normal(size=(len(self.rows),8))
        original=intent.fit(x,self.rows)
        for r in self.rows:
            r.update(at=5000,topic="ignored",q="unrelated",why="ignored")
        np.testing.assert_equal(original,intent.fit(x,self.rows))
        for r in self.rows:
            if r["lesson"]=="a":
                r["kind"]="en"
        changed=intent.fit(x,self.rows)
        self.assertEqual(changed["held"]["a"],original["held"]["a"])
        self.assertNotEqual(changed["full"],original["full"])
        self.assertEqual(changed["full"]["count"],6)

    def test_board_text_filters_unreadable_or_non_alphanumeric_and_bounds_length(self):
        self.assertEqual(board.accepted([{"confidence":.49,"text":"noise"},{"confidence":.5,"text":"A2"},
                                        {"confidence":.97,"text":"---"}]),"A2")
        self.assertEqual(len(board.accepted([{"confidence":.5,"text":"a"*600}])),480)


if __name__=="__main__":
    unittest.main()
