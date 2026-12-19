"""One smaller variation on the paired exercise. Only used for advance editorial work."""
from . import author

WRITE = author.WRITE + """

For this pair build TWO short comparisons. Work with small concrete cases.
Quiz: build a plausible wrong rule that would work on the teacher's original example.
Choose a new setting where the wrong rule and the true one would disagree. Ask which
observation could distinguish them or which correction fixes the wrong prediction.
Another useful task asks which proposal fits two different clues. Design two believable
distractors, each fitting one clue but failing the other. Avoid giving away the answer
with a sign, unit or word from the question. Check that only one answer is possible.
Example: teach through a DIFFERENT comparison. Set two cases side by side. Change one
assumption or test the claim at a boundary. Give enough information to work out a
concrete difference from the evidence. No more than two simple values in this case.
The teacher has only three short sentences to work with. If your case needs several
formulas or a long description, simplify it. A sharp counterexample is often enough.
Keep the comparison meaningful. Do not change the numerical values alone."""

SOLVE = author.REVIEW + """

Your three captions solve the case under 'example'. Do not use the original lecture's
example in its place. Preserve its key comparison, with explicit new givens. Work it, then
resolve it. Avoid recapping the video. For instance, if the evidence concerns subtracting
breaks from paid time, a complete answer might be:
'One shift lasts eight hours with an unpaid hour. Another lasts seven without breaks.' /
'The first shift pays for eight minus one, or seven hours.' /
'Both pay seven hours. Comparing shift lengths alone would favour the first.'
Do not copy this example. Shorten notation where needed. Each caption must still be under
16 words. A first line with a complete claim can be shorter than a question. End with
what the numbers or observation rule out. For the quiz reject actual ambiguity or
a missing premise, not merely the presence of a tempting distractor."""


class Brief:
    def __init__(self, engine):
        self.engine = engine

    def request(self, instructions, payload, schema, *, name, tokens):
        prompt = {"design":WRITE, "edit":SOLVE}[name]
        return self.engine.request(prompt, payload, schema, name=name, tokens=9000)


def prepare(lesson, at, topic, engine):
    return author.author(lesson,at,topic,Brief(engine))
