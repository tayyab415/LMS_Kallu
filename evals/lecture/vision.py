"""Apply the existing image encoder to complete thumbnail sheets, never to selected tiles."""
from __future__ import annotations

import argparse
import numpy as np
from PIL import Image

from learning import encoding
from . import timelines, prepare


def embed(encoder,image,grid=(21,12)):
    """28 pooled tokens, near the original 320 by 180 preview size."""
    if encoder.vision is None:
        encoder.vision=encoding.model("vision_encoder_quantized.onnx")
    w,h=grid
    image=image.convert("RGB").resize((16*w,16*h),Image.Resampling.BICUBIC)
    rgb=np.asarray(image,dtype=np.uint8).reshape(h,16,w,16,3)
    patches=rgb.transpose(0,2,1,3,4).reshape(1,w*h,-1).astype(np.float32)/255.
    coords=np.stack(np.meshgrid(np.arange(w),np.arange(h)),axis=-1).reshape(1,w*h,2).astype(np.int64)
    tokens=encoder.vision.run(None,{"pixel_values":patches,"pixel_position_ids":coords})[0]
    if tokens.shape!=(w*h//9,512):
        raise ValueError("Incorrect visual geometry")
    return encoder.encode(features=tokens)


def select(window,slots):
    """Require the entire storyboard time slot to be inside the window."""
    eligible=[s for s in slots if window.start<=s[0] and s[1]<=window.end]
    if eligible:
        return min(eligible,key=lambda pair:(abs((pair[0]+pair[1])/2-window.at),pair[0]))
    return None


def assemble(items,check=False,*,metal=False):
    """No scoring on partially cached recordings."""
    from . import previews
    info={c["lesson"]:c for c in timelines.coverage()}
    windows=prepare.grouped(items)
    encoder=None
    by_lesson={}
    duration=0.
    used={}
    frame_ids={}
    for lid,rows in windows.items():
        if not previews.complete(lid):
            by_lesson[lid]=np.zeros((len(rows),768),np.float32)
            used[lid]=0
            frame_ids[lid]=[None]*len(rows)
            continue
        frames=previews.frames(lid)
        interval=previews.interval(lid)
        end=info[lid]["duration"]
        pictures={(at,min(end,at+interval)):tile for at,tile in frames}
        if len(pictures)!=info[lid]["expected_frames"]:
            raise ValueError(f"Partial preview cache {lid}")
        selected=[select(prepare.segments.Segment(**s),pictures) for s in rows]
        unique=list(dict.fromkeys(slot for slot in selected if slot is not None))
        frame_ids[lid]=selected
        actual=[(slot,prepare.digest(pictures[slot].tobytes()),pictures[slot].size) for slot in unique]
        def compute(records):
            nonlocal encoder
            if encoder is None:
                encoder=encoding.Encoder()
                if metal:
                    from .metal import Tower
                    encoder.vision=Tower(21,12)
            for slot,_,_ in records:
                yield embed(encoder,pictures[slot])
        matrix,elapsed=prepare.features("preview-28-"+encoding.REVISION,{lid:actual},compute,768,check=check)
        duration+=elapsed
        table=dict(zip(unique,matrix))
        by_lesson[lid]=np.stack([table[slot] if slot else np.zeros(768,np.float32) for slot in selected])
        used[lid]=sum(slot is not None for slot in selected)
    return np.concatenate(list(by_lesson.values())),dict(windows=used,seconds=duration,
            frame_id_hash=prepare.signature(frame_ids),unique=sum(len(set(v)-{None}) for v in frame_ids.values()))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--metal",action="store_true")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    matrix,stats=assemble(prepare.recordings(),check=a.check,metal=a.metal)
    print("Frame features",matrix.shape,prepare.digest(matrix.tobytes()))
    print(stats)
