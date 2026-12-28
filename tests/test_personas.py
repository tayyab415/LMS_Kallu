"""Two seeded students share one browser: separate rows, one cookie, no leaked row keys."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from learning import learner
from learning.server import COOKIE, create_app


class Personas(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app=create_app(Path(tmp.name),finder=None)
        self.db=self.app.extensions["records"]
        self.c=self.app.test_client()

    def post(self,route,status=200,**payload):
        response=self.c.post("/api/"+route,json=payload)
        self.assertEqual(response.status_code,status,(route,response.json))
        return response.json

    def token(self):
        return self.c.get_cookie(COOKIE).value

    def test_seeds(self):
        asha,ravi,blank=learner.new_record(),learner.new_record("ravi"),learner.new_record(False)
        self.assertEqual(asha,learner.new_record("asha"))
        self.assertEqual(("Asha","asha","en",True,"phases"),
                         tuple(asha[k] for k in ("name","persona","lang","sample","resume")))
        self.assertEqual(13,asha["progress"]["phases"]["seconds"])
        self.assertEqual(("Ravi","ravi","hi",True,"clouds"),
                         tuple(ravi[k] for k in ("name","persona","lang","sample","resume")))
        self.assertEqual(("","","en",False),tuple(blank[k] for k in ("name","persona","lang","sample")))
        self.assertEqual(["weather","data","maps"],ravi["enrolled"])
        self.assertEqual(["weather","data"],ravi["interests"])
        for lid in ("winds","baseline","rates","scale"):
            self.assertTrue(learner.watched(ravi,lid),lid)
        self.assertEqual((12,9),(ravi["progress"]["clouds"]["seconds"],ravi["progress"]["contours"]["seconds"]))
        self.assertEqual([("winds",True),("baseline",True),("rates",True),("scale",False)],
                         [(a["lesson"],a["correct"]) for a in ravi["attempts"] if a["kind"]=="practice"])
        # Ravi also passed one entry question unaided, two days ago, on a lesson he has not opened.
        entry=ravi["attempts"][-1]
        self.assertEqual(("trend","diagnostic",True,learner.LESSONS["trend"]["diagnostic"]["answer"]),
                         tuple(entry[k] for k in ("lesson","kind","correct","choice")))
        self.assertNotIn("trend",ravi["progress"])
        # Every seeded answer names a real option: the key when right, another option when wrong.
        for a in asha["attempts"]+ravi["attempts"]:
            self.assertEqual(a["correct"],a["choiceText"]==a["correctText"],a)
        self.assertFalse(any("when" in a for a in asha["attempts"]))
        passed=lambda d:sum(a["correct"] for a in d["attempts"] if a["kind"]=="practice")
        self.assertEqual(3,passed(asha))
        self.assertEqual(3,passed(ravi))
        a,r=learner.dashboard(asha),learner.dashboard(ravi)
        self.assertEqual(["prism"],[x["lesson"] for x in a["review"]["open"]])
        self.assertEqual(["scale"],[x["lesson"] for x in r["review"]["open"]])
        self.assertEqual(["winds"],[x["lesson"] for x in r["review"]["due"]])
        self.assertFalse(a["review"]["due"])
        self.assertNotEqual(a["picks"],r["picks"])
        for view in (a,r):
            reasons={c["id"]:c["reason"] for c in view["courses"]}
            self.assertTrue(all(reasons[cid] for cid in view["picks"]))
        with self.assertRaises(learner.InputError):
            learner.new_record("nobody")

    def test_switching_keeps_one_row_per_student(self):
        self.post("persona",400,id="ravi")  # no session yet
        first=self.c.get("/api/state").json
        base=self.token()
        self.assertEqual(("Asha","asha","en"),(first["name"],first["persona"],first["lang"]))
        # A student with a saved row also carries a mark of everything saved for them.
        self.assertRegex(first["personas"][0].pop("version"),r"^[0-9a-f]{16}$")
        # The list also says which of the two this page is.
        self.assertEqual([{"id":"asha","name":"Asha","lang":"en","sample":True,"here":True},
                          {"id":"ravi","name":"Ravi","lang":"hi","sample":True,"here":False}],first["personas"])
        for bad in ({},{"id":"nobody"},{"id":1},{"id":["ravi"]}):
            self.post("persona",400,**bad)
        self.assertEqual(base,self.token())
        ravi=self.post("persona",id="ravi")
        self.assertEqual(base+"~ravi",self.token())
        self.assertEqual(("Ravi","ravi","hi"),(ravi["name"],ravi["persona"],ravi["lang"]))
        self.assertEqual({"weather","data","maps"},{c["id"] for c in ravi["courses"] if c["enrolled"]})
        self.assertNotIn(base,json.dumps(ravi))
        # Ravi's work stays in Ravi's row and survives a round trip.
        self.post("view",lesson="rain",position=5,ranges=[[0,5]])
        self.post("profile",name="Ravi K",interests=["weather"],signals=True)
        asha=self.post("persona",id="asha")
        self.assertEqual(base,self.token())
        self.assertEqual(first["courses"],asha["courses"])
        self.assertEqual("Ravi K",asha["personas"][1]["name"])
        self.assertNotIn("rain",self.db.get(base)["progress"])
        again=self.post("persona",id="ravi")
        self.assertEqual("Ravi K",again["name"])
        self.assertEqual(5,self.db.get(base+"~ravi")["progress"]["rain"]["seconds"])
        self.assertEqual(again,self.post("persona",id="ravi"))
        with sqlite3.connect(self.db.database) as db:
            self.assertEqual(2,db.execute("SELECT COUNT(*) FROM learners").fetchone()[0])

    def test_reset_clears_only_the_current_row(self):
        self.c.get("/api/state")
        base=self.token()
        self.post("persona",id="ravi")
        self.post("language",lang="hi")
        fresh=self.post("reset",confirm=True)
        self.assertEqual(("","",False,"hi"),tuple(fresh[k] for k in ("name","persona","sample","lang")))
        self.assertEqual([],self.db.get(base+"~ravi")["attempts"])
        self.assertEqual("Ravi",fresh["personas"][1]["name"])
        asha=self.post("persona",id="asha")
        self.assertEqual("asha",asha["persona"])
        self.assertEqual(4,len(self.db.get(base)["attempts"]))
        # The slot keeps the learner's own fresh record. Switching never reseeds over it.
        self.assertEqual("",self.post("persona",id="ravi")["persona"])

    def test_rows_saved_before_personas_default_safely(self):
        old=learner.new_record()
        del old["persona"],old["lang"]
        with sqlite3.connect(self.db.database) as db:
            db.execute("INSERT INTO learners VALUES (?,?)",("old",json.dumps(old)))
        self.c.set_cookie(COOKIE,"old")
        view=self.c.get("/api/state").json
        self.assertEqual(("asha","en"),(view["persona"],view["lang"]))
        self.assertEqual("ravi",self.post("persona",id="ravi")["persona"])
        self.assertEqual("old~ravi",self.token())


if __name__=="__main__":
    unittest.main()
