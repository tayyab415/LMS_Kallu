"""Browser checks for the class archive: a teacher adds material, a student finds, opens and asks about it.

Nothing leaves this machine. The chat and speech calls go to a stand-in through the real client.
Run: python3 tests/run_archive_ui.py    Screenshots go to .local/archive-ui, which Git ignores.
"""
import io
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading

from PIL import Image
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from learning import archive, ask, speech
from learning.server import create_app
from tests.provider_fake import Fake
from tests.test_archive import Ideas, crafted

HEARD = "The rods use a pigment called rhodopsin, and bright white light bleaches it."


class NoSearch:
    """These checks never search the lessons, so the on-device search weights stay unloaded."""
    def within(self, *args, **options): return None
    def search(self, *args, **options): return None


def reply(handler, status, payload):
    raw = json.dumps(payload).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(raw)))
    handler.end_headers()
    handler.wfile.write(raw)


def tutor(fake):
    """Answers from the archive passage that shares the most words with the question, quoting one of its sentences."""
    def chat(handler):
        sent = json.loads(fake.seen[-1]["body"])
        last = sent["messages"][-1]["content"]
        message = last if isinstance(last, str) else last[0]["text"]
        question = message.rsplit("The learner's message: ", 1)[1]

        def done(result):
            reply(handler, 200, dict(model="stand-in", usage=dict(prompt_tokens=1, completion_tokens=1),
                                     choices=[dict(finish_reason="stop", message=dict(content=json.dumps(result)))]))
        if "capital of France" in question:
            return done(dict(relation="outside", language="en", parts=[], check=""))
        # The archive's passages as the tutor was given them: {number: (heading, words)}.
        filed = {}
        for block in re.split(r"\n(?=\[\d+\] )", message.rsplit("\n\nThe learner's message: ", 1)[0])[1:]:
            head, _, rest = block.partition("\n")
            body = re.split(r"\n\n(?:Lesson|Document|Class recording): ", rest)[0]
            if body.startswith("Text: ") or re.fullmatch(r"\[\d+\] \d+:\d\d to \d+:\d\d", head):
                filed[int(head[1:head.index("]")])] = (head.split("] ", 1)[1], body.split(": ", 1)[1])
        asked = set(archive.terms(question))
        words = lambda n: set(archive.terms(filed[n][1]))
        open_at = re.search(r"open at (page \d+)", message)
        if open_at and "this page" in question:
            n = next((k for k, (head, _) in filed.items() if head.lower() == open_at[1]), None)
        else:
            n = max(filed, key=lambda k: len(asked & words(k))) if filed else None
            if n is not None and not asked & words(n):
                n = None
        if n is None:
            return done(dict(relation="related", language="en", check="", parts=[
                dict(text="The course material given here does not say.", basis="beyond", section=0, quote="")]))
        lines = [s for line in filed[n][1].split("\n") for s in ask.sentences(line)]
        quote = max(lines, key=lambda s: len(asked & set(archive.terms(s))))
        done(dict(relation="covered", language="en", check="", parts=[
            dict(text=f"The class material answers this: {quote}", basis="course", section=n, quote=quote),
            dict(text="Check the date with your teacher if plans change.", basis="beyond", section=0, quote="")]))

    fake.on("POST", "/v2/chat/completions", chat)
    fake.on("POST", "/speech-to-text", (200, dict(transcript=HEARD, language_code="en-IN"), .25))


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        sys.exit("ffmpeg and ffprobe are needed to read the class recording")
    with tempfile.TemporaryDirectory() as d:
        fake = Fake()
        tutor(fake)
        speaker = speech.Sarvam("stand-in-key", host=fake.url, timeout=10)
        scribe = speech.Sarvam("stand-in-key", host=fake.url, questions=0, clips=60, characters=0, timeout=10)
        app = create_app(Path(d) / "orbit", finder=NoSearch(), teacher_code="246810", speaker=speaker, scribe=scribe,
                         shelf=dict(file_mb=5, total_mb=40, minutes=10, price=speech.Sarvam.HEAR_PRICE,
                                    meaning=archive.Meaning(Ideas, "stand-in")))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        # A page with a picture and no text, as a scanner makes it.
        scan = io.BytesIO()
        Image.new("RGB", (600, 800), "white").save(scan, "PDF")
        (Path(d) / "scan.pdf").write_bytes(scan.getvalue())
        # A circular as offices send them: Hindi in a font from before Unicode, a scanned page, a page of plain text.
        (Path(d) / "mixed.pdf").write_bytes(crafted(
            [("Helvetica", None, [b"Sub: iGOT Karmayogi Platform for all staff"]), ("ABCDEE+KrutiDev100Wide", None, [b"egkys[kkdkj dk dk;kZy;"])],
            [], [("Helvetica", None, [b"Every employee completes six hours of training each year."])]))
        (Path(d) / "renamed.docx").write_bytes((ROOT / "tests/fixtures/archive/handout.pdf").read_bytes())
        (Path(d) / "big.txt").write_bytes(b"word " * 1_100_000)
        # The seven-slide deck is longer than this server reads, so the pages can show what a cut-short reading says.
        archive.PAGES = 6
        try:
            env = dict(os.environ, ORBIT_TEST_CODE="246810", ORBIT_URL=f"http://127.0.0.1:{server.server_port}/",
                       ORBIT_FIXTURES=str(ROOT / "tests/fixtures/archive"), ORBIT_SCRATCH=d)
            env["NODE_PATH"] = os.pathsep.join([str(ROOT / ".local/tools/node_modules"), env.get("NODE_PATH", "")])
            code = subprocess.run(["node", "tests/archive_ui.cjs", *sys.argv[1:]], cwd=ROOT, env=env).returncode
            assert all(call["headers"].get("api-subscription-key") == "stand-in-key" for call in fake.seen)
            sys.exit(code)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
            fake.close()
