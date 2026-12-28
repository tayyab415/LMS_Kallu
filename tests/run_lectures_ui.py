"""Browser checks for the real lectures. Needs a connection: the lectures play from YouTube.

Run: python3 tests/run_lectures_ui.py
Screenshots and a short report go to .local/lectures-ui, which Git ignores.
"""
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from werkzeug.serving import make_server

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from learning.server import create_app


class NoSearch:
    """These checks never search, so the on-device search weights stay unloaded."""
    def within(self, *args, **options): return None
    def search(self, *args, **options): return None


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as d:
        server=make_server("127.0.0.1",0,create_app(d,finder=NoSearch()),threaded=True)
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        try:
            env=dict(os.environ)
            env["NODE_PATH"]=os.pathsep.join([str(ROOT/".local/tools/node_modules"),env.get("NODE_PATH","")])
            env["ORBIT_URL"]=f"http://127.0.0.1:{server.server_port}/"
            sys.exit(subprocess.run(["node","tests/lectures_ui.cjs",*sys.argv[1:]],cwd=ROOT,env=env).returncode)
        finally:
            server.shutdown()
            t.join(timeout=5)
            server.server_close()
