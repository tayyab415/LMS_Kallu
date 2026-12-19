"""Generate a small, inspectable practice bank for offline use. Explicitly billable."""
import argparse
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from learning import provider, tutor

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/"content/catalog.json"
BANK = ROOT/"content/study.json"
LEDGER = ROOT/".local/content-receipts.jsonl"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true",required=True)
    p.add_argument("--opencode",action="store_true")
    p.add_argument("--limit",type=int,default=2)
    args=p.parse_args()
    if not 1<=args.limit<=108:
        raise SystemExit("Use 1 to 108 requests")
    bank=json.loads(BANK.read_text()) if BANK.exists() else {}
    ledger=LEDGER
    todo=[(l,i,k) for c in json.loads(SOURCE.read_text()) for l in c["lessons"]
          for i in range(len(l["chapters"])) for k in ("quiz","explain")
          if f"{l['id']}.{i}.{k}" not in bank][:args.limit]
    client=provider.Luna(provider.credential(opencode=args.opencode),limit=args.limit,timeout=45)
    stop=threading.Event()
    def build(task):
        l,i,kind=task
        code=f"{l['id']}.{i}.{kind}"
        if stop.is_set():return code,None,{"status":"cancelled"}
        try:
            item,receipt=tutor.generate(l,l["chapters"][i]["end"],i,kind,client)
        except provider.ModelError as err:
            item,receipt=None,{"status":"error","reason":str(err)}
            if "HTTP" in str(err):stop.set()
        return code,item,receipt
    ledger.parent.mkdir(exist_ok=True)
    digest=hashlib.sha256(Path(tutor.__file__).read_bytes()).hexdigest()
    with ThreadPoolExecutor(max_workers=3) as pool, ledger.open("a") as dest:
        for code,item,receipt in pool.map(build,todo):
            print(json.dumps({"key":code,"generator":digest,"receipt":receipt}),file=dest,flush=True)
            if item:
                bank[code]=item
                temp=BANK.with_suffix(".partial")
                temp.write_text(json.dumps(bank,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
                temp.replace(BANK)
            print(code,receipt["status"],flush=True)
    print(f"{len(bank)} items")


if __name__=="__main__":main()
