"""Browser checks for the course tutor and its voice. Nothing leaves this machine.

Two learner servers run: one with no service connected, and one whose chat and speech calls go to
a stand-in on this machine through the real client. Run: python3 tests/run_ask_ui.py
Screenshots go to .local/ask-ui, which Git ignores.
"""
import base64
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
import time

from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from learning import ask, speech
from learning.server import create_app
from tests.provider_fake import Fake

SPOKEN = "why does the bright part grow"


class NoSearch:
    """These checks never search, so the on-device search weights stay unloaded."""
    def within(self, *args, **options): return None
    def search(self, *args, **options): return None


def tone(folder):
    """A second of real MP3 for the stand-in to answer with, so the browser has something to play."""
    out = Path(folder) / "tone.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "sine=frequency=330:duration=1.2",
                    "-ac", "1", "-b:a", "32k", str(out)], check=True, timeout=30)
    return out.read_bytes()


def reply(handler, status, payload):
    raw = json.dumps(payload).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(raw)))
    handler.end_headers()
    handler.wfile.write(raw)


def tutor(fake, sound):
    """Answers as the service would, from the course text it was sent. What it says is set by the question."""
    failed = set()

    def chat(handler):
        sent = json.loads(fake.seen[-1]["body"])
        turns = sent["messages"]
        last = turns[-1]["content"]
        message = last if isinstance(last, str) else last[0]["text"]
        pictured = not isinstance(last, str)
        name = sent["response_format"]["json_schema"]["name"]

        def done(result):
            reply(handler, 200, dict(model="stand-in", usage=dict(prompt_tokens=1, completion_tokens=1),
                                     choices=[dict(finish_reason="stop", message=dict(content=json.dumps(result)))]))
        if name == "spoken":
            return done(dict(spoken="The transform of e to the a t equals one over s minus a, and it holds for s greater than a."))
        question = message.rsplit("The learner's message: ", 1)[1]
        sections = {int(n): (title, said) for n, title, said in
                    re.findall(r"^\[(\d+)\] (.+?) \(\d+:\d\d to \d+:\d\d\)\nSaid: (.+)$", message, re.M)}
        here = re.search(r'in the section "(.+?)"\.', message)[1]
        n = next(k for k, (title, _) in sections.items() if title == here)
        quote = ask.sentences(sections[n][1])[0]
        hindi = bool(re.search(r"[ऀ-ॿ]", question))
        if "once" in question and question not in failed:
            failed.add(question)
            return reply(handler, 500, dict(error=dict(message="stand-in failure", code="internal")))
        if "capital of France" in question:
            return done(dict(relation="outside", language="en", parts=[], check=""))
        if "slowly" in question:
            time.sleep(1.5)
        parts = [dict(text=("यह हिस्सा यही कहता है।" if hindi else f"The section “{here}” says this directly."), basis="course", section=n, quote=quote)]
        check = ""
        if len(turns) > 2:
            parts[0]["text"] = f"Following your earlier message “{turns[-3]['content']}”: " + parts[0]["text"]
        if pictured:
            kind = "frame" if ask.PICTURES["frame"] in turns[0]["content"] else "own"
            parts.append(dict(text=f"I read the picture you attached ({kind}).", basis="beyond", section=0, quote=""))
        if "eclipse" in question.lower():
            other = max(sections)
            parts.append(dict(text="A later lesson takes this further.", basis="course", section=other,
                              quote=ask.sentences(sections[other][1])[0]))
        if "deeper" in question.lower() or "formula" in question.lower():
            parts.append(dict(text="As a formula: L{e^(at)} = 1/(s - a), valid for s > a.", basis="beyond", section=0, quote=""))
        if "invented" in question:
            parts = [dict(text="This claim names a section but its quote is made up.", basis="course", section=n,
                          quote="The Moon is made of green cheese and glows.")]
        if "<script>" in question:
            parts.append(dict(text="<img src=x onerror=\"document.title='broken'\"> stays as text.", basis="beyond", section=0, quote=""))
        if "test me" in question.lower() or "परख" in question or "सवाल पूछिए" in question:
            check = "यह हिस्सा क्या दिखाता है?" if hindi else "In one sentence: why is a crescent Moon not a smaller Moon?"
        if "long" in question:
            parts += [dict(text=" ".join(f"Point {p}.{i} adds one more step to the reasoning." for i in range(14)),
                           basis="beyond", section=0, quote="") for p in range(5)]
        done(dict(relation="covered", language="hi" if hindi else "en", parts=parts, check=check))

    fake.on("POST", "/v2/chat/completions", chat)
    # Slow enough for the page to be caught between Stop and the words coming back.
    fake.on("POST", "/speech-to-text", (200, dict(transcript=SPOKEN, language_code="en-IN"), .7))
    fake.on("POST", "/text-to-speech", (200, dict(audios=[base64.b64encode(sound).decode()]), .3))


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is needed to make the stand-in's audio")
    with tempfile.TemporaryDirectory() as d:
        marker = Path(d) / "offset"
        marker.write_text("0")
        clock = lambda: time.time() + int(marker.read_text() or "0")
        fake = Fake()
        tutor(fake, tone(d))
        speaker = speech.Sarvam("stand-in-key", host=fake.url, timeout=10)
        servers = [make_server("127.0.0.1", 0, create_app(Path(d) / name, finder=NoSearch(), clock=clock, speaker=s), threaded=True)
                   for name, s in (("offline", None), ("connected", speaker))]
        threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in servers]
        for t in threads:
            t.start()
        try:
            env = dict(os.environ)
            env["NODE_PATH"] = os.pathsep.join([str(ROOT / ".local/tools/node_modules"), env.get("NODE_PATH", "")])
            env["ORBIT_OFFLINE_URL"], env["ORBIT_URL"] = (f"http://127.0.0.1:{s.server_port}/" for s in servers)
            env["ORBIT_TEST_CLOCK"] = str(marker)
            env["ORBIT_SPOKEN"] = SPOKEN
            code = subprocess.run(["node", "tests/ask_ui.cjs", *sys.argv[1:]], cwd=ROOT, env=env).returncode
            # The stand-in saw the key in the one header it belongs in, and the learner pages never did.
            assert all(call["headers"].get("api-subscription-key") == "stand-in-key" for call in fake.seen)
            sys.exit(code)
        finally:
            for s, t in zip(servers, threads):
                s.shutdown()
                t.join(timeout=5)
                s.server_close()
            fake.close()
