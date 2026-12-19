"""Collect small public YouTube timeline previews for private visual checks.

Only use the exposed storyboard metadata. No streaming credentials, logins or
downloads of full lectures. The image and timing are approximate, and cannot
establish anything said aloud. Keep all source images in the ignored cache.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import subprocess as sp
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image
import requests

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[1]/".local/teachers/frames"


def collect(lesson, dest):
    video = lesson["video_id"]
    url = "https://www.youtube.com/watch?v=" + video
    result = sp.run(["yt-dlp","--ignore-config","--no-playlist","--no-warnings","--no-cache-dir",
                     "--skip-download","-J",url],capture_output=True,timeout=60,check=True)
    meta = json.loads(result.stdout)
    assert meta["id"] == video and abs(meta["duration"] - lesson["duration"])<=2
    choices = [f for f in meta["formats"] if f["format_id"].startswith("sb") and f.get("fragments")]
    if not choices:
        raise ValueError("No timeline")
    sb = max(choices, key=lambda f:f["width"])
    w,h = sb["width"],sb["height"]
    cols,count = sb["columns"],sb["rows"]*sb["columns"]
    tiles = {}
    rows = []
    for i,ch in enumerate(lesson["chapters"]):
        # Use an interval rounded to the common whole-second sampling rate.
        interval = max(1, round(1/sb["fps"]))
        for frac in (.33, .65, .87):
            target = ch["start"] + (ch["end"]-ch["start"])*frac
            k = math.floor(target/interval)
            if k*interval < ch["start"] or (k+1)*interval > ch["end"]:
                continue
            sheet,offset = divmod(k,count)
            if sheet not in tiles:
                address = sb["fragments"][sheet]["url"]
                assert (urlsplit(address).hostname or "").endswith(".ytimg.com")
                response = requests.get(address,timeout=10)
                response.raise_for_status()
                tiles[sheet] = Image.open(io.BytesIO(response.content)).convert("RGB")
            x,y=(offset%cols)*w,(offset//cols)*h
            frame=tiles[sheet].crop((x,y,x+w,y+h))
            name=f"{video}_{i}_{k*interval}.png"
            frame.save(dest/name)
            rows.append(dict(video=video,chapter=i,index=k,approx_seconds=k*interval,width=w,height=h,
                             tile=name,hash=hashlib.sha256(frame.tobytes()).hexdigest()))
    print(video, len(rows), f"{w}x{h}", flush=True)
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("course",choices=("gp","threeblue"))
    args = p.parse_args()
    module=json.loads((HERE/(args.course+".json")).read_text())
    CACHE.mkdir(parents=True, exist_ok=True)
    results=[]
    for row in module["lessons"]:
        try:
            results.extend(collect(row,CACHE))
        except (sp.TimeoutExpired, sp.CalledProcessError, requests.RequestException, ValueError) as err:
            print(row["video_id"], type(err).__name__, "No preview", flush=True)
    (CACHE/f"{args.course}.json").write_text(json.dumps(results,indent=2)+"\n")
