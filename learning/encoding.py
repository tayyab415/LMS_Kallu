"""Optional on-device encoder. Inference reads local files only."""
import json
import subprocess
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

ROOT=Path(__file__).resolve().parents[1]
PATH=ROOT/".local/gemma"
REVISION="daa72c51243991dfcaf9f9137d2c573d8f7790c0"
MODEL="onnx-community/embeddinggemma-2-ONNX"
FILES=("config.json","processor_config.json","tokenizer.json","tokenizer_config.json",
       "onnx/model_q4.onnx","onnx/model_q4.onnx_data",
       "onnx/vision_encoder_quantized.onnx","onnx/vision_encoder_quantized.onnx_data")


def unit(v):
    n=np.linalg.norm(v)
    if not np.isfinite(n) or n < 1e-6:
        raise ValueError("Degenerate embedding")
    return v/n


def model(name):
    config=ort.SessionOptions()
    config.intra_op_num_threads=2
    config.inter_op_num_threads=1
    config.enable_cpu_mem_arena=False
    return ort.InferenceSession(str(PATH/"onnx"/name),sess_options=config,
                                providers=["CPUExecutionProvider"])


class Encoder:
    def __init__(self):
        self.tok=Tokenizer.from_file(str(PATH/"tokenizer.json"))
        self.text=model("model_q4.onnx")
        self.vision=None
        self.cfg=json.loads((PATH/"config.json").read_text())

    def encode(self,text="",features=None):
        empty=np.empty((0,512),np.float32)
        if features is None:
            ids=self.tok.encode(text).ids
        else:
            ids=[self.tok.token_to_id("<bos>"),self.cfg["boi_token_id"]]
            ids+=[self.cfg["image_token_id"]]*len(features)
            ids+=[self.cfg["eoi_token_id"],self.tok.token_to_id("<eos>")]
        ids=np.array([ids],np.int64)
        feed={"input_ids":ids,"attention_mask":np.ones_like(ids),
              "image_features":empty if features is None else features,
              "audio_features":empty,"video_features":empty}
        out=self.text.run(["sentence_embedding"],feed)[0][0]
        return unit(out)

    def similar(self,text):
        return self.encode("task: sentence similarity | query: "+text)

    def frame_tokens(self,film,seconds,*,crop_title=True):
        # 16:9 frame, 15 x 8 soft tokens. Cropping the heading keeps this
        # check about the picture. Pixel triples, x/y positions, 3x3 pooling.
        if self.vision is None:
            self.vision=model("vision_encoder_quantized.onnx")
        x,y=15*3,8*3
        seek = ["-ss",str(seconds)] if seconds else []
        crop = "crop=960:512:96:110," if crop_title else ""
        data=subprocess.check_output(["ffmpeg","-v","error",*seek,"-i",str(film),
            "-frames:v","1","-vf",f"{crop}scale={x*16}:{y*16}:flags=bicubic",
            "-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
        pixels=np.frombuffer(data,np.uint8).reshape(y,16,x,16,3)
        patches=pixels.transpose(0,2,1,3,4).reshape(1,y*x,-1).astype(np.float32)/255.
        pos=np.stack(np.meshgrid(np.arange(x),np.arange(y)),axis=-1).reshape(1,y*x,2).astype(np.int64)
        vision=self.vision.run(None,{"pixel_values":patches,"pixel_position_ids":pos})[0]
        if vision.shape != (x*y//9,512):
            raise ValueError(f"Wrong image features {vision.shape}")
        return vision

    def frame(self,film,seconds,*,crop_title=True):
        return self.encode(features=self.frame_tokens(film,seconds,crop_title=crop_title))

    def query(self,text):
        return self.encode("task: search result | query: "+text)

    def document(self,title,text):
        return self.encode("title: "+(title or "none")+" | text: "+text)

    def sequence(self,frames,text=""):
        # One ordered sequence in the video input. Never pool frames
        # into the image field or pass a text task prefix to a video.
        if not frames or any(x.ndim!=2 or x.shape[1]!=512 or not len(x) for x in frames):
            raise ValueError("Invalid sequence")
        cfg=self.cfg
        ids=[self.tok.token_to_id("<bos>")]
        for f in frames:
            ids.extend([cfg["boi_token_id"], *([cfg["video_token_id"]]*len(f)), cfg["eoi_token_id"]])
        if text:
            ids.extend(self.tok.encode(text,add_special_tokens=False).ids)
        ids.append(self.tok.token_to_id("<eos>"))
        if len(ids)>8192:
            raise ValueError("Clip exceeds the sequence limit")
        ids=np.array([ids],np.int64)
        empty=np.empty((0,512),np.float32)
        feed=dict(input_ids=ids,attention_mask=np.ones_like(ids),
                  video_features=np.concatenate(frames),image_features=empty,audio_features=empty)
        return unit(self.text.run(["sentence_embedding"],feed)[0][0])
