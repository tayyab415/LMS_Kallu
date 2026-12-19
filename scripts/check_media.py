"""Check the complete offline film library and every caption. Never call a provider."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from typing import Iterator


ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "media"


def time_ms(s):
    h,m,sec,ms = map(int,re.split(r"[:.]",s))
    return ((h*60+m)*60+sec)*1000+ms


def cues(path:Path) -> Iterator[tuple[int,int,str]]:
    header,*blocks=path.read_text().strip().split("\n\n")
    assert header=="WEBVTT" and blocks
    for block in blocks:
        stamp,*text=block.splitlines()
        start,end=map(time_ms,stamp.split(" --> "))
        assert text and 0 < end-start <= 5000, (path,stamp)
        yield start,end," ".join(text)


def verify(voice=False):
    courses=json.loads((ROOT/"content/catalog.json").read_bytes())
    lessons=[l for c in courses for l in c["lessons"]]
    assert {p.stem for p in MEDIA.glob("*.mp4")} == {p.stem for p in MEDIA.glob("*.vtt")} == {l["id"] for l in lessons}
    lines=chapters=duration=0
    if voice:
        cache=ROOT/".local/voice"
        ledger=json.loads((cache/"speech.json").read_bytes())
    for lesson in lessons:
        name=lesson["id"]
        movie=MEDIA/(name+".mp4")
        length=lesson["duration"]
        duration+=length
        v,a=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",movie]))["streams"]
        assert (v["codec_name"],v["width"],v["height"],v["avg_frame_rate"]) == ("h264",1152,648,"24/1")
        assert int(v["nb_frames"]) == length*24 and a["codec_name"]=="aac"
        assert max(abs(float(s["duration"])-length) for s in (a,v)) < .05
        contents=movie.read_bytes()
        assert 0 < contents.index(b"moov") < contents.index(b"mdat")
        # Decode both tracks to catch corrupt frames or unreadable audio packets.
        subprocess.run(["ffmpeg","-v","error","-xerror","-threads","2","-nostdin","-i",movie,
                        "-map","0:v","-map","0:a","-f","null","-"],check=True)
        parts=list(cues(MEDIA/(name+".vtt")))
        lines+=len(parts)
        assert [0]+[end for _,end,_ in parts] == [start for start,_,_ in parts]+[length*1000]
        for idx,ch in enumerate(lesson["chapters"]):
            chapter=[text for start,end,text in parts if ch["start"]*1000<=start and end<=ch["end"]*1000]
            assert " ".join(chapter)==ch["text"], (name,idx)
            chapters+=1
            if voice:
                key=f"{name}-{idx}"
                entry=ledger[key]
                assert entry["text"]==ch["text"] and entry["heard"].strip()
                assert entry["sha256"]==hashlib.sha256((cache/(key+".wav")).read_bytes()).hexdigest()
                assert entry["seconds"] < ch["end"]-ch["start"]
    print(f"Decoded {len(lessons)} films, {duration} s. Matched {lines} caption cues to {chapters} sections.")
    if voice:
        print(f"Verified {chapters} speech hashes and transcription receipts.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voice",action="store_true",help="Also verify the private cache of narration files")
    if not __debug__:
        raise SystemExit("Enable Python assertions for validation")
    verify(parser.parse_args().voice)
