"""Build once from time-coded captions. Search locally using just a text encoder."""
from __future__ import annotations

from dataclasses import asdict
import hashlib
from html import unescape
import json
import math
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock

import numpy as np

from . import retrieval, segments

FORMAT=1
WIDTH=768
# Derived from caption-only development searches. A cutoff can hide valid results.
DEFAULT_MINIMUM=0.7392835021018982
_TIME=r"(?:(?:[0-9]{2,}):)?[0-5][0-9]:[0-5][0-9]\.[0-9]{3}"
_SPAN=re.compile(rf"^({_TIME})[ \t]+-->[ \t]+({_TIME})(?:[ \t]+.*)?$")


def _seconds(stamp):
    value=0
    for field in stamp.split(":"):
        value=value*60+float(field)
    return value


def captions(source):
    """Read ordinary UTF-8 WebVTT. Ignore cue IDs, cue settings, styles and notes."""
    source=source.replace("\r\n","\n").replace("\r","\n").lstrip("\ufeff")
    blocks=re.split(r"\n[ \t]*\n+",source.strip())
    if not re.fullmatch(r"WEBVTT(?:[ \t].*)?",blocks[0].split("\n")[0]) or "-->" in blocks[0]:
        raise ValueError("Expected a WebVTT header and a blank line")
    cues=[]
    for block in blocks[1:]:
        lines=block.strip().splitlines()
        if not lines or re.match(r"^(NOTE|STYLE|REGION)([ \t]|$)",lines[0]):
            continue
        n=0 if "-->" in lines[0] else 1
        match=_SPAN.fullmatch(lines[n]) if len(lines)>n else None
        if not match or any("-->" in s for s in lines[n+1:]):
            raise ValueError("Malformed WebVTT timing or missing blank line")
        start,end=map(_seconds,match.groups())
        if not 0<=start<end or not math.isfinite(end):
            raise ValueError("Invalid WebVTT interval")
        text=unescape(re.sub(r"<[^>\n]+>",""," ".join(lines[n+1:])))
        text=" ".join(text.split())
        if text:
            cues.append(dict(start=start,end=end,text=text))
    if not cues:
        raise ValueError("No caption text in the recording")
    return cues


def read_vtt(files):
    """File stems are recording IDs. The last cue end is the search horizon."""
    items=[]
    seen=set()
    for path in sorted(map(Path,files),key=lambda p:p.stem):
        if path.stem in seen:
            raise ValueError("Two recordings have the same ID")
        seen.add(path.stem)
        rows=captions(path.read_text(encoding="utf-8-sig"))
        items.extend(segments.windows(path.stem,max(r["end"] for r in rows),rows))
    if not items:
        raise ValueError("At least one transcript is required")
    return items


def _encode(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":")).encode()


def _schema(revision):
    return [FORMAT,revision,WIDTH,segments.STRIDE,segments.RADIUS,"document-without-title"]


def _fingerprint(meta,table):
    digest=hashlib.sha256(_encode(meta))
    digest.update(table.tobytes())
    return digest.hexdigest()


def save(path,items,vectors,revision):
    """Atomically publish matching evidence and vectors. Optional caches remain private."""
    path=Path(path)
    table=np.asarray(vectors,dtype="<f2")
    if table.shape!=(len(items),WIDTH):
        raise ValueError("Wrong vector shape")
    retrieval.Collection(items,{"gemma":table})
    meta=dict(schema=_schema(revision),windows=[asdict(w) for w in items])
    meta["checksum"]=_fingerprint(meta,table)
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:
        staged=Path(f.name)
        try:
            np.savez_compressed(f,metadata=np.frombuffer(_encode(meta),dtype=np.uint8),captions=table)
            f.flush()
            f.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def load(path,revision):
    with np.load(path,allow_pickle=False) as parts:
        table=parts["captions"]
        meta=json.loads(parts["metadata"].tobytes())
    if meta["schema"]!=_schema(revision) or table.dtype!=np.dtype("<f2"):
        raise ValueError("Rebuild this index with the installed encoder")
    if meta.pop("checksum")!=_fingerprint(meta,table) or table.shape!=(len(meta["windows"]),WIDTH):
        raise ValueError("Damaged recording index")
    return [segments.Segment(**w) for w in meta["windows"]],table


def build(path,items,encoder,revision):
    """Refresh a complete snapshot, recomputing only changed texts and dropping removed sources."""
    path=Path(path)
    reusable={}
    if path.exists():
        previous,old=load(path,revision)
        reusable.update((w.text,v) for w,v in zip(previous,old,strict=True))
    added=0
    for w in items:
        if w.text not in reusable:
            reusable[w.text]=encoder.document("",w.text)
            added+=1
    save(path,items,[reusable[w.text] for w in items],revision)
    return dict(windows=len(items),encoded=added,bytes=path.stat().st_size)


class Archive:
    """Read-only recording snapshot. No query cache or access to a learner's profile."""
    def __init__(self,path,*,minimum=DEFAULT_MINIMUM,encoder=None,revision=None):
        if revision is None or encoder is None:
            from .encoding import REVISION,Encoder
            revision=REVISION if revision is None else revision
            encoder=Encoder() if encoder is None else encoder
        if isinstance(minimum,bool) or not -1<=minimum<=1:
            raise ValueError("Invalid confidence threshold")
        items,table=load(path,revision)
        self.collection=retrieval.Collection(items,{"gemma":table})
        self.global_view=self.collection.select()
        self.encoder=encoder
        self.lock=Lock()
        self.minimum=minimum

    def search(self,query,*,lesson=None,until=None):
        if not isinstance(query,str) or not 2<=len(query.strip())<=500:
            raise ValueError("Expected a short description")
        if lesson is None and until is None:
            visible=self.global_view
        else:
            visible=self.collection.select(lesson,until)
        if not visible.items:
            return []
        with self.lock:
            embedding=self.encoder.query(query.strip())
        scores=visible.cosine("gemma",embedding)[0]
        return visible.rank(scores,minimum=self.minimum)
