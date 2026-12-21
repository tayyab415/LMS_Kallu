"""Exercise the learner path for on-demand guided replays, independent of the evaluation code."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from learning import learner, materials, tutor, clips
from learning.server import COOKIE, create_app


class ExplanationFlow(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.model=Mock(side_effect=AssertionError("Unexpected model use"))
        self.app=create_app(Path(work.name),engine=self.model)
        self.app.testing=True
        self.client=self.app.test_client()
        self.client.get("/api/state")
        self.token=self.client.get_cookie(COOKIE).value
        self.request("reset", confirm=True)

    def request(self, path, status=200, **body):
        reply=self.client.post("/api/"+path,json=body)
        self.assertEqual(status,reply.status_code,(path,reply.json))
        return reply.json

    def profile(self):
        return self.app.extensions["records"].get(self.token)

    def test_all_54_source_replays_stop_at_the_pause(self):
        films=[c for c in learner.CATALOG if not learner.external(c["lessons"][0])]
        keys={k for k in materials.BANK if k.endswith(".explain")
              and not learner.external(learner.LESSONS[k.split(".")[0]])}
        self.assertEqual(len(keys),54)
        with patch.object(clips,"clip",return_value="abc") as encode:
            for course in films:
                self.request("path",course=course["id"])
                for lesson in course["lessons"]:
                    lid=lesson["id"]
                    self.request("view",lesson=lid,position=lesson["duration"],ranges=[])
                    for i,ch in enumerate(lesson["chapters"]):
                        key=f"{lid}.{i}.explain"
                        expected=materials.BANK[key]
                        with self.subTest(key=key):
                            payload=dict(lesson=lid,kind="explain",topic=i)
                            encode.reset_mock()
                            self.request("study",400,**payload,at=ch["end"]-1)
                            encode.assert_not_called()
                            response=self.request("study",**payload,at=ch["end"])
                            self.assertNotIn("example",response)
                            self.assertFalse(response["live"])
                            self.assertEqual(response["steps"],expected["steps"])
                            self.assertEqual(response["quote"],expected["quote"])
                            self.assertTrue(tutor.valid(dict(supported=True,quote=response["quote"],
                                                 steps=response["steps"]),"explain",ch))
                            self.assertEqual(response["start"],ch["start"])
                            self.assertEqual(response["video"],"/clips/abc.mp4")
                            encode.assert_called_once()
                            self.assertEqual(encode.call_args.args[:3],(lesson,i,expected["steps"]))
                            self.assertFalse({"answer","choices","question","counts","score"} & response.keys())
        self.model.assert_not_called()
        self.assertEqual([],self.profile()["attempts"])
        self.assertEqual({},self.profile()["pending"])
        self.assertEqual(0,sum(x["seconds"] for x in self.profile()["progress"].values()))

    def test_rejects_flags_and_unreached_chapters_before_logging_or_encoding(self):
        args=dict(lesson="phases",at=30,kind="explain",topic=0)
        with patch.object(clips,"clip") as process:
            self.request("study",400,**args)
            self.request("path",course="sky")
            self.request("study",400,**args)
            self.request("view",lesson="phases",position=30,ranges=[])
            for bad in ({"fresh":1},{"example":True},{"example":1},{"example":"false"},{"example":None},
                        {"kind":"bad"},{"topic":False},{"topic":-1},{"topic":3}):
                self.request("study",400,**(args|bad))
            process.assert_not_called()
            self.assertEqual([],self.profile()["activity"])
        self.model.assert_not_called()

    @unittest.skipUnless(shutil.which("ffmpeg"),"Needs FFmpeg")
    def test_each_decoded_frame_comes_from_the_selected_interval(self):
        # Adjacent sections are red and blue. Only the middle green section is eligible.
        # Decoding the whole output catches a leaked first or last frame on a non-keyframe cut.
        lesson={"id":"signal","chapters":[dict(start=2,end=10)]}
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"media").mkdir()
            (root/"content").mkdir()
            shutil.copy(learner.ROOT/"content/display.ttf",root/"content")
            command=["ffmpeg","-nostdin","-v","error"]
            source=";".join(f"color=c={c}:s=160x90:r=24:d={seconds}[v{n}]"
                            for n,(c,seconds) in enumerate([("red",2),("lime",8),("blue",2)]))
            source+=";[v0][v1][v2]concat=n=3:v=1:a=0"
            subprocess.run(command+["-f","lavfi","-i",source,"-c:v","libx264","-g","300",
                                    "-sc_threshold","0",str(root/"media/signal.mp4")],check=True)
            with patch.object(clips,"ROOT",root):
                key=clips.clip(lesson,0,["First","Second","Third"],root/"clips")
            pixels=subprocess.check_output(command+["-i",str(root/"clips"/(key+".mp4")),
                "-vf","crop=16:16:320:320,scale=1:1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
            self.assertEqual(len(pixels),432*3)
            for frame,(r,g,b) in enumerate(zip(pixels[::3],pixels[1::3],pixels[2::3])):
                self.assertTrue(g>230 and max(r,b)<20,(frame,r,g,b))

    def test_missing_renderer_still_gives_readable_steps_and_never_replaces_quiz(self):
        self.request("path",course="sky")
        self.request("view",lesson="phases",position=22,ranges=[])
        common=dict(lesson="phases",topic=0,at=20)
        task=self.request("study",kind="quiz",**common)
        with patch.object(clips,"clip",side_effect=FileNotFoundError):
            alt=self.request("study",kind="explain",**common)
        self.assertIsNone(alt["video"])
        self.assertEqual(alt["steps"],materials.BANK["phases.0.explain"]["steps"])
        self.assertEqual(list(self.profile()["pending"]),[task["id"]])
        result=self.request("check",id=task["id"],choice=materials.BANK["phases.0.quiz"]["answer"])
        self.assertTrue(result["counts"] and result["correct"])


if __name__=="__main__":
    unittest.main()
