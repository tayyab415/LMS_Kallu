"""Run the offline browser contract in a fresh learner database. No live model calls."""
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

from werkzeug.serving import make_server

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from learning.server import create_app
from tests.provider_fake import browser_stand_in


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as d:
        # This clock belongs to the temporary test service. The learner API
        # has no way to set timestamps or unlock tomorrow's question.
        marker=Path(d)/"offset"
        marker.write_text("0")
        def clock():
            return time.time()+int(marker.read_text() or "0")
        # A known code lets the browser suite schedule a live class through the teacher API.
        # A local stand-in for Zoom. It stays switched off until a scenario connects it.
        provider=browser_stand_in()
        app=create_app(d,clock=clock,teacher_code="246810")
        server=make_server("127.0.0.1",0,app,threaded=True)
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        try:
            env=dict(os.environ)
            env["NODE_PATH"]=os.pathsep.join([str(ROOT/".local/tools/node_modules"),env.get("NODE_PATH","")])
            env["ORBIT_URL"]=f"http://127.0.0.1:{server.server_port}/"
            env["ORBIT_TEST_CLOCK"]=str(marker)
            env["ORBIT_TEST_CODE"]="246810"
            env["ORBIT_FAKE_PROVIDER"]=provider.url
            script = ("explainers/learner-explainer/capture.cjs" if "--walkthrough" in sys.argv
                      else "tests/ui.cjs")
            sys.exit(subprocess.run(["node",script,*sys.argv[1:]],cwd=ROOT,env=env).returncode)
        finally:
            server.shutdown()
            t.join(timeout=5)
            server.server_close()
            provider.close()
