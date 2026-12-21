"""An explanation can be read as cards beside the lesson: steps, a still, and an optional clip."""
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

from learning import clips, learner, materials, server
from learning.server import create_app

L=learner.LESSONS["phases"]


class ExplainCards(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.c=create_app(self.home,finder=None).test_client()
        self.c.get("/api/state")
        self.post("view",lesson="phases",position=L["duration"],ranges=[])
        self.where=dict(lesson="phases",kind="explain",topic=1,at=L["duration"])

    def post(self,route,status=200,**payload):
        response=self.c.post("/api/"+route,json=payload)
        self.assertEqual(response.status_code,status,(route,response.json))
        return response.json

    def test_video_flag_and_card_fields(self):
        ch,item=L["chapters"][1],materials.BANK["phases.1.explain"]
        with patch.object(clips,"clip",return_value="ab"*32) as render, \
             patch.object(server,"still",return_value="/clips/"+"cd"*32+".jpg") as frame:
            for bad in (0,1,"false",None):
                self.post("study",400,**self.where,video=bad)
            render.assert_not_called()
            cards=self.post("study",**self.where,video=False)
            render.assert_not_called()
            default=self.post("study",**self.where)
            self.assertEqual(default,self.post("study",**self.where,video=True))
            self.assertEqual(2,render.call_count)
            self.assertEqual((L,1),frame.call_args.args[:2])
        self.assertIsNone(cards["video"])
        self.assertEqual("/clips/"+"ab"*32+".mp4",default["video"])
        self.assertEqual({**cards,"video":default["video"]},default)
        self.assertEqual(dict(title=ch["title"],start=ch["start"],end=ch["end"],visual=ch["visual"],
                              steps=item["steps"],quote=item["quote"],image="/clips/"+"cd"*32+".jpg"),
                         {k:cards[k] for k in ("title","start","end","visual","steps","quote","image")})

    def test_no_encoder_means_no_image_and_no_error(self):
        with patch.object(server.subprocess,"run",side_effect=FileNotFoundError):
            reply=self.post("study",**self.where)
        self.assertEqual((None,None,3),(reply["image"],reply["video"],len(reply["steps"])))

    @unittest.skipUnless(shutil.which("ffmpeg"),"Needs FFmpeg")
    def test_still_is_cached_and_served_by_hash_only(self):
        with patch.object(server.subprocess,"run",wraps=server.subprocess.run) as run:
            first=self.post("study",**self.where,video=False)
            self.assertEqual(first,self.post("study",**self.where,video=False))
            self.assertEqual(1,run.call_count)
        at=str(L["chapters"][1]["start"]+.72*(L["chapters"][1]["end"]-L["chapters"][1]["start"]))
        command=run.call_args.args[0]
        self.assertEqual(at,command[command.index("-ss")+1])
        self.assertRegex(first["image"],r"^/clips/[a-f0-9]{64}\.jpg$")
        with self.c.get(first["image"]) as reply:
            self.assertEqual((200,"image/jpeg","private, no-store"),
                             (reply.status_code,reply.mimetype,reply.headers["Cache-Control"]))
            self.assertTrue(reply.data.startswith(b"\xff\xd8"))
        (self.home/"clips"/"notes.jpg").write_bytes(b"x")
        name=re.search(r"[a-f0-9]{64}",first["image"]).group()
        for path in ("notes.jpg",name+".png",name.upper()+".jpg",name[:-1]+".jpg","0"*64+".jpg"):
            with self.c.get("/clips/"+path) as reply:
                self.assertEqual(404,reply.status_code,path)

    def test_a_section_without_an_item_is_a_plain_400(self):
        quiz=dict(self.where,kind="quiz")
        for bank,key,payload in ((materials.BANK,"phases.1.explain",self.where),
                                 (materials.BANK,"phases.1.quiz",quiz)):
            with patch.dict(bank):
                del bank[key]
                self.assertEqual("There's no practice for this part yet.",
                                 self.post("study",400,**payload)["error"])
        task=self.post("study",**quiz)
        self.post("check",id=task["id"],choice=(materials.BANK["phases.1.quiz"]["answer"]+1)%3)
        with patch.dict(materials.RECHECKS):
            del materials.RECHECKS["phases.1.quiz"]
            # No follow-up to serve: the same question comes back without credit, and the review can be closed.
            again=self.post("study",**quiz)
            self.assertEqual((task["question"],False,False,True),
                             tuple(again[k] for k in ("question","counts","followUp","single")))
        self.assertTrue(self.post("study",**quiz)["followUp"])


if __name__=="__main__":
    unittest.main()
