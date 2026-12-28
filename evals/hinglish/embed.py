"""Embed the rebuilt corpus and any query file with one encoder.

python3 -m evals.hinglish.embed MODEL corpus
python3 -m evals.hinglish.embed MODEL queries FIELD [FILE]
MODEL is one of the names in MODELS. Vectors are stored as float16 under .local/hinglish/vec/.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".local/hinglish"
VEC = OUT / "vec"
CHUNK = 1000

# name: (repo, pooling, query prefix, passage prefix)
MODELS = {
    "bge-m3": ("BAAI/bge-m3", "cls", "", ""),
    "me5-base": ("intfloat/multilingual-e5-base", "mean", "query: ", "passage: "),
    "me5-large": ("intfloat/multilingual-e5-large", "mean", "query: ", "passage: "),
}


def rows(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines()]


class Torch:
    def __init__(self, name):
        import torch
        sys.modules.setdefault("torchaudio", None)  # A broken local build must not block text models.
        from transformers import AutoModel, AutoTokenizer
        repo, self.pool, self.qp, self.pp = MODELS[name]
        self.torch = torch
        self.dev = "mps" if torch.backends.mps.is_available() else "cpu"
        self.tok = AutoTokenizer.from_pretrained(repo)
        self.model = AutoModel.from_pretrained(repo, torch_dtype=torch.float16).to(self.dev).eval()

    def encode(self, texts, query, batch=16):
        torch = self.torch
        texts = [(self.qp if query else self.pp) + t for t in texts]
        order = np.argsort([-len(t) for t in texts])
        out = np.zeros((len(texts), self.model.config.hidden_size), np.float16)
        t0 = time.time()
        for i in range(0, len(texts), batch):
            idx = order[i:i + batch]
            enc = self.tok([texts[j] for j in idx], padding=True, truncation=True, max_length=512,
                           return_tensors="pt").to(self.dev)
            with torch.no_grad():
                h = self.model(**enc).last_hidden_state.float()
            if self.pool == "cls":
                v = h[:, 0]
            else:
                m = enc["attention_mask"].unsqueeze(-1).float()
                v = (h * m).sum(1) / m.sum(1)
            v = torch.nn.functional.normalize(v, dim=-1)
            out[idx] = v.cpu().numpy().astype(np.float16)
            if i and (i // batch) % 100 == 0:
                print(f"{i}/{len(texts)} {time.time() - t0:.0f}s", flush=True)
        return out


class Gemma:
    """The encoder the learner app already ships (EmbeddingGemma 2, 4-bit ONNX)."""

    def __init__(self):
        from learning import encoding
        import onnxruntime as ort
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = 6
        self.enc = encoding.Encoder.__new__(encoding.Encoder)
        from tokenizers import Tokenizer
        self.enc.tok = Tokenizer.from_file(str(encoding.PATH / "tokenizer.json"))
        self.enc.tok.enable_truncation(max_length=512)
        self.enc.text = ort.InferenceSession(str(encoding.PATH / "onnx/model_q4.onnx"), sess_options=opt,
                                             providers=["CPUExecutionProvider"])
        self.enc.vision = None
        self.enc.cfg = json.loads((encoding.PATH / "config.json").read_text())

    def encode(self, texts, query, batch=1):
        out, t0 = [], time.time()
        for i, t in enumerate(texts):
            if query:
                out.append(self.enc.query(t))
            else:
                title, _, body = t.partition("\n")
                out.append(self.enc.document(title, body))
            if i and i % 500 == 0:
                print(f"{i}/{len(texts)} {time.time() - t0:.0f}s", flush=True)
        return np.array(out, np.float16)


def load(name):
    if name != "gemma" and name not in MODELS:
        # The saved table also has multilingual-e5-large-instruct and Qwen3-Embedding-0.6B.
        # Their vectors came from a Kaggle notebook that was deleted after the run.
        sys.exit(f"Unknown encoder {name!r}. This script can build: gemma, {', '.join(MODELS)}.")
    return Gemma() if name == "gemma" else Torch(name)


def passage(d, name):
    if name == "gemma":
        return d["title"] + "\n" + d["text"]
    return (d["title"] + "\n" + d["text"]).strip()


def main():
    name, what = sys.argv[1], sys.argv[2]
    VEC.mkdir(parents=True, exist_ok=True)
    model = load(name)
    if what == "corpus":
        # Resumable: vectors land in a memory-mapped file every CHUNK passages.
        docs = rows(OUT / "corpus.jsonl")
        part, mark = VEC / f"{name}.corpus.partial.npy", VEC / f"{name}.corpus.count"
        done = int(mark.read_text()) if mark.exists() and part.exists() else 0
        t0 = time.time()
        for i in range(done, len(docs), CHUNK):
            v = model.encode([passage(d, name) for d in docs[i:i + CHUNK]], False)
            if i == 0:
                table = np.lib.format.open_memmap(part, "w+", np.float16, (len(docs), v.shape[1]))
            else:
                table = np.load(part, mmap_mode="r+")
            table[i:i + len(v)] = v
            table.flush()
            del table
            mark.write_text(str(i + len(v)))
            print(f"saved {i + len(v)}/{len(docs)} {time.time() - t0:.0f}s", flush=True)
        part.rename(VEC / f"{name}.corpus.npy")
        mark.unlink()
    else:
        field = sys.argv[3]
        path = sys.argv[4] if len(sys.argv) > 4 else OUT / "queries.jsonl"
        qs = rows(path)
        v = model.encode([q[field] for q in qs], True)
        np.save(VEC / f"{name}.q.{field}.npy", v)
        print(v.shape)


if __name__ == "__main__":
    main()
