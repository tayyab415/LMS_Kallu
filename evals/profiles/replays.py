"""Time every on-demand guided replay through the learner API, then discard the files."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from learning import learner, server
from .simulate import get, post


def stats(values):
    points = sorted(values)
    return dict(median=round(median(points),2),p95=round(points[(95*len(values)-1)//100],2),
                maximum=round(points[-1],2))


def details(path):
    data = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries",
        "stream=width,height,codec_name,codec_type,duration,nb_frames","-of","json",str(path)]))
    stream, = data["streams"]
    assert (stream["width"],stream["height"],stream["codec_name"],stream["codec_type"])==(1152,648,"h264","video")
    assert int(stream["nb_frames"])==432 and abs(float(stream["duration"])-18)<.01


def measure():
    rows = []
    sources = ["learning/server.py","learning/clips.py","learning/materials.py","content/study.json",
               "content/catalog.json","evals/profiles/replays.py"]
    with TemporaryDirectory() as folder:
        app = server.create_app(Path(folder))
        c = get(app)
        post(c,"reset",confirm=True)
        for course in learner.CATALOG:
            post(c,"path",course=course["id"])
            for lesson in course["lessons"]:
                lid = lesson["id"]
                sources.append("media/"+lid+".mp4")
                post(c,"view",lesson=lid,position=lesson["duration"],ranges=[])
                for i,ch in enumerate(lesson["chapters"]):
                    payload = dict(lesson=lid,kind="explain",topic=i,at=ch["end"])
                    post(c,"study",400,**(payload|{"at":ch["end"]-.001}))
                    t = perf_counter_ns()
                    first = post(c,"study",**payload)
                    ms = (perf_counter_ns()-t)/1e6
                    assert not first["live"] and first["video"] and first["start"]==ch["start"]
                    assert first["steps"]==server.BANK[f"{lid}.{i}.explain"]["steps"]
                    path = Path(folder)/first["video"].lstrip("/")
                    timestamp = path.stat().st_mtime_ns
                    t = perf_counter_ns()
                    cached = post(c,"study",**payload)
                    repeat = (perf_counter_ns()-t)/1e6
                    assert cached==first and timestamp==path.stat().st_mtime_ns
                    details(path)
                    with c.get(first["video"],headers={"Range":"bytes=0-31"}) as part:
                        assert part.status_code==206 and len(part.data)==32 and b"ftyp" in part.data
                    rows.append(dict(lesson=lid,topic=i,ms=round(ms,4),cached_ms=round(repeat,4),
                                     bytes=path.stat().st_size))
                    path.unlink()
            print(course["id"],len(rows),"sections tested",flush=True)
    sources = {k:sha256((learner.ROOT/k).read_bytes()).hexdigest() for k in sources}
    return dict(rows=rows,first_ms=stats([r["ms"] for r in rows]),
                repeat_ms=stats([r["cached_ms"] for r in rows]),bytes=sum(r["bytes"] for r in rows),
                ffmpeg=subprocess.check_output(["ffmpeg","-version"]).decode().splitlines()[0],
                source=sources)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("result",type=Path)
    args = cli.parse_args()
    if not __debug__ or args.result.exists():
        cli.error("Provide a new result path with assertions enabled")
    data = measure()
    args.result.write_text(json.dumps(data,indent=2)+"\n")
    print({k:v for k,v in data.items() if k not in ("rows","source")})
