"""Run the lecture-player browser checks against a tiny synthetic lecture pack. Offline, no model calls."""
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from learning import lectures
from learning.server import create_app

CUES = [(1, 3, "A loop repeats a block of code."),
        (100, 110, "The while loop checks its condition first."),
        (2000, 2010, "A for loop counts with a variable."),
        (3600, 3604, "Now the loop variable reaches its last value."),
        (3606, 3610, "The loop stops when the test fails."),
        (3612, 3616, "After the loop the program continues."),
        (3640, 3650, "Recursion calls the function again.")]
PARTS = [("Introduction", 0, 4), ("While", 4, 1800), ("For", 1800, 3620), ("Recursion", 3620, 3660)]


def stamp(s):
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}.000"


def build(folder):
    # Just over an hour at two frames a second with a keyframe every two seconds: small, and seeks land.
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=2",
                    "-t", "3660", "-g", "4", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
                    "-movflags", "+faststart", str(folder / "loops.mp4")], check=True)
    (folder / "loops.vtt").write_text("WEBVTT\n\n" + "\n\n".join(
        f"{stamp(a)} --> {stamp(b)}\n{text}" for a, b, text in CUES) + "\n")
    lesson = dict(id="loops", title="Loops", summary="Repeating work", skill="loops", requires=[],
                  duration=3660, media="loops.mp4", credit="Fixture lecture. CC BY-NC-SA 4.0.",
                  captions={"en": "loops.vtt"},
                  chapters=[dict(title=title, text=title, visual="", start=a, end=b) for title, a, b in PARTS])
    items = {}
    for i, quote in enumerate(CUES[j][2] for j in (0, 1, 2, 6)):
        base = dict(topic=i, quote=quote, origin="ai-draft")
        items[f"loops.{i}.quiz"] = dict(**base, question=f"Question {i}?", answer=1,
                                        choices=["Never", "Each pass", "Once"], explanation="Because.")
        items[f"loops.{i}.explain"] = dict(**base, steps=["See", "Think", "Do"])
    course = dict(id="coding", title="Coding", description="Programs", skills=[],
                  source=dict(name="Local", licence="CC BY-NC-SA 4.0", url="https://example.org"),
                  lessons=[lesson])
    (folder / "pack.json").write_text(json.dumps(dict(version=1, courses=[course], items=items)))


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as storage, tempfile.TemporaryDirectory() as folder:
        build(Path(folder))
        # Word search only: the optional local encoder is slow to load and has its own tests.
        lectures.local_encoder = lambda: None
        env = dict(os.environ, ORBIT_TEST_CODE="246810")
        env["NODE_PATH"] = os.pathsep.join([str(ROOT / ".local/tools/node_modules"), env.get("NODE_PATH", "")])
        app = create_app(storage, teacher_code=env["ORBIT_TEST_CODE"], lectures=lectures.load(Path(folder)))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env["ORBIT_URL"] = f"http://127.0.0.1:{server.server_port}/"
            sys.exit(subprocess.run(["node", "tests/lecture_ui.cjs"], cwd=ROOT, env=env).returncode)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
