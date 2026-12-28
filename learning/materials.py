"""Reviewed content loaded locally. Keep keys and wrong-choice notes server-side."""
import hashlib
import json
import re

from .learner import CATALOG, LESSONS, ROOT, external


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


HI={}


def load_hindi(folder=ROOT/"content"):
    """Optional translations. A missing or unreadable file leaves that part in English."""
    for name in ("catalog","study","recheck","later","feedback"):
        try:
            found=json.loads((folder/(name+".hi.json")).read_bytes())
        except (OSError,ValueError,RecursionError):
            found=None
        HI[name]=found if isinstance(found,dict) else {}


load_hindi()


def pairing(*parts):
    """Names these texts together. None when one of them is not text that can be written out."""
    try:
        return hashlib.sha256(json.dumps(parts,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:16]
    except (TypeError,ValueError,RecursionError):
        return None


# A translation is read by position: the English answer number picks the Hindi choice, and a note
# belongs to the choice with its number. So each one counts only as the pair that was checked:
# this English item with this translation. Rebuild either side and the item is served in English
# until the translation has been checked against it and this list written again.
def _checked_list(folder=ROOT/"content"):
    """A missing or unreadable list checks nothing, so everything on it is served in English."""
    try:
        found=json.loads((folder/"translated.json").read_bytes())
    except (OSError,ValueError,RecursionError):
        found=None
    return found if isinstance(found,dict) else {}


TRANSLATED=_checked_list()


def checked(key, pair):
    """Whether this pair is the one on the list under that key."""
    return isinstance(pair,str) and TRANSLATED.get(key)==pair


def entry_pair(lesson):
    """Names a lesson's English entry question together with its translation. None without both."""
    hindi=HI["catalog"].get("lessons")
    hindi=hindi.get(lesson["id"]) if isinstance(hindi,dict) else None
    hindi=hindi.get("diagnostic") if isinstance(hindi,dict) else None
    english=lesson.get("diagnostic")
    if hindi is None or english is None:
        return None
    return pairing([english.get(k) for k in ("question","choices","answer","explanation")],hindi)


def _same_shape(english, hindi):
    if isinstance(english,str):
        return isinstance(hindi,str) and bool(hindi.strip())
    return (isinstance(english,list) and isinstance(hindi,list) and len(english)==len(hindi)
            and all(_same_shape(a,b) for a,b in zip(english,hindi)))


def _merge(english, hindi, fields):
    """Take each translated field that has the English field's shape. Keys never change."""
    hindi=hindi if isinstance(hindi,dict) else {}
    return {**english, **{k:hindi[k] for k in fields if k in english and _same_shape(english[k],hindi.get(k))}}


def item(name, key, source, lang):
    """A prepared question or explanation from study, recheck or later, in the learner's language."""
    if lang!="hi":
        return source
    return _merge(source,HI[name].get(key),("question","choices","explanation","quote","steps"))


def lesson_text(lesson, lang):
    # Lecture lessons have no translation and no entry question.
    if lang!="hi" or lesson["id"] not in LESSONS:
        return lesson
    hindi=HI["catalog"].get("lessons")
    hindi=hindi.get(lesson["id"]) if isinstance(hindi,dict) else None
    hindi=hindi if isinstance(hindi,dict) else {}
    chapters=hindi.get("chapters")
    chapters=chapters if isinstance(chapters,list) else []
    out=_merge(lesson,hindi,("title","summary"))
    out["chapters"]=[_merge(ch,chapters[i] if i<len(chapters) else None,("title","text","visual"))
                     for i,ch in enumerate(lesson["chapters"])]
    # Marked by the English answer number, so the translation counts only as the checked pair.
    paired=checked("entry/"+lesson["id"],entry_pair(lesson))
    out["diagnostic"]=_merge(lesson["diagnostic"],hindi.get("diagnostic") if paired else None,
                             ("question","choices","explanation"))
    return out


# Subject tags in Hindi, in the form that goes before में. Course and lesson names come from the Hindi catalogue.
SUBJECTS={"astronomy":"खगोल विज्ञान","data":"आँकड़ों","geography":"भूगोल","light":"प्रकाश",
          "photography":"फ़ोटोग्राफ़ी","weather":"मौसम"}
_READY="शुरू करने के लिए ज़रूरी तैयारी आपके पास है।"
_FIRST=(r"It helps to cover (.+) first\.","पहले {} पूरा कर लेना मददगार होगा।")
# The sentences the course ranker writes, each with its Hindi form. The ranker itself stays as it is.
REASONS=[
    (r"Matches your interest in (.+?)\.","यह आपकी {} में रुचि से मेल खाता है।"),
    (r"Covers (.+), which you need for (.+)\.","इसमें {} शामिल है, जो {} के लिए ज़रूरी है।"),
    (r"Practise (.+) again with a different example\.","{} का अभ्यास एक अलग उदाहरण के साथ दोबारा करें।"),
    (r"Builds on (.+), which you have shown you know\.","यह {} पर आगे बढ़ता है, जो आप दिखा चुके हैं कि आपको आता है।"),
    (r"Builds on (.+), which you have already covered\.","यह {} पर आगे बढ़ता है, जो आप पहले ही पढ़ चुके हैं।"),
    (r"Follows on from (.+)\.","यह {} के बाद का अगला कदम है।"),
    (r"Close to your interest in (.+?)\.","यह आपकी {} में रुचि के क़रीब है।"),
    (r"Start with (.+)\.","{} से शुरू करें।"),
    (r"You can start here\.","आप यहीं से शुरू कर सकते हैं।"),
    (r"Teaches (.+?)\.","इसमें {} सिखाया जाता है।"),
    (r"You have what you need to start\.",_READY),
    _FIRST,
]


def _names():
    """English course title, lesson title or subject tag -> its Hindi name."""
    hindi=HI["catalog"]
    courses=hindi.get("courses") if isinstance(hindi.get("courses"),dict) else {}
    lessons=hindi.get("lessons") if isinstance(hindi.get("lessons"),dict) else {}
    names=dict(SUBJECTS)
    for c in CATALOG:
        for english,found in [(c["title"],courses.get(c["id"]))]+[(l["title"],lessons.get(l["id"])) for l in c["lessons"]]:
            if isinstance(found,dict) and isinstance(found.get("title"),str) and found["title"].strip():
                names[english.casefold()]=found["title"]
    return names


def reason_text(reason, fallback=""):
    """A recommendation reason in Hindi. An unknown sentence gives the fallback, never English."""
    names=_names()
    def one(sentence):
        for pattern,hindi in REASONS:
            found=re.fullmatch(pattern,sentence)
            if found and all(g.casefold() in names for g in found.groups()):
                return hindi.format(*(names[g.casefold()] for g in found.groups()))
    whole=one(reason)
    if whole:
        return whole
    # Two sentences: the reason, then whether the learner is ready to start.
    for tail in (r"You have what you need to start\.",_FIRST[0]):
        found=re.fullmatch(r"(.+?\.) ("+tail+")",reason)
        parts=found and [one(found[1]),one(found[2])]
        if parts and all(parts):
            return " ".join(parts)
    return fallback


def preview_text(lesson, topic, preview, lang):
    """The search result's line of evidence. Hindi has no narration index, so it gets the
    Hindi section text (or what is on screen) as a summary, marked as such."""
    if not preview or lang!="hi" or lesson["id"] not in LESSONS:
        return preview and {**preview,"lang":"en","summary":False}
    english,hindi=lesson["chapters"][topic],lesson_text(lesson,lang)["chapters"][topic]
    field="visual" if preview.get("source")=="visual" else "text"
    if hindi[field]==english[field]:
        return {**preview,"lang":"en","summary":False}
    return {"source":preview.get("source"),"text":hindi[field],"lang":"hi","summary":True}


def state_text(state, lang):
    """Translate the dashboard in place, after routing has run on the English catalogue."""
    if lang!="hi":
        return state
    courses=HI["catalog"].get("courses")
    courses=courses if isinstance(courses,dict) else {}
    for c in state["courses"]:
        english=c["description"]
        c.update(_merge(c,courses.get(c["id"]),("title","description")))
        if c["reason"] and c["description"]!=english:
            # A sentence with no Hindi form gives way to the Hindi description. A course
            # with no translation keeps its English reason.
            c["reason"]=reason_text(c["reason"],c["description"])
        for l in c["lessons"]:
            if l["id"] not in LESSONS:
                continue
            hindi=lesson_text(LESSONS[l["id"]],lang)
            l["title"]=hindi["title"]
            for ch,translated in zip(l["chapters"],hindi["chapters"]):
                ch.update({k:translated[k] for k in ("title","text","visual")})
    for row in state["review"]["open"]+state["review"]["due"]:
        if row["lesson"] in LESSONS:
            row["title"]=lesson_text(LESSONS[row["lesson"]],lang)["chapters"][row["topic"]]["title"]
    return state


def note(lid, topic, variant, choice, lang="en"):
    """A note is specific to an exact wrong choice in a prepared version."""
    key=f"{lid}.{topic}.quiz"
    if type(choice) is int and 0<=choice<3 and variant in (0,1):
        english=FEEDBACK[key][variant][choice]
        if lang=="hi" and english is not None:
            try:
                hindi=HI["feedback"][key][variant][choice]
            except (LookupError,TypeError):
                hindi=None
            if isinstance(hindi,str) and hindi.strip():
                return hindi
        return english
    return None
