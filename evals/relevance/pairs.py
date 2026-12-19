"""Read the same query with each candidate caption. Private local experiment."""
from pathlib import Path
import numpy as np

from evals.pause import data

REPO = "Horizon-Labs/multilingual-reranker-small"
REVISION = "71cee4be46041e0d204350b57189e5903fe735e1"
FILES = {"tokenizer.json":"7925f638b5444897efe3b4608eed56c1652f0ed39c2662c8302de1bc264c6088",
         "onnx/model_quantized.onnx":"f913154682468bfe92d6a7e02ed4e994e548c112fddc74452b573b17c949046e"}
HOME = data.ROOT / ".local/relevance/model"


def check(folder):
    if any(data.digest(Path(folder)/name)!=value for name,value in FILES.items()):
        raise ValueError("Reranker file does not match the pinned revision")


class Pairs:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        check(HOME)
        self.tokenizer = Tokenizer.from_file(str(HOME/"tokenizer.json"))
        self.tokenizer.enable_truncation(384, strategy="only_second")
        self.tokenizer.enable_padding(pad_id=0,pad_token="<pad>")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(HOME/"onnx/model_quantized.onnx"), options,
                                            providers=["CPUExecutionProvider"])

    def logits(self, question, passages):
        if not passages:
            return [],0
        batch = self.tokenizer.encode_batch([(question,p) for p in passages])
        scores, = self.session.run(["logits"], {
            "input_ids":np.array([x.ids for x in batch],dtype=np.int64),
            "attention_mask":np.array([x.attention_mask for x in batch],dtype=np.int64)})
        if scores.shape!=(len(passages),1) or not np.isfinite(scores).all():
            raise ValueError("Missing or invalid scores")
        return scores[:,0].tolist(),sum(bool(x.overflowing) for x in batch)


def shortlist(collection, vector, lesson, at):
    """Exceptions on scope errors must not fall back to a search of all captions."""
    if not lesson or at is None:
        raise ValueError("Require both a recording and a time")
    view = collection.select(lesson,at)
    if not view.items:
        return []
    candidates = view.rank(view.cosine("gemma",vector)[0],k=6)
    if any(h.end>at or h.passage.lesson!=lesson for h in candidates):
        raise ValueError("A passage is outside the available evidence")
    return candidates


def compare(model, phrase, candidates):
    scores, clipped = model.logits(phrase,[hit.passage.text for hit in candidates])
    if len(scores)!=len(candidates) or not np.isfinite(scores).all():
        raise ValueError("Invalid number of scores or non-finite logit")
    return dict(periods=[[h.start,h.passage.at,h.end] for h in candidates],
                cosine=[float(h.score) for h in candidates],logit=scores,truncated=clipped)
