"""Secondary development comparison. Read only the fully covered slots of existing windows."""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
from io import BytesIO
import json
import platform
import subprocess
from time import perf_counter

import numpy as np
from PIL import Image

from learning import encoding, segments
from . import prepare, previews, timelines, vision

SOURCE=prepare.HERE/"read_board.swift"
CACHE=prepare.CACHE/"board"
EXECUTABLE=prepare.CACHE/"reader"


@contextmanager
def reader(check):
    if check:
        yield None
        return
    subprocess.run(["swiftc","-O",str(SOURCE),"-o",str(EXECUTABLE)],check=True)
    with subprocess.Popen([str(EXECUTABLE)],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as process:
        def process_image(image):
            stream=BytesIO()
            w,h=image.size
            image.resize((w*3,h*3),Image.Resampling.LANCZOS).save(stream,format="PNG",compress_level=1)
            process.stdin.write(base64.b64encode(stream.getvalue())+b"\n")
            process.stdin.flush()
            return json.loads(process.stdout.readline())
        try:
            yield process_image
        finally:
            process.stdin.close()
            if process.wait(timeout=60):
                raise RuntimeError("Local recognition failed")


def accepted(rows):
    # Each reader result is untrusted data. Never put it in a prompt, log or learner UI.
    return " ".join(text for row in rows if row["confidence"]>=.5
                    if (text:=row["text"].strip()) and any(c.isalnum() for c in text))[:480]


def read(items,check):
    CACHE.mkdir(parents=True,exist_ok=True)
    info=timelines.lessons()
    words=[]
    elapsed=0.
    environment=set()
    hashes={}
    with reader(check) as ocr:
        for lid,rows in prepare.grouped(items).items():
            if not previews.complete(lid):
                raise ValueError("OCR needs complete coverage")
            interval=previews.interval(lid)
            pictures={(at,min(info[lid]["duration"],at+interval)):tile
                      for at,tile in previews.frames(lid)}
            slots=[vision.select(segments.Segment(**s),pictures) for s in rows]
            ordered=[None if slot is None else
                     [slot,pictures[slot].size,prepare.digest(pictures[slot].tobytes())]
                     for slot in slots]
            key=prepare.signature([prepare.digest(SOURCE.read_bytes()),"3x-lanczos-v1",lid,ordered])
            path=CACHE/(key+".json")
            if not path.exists():
                if check:
                    raise ValueError("Missing OCR cache for "+lid)
                then=perf_counter()
                recognized=[[] if slot is None else ocr(pictures[slot]) for slot in slots]
                payload=dict(os=platform.mac_ver()[0],input=key,readings=recognized,
                             seconds=perf_counter()-then)
                temp=path.with_suffix(".tmp")
                temp.write_text(json.dumps(payload,ensure_ascii=False))
                temp.replace(path)
                print(lid,len(ordered),sum(bool(accepted(r)) for r in recognized),
                      round(payload["seconds"],2),"s",flush=True)
            data=json.loads(path.read_bytes())
            if data["input"]!=key or len(data["readings"])!=len(rows):
                raise ValueError("Wrong OCR input or length")
            environment.add(data["os"])
            hashes[lid]=prepare.signature([key,data["readings"]])
            elapsed+=data["seconds"]
            words.extend(accepted(r) for r in data["readings"])
    return words,dict(read_seconds=elapsed,os=sorted(environment),
                      readings=prepare.signature(hashes),nonempty=sum(bool(s) for s in words))


def vectors(items,caption,check):
    words,stats=read(items,True)
    encoder=None
    def compute(lines):
        nonlocal encoder
        if encoder is None:
            encoder=encoding.Encoder()
        for title,doc in lines:
            yield encoder.document(title,doc)
    result={}
    for role in ("board","titled"):
        rows={}
        indices=[]
        for i,(word,w) in enumerate(zip(words,items,strict=True)):
            if word:
                rows.setdefault(w.lesson,[]).append((word,w.text) if role=="titled" else ("",word))
                indices.append(i)
        table=caption.copy()
        if rows:
            subset,seconds=prepare.features(role+"-"+encoding.REVISION,rows,compute,768,check=check)
            table[indices]=subset
            stats[role+"_seconds"]=seconds
        else:
            stats[role+"_seconds"]=0.
        result[role]=table
    return result,stats


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("read","embed","check"))
    mode=p.parse_args().mode
    items=prepare.recordings()
    if mode=="read":
        print(read(items,False)[1])
    else:
        caption=prepare.text_data(items,"gemma",True)[0]
        print(vectors(items,caption,mode=="check")[1])
