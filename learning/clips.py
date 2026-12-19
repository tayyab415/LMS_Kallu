"""Render a short captioned explanation using only the selected part of the lesson."""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .learner import ROOT

RENDER = threading.Lock()
VERSION = "5"


@lru_cache(None)
def face(size):
    return ImageFont.truetype(str(ROOT/"content/display.ttf"),size)


def wrap(draw, string, width, font=face):
    for size in (36,34,32,30,28,26):
        f = font(size)
        lines = []
        if any(draw.textlength(word,font=f)>width for word in string.split()):
            continue
        for word in string.split():
            if not lines or draw.textlength(lines[-1]+" "+word,font=f)>width:
                lines.append(word)
            else:
                lines[-1]+=" "+word
        if len(lines)*(size+7)<=344:
            return lines, f, size+7
    raise ValueError("Caption too long")


def card(i,text, *, font=face, label="Guided replay"):
    image=Image.new("RGB",(448,648),"#111b29")
    draw=ImageDraw.Draw(image)
    for j in range(3):
        x=34+130*j
        draw.rounded_rectangle((x,67,x+117,73),3,fill="#b8f5dd" if i>=j else "#445469")
    labels=("Look closely","Why it works","Try it out")
    draw.text((34,125),labels[i],font=face(24),fill="#a5e9d5")
    lines,f,dy=wrap(draw,text,379,font)
    for n,ln in enumerate(lines):
        draw.text((34,190+dy*n),ln,font=f,fill="#f8fbff")
    draw.text((34,565),label,font=face(20),fill="#b7c3d1")
    return image.tobytes()


def clip(lesson,topic,steps,cache,*,live=False):
    src=ROOT/"media"/(lesson["id"]+".mp4")
    ch=lesson["chapters"][topic]
    fingerprint=json.dumps([VERSION,src.name,src.stat().st_size,src.stat().st_mtime_ns,
                            ch,steps,live],sort_keys=True)
    key = hashlib.sha256(fingerprint.encode()).hexdigest()
    dest=cache/(key+".mp4")
    if dest.exists():return key
    with RENDER:
        if dest.exists():return key
        cache.mkdir(parents=True,exist_ok=True)
        duration=ch["end"]-ch["start"]
        label="New AI example" if live else "Guided replay"
        panels=b"".join(card(i,text,label=label) for i,text in enumerate(steps))
        # Trim first. Scaling the timestamps of a whole lesson would let
        # the following chapter enter a paused explanation.
        filters=(f"[0:v]trim=start=0:end={duration},setpts=(PTS-STARTPTS)*18/{duration},"
                 "fps=24,scale=704:396,pad=704:648:0:126:color=0x0c1320,"
                 "tpad=stop_mode=clone:stop_duration=1[left];"
                 "[1:v]fps=24,format=yuv420p[right];[left][right]hstack=inputs=2:shortest=1[video]")
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            output=Path(temp)/"clip.mp4"
            subprocess.run(["ffmpeg","-v","error","-nostdin","-ss",str(ch["start"]),"-t",str(duration),
                "-i",str(src),"-f","rawvideo","-pix_fmt","rgb24","-video_size","448x648",
                "-framerate","1/6","-i","pipe:0","-filter_complex",filters,"-map","[video]",
                "-t","18","-an","-c:v","libx264","-preset","veryfast","-threads","2",
                "-crf","21","-pix_fmt","yuv420p","-movflags","+faststart",str(output)],
                input=panels,capture_output=True,check=True,timeout=40)
            output.replace(dest)
    return key
