"""Reviewed content loaded locally. Keep keys and wrong-choice notes server-side."""
import json

from .learner import LESSONS, ROOT, external


def _read(name):
    return json.loads((ROOT/"content"/(name+".json")).read_bytes())


def _bank(name, updates):
    questions=_read(name)
    for key,fields in updates[name].items():
        if not fields.keys() <= {"question","choices","explanation"}:
            raise ValueError(f"Unexpected edit to {key}")
        questions[key].update(fields)
    return questions


_revisions=_read("clarifications")
BANK=_bank("study",_revisions)
RECHECKS=_bank("recheck",_revisions)
LATER=_read("later")
FEEDBACK=_read("feedback")

# Questions for the real lectures stay in one separate file, like their catalogue.
if any(external(l) for l in LESSONS.values()):
    for _bank,_extra in zip((BANK,RECHECKS,LATER,FEEDBACK),
                            (_read("lecture-bank")[k] for k in ("study","recheck","later","feedback"))):
        if _bank.keys() & _extra.keys():
            raise ValueError("A lecture question reuses an existing key")
        _bank.update(_extra)


def note(lid, topic, variant, choice):
    """A note is specific to an exact wrong choice in a prepared version."""
    key=f"{lid}.{topic}.quiz"
    if type(choice) is int and 0<=choice<3 and variant in (0,1):
        return FEEDBACK[key][variant][choice]
    return None
