"""Pictures and a recording of Ask against the real chat and speech service.

    SARVAM_API_KEY=... python -m evals.ask.evidence

One learner server runs on this machine with the service connected, and Chrome works through a
fixed script: a film lesson, a lecture with formulas, a picture of handwritten working, Hindi,
Roman Hindi and a question outside the course. Screenshots, the recording, the clips the learner
heard and the words of every answer go to reports/evidence/ask/. This costs a few rupees.
"""
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from werkzeug.serving import make_server

from learning import speech
from learning.server import create_app

ROOT = Path(__file__).resolve().parents[2]


class NoSearch:
    def within(self, *args, **options): return None
    def search(self, *args, **options): return None


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    speaker = speech.Sarvam(speech.credential(), questions=40, clips=10, characters=12000, timeout=40)
    with tempfile.TemporaryDirectory() as d:
        server = make_server("127.0.0.1", 0, create_app(Path(d) / "orbit", finder=NoSearch(), speaker=speaker), threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = dict(os.environ)
            env.pop("SARVAM_API_KEY", None)  # the browser script has no use for it
            env["NODE_PATH"] = os.pathsep.join([str(ROOT / ".local/tools/node_modules"), env.get("NODE_PATH", "")])
            env["ORBIT_URL"] = f"http://127.0.0.1:{server.server_port}/"
            env["ORBIT_VIDEO"] = d
            code = subprocess.run(["node", "evals/ask/evidence.cjs"], cwd=ROOT, env=env).returncode
            print("left", speaker.left())
            sys.exit(code)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
