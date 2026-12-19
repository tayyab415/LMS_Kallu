"""Editorial examples for the developer test set, written after reviewing the frozen answers.

These are worked solutions for inspection, never targets for rerunning the
original experiment. Each one uses a single previously annotated time window.
"""
from __future__ import annotations

from .corpus import catalog
from learning.tutor import valid, source


def example(topic, evidence, question, choices, answer, why, steps):
    return dict(topic=topic,quote=evidence,question=question,choices=choices,answer=answer,
                explanation=why,steps=steps)


EXAMPLES = {
    "gp-01": example(0,
        "after solving in the s-world you must take the inverse to get the final answer",
        "A sensor signal has transform 2F(s) − G(s). F and G come from f and g. What should the display show over time?",
        ["2f(t) − g(t)", "2F(s) − G(s)", "f(t) − 2g(t)"],0,
        "Undo the transform to get the time signal. The multiplier two belongs to the first signal. Stopping at F and G leaves the display in the wrong variable.",
        ["The display needs a value for each time t.",
         "The two transforms keep their original weights, plus two and minus one.",
         "Apply the inverse. The time signal keeps those weights too."]),
    "gp-02": example(0,
        "using e^(−at) instead shifts s to s + a.",
        "Suppose F(s) = s/(s² + 1). The original signal is multiplied by e^(−2t). Which expression correctly updates both appearances of s?",
        ["(s−2)/((s−2)² + 1)", "(s+2)/((s+2)² + 1)", "s/((s+2)² + 1)"],1,
        "A negative exponent moves the argument to s + 2. The rule applies to the entire function. Leaving s unchanged on top misses one substitution.",
        ["Mark both places where the original formula uses s.",
         "For e^(−2t), replace each marked s with s + 2.",
         "Check the numerator as well as the squared term below."]),
    "gp-03": example(0,
        "L{f(t−a) H(t−a)} = e^(−as) F(s).",
        "A timer holds a signal at zero for two seconds, then starts the original signal from its beginning. Which factor multiplies F(s)?",
        ["e^(−2)", "e^(2s)", "e^(−2s)"],2,
        "The delay is two, so its factor is e^(−2s). A constant e^(−2) would reduce the signal everywhere instead of delaying its start.",
        ["Before the two-second mark, the switch holds the output at zero.",
         "After the switch, read the original signal at t − 2.",
         "Keep s in the exponent. A constant multiplier cannot move a starting time."]),
    "gp-04": example(2,
        "applying −d/ds with the quotient rule gives L{t cos 2t} = (s²−4)/(s²+4)².",
        "Replace the decay e^(−t) with e^(−3t) in the integral of t cos 2t. Which calculation uses the new decay correctly?",
        ["(9 − 4) / (9 + 4)", "(9 − 4) / (9 + 4)²", "(4 − 9) / (9 + 4)²"],1,
        "Read the decay as s = 3. The squared denominator stays. Substituting after the negative derivative gives 5/169. Reversing the numerator would flip the sign.",
        ["Leave s free while taking the derivative. Substituting first removes the variable.",
         "The minus sign reverses the numerator. The denominator stays squared.",
         "Now set s to three. Five divided by thirteen squared gives 5/169."]),
    "gp-05": example(0,
        "For cos t / t the integral gives ½ log(u²+1) evaluated at ∞, which diverges",
        "A calculator returns a finite value for the cosine example when it stops at u = 100. What would show that the transform still fails?",
        ["The result grows without bound as the stopping point increases.",
         "The result is positive at u = 100.", "The result changes once when the stopping point moves."],0,
        "A finite cutoff only checks part of the integral. Even a converging integral can change with the cutoff. Here the logarithm keeps growing without a finite limit.",
        ["Stopping at a finite number always leaves out the tail here.",
         "Raise the cutoff and watch the logarithm keep growing.",
         "The lower limit subtracts a fixed number. It cannot cancel endless growth."]),
    "gp-06": example(2,
        "simplifies to (a sin at − b sin bt)/(a² − b²).",
        "For a = 2, b = 3 and t = π/6, someone gets 3/5 by dropping the first sine term. What is the corrected value?",
        ["3/5", "(3 + √3)/5", "(3 − √3)/5"],2,
        "The first angle is π/3, so twice its sine is √3. The second contribution is 3. Divide √3 − 3 by −5. Dropping the first term gives 3/5.",
        ["Work out both angles before taking either sine.",
         "The first contribution is √3. The second is three.",
         "The numerator and denominator are both negative, giving a positive answer near 0.254."]),
    "threeblue-01": example(0,
        "the first number moves along the x-axis (positive right, negative left)",
        "An arrow should end three squares left and two up from the origin. A robot follows [2, −3] instead. Which edit puts it on target?",
        ["Change both signs to get [−2, 3].", "Swap the entries to get [−3, 2].", "Change the first sign to get [−2, −3]."],1,
        "The horizontal move belongs first. Three left gives −3, then two up gives 2. Flipping both signs gives the right directions but the wrong distances.",
        ["Read the horizontal instruction first, even if you drew the vertical one first.",
         "A leftward move gives a negative first coordinate.",
         "Check the endpoint. Reversing both signs fixes the directions but misses the distances."]),
    "threeblue-02": example(0,
        "i-hat is the unit vector pointing right along x, j-hat the unit vector pointing up along y.",
        "A drawing uses the usual unit arrows. You want to keep the rightward move of [3, −2] and double only its downward move. Which combination works?",
        ["3i − 4j", "6i − 4j", "3i + 4j"],0,
        "Keep the horizontal coefficient three. Doubling the vertical coefficient gives −4. Doubling both coefficients would move the endpoint farther right as well.",
        ["Keep the first arrow fixed at three steps right.",
         "The second arrow points up. A negative weight sends us down.",
         "Double that weight alone. The endpoint moves straight down, keeping the same horizontal position."]),
    "threeblue-03": example(0,
        "Visually it is linear if lines stay lines and the origin stays fixed.",
        "A grid keeps its straight lines and spacing. Every point slides one square to the right. Why does this fail the test for a linear map?",
        ["Any movement of points rules out linearity.", "The horizontal lines must have curved.", "The origin has moved to [1, 0]."],2,
        "A translation can preserve every straight line and still move zero. One failed condition is enough. Linear maps can move other points.",
        ["Track the marked origin separately from the grid lines.",
         "Slide the whole grid right. Every line stays straight.",
         "The marked zero left its home. That single point rules out linearity."]),
    "threeblue-04": example(0,
        "A product is read right to left: the right matrix acts first",
        "A program applies shear S first, then rotation R. It stores the product SR. What should change to preserve the intended order?",
        ["Keep SR, since the program names S first.", "Use RS, with the shear on the right.", "Use SS, since the shear acts first."],1,
        "Follow an input vector. First it becomes Sv, then R acts on Sv. So RS applies the intended operations. SR would rotate first.",
        ["Choose one arrow and follow its tip through both operations.",
         "Shear first. Its output becomes the input to the rotation.",
         "Write the last operation on the left. Swapping the order can move the endpoint."]),
    "threeblue-05": example(0,
        "A 3D linear transformation is fixed by where they land; record those as the columns of a 3x3 matrix",
        "Only the image of the first basis vector changes, from [1, 0, 0] to [2, 3, 4]. Which entries must be replaced?",
        ["All three entries of the first column", "All three entries of the first row", "Just the top left entry"],0,
        "One image fills a column. All three of its coordinates changed, so three rows change within that one column. A single entry cannot record the new direction.",
        ["Start with one column for each of the three input directions.",
         "Record all three new coordinates down the first column.",
         "Read the other two columns back. Their directions have stayed exactly the same."]),
    "threeblue-06": example(4,
        "For a 2x2 matrix with entries a, b, c, d, the determinant is ad - bc.",
        "Two maps have diagonal entries 3 and 2. For one map b = c = 0. For the other b = 1 and c = 2. How do their determinants compare?",
        ["Both are 6.", "The second rises from 6 to 8.", "The second drops from 6 to 4."],2,
        "The diagonal product remains six. In the second map the other product is two. Subtracting it gives four. Adding it would give eight.",
        ["The first map makes a three by two rectangle.",
         "The new off-diagonal entries leave the diagonal product at six.",
         "Subtract their product, two. The new parallelogram covers four square units."]),
}


def items():
    selected=[]
    for course in catalog()[1:]:
        for lesson in course["lessons"]:
            key=lesson["id"]
            item=EXAMPLES[key]
            i=item["topic"]
            ch=lesson["chapters"][i]
            for kind,fields in (("quiz",("question","choices","answer","explanation")),("explain",("steps",))):
                answer=dict(supported=True,quote=item["quote"],**{k:item[k] for k in fields})
                assert not source(lesson,ch["end"]-.01,i)
                assert valid(answer,kind,source(lesson,ch["end"],i)), (key,kind)
            assert len(item["question"].split())<=32 and len(item["explanation"].split())<=36,key
            assert max(len(s.split()) for s in item["choices"])<=16
            assert max(len(s.split()) for s in item["steps"])<=15
            selected.append((lesson,ch,item))
    assert len(selected)==len(EXAMPLES)==12
    return selected


if __name__=="__main__":
    print(len(items()),"editorial examples validated against their source notes")
