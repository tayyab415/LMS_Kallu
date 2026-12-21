"""Reviewed content loaded locally. Keep keys and wrong-choice notes server-side."""
import json

from .learner import ROOT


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


def note(lid, topic, variant, choice):
    """A note is specific to an exact wrong choice in a prepared version."""
    key=f"{lid}.{topic}.quiz"
    if type(choice) is int and 0<=choice<3 and variant in (0,1):
        return FEEDBACK[key][variant][choice]
    return None
