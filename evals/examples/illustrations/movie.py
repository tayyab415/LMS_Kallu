"""Stream a worked example to the same local H.264 cache as the chapter replay."""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import subprocess
import threading

from PIL import Image

from . import panel
from .pen import ease, TYPEFACE

RATE=24
BEAT=6
BASE=Path(__file__).resolve().parent


@lru_cache(maxsize=6)
def revision(course):
    """The drawing code and typeface are part of the cache key."""
    h=sha256()
    for p in (TYPEFACE,BASE/"__init__.py",BASE/"pen.py",BASE/(course+".py"),Path(__file__)):
        h.update(p.read_bytes())
    return h.hexdigest()


def frames(course,lid,topic,title,steps,caption):
    image=Image.new("RGB",(1152,648))
    for beat,step in enumerate(steps):
        right=Image.frombytes("RGB",(448,648),caption(beat,step))
        image.paste(right,(704,0))
        previous=None
        for n in range(BEAT*RATE):
            # Start each step with a short reading pause. Hold the final diagram.
            progress=ease((n/RATE-.38)/4.28)
            if progress!=previous:
                image.paste(panel(course,lid,topic,title,beat,progress),(0,0))
                raw=image.tobytes()
                previous=progress
            yield raw


def encode(course,lid,topic,title,steps,caption,output):
    args=["ffmpeg","-nostdin","-v","error","-f","rawvideo","-pix_fmt","rgb24",
          "-video_size","1152x648","-framerate",str(RATE),"-i","pipe:0",
          "-an","-c:v","libx264","-preset","veryfast","-threads","2",
          "-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(output)]
    # Keep only a frame in memory and prevent an encoder issue from blocking
    # the other sessions. The server still returns the readable steps on failure.
    with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as proc:
        timer=threading.Timer(40,proc.kill)
        timer.start()
        try:
            for raw in frames(course,lid,topic,title,steps,caption):
                proc.stdin.write(raw)
            proc.stdin.close()
            if proc.wait()!=0:
                raise subprocess.CalledProcessError(proc.returncode,args)
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
