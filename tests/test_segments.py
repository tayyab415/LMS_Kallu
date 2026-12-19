"""Retrieval contracts on made-up recordings. All tests run without the lecture cache."""
import unittest
import numpy as np
from learning import segments, retrieval
from evals.lecture.vision import select


def cue(a,b,t):
    return {"start":a,"end":b,"text":t}


class TimelineTest(unittest.TestCase):
    def test_whole_cues_rolling_captions_and_quiet_gaps(self):
        cues=[cue(1,4,"one"),cue(3,8,"two"),cue(18,30,"three"),cue(96,99,"last")]
        result=segments.windows("course",100,list(reversed(cues)))
        self.assertTrue(result)
        self.assertEqual(len({s.text for s in result}),len(result))
        self.assertFalse(any(41<s.at<76 for s in result))
        for c in cues:
            spans=[s for s in result if c["text"] in s.text]
            self.assertTrue(spans)
            self.assertTrue(all(s.start<=c["start"] and s.end>=c["end"] for s in spans))
        self.assertEqual(result[0].text,"one two")
        self.assertEqual(segments.windows("c",20,[]),[])

    def test_tiny_film_and_cue_longer_than_window(self):
        result=segments.windows("c",3,[cue(0,3,"a")])
        self.assertEqual(result,[segments.Segment("c",0,1.5,3,"a")])
        result=segments.windows("c",120,[cue(8,110,"b")])
        self.assertEqual(result,[segments.Segment("c",8,59,110,"b")])

    def test_malformed_input_does_not_get_retimed(self):
        for c in [cue(2,1,"x"),cue(True,3,"x"),cue(0,float("nan"),"x"),cue(-1,2,"x"),
                  cue(1,2," "),cue(1,2,3),{},cue(3,5,"x")]:
            with self.subTest(c=c),self.assertRaises(ValueError):
                segments.windows("a",4,[c])

    def test_eligibility_is_inclusive_of_the_whole_passage_end(self):
        rows=[segments.Segment("a",0,1,2,"a"),segments.Segment("b",0,1,2,"b")]
        self.assertEqual(segments.scope(rows,"a",1.999),[])
        self.assertEqual(segments.scope(rows,"a",2),[0])
        self.assertEqual(segments.scope(rows,"b",3),[1])
        for pair in [(None,2),("a",True),("a",float("inf")),("a",-1)]:
            with self.assertRaises(ValueError):
                segments.scope(rows,*pair)

    def test_diversity_is_in_seconds_and_per_recording(self):
        passages=[segments.Segment(lid,at-1,at,at+1,"t") for lid,at in
                  [("a",1),("a",30.99),("b",1),("a",31)]]
        self.assertEqual(segments.distinct(passages,[0,1,2,3]),[0,2,3])
        self.assertEqual(segments.distinct(passages,[0,1,2,3],1),[0])

    def test_previews_never_cross_a_window_edge(self):
        s=segments.Segment("c",10,13,25,"x")
        self.assertEqual(select(s,[(5,14),(11,16),(13,26)]),(11,16))
        self.assertIsNone(select(s,[(8,15),(25,35)]))

    def setUp(self):
        self.items=[segments.Segment("one",0,t,t+5,"t") for t in [4,16,28]]
        self.items.append(segments.Segment("two",0,8,10,"r"))
        self.table=np.array([[1,0],[0,1],[1,1],[1,-1]],np.float32)

    def test_future_edits_do_not_move_visible_scores_or_context(self):
        def passage(table):
            view=retrieval.Collection(self.items,{"text":table,"frame":table}).select("one",21)
            scores={k:view.cosine(k,[1,1]) for k in ("text","frame")}
            raw=view.blend(scores,{"text":.75,"frame":.25},expand=True)
            return view.rank(raw[0],expand=True)
        before=passage(self.table)
        self.table[2:]=[20,1]
        self.assertEqual(before,passage(self.table))
        self.assertEqual(before[0].end,21)

    def test_hand_computed_context_cannot_cross_lessons(self):
        view=retrieval.Collection(self.items,{"text":self.table}).select()
        src=np.array([1.,0.,.6,-.5])
        scores=view.blend({"text":src},{"text":1},expand=True)
        np.testing.assert_allclose(scores,[.5,.4,.3,-.5])
        self.assertEqual(view.rank(scores,minimum=.51),[])
        self.assertEqual(view.rank(scores,minimum=.5)[0].passage.at,4)

    def test_zero_vector_is_for_absent_previews_only(self):
        frames=self.table.copy()
        frames[0]=0
        with self.assertRaises(ValueError):
            retrieval.Collection(self.items,{"text":frames})
        view=retrieval.Collection(self.items,{"text":self.table,"frame":frames}).select()
        x=view.cosine("text",[0.,1.])
        frame=view.cosine("frame",[1.,0.])
        result=view.blend({"text":x,"frame":frame},{"text":.75,"frame":.25})
        self.assertAlmostEqual(float(retrieval.standardise(x)[0,0]),float(result[0,0]),places=6)
        self.assertEqual(float(frame[0,0]),0.)

    def test_unsafe_vectors_and_truncated_rows_are_rejected(self):
        for bad in (self.table[:3],self.table*np.nan):
            with self.assertRaises(ValueError):
                retrieval.Collection(self.items,{"text":bad})
        view=retrieval.Collection(self.items,{"text":self.table}).select()
        for value in ([0,0],[float("nan"),1],[1,1,1]):
            with self.assertRaises(ValueError):
                view.cosine("text",value)
        with self.assertRaises(ValueError):
            view.rank([.3,.3,.4,np.nan])
        with self.assertRaises(ValueError):
            view.blend({"t":np.array([.4])},{"t":.7})

    def test_exact_cosine_and_stable_tie_break(self):
        data=retrieval.Collection(self.items,{"text":self.table})
        view=data.select()
        rows=view.cosine("text",[1.,0.])
        np.testing.assert_allclose(rows[0],[1,0,2**-.5,2**-.5],rtol=1e-6)
        self.assertEqual(view.rank(rows[0])[1].passage.lesson,"two")
        no=data.select("one",0)
        self.assertEqual(no.rank([]),[])
        self.assertEqual(no.cosine("text",[1,0]).shape,(1,0))


if __name__=="__main__":
    unittest.main()
