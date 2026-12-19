"""Checks for the development-only resource models. Synthetic inputs only."""
from copy import deepcopy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from evals.nextcourse import data
from evals.pacing import cohort, final, personal, fit
from evals.pacing.features import ALL, BASE, Snapshot
from evals.pacing.score import Predictor, rank, trained


def catalog(n=6):
    def item(i):
        return dict(id=str(i),skills=["quiz" if i%2 else "resource"],
                    lessons=[dict(id=f"l{i}")],available=i!=2,
                    signals=dict(learners=2*i,recent_learners=i,
                                 planned_week=None if i==0 else 3 if i==2 else 2,
                                 related=[str(j) for j in range(i)]))
    return [item(i) for i in range(n)]


class TestPacing(unittest.TestCase):
    def setUp(self):
        self.cat=catalog()
        self.state=dict(context={"week":2,"day":14},enrolled=["1"],
                        activity=[dict(lesson="l1",day=13)])
        self.snap=Snapshot(self.cat,2)
        self.ids=self.snap.eligible(self.state)

    def test_no_identity_or_targets(self):
        x=self.snap.matrix(self.state,self.ids)
        poisoned=dict(self.state,student=1337,targets=["5"],correct=1,age=41)
        y=self.snap.matrix(poisoned,self.ids)
        np.testing.assert_array_equal(x,y)
        self.assertEqual((4,len(ALL)),x.shape)
        self.assertTrue(np.isfinite(x).all())

    def test_future_does_not_enter(self):
        future=dict(self.state,activity=self.state["activity"]+
                    [dict(lesson="l4",day=d) for d in (14,15,30)])
        np.testing.assert_array_equal(self.snap.matrix(self.state,self.ids),
                                      self.snap.matrix(future,self.ids))

    def test_swap_changes_only_personal_inputs(self):
        x=self.snap.matrix(self.state,self.ids)
        other=dict(self.state,activity=[dict(lesson="l0",day=2)])
        y=self.snap.matrix(other,self.ids)
        np.testing.assert_array_equal(x[:,:len(BASE)],y[:,:len(BASE)])
        self.assertGreater(np.max(np.abs(y-x)),0)
        np.testing.assert_array_equal(self.snap.eligible(other),self.ids)
        self.assertEqual(cohort.recommend(self.cat,self.state),cohort.recommend(self.cat,other))

    def test_empty_history_and_padding(self):
        state=dict(self.state,enrolled=[],activity=[])
        row=self.snap.matrix(state,np.array([0]))[0]
        self.assertTrue(np.isfinite(row).all())
        self.assertEqual(0,row[ALL.index("near_week")])
        self.assertEqual(0,row[ALL.index("nb_recent")])
        self.assertEqual(0,row[ALL.index("scheduled")])

    def test_stable_order_input_integrity_and_exclusions(self):
        old=deepcopy((self.cat,self.state))
        for method in (cohort.recommend,personal.recommend):
            a=method(self.cat,self.state,20)
            self.assertEqual(set(a),{"0","3","4","5"})
            self.assertEqual(a,method(list(reversed(self.cat)),self.state,20))
            self.assertEqual([],method(self.cat,self.state,0))
            self.assertEqual([],method(self.cat,dict(self.state,enrolled=a+["1"])))
        self.assertEqual(old,(self.cat,self.state))
        self.assertEqual(["a","z"],rank(["z","a"],[.1,.1],2))

    def test_sample_represents_every_eligible_item_and_keeps_rare_positives(self):
        snap=Snapshot(catalog(100),2)
        keys=frozenset(snap.keys[i] for i in snap.eligible(self.state))
        case=SimpleNamespace(state=self.state,candidates=keys,targets={"0","4","99"})
        x,y,w=fit.sample(snap,case,np.random.default_rng(1712))
        self.assertAlmostEqual(w.sum(),1.0)
        self.assertEqual(y.sum(),3)
        self.assertEqual(set(x[y,0]),{0,4,99})
        self.assertAlmostEqual(w[y].sum(),3/len(keys))

    def test_only_old_terms_reach_training(self):
        fake={"split":"dev","pres":{k:dict(module="A",presentation=k)
                                     for k in ("2013B","2013J","2014B","2014J")}}
        def gen(dev,runs,cutoffs):
            yield runs[0],max(cutoffs)
        with patch.object(data,"iter_groups",gen):
            self.assertEqual(dict(fit.groups(fake,"fit")),{"A-2013B":224,"A-2013J":70})
            self.assertEqual(dict(fit.groups(fake,"inner")),{"A-2014B":224})
            self.assertEqual(dict(fit.groups(fake,"refit")),
                {"A-2013B":224,"A-2013J":224,"A-2014B":196})
        with self.assertRaises(ValueError):
            list(fit.groups({"split":"final"},"fit"))
        with self.assertRaises(data.HoldoutSealed):
            data.load_split("final")

    def test_contract_and_scores(self):
        with self.assertRaises(ValueError):
            Predictor(dict(personal=True,family="tree",columns=list(BASE)))
        with self.assertRaises(ValueError):
            trained("../personal")
        x=self.snap.matrix(self.state,self.ids)
        model=trained("personal")
        a=model(x)
        np.testing.assert_allclose(model(np.tile(x,(514,1))),np.tile(a,514))
        self.assertTrue(np.isfinite(a).all())

    def test_capture_is_transparent_and_restores_on_error(self):
        before=personal.recommend
        expected=before(self.cat,self.state)
        with self.assertRaises(RuntimeError):
            with final.retain(personal) as records:
                ans=final.run.load_ranker("evals.pacing.personal")(self.cat,self.state)
                self.assertEqual(ans,expected)
                self.assertEqual(records,[tuple(expected)])
                raise RuntimeError()
        self.assertIs(personal.recommend,before)

    def test_pairing_uses_each_original_prediction_once(self):
        groups=[SimpleNamespace(cases=[
            SimpleNamespace(student=i//2,targets={"a"},candidates={"a","b"}) for i in range(6)])]
        bootstrap=final.Bootstrap([0,0,1,1,2,2])
        summary=dict(cases=6,methods={name:{"ndcg@3":bootstrap.summary([float(j)]*6)}
                                     for j,name in enumerate(final.TRACK)})
        with patch.object(data,"load_split",return_value={}), \
             patch.object(data,"iter_groups",return_value=groups), \
             patch.object(final.run,"sha",return_value="fake"):
            pair=final.compare([["b"]]*6,[["a"]]*6,summary)
            self.assertEqual(pair["wins"],6)
            self.assertEqual(pair["personal_minus_cohort"]["mean"],1)
            with self.assertRaises(AssertionError):
                final.compare([["b"]]*6,[["b"]]*6,summary)
