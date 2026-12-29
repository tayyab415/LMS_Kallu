"""Pictures and a recording of the class archive against the real speech and chat service.

    SARVAM_API_KEY=... python -m evals.archive.evidence

One server runs on this machine with the service connected and the on-device encoder loaded.
Chrome works through a fixed script: a trainer uploads the sample handout, a class recording with
no captions, a Hindi circular, notes and slides, and has the recording transcribed. A trainee then
searches, opens a page and a minute, and asks the tutor. Screenshots, the recording and the words
of every answer go to reports/evidence/archive/. This costs about 2 rupees.
"""
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from werkzeug.serving import make_server

from evals.archive.run import encoder
from evals.ask.run import NoSearch
from learning import speech
from learning.server import create_app

ROOT = Path(__file__).resolve().parents[2]

if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    speaker = speech.Sarvam(speech.credential(), questions=20, clips=0, characters=0, timeout=40)
    scribe = speech.Sarvam(speech.credential(), questions=0, clips=20, characters=0, timeout=60)
    with tempfile.TemporaryDirectory() as d:
        app = create_app(Path(d) / "orbit", finder=NoSearch(), teacher_code="246810", speaker=speaker, scribe=scribe,
                         shelf=dict(minutes=5, price=speech.Sarvam.HEAR_PRICE, meaning=encoder()))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = dict(os.environ)
            env.pop("SARVAM_API_KEY", None)  # the browser script has no use for it
            env["NODE_PATH"] = os.pathsep.join([str(ROOT / ".local/tools/node_modules"), env.get("NODE_PATH", "")])
            env.update(ORBIT_URL=f"http://127.0.0.1:{server.server_port}/", ORBIT_VIDEO=d, ORBIT_TEST_CODE="246810",
                       ORBIT_FIXTURES=str(ROOT / "tests/fixtures/archive"))
            code = subprocess.run(["node", "evals/archive/evidence.cjs"], cwd=ROOT, env=env).returncode
            print("left", dict(chat=speaker.left(), speech=scribe.left()))
            sys.exit(code)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
