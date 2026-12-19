"""The playback time is a strict evidence boundary, independent of the playhead high-water mark."""
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np

from learning import lookup
from learning.server import COOKIE, create_app


class ScopedTests(unittest.TestCase):
    def setUp(self):
        self.finder=lookup.Library()
        self.finder.disabled=False
        self.finder.encoder=Mock()
        self.finder.encoder.query.return_value=np.array([1.,0.])
        # Put three stronger matches outside the scope. Filtering a global top-three would fail.
        self.finder.data={"minimum":.65, "keys":["mirror.0","prism.2","phases.2","phases.0","phases.1"]}
        self.finder.matrices={"query":np.array([[1.,0.],[.97,.1],[.9,.2],[.7,.3],[.5,0.]],np.float16)}
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app=create_app(folder.name,finder=self.finder)
        self.client=self.app.test_client()
        self.client.get("/api/state")
        self.app.testing=True
        self.token=self.client.get_cookie(COOKIE).value

    def request(self,**fields):
        return self.client.post("/api/find",json={"q":"  चाँद  ","lesson":"phases","at":10,**fields})


    def test_concurrent_warmup_has_no_search_or_session_data(self):
        from concurrent.futures import ThreadPoolExecutor
        worker=lookup.Library()
        worker.disabled=False
        first=Mock()
        def load():
            worker.encoder=first
            worker.matrices={'query':None}
        with patch.object(worker,"_load",side_effect=load) as called, ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _:worker.warm(), range(12)))
        called.assert_called_once()
        first.query.assert_called_once_with("")

    def test_missing_search_dependencies_leave_browsing_available(self):
        self.finder.encoder=None
        with patch.object(self.finder,"_load",side_effect=ImportError("private message")):
            with self.assertLogs(lookup.__name__,level="WARNING") as logs:
                self.finder.warm()
        self.assertNotIn("private message",str(logs.output))
        self.assertEqual(self.request().json,dict(available=False,hits=[]))
        self.assertEqual(self.client.get("/api/state").status_code,200)

    def test_eligible_rows_selected_before_scoring_and_blended_scores_keep_magnitude(self):
        self.assertEqual([h["lesson"] for h in self.finder.search("चाँद")],["mirror","prism","phases"])
        self.finder.encoder.reset_mock()
        with patch.object(lookup,"score",wraps=lookup.score) as scored:
            response=self.request()
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json,dict(available=True,hits=[dict(lesson="phases",topic=0)]))
        self.assertEqual(len(scored.call_args.args[0]["query"]),1)
        self.finder.encoder.query.assert_called_once_with("चाँद")
        self.assertEqual(self.finder.within("चाँद","phases",[1]),[])

    def test_first_cutoff_and_rewinding_after_a_full_view(self):
        self.assertEqual(self.request(at=9.999).json["hits"],[])
        self.finder.encoder.query.assert_not_called()
        response=self.client.post("/api/view",json=dict(lesson="phases",position=30,ranges=[[0,30]]))
        self.assertEqual(response.status_code,200)
        self.assertEqual([r["topic"] for r in self.request(at=30).json["hits"]],[2,0])
        self.assertEqual([r["topic"] for r in self.request(at=29.999).json["hits"]],[0])
        self.assertEqual(self.request(at=3).json["hits"],[])

    def test_submillisecond_rounding_cannot_unlock_the_next_section(self):
        # A high-water mark just short of the boundary must stay short, even when
        # a second tab submits the rounded-up timestamp for the pausing tab.
        for position in (19.985,19.9999):
            with self.subTest(position=position):
                saved=self.client.post("/api/view",json=dict(lesson="phases",position=position,ranges=[]))
                self.assertEqual(saved.status_code,200)
                with patch.object(self.finder,"within",return_value=[]) as called:
                    result=self.request(at=20)
                    if result.status_code==200:
                        self.assertEqual(called.call_args.args[-1],[0])
                    else:
                        self.assertEqual(result.status_code,400)
                for kind in ("quiz","explain"):
                    result=self.client.post("/api/study",json=dict(lesson="phases",kind=kind,at=20,topic=1))
                    self.assertEqual(result.status_code,400)
        self.client.post("/api/view",json=dict(lesson="phases",position=20,ranges=[]))
        result=self.client.post("/api/study",json=dict(lesson="phases",kind="quiz",at=20,topic=1))
        self.assertEqual(result.status_code,200)

    def test_bad_scope_does_not_fall_back_to_global(self):
        for fields in ({"at":14},{"lesson":"shutter","at":0},{"lesson":"does-not-exist"},
                       {"lesson":None},{"lesson":[]},{"at":True},{"at":-1},{"at":float("nan")},
                       {"at":float("inf")},{"at":"10"},{"q":"  x "},{"q":"abc\0"},{"q":"x"*181}):
            with self.subTest(params=fields):
                self.assertEqual(self.request(**fields).status_code,400)
        for incomplete in (dict(at=10),dict(lesson="phases")):
            self.assertEqual(self.client.post("/api/find",json=dict(q="Moon",**incomplete)).status_code,400)
        self.finder.encoder.query.assert_not_called()

    def test_before_save_and_after_reset(self):
        self.assertEqual(self.request(at=13).status_code,200)
        self.assertEqual(self.request(at=14).status_code,400)
        self.client.post("/api/reset",json={"confirm":True})
        self.assertEqual(self.request().status_code,400)

    def test_phrase_never_enters_the_profile_or_logs(self):
        records=self.app.extensions["records"]
        before=records.get(self.token)
        phrase="my own private study topic"
        self.assertTrue(self.request(q=phrase).json["available"])
        self.finder.encoder.query.side_effect=RuntimeError(phrase)
        with self.assertLogs("learning.lookup") as logs:
            response=self.request(q=phrase)
        self.assertEqual(response.json,dict(available=False,hits=[]))
        self.assertNotIn(phrase,str(logs.output))
        self.assertEqual(before,records.get(self.token))
        self.assertIn("no-store",response.headers["Cache-Control"])

    def test_no_encoder_has_a_graceful_fallback(self):
        self.finder.disabled=True
        self.assertEqual(self.request().json,dict(available=False,hits=[]))
        self.finder.encoder.query.assert_not_called()


if __name__=="__main__":
    unittest.main()
