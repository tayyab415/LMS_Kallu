"""Synthetic, adversarial cases for the same ranking path used in offline comparisons."""
from math import nextafter, inf
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np

from evals.moments import metrics, study
from learning import passages
from learning.moments import Interval
from learning.passages import Found, Index


class PassageTests(unittest.TestCase):
    def setUp(self):
        self.items = [Interval("a",0,18,42),Interval("a",30,54,78),Interval("b",0,18,42)]
        self.data = dict(captions=[[.6,.8],[.8,.6],[1.,0.]],idea=[[0.,1.],[0.,0.],[-1.,0.]],
                         scene=[[.8,.6],[0.,0.],[0.,0.]])
        self.index = Index(self.items,self.data)

    def test_different_methods(self):
        self.assertAlmostEqual(self.index.order([1.,0.],"blend",lesson="a",until=42)[0].score,.7)
        self.assertAlmostEqual(self.index.order([1.,0.],"idea",lesson="a",until=42)[0].score,.6)
        self.assertAlmostEqual(self.index.order([1.,0.],"maximum",lesson="a",until=42)[0].score,.8)
        self.assertAlmostEqual(self.index.order([1.,0.],"blend",lesson="b")[0].score,0.)
        self.assertEqual(self.index.order([1.,0.],"blend")[0].interval,self.items[1])

    def test_no_capability_to_raise_negatives_to_zero(self):
        idx = Index(self.items,dict(captions=[[-1,0],[0,0],[0,0]],left=[[0,0]]*3,
                                    right=[[0,0],[0,0],[-.6,-.8]]))
        self.assertEqual([x.interval for x in idx.order([1,0],"frames")],self.items[2::-2])
        self.assertFalse(idx.rank([1,0],"frames",-.5))

    def test_notes_are_not_required(self):
        no_notes = Index(self.items,dict(self.data,idea=[[0,0]]*3,scene=[[0,0]]*3))
        for method in metrics.NOTES:
            self.assertEqual(no_notes.order([0,1],method),no_notes.order([0,1],"captions"))
        silent = Index(self.items,dict(self.data,captions=[[0,0]]*3))
        self.assertAlmostEqual(silent.order([1,0],"blend")[0].score,.8)

    def test_equality_and_just_before(self):
        idx = self.index
        self.assertEqual(idx.order([1,0],"maximum",lesson="a",until=nextafter(42,-inf)),[])
        hit, = idx.order([1,0],"maximum",lesson="a",until=42)
        self.assertEqual(idx.rank([1,0],"maximum",nextafter(hit.score,inf),lesson="a",until=42),[])
        self.assertEqual(idx.rank([1,0],"maximum",hit.score,lesson="a",until=42),[hit])
        with self.assertRaises(ValueError):
            idx.order([1,0],"maximum",until=42)
        with self.assertRaises(ValueError):
            idx.order([1,0],"maximum",lesson="a",until=float("nan"))

    def test_only_eligible_vectors_scored(self):
        with patch.object(np,"einsum",wraps=np.einsum) as dot:
            self.index.order([1,0],"blend",lesson="a",until=42)
            self.assertEqual([c.args[1].shape[0] for c in dot.call_args_list],[1,1,1])

    def test_no_near_duplicates_in_a_video(self):
        rows = [Interval("z",0,x,60) for x in (2.,31.9,32.)]+[Interval("y",0,2,60)]
        idx = Index(rows,{"captions":[[1,0]]*4})
        self.assertEqual([x.interval for x in idx.order([1,0],"captions")],[rows[0],rows[2],rows[3]])

    def test_bad_input(self):
        for data in ({},{"other":[[0,1]]*3},dict(self.data,captions=[[float('nan'),1]]*3),
                     dict(self.data,scene=[[0,1]]),dict(self.data,scene=[[0,1,2]]*3)):
            with self.assertRaises(ValueError):
                Index(self.items,data)
        for x in ([0.,0.],[1],[1,float("inf")]):
            with self.assertRaises(ValueError):
                self.index.order(x,"captions")
        with self.assertRaises(ValueError):
            self.index.order([0,1],"bad")

    def test_file_round_trip_and_private_fields(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"snap.npz"
            passages.save(path,self.items,self.data,"test","idea",.5)
            with np.load(path,allow_pickle=False) as archive:
                self.assertEqual(set(archive.files),{"captions","idea","metadata"})
                self.assertNotIn(b"scene",archive["metadata"].tobytes())
                parts = dict(archive)
            encoder = Mock()
            encoder.query.return_value = [1,0]
            lib = passages.Library(path,encoder=encoder,revision="test")
            self.assertEqual(lib.search("phrase",lesson="a",until=0),[])
            encoder.query.assert_not_called()
            self.assertEqual([h.interval for h in lib.search("phrase")],self.items[::-1])
            encoder.query.assert_called_once_with("phrase")
            with self.assertRaises(ValueError):
                passages.load(path,"different")
            parts["idea"][0,0] = .5
            np.savez(path,**parts)
            with self.assertRaises(ValueError):
                passages.load(path,"test")


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.p = Interval("p",5,10,15)
        self.q = Interval("q",5,10,15)
        self.yes = dict(id="1",lesson="p",at=5,kind="visual",language="en")
        self.no = dict(id="2",lesson=None,at=None,kind="unknown",language="hi")

    def test_clip_contains_target(self):
        hit = Found(self.p,.9)
        self.assertTrue(metrics.target(self.yes,hit))
        self.assertFalse(metrics.target(dict(self.yes,at=15),hit))
        self.assertTrue(metrics.within(dict(self.yes,at=15),hit))
        self.assertFalse(metrics.target(self.no,hit))

    def test_cost_tie_prefers_more_hits(self):
        self.assertEqual(metrics.tune([self.yes,self.no],
            [[Found(self.q,.93),Found(self.p,.55)],[Found(self.q,.7)]]),.55)
        self.assertEqual(metrics.tune([self.yes,self.no],
            [[Found(self.p,.8)],[Found(self.q,.8)]]),.8)

    def test_zero_hit_can_decline_everything(self):
        t = metrics.tune([self.yes,self.no],[[Found(self.q,.71)],[Found(self.p,.75)]])
        self.assertGreater(t,.75)
        self.assertFalse(study.usable([Found(self.p,.75)],t))

    def test_against_bruteforce(self):
        rng = np.random.default_rng(18)
        cases = [self.yes]*7 + [self.no]*3
        for _ in range(130):
            sets = []
            for r in cases:
                pairs = [Found(w,float(rng.integers(-4,5)/4)) for w in (self.p,self.q) if rng.random()>.3]
                sets.append(sorted(pairs,key=lambda h:-h.score))
            def quality(t):
                h = sum(any(a.interval==self.p and a.score>=t for a in hits) for hits in sets[:7])
                b = sum(any(a.score>=t for a in hits) for hits in sets[7:])
                return h*3-b*7,h,-b
            self.assertEqual(quality(metrics.tune(cases,sets)), max(quality(t/4) for t in range(-4,6)))

    def test_exact_method_tie(self):
        same = dict(overall=dict(known=48,negative=12,hit=17,suggested=3))
        self.assertEqual(metrics.choose({n:same for n in metrics.NOTES}),"idea")

    def test_empty_and_wrong_responses(self):
        known = metrics.outcome(self.yes,[Found(self.p,.2)],[])
        self.assertEqual((known["known"],known["raw"],known["hit"]),(1,1,0))
        unknown = metrics.outcome(self.no,[],[Found(self.p,1.)])
        self.assertEqual(unknown["suggested"],1)
        held = metrics.paired([known,unknown],[known,unknown])
        self.assertEqual(held["clusters"],1)
        self.assertEqual(held["ci95"],[0.,0.])


class AuditTests(unittest.TestCase):
    def test_no_implicit_tuning_on_test(self):
        settings = dict(selected="idea",thresholds={m:.1 for m in metrics.NOTES+metrics.CONTROLS})
        study.validate_settings("test",settings)
        with patch.object(study.source,"recordings",side_effect=AssertionError("Read test data")):
            for bad in (None,0.,False,float("inf"),float("nan"),"0.5"):
                candidate = None if bad==0. and type(bad) is float else dict(
                    settings, thresholds=dict(settings["thresholds"],dense=bad))
                with self.assertRaises(ValueError):
                    study.experiment("test",settings=candidate)

    def test_simultaneous_cues(self):
        same = Interval("a",0,25,50)
        idx = Index([same,same],{"captions":[[0,1],[1,0]]})
        self.assertEqual(idx.order([1,0],"captions"),[Found(same,1.)])

    def test_every_recording_boundary_counted_once(self):
        windows = [Interval("x",0,n-18,n) for n in [42,78,114,150,180]]
        idx = Index(windows,{"captions":[[1,0]]*5})
        cases = [dict(kind="concept",lesson="x",at=90,language="en",id=str(i)) for i in (1,2)]
        summary,values = study.pause_checks(cases,[[1,0]]*2,idx,{"x":Mock(duration=180)},"captions",.5)
        self.assertEqual(summary["query_boundary_checks"],10)
        self.assertEqual(summary["boundaries"],5)
        self.assertEqual(values["1"]["first"]["pause"],114)

    def test_repeated_reference_cannot_create_new_moments(self):
        from evals.moments import probes
        records = {}
        rows = []
        def add(lid,kind,lang,stamp,index):
            rows.append(dict(id=f"m1-{len(rows):03d}",kind=kind,lesson=lid,language=lang,
                             at=stamp,evidence=index,why="Test reference",q="मेरा सवाल" if lang=="hi" else "query"))
        for group in ("gp-a1","gp-a2","tb-a1","tb-a2"):
            records[group] = Mock(duration=10,interval=6,cues=[dict(start=0,end=6)],frames=[None])
            for kind in ("visual","concept"):
                for n in range(6):
                    add(group,kind,probes.LANGS[n%3],3.+n*.00005,0)
        for n in range(12):
            add(None,"unknown",probes.LANGS[n%3],None,None)
        with self.assertRaisesRegex(ValueError,"distinct"):
            probes.validate(rows,1,records)
        self.assertEqual(rows[5]["at"],3.)
