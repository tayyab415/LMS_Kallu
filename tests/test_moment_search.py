"""No real queries, weights, sealed labels or paid providers are needed."""
import json
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import numpy as np

from learning import find
from evals.find import run


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.labels = run.LABELS
        n = len(self.labels)
        self.x = np.random.default_rng(3).normal(size=(n,768)).astype(np.float32)
        self.y = np.random.default_rng(6).normal(size=(n,768)).astype(np.float32)
        self.spec = dict(dimensions=256, weights={"notes":.75,"pooled":.25})

    def test_fused_is_weighted_cosine_not_normalized_twice(self):
        a = find.fuse(dict(notes=self.x,pooled=self.y), **self.spec)
        self.assertEqual(set(a),{"query"})
        q = self.x[:5]
        actual = find.score(a,{"query": q})
        ref = np.stack([[sum(w * float(np.dot(find.normalise(v[j],256),find.normalise(row,256)))
                            for w,v in ((.75,self.x),(.25,self.y)))
                         for j in range(len(self.labels))] for row in q])
        np.testing.assert_allclose(actual,ref,atol=1e-4)
        np.testing.assert_allclose(actual[0],find.score(a,{"query":q[0]}),atol=1e-7)

    def test_serialization_checks_revision_catalog_order_width_and_data(self):
        a = find.fuse(dict(notes=self.x,pooled=self.y), **self.spec)
        raw = find.CATALOGUE.read_bytes()
        data = find.pack(self.labels,a,self.spec,.2,"abc",raw)
        np.testing.assert_array_equal(find.unpack(data,"abc",raw)["query"],a["query"])
        for bad in (dict(revision="wrong"),dict(minimum=float("nan")),dict(keys=data["keys"][::-1]),
                    dict(vectors={"empty":"abc"}),dict(vectors={"query":"xxxx"})):
            with self.assertRaises(ValueError):
                find.unpack(data | bad,"abc",raw)
        with self.assertRaises(ValueError):
            find.unpack(data,"abc",raw+b" ")

    def test_bad_vectors_and_unavailable_index(self):
        with tempfile.TemporaryDirectory() as d:
            finder = find.Finder(Path(d)/"missing")
            self.assertIsNone(finder.search("hello"))
        for v in (np.zeros(5), np.full(10,np.nan)):
            with self.assertRaises(ValueError):
                find.normalise(v,len(v))
        with self.assertRaises(ValueError):
            find.fuse({"notes":self.x},{"notes":.999},256)

    def test_bounded_hits_filter_and_query_is_not_stored(self):
        a = find.Finder(index=find.CATALOGUE)
        a.encoder = mock.Mock()
        a.encoder.query.return_value = self.x[2]
        a.matrices = {"query": find.normalise(self.x,256)}
        a.data = {"keys":self.labels, "minimum":.8}
        self.assertEqual(a.search("  अलग  "),[{"lesson":self.labels[2].split(".")[0],"topic":2}])
        a.encoder.query.assert_called_once_with("अलग")
        self.assertFalse(any(isinstance(v,str) and "अलग" in v for v in vars(a).values()))
        a.data["minimum"] = -.8
        self.assertEqual(len(a.search("two words")),3)
        a.encoder.query.return_value = self.y[2]
        a.data["minimum"] = .8
        self.assertEqual(a.search("another question"),[])
        for s in ("x", "w"*181, None, 37):
            self.assertEqual(a.search(s),[])
        a.encoder.query.side_effect = ValueError("private search string")
        with self.assertLogs("learning.find") as captured:
            self.assertIsNone(a.search("private search string"))
        self.assertNotIn("private search string","".join(captured.output))

    def test_unknown_and_allowed_alternatives(self):
        rows = [{"targets":[self.labels[4],self.labels[1]],"kind":"visual"},
                {"targets":[],"kind":"unknown"}]
        a = np.zeros((2,len(self.labels)))
        a[0,1] = .9
        a[0,4] = .2
        a[1,1] = .5
        result = run.hits(a,rows)
        self.assertEqual(result[0]["strict"],0)
        self.assertEqual(result[0]["hit1"],1)
        self.assertEqual(result[0]["mrr5"],1)
        self.assertGreater(run.fit_threshold(result),.5)
        self.assertLessEqual(run.fit_threshold(result),.9)
        for r in result:
            r["kept3"] = r["hit3"]
        totals = run.summarise(result,.7)
        self.assertEqual(totals["known"]["shown_right"],1)
        self.assertEqual(totals["unknown"]["declined"],1)
        self.assertEqual(run.hits(np.zeros_like(a),rows,lexical=True)[0]["top5"],[])

    def test_score_gate_prefers_text_if_video_does_not_help_visuals(self):
        spec={"a":self.spec, "b":{"weights":{"notes":1},"dimensions":768}}
        scores={k:{"known":{"hit1":v,"hit3":22,"mrr5":.88},"visual":{"hit1":11}}
                for k,v in [("a",20),("b",19)]}
        self.assertEqual(run.choose(scores,spec),"b")
        scores["a"]["visual"]["hit1"]+=1
        self.assertEqual(run.choose(scores,spec),"a")

    def test_no_silent_method_switch_or_test_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            with mock.patch.object(run,"LOCK",p/"freeze.json"),mock.patch.object(run,"RESULTS",p):
                with self.assertRaises(ValueError):
                    run.compare("test")
                (p/"freeze.json").write_text("{}")
                (p/"test.json").write_text("{}")
                with self.assertRaises(ValueError):
                    run.compare("test")
                with self.assertRaises(ValueError):
                    run.compare("dev")
