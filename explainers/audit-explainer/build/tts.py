"""Generate narration per line with Sarvam Bulbul, then transcribe back with Saaras.
Usage: python3 tts.py [--only s05:2,s01:4] [--force]
The API key is read from ~/.dsh/.env into memory only."""
import base64, hashlib, json, os, re, subprocess, sys, time, wave
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).parent))
from lines import SCENES

HERE = Path(__file__).parent
AUD = HERE / "audio"
AUD.mkdir(exist_ok=True)
LEDGER = HERE / "ledger.json"


def key():
    for ln in Path(os.path.expanduser("~/.dsh/.env")).read_text().splitlines():
        ln = ln.strip()
        if ln.startswith("export "):
            ln = ln[7:]
        if ln.startswith("SARVAM_API_KEY="):
            return ln.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("key not found")


KEY = key()
H = {"api-subscription-key": KEY}


def tts(text, out):
    body = dict(text=text, language_code="en-IN", model="bulbul:v4-flash",
                speaker="simran_en_narration", speech_sample_rate=24000)
    for attempt in range(4):
        r = requests.post("https://api.sarvam.ai/text-to-speech", headers=H, json=body, timeout=120)
        if r.status_code == 200:
            out.write_bytes(base64.b64decode(r.json()["audios"][0]))
            return
        print("TTS err", r.status_code, r.text[:300]); time.sleep(3 * (attempt + 1))
    raise SystemExit("tts failed")


def stt(path):
    for attempt in range(4):
        with open(path, "rb") as f:
            r = requests.post("https://api.sarvam.ai/speech-to-text", headers=H,
                              data={"model": "saaras:v4", "mode": "transcribe"},
                              files={"file": (path.name, f, "audio/wav")}, timeout=120)
        if r.status_code == 200:
            return r.json().get("transcript", "")
        print("STT err", r.status_code, r.text[:300]); time.sleep(3 * (attempt + 1))
    return "<STT FAILED>"


def dur(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def norm(s):
    s = s.lower().replace("-", " ")
    return re.sub(r"[^a-z0-9 ]+", "", s).split()


def main():
    force = "--force" in sys.argv
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    led = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"tts_chars": 0, "stt_seconds": 0.0, "lines": {}}
    for sc in SCENES:
        for i, ln in enumerate(sc["lines"]):
            lid = f"{sc['id']}:{i}"
            if only and lid not in only:
                continue
            text = ln[0]
            h = hashlib.sha1(text.encode()).hexdigest()[:10]
            wav = AUD / f"{sc['id']}_{i:02d}.wav"
            rec = led["lines"].get(lid)
            if force or not wav.exists() or not rec or rec.get("hash") != h:
                tts(text, wav)
                led["tts_chars"] += len(text)
                d = dur(wav)
                tr = stt(wav)
                led["stt_seconds"] += d
                rec = dict(hash=h, text=text, dur=round(d, 2), stt=tr)
                led["lines"][lid] = rec
                LEDGER.write_text(json.dumps(led, indent=1, ensure_ascii=False))
            a, b = norm(text), norm(rec["stt"])
            sa, sb = set(a), set(b)
            miss = [w for w in a if w not in sb]
            extra = [w for w in b if w not in sa]
            flag = "OK " if not miss and not extra else "CHK"
            print(f"{flag} {lid} {rec['dur']:5.1f}s | miss={miss} extra={extra}")
            if flag == "CHK":
                print("     said:", rec["stt"])
    print("TTS chars total:", led["tts_chars"], " STT seconds:", round(led["stt_seconds"], 1))


if __name__ == "__main__":
    main()
