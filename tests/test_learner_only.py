"""Run the local experience from its own files with the research tree absent."""
import inspect
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def exercise_demo():
    # This function runs alone in an isolated Python process. A development
    # checkout on PYTHONPATH must not accidentally satisfy a dependency.
    import os
    from pathlib import Path
    import sys

    root = Path.cwd()
    sys.path.insert(0, str(root))
    assert not (root / ".local").exists()
    assert not (root / "evals").exists()
    assert not any(k.endswith("_API_KEY") for k in os.environ)
    forbidden = {"evals", "scripts", "tests", "torch", "numpy", "onnxruntime", "tokenizers"}
    for package in forbidden:
        sys.modules[package] = None

    outbound = []

    def deny_network(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
            outbound.append(event)
            raise AssertionError(event)

    sys.addaudithook(deny_network)
    from learning.server import create_app
    from learning.materials import BANK, RECHECKS

    assert Path(sys.modules["learning.server"].__file__).resolve().is_relative_to(root)
    client = create_app().test_client()

    def post(path, **params):
        response = client.post("/api/" + path, json=params)
        assert response.status_code == 200, (path, response.status_code)
        return response.get_json()

    with client.get("/") as page:
        assert page.status_code == 200
    with client.get("/media/phases.mp4", headers={"Range": "bytes=0-31"}) as film:
        assert film.status_code == 206 and len(film.data) == 32
    with client.get("/media/phases.vtt") as captions:
        assert captions.data.startswith(b"WEBVTT")
    state = client.get("/api/state").get_json()
    assert len(state["courses"]) == 6 and state["picks"]
    by_id = {course["id"]: course for course in state["courses"]}
    assert all(by_id[cid]["reason"] and not by_id[cid]["enrolled"] for cid in state["picks"])
    assert post("find", q="Why do photos blur?", preview=True) == {"available": False, "hits": []}
    post("view", lesson="phases", position=13, ranges=[[0, 13]])
    where = dict(lesson="phases", topic=0, at=13)
    first = post("study", kind="quiz", **where)
    assert not first["canCreate"] and not first["live"] and "answer" not in first
    wrong = (BANK["phases.0.quiz"]["answer"] + 1) % 3
    feedback = post("check", id=first["id"], choice=wrong)
    assert feedback["counts"] and not feedback["correct"] and feedback["choiceFeedback"]
    assert feedback["evidence"] == {"lesson": "phases", "start": 0, "end": 10}
    clip = post("study", kind="explain", **where)
    assert len(clip["steps"]) == 3 and not clip["live"]
    if os.environ["CHECK_VIDEO"] == "1":
        assert clip["video"].startswith("/clips/")
        with client.get(clip["video"], headers={"Range": "bytes=0-31"}) as replay:
            assert replay.status_code == 206 and b"ftyp" in replay.data
    else:
        assert clip["video"] is None
    again = post("study", kind="quiz", **where)
    assert again["followUp"] and again["question"] != first["question"]
    result = post("check", id=again["id"], choice=RECHECKS["phases.0.quiz"]["answer"])
    assert result["counts"] and result["correct"]
    assert not outbound


class LearnerOnlyTests(unittest.TestCase):
    def check_runtime(self, video):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for pattern in ("web/**/*", "learning/*.py", "content/*.json", "content/display.ttf",
                            "media/*.mp4", "media/*.vtt"):
                for path in ROOT.glob(pattern):
                    if not path.is_file():
                        continue
                    target = dest / path.relative_to(ROOT)
                    target.parent.mkdir(exist_ok=True, parents=True)
                    shutil.copyfile(path, target)
            env = {"HOME": tmp, "TMPDIR": tmp, "CHECK_VIDEO": str(int(video)),
                   "PATH": os.environ.get("PATH", "") if video else tmp}
            if "SYSTEMROOT" in os.environ:
                env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-"], cwd=dest, env=env,
                input=inspect.getsource(exercise_demo) + "\nexercise_demo()\n",
                capture_output=True, text=True, timeout=40,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_fallback_without_encoder(self):
        self.check_runtime(False)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required for video")
    def test_replay_without_evaluation_or_model_packages(self):
        self.check_runtime(True)
