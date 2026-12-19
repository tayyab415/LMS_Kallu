"""The only pilot input is a few seconds from the original, locally authored course."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import subprocess

from learning import provider, learner
from scripts import describe_moment as writer

HERE=Path(__file__).parent
ROOT=HERE.parents[1]
CACHE=ROOT/".local"/"moments"
RECEIPTS=HERE/"receipts"


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x") as f:
        json.dump(value,f,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)
        f.write("\n")


def sha(b):
    return sha256(b).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def price(meta):
    # Nominal list-rate estimate. A missing receipt consumes $0.002 in the local budget.
    if "input_tokens" not in meta or "output_tokens" not in meta:
        return .002
    return (meta["input_tokens"]*.10+meta["output_tokens"]*.50)/1e6


def pilot(effort):
    if effort not in {"low","none"}:
        raise ValueError("Unexpected setting")
    if ready() or (effort=="low" and not (RECEIPTS/"pilot-none.json").exists()):
        raise ValueError("Already tested or missing receipt")
    lesson=learner.LESSONS["phases"]
    excerpt=" ".join(lesson["chapters"][0]["text"].split()[:24])
    images=[subprocess.check_output(["ffmpeg","-v","error","-nostdin","-ss",str(t),
            "-i",str(ROOT/"media/phases.mp4"),"-frames:v","1","-vf","scale=320:180",
            "-f","image2pipe","-vcodec","png","pipe:1"]) for t in (2,7)]
    payload=writer.make_request(excerpt,images,effort=effort)
    key=provider.credential(opencode=True)
    put(RECEIPTS/f"pilot-{effort}-start.json",dict(model=writer.MODEL,sha256=sha(payload)))
    value,meta=writer.send(payload,key)
    put(RECEIPTS/f"pilot-{effort}.json",dict(value=value,meta=meta))
    print(meta,value)


def ready():
    for effort in ("none","low"):
        path=RECEIPTS/f"pilot-{effort}.json"
        if path.exists():
            logged=read(path)
            if logged["meta"]["status"]=="ok" and all(logged["value"].values()):
                return effort
    return None


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-pilot",choices=("none","low"),required=True)
    pilot(p.parse_args().confirm_pilot)
