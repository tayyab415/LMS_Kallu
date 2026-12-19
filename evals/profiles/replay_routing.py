"""Regression on previously scored worlds. Does current catalogue adaptation change the ranking?"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from learning import routing, suggestions
from . import rank


def replay():
    if rank.fingerprint()!=rank.load(rank.LOCK)["files"]:
        raise ValueError("The original ranker changed")
    frozen=rank.load(rank.FINAL)
    result=Counter()
    hashes=[]
    for i,expected in enumerate(frozen["worlds"]):
        wc,pc=rank.config(i)
        w=rank.world.build_world(wc)
        learners=rank.population.build_population(w,pc)
        if (w.fingerprint()!=expected["world"] or
                rank.population.population_fingerprint(learners)!=expected["population"]):
            raise ValueError("Different catalogue or learner history")
        records=[]
        for sample in learners:
            state=sample["state"]
            old=suggestions.recommend(w.catalog,state)
            new=routing.recommend(w.catalog,state)
            result["learners"]+=1
            result["rank_changes"]+=int(old!=new)
            records.append([old,new])
            if new:
                hidden=dict(state,hidden=[new[0]])
                result["hidden_leaks"]+=int(new[0] in routing.recommend(w.catalog,hidden))
            for case in sample["contexts"]:
                course=w.course_index[case["course"]]
                args=course,state,case["budget"]
                path=routing.plan(*args,catalog=w.catalog)
                result["routes"]+=1
                result["route_changes"]+=int(path!=suggestions.plan(*args,catalog=w.catalog))
                records.append(path)
        hashes.append(sha256(rank.dumps(records).encode()).hexdigest())
    result=dict(result)
    return dict(counts=result,predictions=hashes,ranking=rank.digest(rank.FINAL),
                adaptation=rank.digest(Path(routing.__file__)))


if __name__=="__main__":
    data=replay()
    path=Path(__file__).with_name("routing-replay.json")
    if sys.argv[1:]==["--save"]:
        rank.save(path,data)
    elif sys.argv[1:] or data!=json.loads(path.read_bytes()):
        raise SystemExit("Routing comparison changed")
    print(data["counts"])
