"""Exercise the staff UI against a temporary, local Orbit database."""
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
from tests.provider_fake import browser_stand_in


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as folder:
        # A local stand-in for Zoom. It stays switched off until a scenario connects it.
        provider = browser_stand_in()
        env = dict(os.environ, ORBIT_TEST_CODE="246810", ORBIT_FAKE_PROVIDER=provider.url)
        env["NODE_PATH"] = os.pathsep.join([str(ROOT / ".local/tools/node_modules"), env.get("NODE_PATH", "")])
        app = create_app(folder, teacher_code=env["ORBIT_TEST_CODE"])
        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env["ORBIT_URL"] = f"http://127.0.0.1:{server.server_port}/"
            sys.exit(subprocess.run(["node", "tests/teacher_ui.cjs"], cwd=ROOT, env=env).returncode)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
            provider.close()
