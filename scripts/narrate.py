"""Build only the chosen clips. Credentials never go in the render ledger."""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import time
import wave
from difflib import SequenceMatcher
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]


def token():
    if os.getenv("SARVAM_API_KEY"):
        return os.environ["SARVAM_API_KEY"]
    for line in (Path.home()/".dsh/.env").read_text().splitlines():
        if line.strip().removeprefix("export ").startswith("SARVAM_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("Speech key unavailable")


def normal(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("’", "").replace("'", ""))


def speak(lines, root, *, max_chars=7200, check=True):
    root.mkdir(exist_ok=True, parents=True)
    ledger = root / "speech.json"
    data = json.loads(ledger.read_text()) if ledger.exists() else {}
    if sum(len(x) for x in lines.values()) > max_chars:
        raise ValueError("Script exceeds the speech allowance")
    session = requests.Session()
    session.headers.update({"api-subscription-key": token()})
    for key, text in lines.items():
        target = root / (key + ".wav")
        entry = data.get(key, {})
        if entry.get("text") != text or not target.is_file():
            body = {"text": text, "language_code": "en-IN", "model": "bulbul:v4-flash",
                    "speaker": "simran_en_narration", "speech_sample_rate": 24000}
            r = session.post("https://api.sarvam.ai/text-to-speech", json=body, timeout=80)
            if not r.ok:
                raise SystemExit(f"Speech HTTP {r.status_code} at {key}")
            buf = base64.b64decode(r.json()["audios"][0])
            with wave.open(io.BytesIO(buf)) as f:
                assert f.getframerate() == 24000 and f.getnchannels() == 1 and f.getsampwidth() == 2
                duration = f.getnframes() / f.getframerate()
            if duration < 1 or duration > 36:
                raise ValueError(f"Bad audio length for {key}")
            target.write_bytes(buf)
            entry = data[key] = {"text": text, "seconds": round(duration, 4),
                                 "sha256": hashlib.sha256(buf).hexdigest()}
            ledger.write_text(json.dumps(data, indent=2) + "\n")
        if check and not entry.get("heard"):
            r = session.post("https://api.sarvam.ai/speech-to-text",
                             data={"model": "saaras:v4", "mode": "transcribe"},
                             files={"file": (key + ".wav", target.read_bytes(), "audio/wav")}, timeout=90)
            if not r.ok:
                raise SystemExit(f"Transcription HTTP {r.status_code} at {key}")
            entry["heard"] = r.json()["transcript"]
            entry["similarity"] = round(SequenceMatcher(None, normal(text), normal(entry["heard"])).ratio(), 3)
            ledger.write_text(json.dumps(data, indent=2) + "\n")
        print(key, entry["seconds"], entry.get("similarity"), flush=True)
    return data


if __name__ == "__main__":
    from content.coursebook import COURSES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=1)
    args = parser.parse_args()
    clips = [(f"{l['id']}-{i}", cue["text"]) for c in COURSES for l in c["lessons"]
             for i, cue in enumerate(l["chapters"])]
    speak(dict(clips[:args.limit]), ROOT/".local/voice")
