"""Local-only rendering check. These preview strips must not be published.

Run after the two teacher passes and sample_frames. The original lessons use
the normal video renderer. For an external lecture we only have low-resolution
timeline images. Show those as three clearly dated stills, never faux footage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from functools import lru_cache
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageStat, ImageOps
from learning import clips
from .corpus import catalog, ROOT
from .verify import CACHE, verify


@lru_cache(None)
def math_face(size):
    for f in [os.environ.get("ORBIT_MATH_FONT", ""),
              "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if f and Path(f).exists():
            return ImageFont.truetype(f, size)
    raise ValueError("Set ORBIT_MATH_FONT to a local Unicode maths font")


def stamp(s):
    return f"{s//60}:{s%60:02d}"


def strip(lesson, tile, index, step, creator):
    frame = Image.new("RGB", (1152,648), "#0c1320")
    draw = ImageDraw.Draw(frame)
    draw.text((32,36),creator,font=clips.face(27),fill="#e4ebff")
    draw.text((32,76),"Timeline preview   ·   "+stamp(tile["approx_seconds"]),
              font=clips.face(21),fill="#a5e9d5")
    with Image.open(CACHE / "frames" / tile["tile"]) as source:
        img = ImageOps.contain(source, (704,396), method=Image.Resampling.LANCZOS)
        frame.paste(img,((704-img.width)//2,126))
    ch = lesson["chapters"][0]
    draw.text((32,556),f'Section   {stamp(ch["start"])} – {stamp(ch["end"])}',
              font=clips.face(21),fill="#d4dbea")
    panel = clips.card(index, step, font=math_face)
    frame.paste(Image.frombytes("RGB",(448,648),panel),(704,0))
    return frame


def encode(frames, path):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-f","rawvideo","-pix_fmt","rgb24",
                    "-video_size","1152x648","-framerate","1/6","-i","pipe:0",
                    "-an","-c:v","libx264","-preset","veryfast","-threads","2",
                    "-crf","19","-pix_fmt","yuv420p","-vf","fps=24","-t","18",
                    "-movflags","+faststart",str(path)],
                   input=b"".join(f.tobytes() for f in frames),check=True,timeout=45)


def decoded(path, t):
    buf=subprocess.check_output(["ffmpeg","-v","error","-nostdin","-ss",str(t),"-i",str(path),
                                 "-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","pipe:1"])
    assert len(buf)==1152*648*3
    return Image.frombytes("RGB",(1152,648),buf)


def check(path, steps, originals, track, preview):
    info = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams",
                                              "-of","json",str(path)]))["streams"]
    assert len(info) == 1 and info[0]["codec_name"] == "h264" and int(info[0]["nb_frames"]) == 432
    assert float(info[0]["duration"]) == 18
    for i, t in enumerate([3,9,15]):
        actual = decoded(path, t)
        if originals:
            expected = originals[i]
        else:
            expected = Image.frombytes("RGB",(448,648),clips.card(i,steps[i]))
        target = actual if originals else actual.crop((704,0,1152,648))
        diff = ImageStat.Stat(ImageChops.difference(expected,target))
        assert max(diff.mean) < 7, (path, i, diff.mean)
        preview.paste(actual.resize((480,270),Image.Resampling.LANCZOS),(480*i,track*270))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--odd", type=Path, default=CACHE/"dev2/rows.jsonl")
    parser.add_argument("--even", type=Path, default=CACHE/"final/rows.jsonl")
    args = parser.parse_args()
    data = catalog()
    verify(data)
    args.out.mkdir(parents=True,exist_ok=True)
    answers = {row["id"]:row for p in (args.odd,args.even)
               for row in map(json.loads,p.read_text().splitlines()) if row["id"].endswith(".0.explain")}
    assert len(answers) == 18
    report=[]
    for course in data:
        name=course["id"]
        preview=Image.new("RGB",(1440,1620))
        tiles=[] if name=="mock" else json.loads((CACHE/"frames"/(name+".json")).read_text())
        for n,l in enumerate(course["lessons"],1):
            key=f"{name}.{n}.0.explain"
            row=answers[key]
            assert row["at"]==l["chapters"][0]["end"]
            steps=row["output"]["steps"]
            path=args.out/(l["id"]+".mp4")
            originals=[]
            if name=="mock":
                token=clips.clip(l,0,steps,args.out/"cache")
                path.write_bytes((args.out/"cache"/(token+".mp4")).read_bytes())
            else:
                selected=[r for r in tiles if r["video"]==l["video_id"] and r["chapter"]==0]
                assert len(selected)==3 and all(r["approx_seconds"]<row["at"] for r in selected)
                creator=course["creator"].split(" (")[0]
                originals=[strip(l,tile,i,step,creator) for i,(step,tile) in enumerate(zip(steps,selected))]
                encode(originals,path)
            check(path,steps,originals,n-1,preview)
            report.append(dict(lesson=l["id"],id=key,seconds=18,at=row["at"],frames=432,
                               source="three preview stills" if originals else "original clip",
                               sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            print(key,path.name,flush=True)
        preview.save(args.out/(name+".jpg"),quality=94)
    (args.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main()
