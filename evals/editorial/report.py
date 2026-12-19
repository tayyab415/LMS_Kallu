"""Render review.md from ledger.json, changes.json and the original bank. Read-only outside this folder."""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
catalog = json.loads((ROOT / "content/catalog.json").read_text())
study = json.loads((HERE / "original.json").read_text())
changes = json.loads((HERE / "changes.json").read_text())
ledger = json.loads((HERE / "ledger.json").read_text())

# Ledger and proposals must agree: every non-keep verdict has a replacement and vice versa.
bad = [k for k in study if k not in ledger]
bad += [k for k, (v, _) in ledger.items() if (v == "keep") == (k in changes)]
bad += [k for k in ledger if k not in study]
if bad:
    sys.exit(f"ledger/changes mismatch: {sorted(set(bad))}")

LABEL = {"keep": "Keep", "minor": "Minor fix", "weak": "Revise (weak)", "major": "Revise (wrong or ambiguous)"}
totals = collections.Counter(v for v, _ in ledger.values())
by_kind = collections.Counter((k.rsplit(".", 1)[1], v) for k, (v, _) in ledger.items())


def show(item):
    if "steps" in item:
        return "\n".join(f"  {i + 1}. {s}" for i, s in enumerate(item["steps"])) + f"\n  quote: \"{item['quote']}\""
    lines = [f"  Q: {item['question']}"]
    lines += [f"  {'*' if i == item['answer'] else '-'} {c}" for i, c in enumerate(item["choices"])]
    lines += [f"  why: {item['explanation']}", f"  quote: \"{item['quote']}\""]
    return "\n".join(lines)


out = ["# Editorial review of the study bank", "",
       "Private reviewer ledger. Covers all 108 items in `original.json` (54 chapters x one quiz and one silent explainer).",
       "Each item was read against its own chapter's narration and diagram line in `content/catalog.json`.",
       "Proposed replacements are in `changes.json`, keyed like `study.json` with complete values. This is the initial review. The shipped edition also includes follow-up edits in `final-edits.json`.",
       "", "## Totals", "",
       "| Verdict | Quiz | Explainer | All |", "|---|---|---|---|"]
for v in ("keep", "minor", "weak", "major"):
    out.append(f"| {LABEL[v]} | {by_kind[('quiz', v)]} | {by_kind[('explain', v)]} | {totals[v]} |")
out.append(f"| **Total** | {sum(n for (k, _), n in by_kind.items() if k == 'quiz')} | "
           f"{sum(n for (k, _), n in by_kind.items() if k == 'explain')} | {sum(totals.values())} |")
q_changed = sum(1 for k in changes if k.endswith(".quiz"))
e_changed = len(changes) - q_changed
dist_before = collections.Counter(v["answer"] for v in study.values() if "answer" in v)
merged = {**study, **changes}
dist_after = collections.Counter(v["answer"] for v in merged.values() if "answer" in v)
out += ["", f"Replacements proposed: {len(changes)} ({q_changed} quizzes, {e_changed} explainers). Kept as is: {totals['keep']}.",
        f"Correct-answer position 0/1/2: before {dist_before[0]}/{dist_before[1]}/{dist_before[2]}, after {dist_after[0]}/{dist_after[1]}/{dist_after[2]}.",
        "", "Verdict meanings:",
        "- **Wrong or ambiguous**: more than one defensible key, a factual slip, information from a later chapter, or a stem that cannot be solved as written.",
        "- **Weak**: copied recall instead of transfer, throwaway or self-contradicting distractors, or an explainer step that restates the quote or negates the previous step.",
        "- **Minor fix**: correct and useful, but over a length cap, US spelling, or one loose word.",
        "", "## Patterns found", "",
        f"1. **Explainer step 3 is often a tautology.** The prompt asks 'what changes if one thing is different', and the model mostly negates step 2 ('If the opening is narrower, less light passes'). {by_kind[('explain', 'weak')]} of 54 explainers were rated weak, nearly all for this or a restated quote. Replacements use an extreme case, a link to the next idea, or a practical use.",
        f"2. **Quizzes copy the narration.** Most of the {by_kind[('quiz', 'weak')]} weak quizzes ask the quoted sentence back with new nouns (light mixing, clouds.0, prism.1, rotation.2). Replacements reverse the direction of reasoning (effect to cause) or add a constraint the learner must respect.",
        "3. **Ambiguous keys.** phases.1 (a thin sliver can also shrink), shutter.2 (two options reduce blur), baseline.1 (two true statements), eclipse.2 (a distractor true of solar eclipses), mixing.2 (beam colours never named).",
        "4. **Future information.** scale.0 uses multiplication from scale.1; bearing.0 needs east-of-north from bearing.1; mirror.0 needs angle of incidence from mirror.1; phases.1 relies on waxing direction from phases.2.",
        "5. **Duplicates.** scale.0.quiz and scale.1.quiz were the same problem (4 bars x 3 km).",
        "6. **Spelling.** US forms (color, colored, traveling, labeled, counterclockwise) in 7 items; all replaced. 'toward' is left where it is acceptable.",
        "7. **Safety.** No unsafe topics, people, brands or links in any item.",
        "", "## Checks run", "",
        "`python3 -I evals/editorial/validate.py` checks every proposed entry: same fields as the original entry, `topic` equals the chapter index, the quote is an exact span of this chapter's text or diagram line (complete sentence or at least 6 words), three distinct choices or steps, answer 0 to 2, question at most 32 words, choices at most 16, explanation at most 36, steps at most 15, the repo's own `learning/tutor.py` `valid()` accepts it, and no US-only spellings. It also re-checks the 38 entries left unchanged.",
        "Result at writing: all proposals pass; the merged bank has 0 entries over a limit (the original bank has 11).",
        "", "## What the validator cannot check", "",
        "- That each key is the only correct answer. I checked this by reading; the parent should re-read the 12 'wrong or ambiguous' rows.",
        "- Whether the film for each chapter shows exactly what the diagram line describes. I relied on the `visual` text.",
        "- Facts beyond the chapter that some replacements use as setting: the tree's shadow at sunset, condensation on a cold glass, a torch beam into water. These are standard school science.",
        "- bearing.2.quiz has a correct but counter-intuitive key (hold the map with its top facing behind you). Keep it only if that is wanted as a teaching point; otherwise swap tower and bridge so the top faces ahead.",
        "", "## Per-item verdicts", ""]

for course in catalog:
    out += [f"### {course['title']}", ""]
    for lesson in course["lessons"]:
        for i, ch in enumerate(lesson["chapters"]):
            out += [f"#### {lesson['id']}.{i}: {ch['title']}", "",
                    f"> {ch['text']}", ">", f"> Diagram: {ch['visual']}", ""]
            for kind in ("quiz", "explain"):
                key = f"{lesson['id']}.{i}.{kind}"
                verdict, note = ledger[key]
                out.append(f"**{key}**: {LABEL[verdict]}. {note}")
                out.append("")
                if key in changes:
                    out += ["```", "original:", show(study[key]), "proposed:", show(changes[key]), "```", ""]

(HERE / "review.md").write_text("\n".join(out) + "\n")
print(f"wrote review.md: {dict(totals)}; {len(changes)} replacements")
