"""Validate the sealed transfer sources. Exit 1 on any failure.

Checks shape (3 lessons x 2 chapters per file), unique ids, timing inside the video,
timed source URLs, 40-120 words per text, no prior-12 video ids, grading notes kept separate,
and (if the local cache exists) no 8-word run copied from the official English captions.
Writes integrity hashes to hashes.json.

    python3 -I evals/transfer/sources/validate.py
"""
import hashlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE.parents[2] / ".local" / "transfer" / "source-cache"
PRIOR = {"OA1OJrfpP20", "s2IuoytNhL4", "xAlWXV0nfvI", "Idzba9dV6Hc", "lWBQWk4NjLU", "I1svK4H6vrk",
         "fNk_zzaMoSs", "k7RM-ot2NWY", "kYB8IZa5AuE", "XkY2DOUCWMU", "rHLEWRxRGiM", "Ip3X9LOh2dk"}
errors, ids = [], set()


def err(m):
    errors.append(m)


def words(x):
    return re.findall(r"[a-z]+", x.lower())


for name in ("gp", "threeblue"):
    mod = json.loads((HERE / f"{name}.json").read_text())
    if set(mod) != {"id", "title", "lessons"}: err(f"{name}: top keys {sorted(mod)}")
    if len(mod["lessons"]) != 3: err(f"{name}: {len(mod['lessons'])} lessons")
    for les in mod["lessons"]:
        if set(les) != {"id", "title", "source", "duration", "chapters"}: err(f"{les['id']}: keys")
        if les["id"] in ids: err(f"dup id {les['id']}")
        ids.add(les["id"])
        vid = re.search(r"v=([\w-]{11})", les["source"]).group(1)
        if vid in PRIOR: err(f"{les['id']}: reuses prior lesson {vid}")
        meta = CACHE / name / vid / "meta.json"
        if meta.exists():
            d = json.loads(meta.read_text())["duration"]
            if abs(d - les["duration"]) > 1: err(f"{les['id']}: duration {les['duration']} vs {d}")
        if len(les["chapters"]) != 2: err(f"{les['id']}: {len(les['chapters'])} chapters")
        prev_end = -1
        for c in les["chapters"]:
            if set(c) != {"title", "start", "end", "text", "visual", "source"}: err(f"{les['id']}: chapter keys")
            if not (0 <= c["start"] < c["end"] <= les["duration"]): err(f"{les['id']}: bad window")
            if c["start"] < prev_end: err(f"{les['id']}: overlapping windows")
            prev_end = c["end"]
            if c["source"] != f"https://www.youtube.com/watch?v={vid}&t={c['start']}s": err(f"{les['id']}: source url")
            n = len(c["text"].split())
            if not 40 <= n <= 120: err(f"{les['id']} {c['title']}: {n} words")
            if any(w in c for w in ("concept", "trap", "question")): err("grading notes leaked")
            print(f"{les['id']:7} {c['start']:>5}-{c['end']:<5} words={n:3} visual={'yes' if c['visual'] else 'no'}")
        if name == "threeblue":
            st = CACHE / "threeblue" / vid / "english_sentence_timings.json"
            if st.exists():
                cap = words(" ".join(r[0] for r in json.loads(st.read_text())))
                grams = {tuple(cap[i:i + 8]) for i in range(len(cap) - 7)}
                for c in les["chapters"]:
                    w = words(c["text"])
                    hit = [" ".join(w[i:i + 8]) for i in range(len(w) - 7) if tuple(w[i:i + 8]) in grams]
                    if hit: err(f"{les['id']}: copied run '{hit[0]}'")

files = ["gp.json", "threeblue.json", "grading-notes.json", "visuals.json", "build.py", "fetch.py",
         "tiles.py", "check.py", "validate.py", "NOTES.md"]
hashes = {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in files if (HERE / f).exists()}
man = CACHE / "manifest.json"
if man.exists():
    hashes["cache/manifest.json"] = json.loads(man.read_text())
(HERE / "hashes.json").write_text(json.dumps(hashes, indent=1) + "\n")
print("\n".join(errors) or "all checks passed")
sys.exit(1 if errors else 0)
