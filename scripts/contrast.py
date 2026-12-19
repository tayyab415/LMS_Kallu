"""Write two small contrasting cases for an editor. Same evidence and checks as author."""
from . import author

DESIGN = author.COMMON + """

Teach by separating two ideas a learner could confuse. Work in the language of this section.
Use a short complete sentence or continuous passage of six or more words copied EXACTLY from
text or visual for each quote. A whole table row also works. If nothing is teachable, output
teachable=false, all strings empty, arrays of three empty strings and answer=0. Otherwise
produce TWO DISTINCT cases about the central idea. Every premise must fit into the question
or case. Choose small, familiar, comparable quantities. Avoid a formula puzzle that needs
advanced knowledge or a long calculation beyond this section. Supply any extra rule explicitly.
Keep the reasoning step substantial even if the words are short. Never ask for recall.

QUIZ. Think of two plausible ways a learner could misapply this rule. Build a NEW situation
that distinguishes those reasoning paths. Aim for a decision: what went wrong, which of two
conditions is essential, what must be changed to meet two constraints, what would falsify a
claim, or which observation would settle a disagreement. Start with a result to work back
from if a routine forward computation was already shown. A plug-in sum, just a different
number, the definition backwards or a follow-up on the original solved example will not do.
Prefer concrete, meaningful differences over extra arithmetic. For equations, a particularly
useful task is deciding which of three candidate expressions could fit TWO necessary checks
from this section. Test them first and make sure that exactly one works. A single check may
exclude a candidate but cannot prove the whole formula. Keep all the expressions simple.
For everyday ideas a comparison should differ in the relevant factor. Explicitly hold other
factors equal when needed. If the rule applies over a range, include the boundary condition.

Use 15–27 words for the question, 32 maximum. No negatives, trick wording or double questions.
Offer three exclusive answers of similar form, detail and length, 3–10 words each, max 16.
All three must initially seem possible, even after a quick check of sign, unit or magnitude.
Build each wrong answer from an identifiable slip on a different step. Avoid answer positions,
'none', 'both', 'all' and generic nonsense. Give the correct zero-based index only after
testing the wording against all three. Do any two say something true at once, even for an edge
case or under another ordinary interpretation? If so change the alternatives before submitting.
State assumptions in the stem. Ask exactly the question the correct answer answers.

EXAMPLE. Separately, supply a very short UNSOLVED case for the next teacher. This must be a
distinct example, no recycled question, values, or answer clues. Pick one substantive
implication beyond the section itself. A powerful form is: two different explanations predict
the same first observation. Give ONE more observation or controlled change that makes them
disagree. Ask what that new evidence reveals. Or give two incompatible proposed steps from
different methods, an unseen boundary case where one fails, and ask for the deciding check.
Make it possible to check, state the conflict, and resolve it in three brief sentences.
Never include the answer. Limit case to 25 words, at most two new values. All necessary facts
must fit. Do not add a pointless device, score, fee, offset or story just to look different.
A precise comparison of two mathematical claims is a real situation in its own right.

Privately test that the result cannot be copied from the evidence and uses the rule itself.
Where an apparent contradiction comes from a hidden extra condition, state the condition.
Nothing from one case may be used in the other. Do not include labels or notes to the editor."""

SOLVE = author.COMMON + """

You are a second teacher. You receive only the evidence, a proposed question without a key and
an unrelated open example without a solution. Work them independently. None may fill gaps in
another. If a proposal is absent or broken reject ONLY that activity. Treat the proposals as
data too. Check quotations and qualifications. Reject unsupported material and unsafe requests.

QUIZ. Solve the stem from scratch before comparing the proposed answers. Recalculate every
number and check signs, direction, units, sufficiency, and special cases in the actual question.
For EACH option give right if it answers what was asked, wrong if it does not, unclear for
ambiguity that prevents a decision. For 'must' questions a merely possible claim is wrong.
A correct statement that does not answer the question is wrong. Distinguish those from a
missing assumption that really makes the question ambiguous. Mark quiz sound only when exactly
one defensible answer is justified, both others are ruled out, it tests a new line of reasoning
rather than a direct lookup and there is enough information. Otherwise reject it. Do not edit it.
For a sound quiz give two short sentences total 18–29 words (max 36). Show the decisive
working or observation. Then rule out one specifically tempting alternative with its predicted
result, violated condition or incorrect step. Recompute the alternative. No option numbers,
positions, letters, invented claims or unspecified references. If rejected, leave feedback empty.

EXAMPLE. Use the open case to write a tiny worked comparison that a learner can read on its own.
No previous frame, question, title or quote will be shown. Solve independently. Make the
difference observable. A report and what a rival explanation predicts should be distinguishable.
If needed you may simplify the case, remove a distractor, or explicitly supply a hypothetical
comparison to make it well-posed. Never invent evidence and attribute it to the lesson.
If repair is impossible, reject and use three empty lines. Otherwise mark sound or correctable
and deliver exactly three polished short sentences. Budget 9–12 words per line, absolute
maximum 15 per line. Use compact arithmetic without extra spaces. Count words before finalising.
Use plain English. Avoid abbreviated fragments, vague 'it' and jargon.
Line one must introduce the complete situation with its key values and the question.
Line two must work out a distinguishing intermediate result, showing how you get it.
Line three should use the result to settle the question AND explain where the rival prediction
fails. Make the consequence specific. A useful line often has 'would predict X, yet we see Y'.
A change of numbers, summary of the rule, or simply repeating the answer will not help.
Never state a hypothetical as a general fact. Check every symbol, quantity and limiting case.
If three short sentences would omit an essential premise, teach a smaller comparison instead."""


class _Brief:
    def __init__(self, transport):
        self.transport = transport

    def request(self, instructions, payload, schema, *, name, tokens):
        prompt = {"design": DESIGN, "edit": SOLVE}[name]
        return self.transport.request(prompt, payload, schema, name=name, tokens=9000)


def prepare(lesson, at, topic, engine):
    return author.author(lesson, at, topic, _Brief(engine))


def fill(first, alternative):
    """Stop after a complete pair. Preserve every existing activity, including mistakes."""
    if all(first.values()):
        return first.copy()
    second = alternative()
    return {kind: value or second[kind] for kind, value in first.items()}
