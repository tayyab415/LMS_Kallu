"""Eighteen real lesson sources and independent review notes, for private testing only."""
from pathlib import Path
import json
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SELECT = ("phases","contours","prism","shutter","rain","rates")
# Application probes, never included in the model requests or indexed as evidence.
PROBES = [
    ("Distinguish how much of a ball is illuminated from what an observer can see.",
     "Use a sequence of observations to tell whether a bright fraction is growing or shrinking."),
    ("Find a path around a hill without gaining elevation.",
     "Choose a less demanding hike up a hillside using a drawing of it."),
    ("Predict what happens to a beam crossing into a different transparent substance.",
     "Choose which light could pass through glass without fanning into different colours."),
    ("Collect more light from a dim scene without adding a lamp.",
     "Change the exposure to capture a sharp photograph of a runner."),
    ("Identify where an approaching moist air mass first cools on a mountain.",
     "Choose a relatively dry place to camp on a ridge crossed by prevailing winds."),
    ("Decide whether a count is enough to compare groups of unequal sizes.",
     "Distinguish the share of people completing a task from the head count."),
]


def catalog():
    courses = json.loads((ROOT/"content/catalog.json").read_text())
    originals = {l["id"]:l for c in courses for l in c["lessons"]}
    mock = dict(id="mock",title="Everyday science",skills=["everyday-science"],lessons=[])
    for lid,probes in zip(SELECT,PROBES):
        l = originals[lid]
        # The sample is a cross-course survey, not the six full product paths.
        l["requires"]=[]
        for ch,probe in zip((l["chapters"][0],l["chapters"][-1]),probes):
            ch["concept"]=probe
        mock["lessons"].append(l)
    groups=[mock]+[json.loads((HERE/f"{name}.json").read_text()) for name in ("gp","threeblue")]
    all_ids=set()
    for c in groups:
        seen=set()
        assert len(c["lessons"])==6
        for lesson in c["lessons"]:
            assert lesson["id"] not in all_ids
            all_ids.add(lesson["id"])
            assert set(lesson["requires"])<=seen
            seen.add(lesson["skill"])
            prior_end=0
            for ch in lesson["chapters"]:
                assert prior_end<=ch["start"]<ch["end"]<=lesson["duration"]
                assert ch["text"] and ch["title"]
                prior_end=ch["end"]
                if c is not mock:
                    assert ch["source"].startswith("https://")
                    assert re.fullmatch(r"[\w-]{11}", lesson["video_id"])
                    assert ch["concept"] and ch["trap"]
    return groups


def cases(part):
    if part not in ("dev","final"):
        raise ValueError("Choose dev or final")
    for c in catalog():
        for n,l in enumerate(c["lessons"],1):
            if (n%2==1)!=(part=="dev"):
                continue
            for i in (0,len(l["chapters"])-1):
                for kind in ("quiz","explain"):
                    for early in (True,False):
                        key=f"{c['id']}.{n}.{i}.{kind}"
                        yield {"id":key+(".early" if early else ""),"group":c["id"],"lesson":l,
                               "topic":i,"at":l["chapters"][i]["end"]-int(early),
                               "kind":kind,"expect":"decline" if early else "answer"}
