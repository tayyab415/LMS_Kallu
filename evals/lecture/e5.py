"""Pinned optional text comparison. No network except the explicit installation command."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
CACHE=ROOT/".local"/"lecture"/"e5"
MODEL="Xenova/multilingual-e5-small"
REVISION="761b726dd34fb83930e26aab4e9ac3899aa1fa78"
FILES={
    "tokenizer.json":(17_082_730,"0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"),
    "onnx/model_int8.onnx":(118_054_593,"4d24e2bc01a447951524466ef533e52944bf48509e6552810bcee1a2711cb02c")
}


def install(check):
    from scripts.setup_search import ensure_file
    for file,(size,digest) in FILES.items():
        ensure_file(file,size,digest,check,root=CACHE,model=MODEL,revision=REVISION)


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=2
        opts.inter_op_num_threads=1
        opts.enable_cpu_mem_arena=False
        self.graph=ort.InferenceSession(str(CACHE/"onnx/model_int8.onnx"),sess_options=opts,
                                        providers=["CPUExecutionProvider"])
        self.tok=Tokenizer.from_file(str(CACHE/"tokenizer.json"))
        self.tok.enable_truncation(max_length=512)

    def encode(self,s):
        import numpy as np
        ids=np.array([self.tok.encode(s).ids],dtype=np.int64)
        # No padding. Keep the model's special tokens in the mean as specified.
        feed={"input_ids":ids,"attention_mask":np.ones_like(ids),"token_type_ids":np.zeros_like(ids)}
        inputs={item.name:feed[item.name] for item in self.graph.get_inputs()}
        vector=self.graph.run(["last_hidden_state"],inputs)[0][0].mean(axis=0)
        if vector.shape!=(384,) or not np.isfinite(vector).all() or np.linalg.norm(vector)<1e-6:
            raise ValueError("Unexpected E5 embedding")
        return vector/np.linalg.norm(vector)

    def query(self,s):
        return self.encode("query: "+s)

    def passage(self,s):
        return self.encode("passage: "+s)


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["install","check"])
    try:
        install(p.parse_args().action=="check")
    except Exception as e:
        raise SystemExit("E5 setup failed: "+type(e).__name__) from None
    print("Verified",sum(n for n,_ in FILES.values()),"bytes")
    encoder=Encoder()
    print("Smoke cosine",round(float(encoder.query("Which direction?")@encoder.passage("दिशा कौन सी है?")),4))
