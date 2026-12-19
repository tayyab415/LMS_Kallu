"""Validate whole recordings before any questions or generated notes can be read."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from io import BytesIO
import json
from math import ceil
from pathlib import Path
import re

from PIL import Image

from learning import moments, segments
from evals.lecture import timelines
from .smoke import CACHE, HERE, read, sha


def signature(value):
    return sha(json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=False).encode())


@dataclass
class Recording:
    id: str
    video_id: str
    duration: float
    interval: float
    cues: list
    frames: tuple[Path, ...]
    pixels: tuple[str, ...]

    def image(self, i):
        with Image.open(self.frames[i]) as im:
            if im.width > 480 or im.height > 300:
                raise ValueError("A source preview is too large")
            rgb = im.convert("RGB")
        if sha(rgb.tobytes()) != self.pixels[i]:
            raise ValueError("The cached preview changed")
        rgb.info.clear()
        return rgb

    def png(self, i):
        out = BytesIO()
        self.image(i).save(out, format="PNG")
        return out.getvalue()

    def summary(self):
        return dict(id=self.id, video_id=self.video_id, duration=self.duration, interval=self.interval,
                    cues=len(self.cues), frames=len(self.pixels), captions_hash=signature(self.cues),
                    frame_hash=signature(self.pixels))


def read_set(group):
    root = CACHE / group
    videos = sorted(read(root / "manifest.json"), key=lambda v: v["id"])
    if [v["id"] for v in videos] != [f"{group}-a{i}" for i in range(1, 7)]:
        raise ValueError("Unexpected recording list")
    records = []
    for v in videos:
        lid = v["id"]
        if not re.fullmatch(r"[-A-Za-z0-9_]{11}", v["video_id"]):
            raise ValueError("Bad public ID")
        captions, folder = [(root / v[key]).resolve() for key in ("captions", "frames")]
        if any(not path.is_relative_to(root.resolve()) for path in (captions, folder)):
            raise ValueError("Source records must stay inside their own folder")
        cues = read(captions)
        if (not cues or any(c.keys() != {"text", "start", "end"} for c in cues)
                or cues[0]["start"] > 60 or v["duration"] - max(c["end"] for c in cues) > 90):
            raise ValueError(f"Check missing or unexpected cues in {lid}")
        moments.grid(lid, v["duration"], cues, v["interval"])
        slots = ceil(v["duration"] / v["interval"])
        paths = sorted(f for f in folder.iterdir() if f.suffix.lower() in (".webp", ".png"))
        if [p.stem for p in paths] != [f"{i:05d}" for i in range(slots)]:
            raise ValueError(f"Missing, extra or unordered frames in {lid}")
        pixels = []
        for path in paths:
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("Unexpected preview path")
            with Image.open(path) as im:
                if not (1 <= im.width <= 480 and 1 <= im.height <= 300 and not getattr(im,"is_animated",False)):
                    raise ValueError("Invalid preview")
                pixels.append(sha(im.convert("RGB").tobytes()))
        records.append(Recording(lid, v["video_id"], v["duration"], v["interval"], cues,
                                 tuple(paths), tuple(pixels)))
    return records


def recordings():
    videos = read_set("gp") + read_set("tb")
    earlier = {v["video_id"] for v in timelines.lessons().values()}
    ids = {v.video_id for v in videos}
    if len(earlier) != 30 or len(ids) != 12 or ids.intersection(earlier):
        raise ValueError("Expected new and distinct recordings")
    return {v.id:v for v in videos}


def cells(records):
    stride = moments.stride_for(v.duration for v in records.values())
    indexed = {}
    for v in records.values():
        for i, e in enumerate(moments.grid(v.id, v.duration, v.cues, v.interval, stride)):
            indexed[f"{v.id}-{i:04d}"] = e
    return indexed


def inventory(records, indexed):
    return dict(sources=[v.summary() for v in records.values()],
                source_metadata={x:sha((HERE / x / "sources.json").read_bytes()) for x in ("gp","tb")},
                stride=moments.stride_for(v.duration for v in records.values()),
                cells=len(indexed), frames=sum(len(e.slots) for e in indexed.values()),
                captions=sum(bool(e.text) for e in indexed.values()),
                excerpts=sum(bool(e.excerpt) for e in indexed.values()),
                grid_hash=signature({k:asdict(e) for k,e in indexed.items()}))


def dense(records):
    return [s for v in records.values() for s in segments.windows(v.id, v.duration, v.cues)]


if __name__ == "__main__":
    data = recordings()
    print(json.dumps(inventory(data, cells(data)), indent=2))
