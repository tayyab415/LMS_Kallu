"""Rank available next steps. Hiding a suggestion never changes the lesson plan."""
from collections import Counter

from . import recommend as engine
from .recommend import plan, reason


def _candidates(catalog, state):
    """Use public subject tags for related courses, answer evidence for prerequisites."""
    courses={c["id"]:c for c in catalog if isinstance(c,dict) and isinstance(c.get("id"),str)}
    skills={key:set(engine._course_skills(c)) for key,c in courses.items()}
    subjects={key:set(engine._strs(c.get("skills"))) or skills[key] for key,c in courses.items()}
    source={l["id"]:key for key,c in courses.items() for l in engine._lessons(c)}
    interests=set(engine._strs(state.get("interests")))
    hidden=set(engine._strs(state.get("hidden")))
    evidence=engine._evidence(state,engine._index(courses.values()))

    # At most one vote per recent course. Duplicated events and seeking
    # through a video cannot keep adding votes to a subject.
    recent=engine._activity(state, source) if state.get("signals",True) else {}
    visits=dict.fromkeys(source[lid] for lid in recent)
    weights=Counter()
    total=0.
    for index,cid in enumerate(visits):
        weight=.5**index
        total+=weight
        for subject in subjects[cid]:
            weights[subject]+=weight

    for cid,base,foundation in engine._context(catalog,state):
        if cid in hidden:
            continue
        lessons=engine._lessons(courses[cid])
        hits=skills[cid] & interests
        tags=subjects[cid]
        requirements=[set(engine._strs(l.get("requires"))) for l in lessons]
        related=tags.union(*requirements)
        overlap=sum(weights[x] for x in sorted(related))/(total or 1.)
        ready=sum(req<=evidence["met"] and l.get("skill") not in evidence["shown"]
                  for req,l in zip(requirements,lessons))/len(lessons)
        # A directly chosen subject should compete with an old pattern.
        # Give a smaller bonus when the learner can start more of the course.
        score=base + 3 * (len(hits)+overlap)/len(tags) + ready
        yield cid,(score,foundation,hits)


def recommend(catalog,state,k=3):
    try:
        k=max(0,int(k))
    except (TypeError,ValueError,OverflowError):
        k=3
    if not k:
        return []
    state=engine._dict(state)
    if state.get("signals") is False:
        state=dict(state, activity=[])
    choices=dict(_candidates(engine._list(catalog),state))
    covered=set()
    result=[]
    while choices and len(result)<k:
        def priority(cid):
            score,foundation,hits=choices[cid]
            # After the first result, give room to a second chosen subject.
            return round(score + (.7*len(hits-covered) if result else 0.),8),foundation
        best=max(choices,key=priority)
        result.append(best)
        covered.update(choices.pop(best)[2])
    return result
