"""Seal line choices and create two permutations for relevance assessment."""
import argparse
import hashlib
import json
from pathlib import Path
import random

from learning import excerpts, find
from evals.discovery import run as searches

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / ".local/excerpts"
SEAL = HERE / "seal.json"
LINES = HERE / "lines.json"
READERS = ("a", "b")
CONTROLS = [
    ("phases.0", "How much of the Moon gets sunlight outside an eclipse?", [1]),
    ("trend.1", "किस मान में से कौन सा मान घटाना है?", [2]),
    ("prism.2", "Prism se bahar aayi akeli ray ka colour kya tha?", [2]),
    ("rates.1", "Which two counts gave the forty per cent result?", [1]),
    ("aperture.1", "Aperture ka number kis tarah ke number jaisa hai?", [0]),
    ("clouds.2", "बादल की बूँदें धूप का क्या करती हैं?", [1]),
    ("winds.1", "At what temperature does the fabric in the flag melt?", []),
    ("contours.0", "इस पहाड़ी की चोटी पर कितने घर हैं?", []),
    ("rotation.2", "Camera kis company ne banaya hai?", []),
    ("scale.0", "Which river is the map showing by the railway station?", []),
    ("shutter.1", "Lens change karne ke baad kaun sa filter lagana hai?", []),
    ("bearing.0", "इस नक्शे में नहर कितनी चौड़ी है?", []),
]


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def trials():
    prompts = read(searches.PROBES)
    decisions = read(HERE.parent / "profiles/search-flow.json")["panels"]["discovery"]["decisions"]
    for i,(p, outcome) in enumerate(zip(prompts,decisions,strict=True)):
        assert p["id"] == outcome["id"]
        groups = {}
        if p["targets"]:
            chosen = p["targets"][0]
            groups[chosen] = ["primary"]
            if chosen in outcome["library"]:
                groups[chosen].append("returned")
        if outcome.get("before"):
            groups.setdefault(outcome["before"][0],[]).append("earlier")
        if outcome["library"] and outcome["library"][0] not in p["targets"]:
            groups.setdefault(outcome["library"][0],[]).append("unlabelled")
        for key,flags in groups.items():
            yield dict(i=i, key=key, q=p["query"], flags=flags, kind=p["kind"])
    for key,query,expected in CONTROLS:
        yield dict(key=key, q=query, flags=["control"], expected=expected)


def mask(rows, reader):
    rng=random.Random("line-"+reader+"-181226")
    catalogue = find.CATALOGUE.read_bytes()
    source = excerpts.lines(catalogue)
    titles = {f'{l["id"]}.{i}': [l["title"], ch["title"]] for c in json.loads(catalogue)
              for l in c["lessons"] for i,ch in enumerate(l["chapters"])}
    order = list(range(len(rows)))
    rng.shuffle(order)
    labels = {}
    for ix in order:
        r = rows[ix]
        lines = source[r["key"]]
        permutation = list(range(len(lines)))
        rng.shuffle(permutation)
        tag = rng.randbytes(5).hex()
        assert tag not in labels
        labels[tag] = dict(ix=ix,order=permutation)
    packets = [dict(id=tag,q=rows[v["ix"]]["q"],titles=titles[rows[v["ix"]]["key"]],
                    lines=[source[rows[v["ix"]]["key"]][j][1] for j in v["order"]])
               for tag,v in labels.items()]
    blob="".join(json.dumps(x,ensure_ascii=False)+"\n" for x in packets).encode()
    return blob, labels


def prepare(rows):
    index=excerpts.Excerpts(read(LINES), find.CATALOGUE.read_bytes(), searches.first.REVISION)
    estimates = searches.queries(read(searches.PROBES),True)["query"]
    predictions = []
    for r in rows:
        if "expected" in r:
            continue
        k = r["key"]
        group = index.source[k]
        assert group[-1][0]=="visual" and all(s=="text" for s,_ in group[:-1])
        predictions.append(dict(id=r["i"],key=k,flags=r["flags"],kind=r["kind"],choices=dict(
            first=0, last=len(group)-2, visual=len(group)-1, selected=index.choose(k,estimates[r["i"]]))))
    paths = [Path(__file__),HERE/"PROTOCOL.md",HERE/"judge.py",LINES,find.CATALOGUE,searches.PROBES,
             searches.OUT, HERE.parent/"profiles/search-flow.json",ROOT/"learning/excerpts.py",
             ROOT/"learning/encoding.py",ROOT/"scripts/build_excerpts.py",ROOT/"learning/find.py"]
    packets={name:hashlib.sha256(mask(rows,name)[0]).hexdigest() for name in READERS}
    return dict(files={str(p.relative_to(ROOT)):digest(p) for p in paths},packets=packets,
                predictions=predictions,queries_sha256=digest(searches.CACHE))


def verify(replay=False):
    seal=read(SEAL)
    for name,sha in seal["files"].items():
        assert digest(ROOT/name)==sha, name
    rows = list(trials())
    if replay:
        assert prepare(rows)==seal
    for name in READERS:
        assert hashlib.sha256(mask(rows,name)[0]).hexdigest()==seal["packets"][name]
    return seal,rows


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seal",action="store_true")
    args=parser.parse_args()
    if not __debug__:
        parser.error("Assertions required")
    if args.seal:
        with SEAL.open("x") as f:
            json.dump(prepare(list(trials())),f,sort_keys=True,indent=2)
            f.write("\n")
    saved,rows=verify(replay=True)
    CACHE.mkdir(exist_ok=True,parents=True)
    for name in READERS:
        path=CACHE/(name+".jsonl")
        blob=mask(rows,name)[0]
        if not path.exists():
            path.write_bytes(blob)
        assert path.read_bytes()==blob
    print(len(rows),"rows per reader",len(saved["predictions"]),"cases", digest(SEAL))
