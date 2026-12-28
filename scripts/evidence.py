"""Screenshots and a screen recording of the learner and teacher sides, for a pull request.

Run: python scripts/evidence.py [shots|video] [real]     (writes reports/evidence/)
Starts a throwaway server with ten simulated classmates and the staff code 246810.

YouTube does not play a lecture to a browser driven by a script, so the two lecture-playing
steps are skipped unless `real` is given. The committed 03 and 04 screenshots and the
walkthrough video were recorded by hand in a normal browser against the same server setup.
"""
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
from learning.server import create_app

if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as folder:
        app = create_app(folder, teacher_code="246810", classmates=10)
        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = dict(os.environ, ORBIT_TEST_CODE="246810", ORBIT_URL=f"http://127.0.0.1:{server.server_port}/")
            env["NODE_PATH"] = os.pathsep.join([str(ROOT / ".local/tools/node_modules"), env.get("NODE_PATH", "")])
            sys.exit(subprocess.run(["node", "scripts/evidence.cjs", *sys.argv[1:]], cwd=ROOT, env=env).returncode)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
