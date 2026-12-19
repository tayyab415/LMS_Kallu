"""Handwritten English sections. Use public time anchors and the captured video durations.

Print a count by default. With --write, create only the two lesson files.
"""

import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import CACHE, HERE, VIDEOS, WATCH, load, require

TITLES = {
    "gp": "Dr Gajendra Purohit · Probability Distribution and Its Important Results (lectures 5, 12 and 13)",
    "threeblue": "3Blue1Brown · Essence of calculus (chapters 3, 4 and 7)",
}
PREFIX = {"gp": "gps", "threeblue": "tbs"}

# Each pair of decimal seconds is the first caption start and last caption end.
# Previews have their own times in previews.json. See AUDIT.md for editorial decisions.
SECTIONS = {
    "gp": {
        5: (
            "The Poisson distribution",
            [
                (
                    "Poisson probabilities as a limit of binomial ones",
                    382.08,
                    617.36,
                    "Take a binomial count with n trials and success probability p. Let n grow while p shrinks, "
                    "keeping np equal to a fixed λ. Write C(n,x) as n(n − 1)…(n − x + 1)/x! and put p = λ/n. "
                    "Taking n^x out of the product leaves the factors 1, 1 − 1/n, …, 1 − (x − 1)/n, and each tends to 1. "
                    "The factor (1 − λ/n)^n tends to e^(−λ), while (1 − λ/n)^(−x) tends to 1. "
                    "What survives is P(X = x) = e^(−λ)λ^x/x! for x = 0, 1, 2, …, the Poisson probability.",
                    "At 420 s three limiting conditions are circled in green at the top of the board. By 510 s an expansion of the "
                    "factorials sits below the binomial formula. At 610 s a pink limit expression appears at the right edge.",
                ),
                (
                    "Two counts of defective items",
                    629.32,
                    813.48,
                    "The lecture uses a Poisson model with λ = np for counts of defective items. "
                    "Ten tools are sampled from a process in which 10% are defective, so λ = 10 × 0.1 = 1. "
                    "The chance of exactly two defectives is e^(−1) × 1²/2! = 1/(2e), roughly 0.18. "
                    "A box holds 200 fuses and 2% of fuses are defective, so λ = 200 × 0.02 = 4. "
                    "The chance of at most five defective fuses adds the Poisson terms for 0 through 5: "
                    "e^(−4)(1 + 4 + 16/2 + 64/6 + 256/24 + 1024/120) = (643/15)e^(−4), about 0.785.",
                    "At 630 s a printed example gives p = 0.1, λ = np = 10(0.1) = 1 and P(2) = 1/(2e), about 0.18. "
                    "From 740 s a second slide sets p = 2/100 = 0.02 and λ = 200(0.02) = 4 and writes P(X ≤ 5) as six terms. "
                    "By 810 s red handwriting along the top expands those terms.",
                ),
            ],
        ),
        12: (
            "The uniform distribution",
            [
                (
                    "Mean and variance on an interval",
                    266.72,
                    545.36,
                    "A uniform random variable on (a, b) has constant density 1/(b − a) inside the interval and 0 outside. "
                    "Its mean is the integral of x/(b − a) from a to b, which is (b² − a²)/[2(b − a)] = (a + b)/2, the midpoint. "
                    "For the variance, first find E(X²) = (b³ − a³)/[3(b − a)] = (a² + ab + b²)/3. "
                    "Subtract the squared mean (a + b)²/4. Over the common denominator 12 this leaves "
                    "(a² − 2ab + b²)/12 = (b − a)²/12. The standard deviation is its square root, (b − a)/√12.",
                    "At 290 s the heading asks for the mean and variance of a uniform distribution. "
                    "By 400 s the boxed result E(X) = (a+b)/2 sits at lower left. "
                    "By 540 s a bracketed calculation on the right ends in a fraction over 12.",
                ),
                (
                    "Probability of staying away from 1",
                    841.0,
                    1058.12,
                    "Let X be uniform on [−2, 2], so its density is 1/4 there. "
                    "The event |X − 1| ≥ 1/2 splits into two cases: X − 1 ≥ 1/2, meaning X ≥ 3/2, "
                    "or X − 1 ≤ −1/2, meaning X ≤ 1/2. Inside [−2, 2] these are the intervals [−2, 1/2] and [3/2, 2]. "
                    "Between 1/2 and 3/2 the event fails, so that stretch contributes nothing. "
                    "Integrating the density over the two pieces gives (5/2)(1/4) + (1/2)(1/4) = 5/8 + 1/8 = 3/4.",
                    "At 850 s the slide states the distribution on −2 ≤ X ≤ 2 and the event. "
                    "By 910 s red work below the density splits the absolute value into two branches. "
                    "Near 1050 s a column of handwritten steps on the left combines two integrals.",
                ),
            ],
        ),
        13: (
            "The exponential distribution",
            [
                (
                    "Repair times and a conditional probability",
                    532.08,
                    834.24,
                    "The repair time X, in hours, is exponential with rate λ = 1/2, so its density is (1/2)e^(−x/2) for x ≥ 0. "
                    "The chance that a repair takes more than 2 hours is the integral from 2 to infinity, e^(−1) = 1/e. "
                    "For a continuous variable, ≥ and > give the same probability. "
                    "For the conditional chance, P(X ≥ 10 | X ≥ 9) = P(X ≥ 10 and X ≥ 9)/P(X ≥ 9). "
                    "The joint event is just X ≥ 10, so the ratio is e^(−5)/e^(−9/2) = e^(−1/2) = 1/√e.",
                    "At 540 s the slide gives λ = 1/2 and states both parts. "
                    "Near 660 s an integral from 2 to infinity is written at upper left. "
                    "By 750 s the formula P(A∩B)/P(B) sits beside the circled parameter, and by 830 s "
                    "the lower left holds a ratio of exponentials.",
                ),
                (
                    "Call lengths with a three-minute mean",
                    1077.28,
                    1193.64,
                    "Telephone call lengths are exponential with mean 3 minutes. The mean of an exponential law is 1/λ, "
                    "so λ = 1/3 and the density is (1/3)e^(−x/3) for x ≥ 0. "
                    "The chance that a call ends within 3 minutes is the integral of that density from 0 to 3, which is 1 − e^(−1). "
                    "The chance that a call lasts between 3 and 5 minutes is the integral from 3 to 5, e^(−1) − e^(−5/3). "
                    "The lecture leaves both values in exponential form.",
                    "At 1080 s the slide gives a mean of 3 min and two parts. "
                    "By 1130 s the rate 1/3 and the density are written at the right. "
                    "Near 1150 s the first integral ends at lower left, and by 1190 s a second integral fills the upper left.",
                ),
            ],
        ),
    },
    "threeblue": {
        3: (
            "Derivative formulas through geometry",
            [
                (
                    "A growing square",
                    97.92,
                    278.98,
                    "Read x² as the area of a square with side x, and lengthen the side by a small amount dx. "
                    "The new area comes from two thin strips, each x by dx, plus a tiny corner square of area dx². "
                    "With x = 3 and dx = 0.01, the strips add 0.06 while the corner adds only 0.0001. "
                    "As dx shrinks, the corner becomes negligible next to dx, so the change in area is about 2x dx. "
                    "Dividing by dx gives the derivative 2x: a rate of 6 at x = 3 and 10 at x = 5. "
                    "On the parabola this is the tangent slope, which is zero at the origin.",
                    "At 110 s the parabola is graphed with a small inset near x = 2. "
                    "At 180 s a green square labelled x² has yellow strips on two sides and a small corner square. "
                    "At 200 s the sides read 3 and 0.01. By 250 s the label reads df = 2x dx, "
                    "and at 270 s the ratio reads df/dx = 2(3).",
                ),
                (
                    "Sine on the unit circle",
                    756.4,
                    1005.4,
                    "Let θ be an arc length walked counterclockwise on the unit circle from (1, 0). "
                    "Then sin θ is the height of the endpoint. Take a small further step dθ along the circle. "
                    "At that scale the arc is almost straight, so the step forms a tiny right triangle with hypotenuse dθ "
                    "and vertical side d(sin θ). This triangle is similar to the large one with hypotenuse 1 and angle θ "
                    "at the centre, and its own angle at the arc also equals θ. The vertical side is adjacent to that angle, "
                    "so d(sin θ)/dθ = cos θ. The graph agrees: sine rises through 0 and is flat at its peaks.",
                    "At 800 s the circle shows θ = 0.8 with a bracket marking sin(θ). "
                    "At 830 s the sine wave is drawn with a red tangent line at the origin. "
                    "From 930 s an inset magnifies a green triangle with sides dθ and d(sin(θ)). "
                    "At 1000 s a label compares a second wave to cosine.",
                ),
            ],
        ),
        4: (
            "Visualizing the product rule and the chain rule",
            [
                (
                    "A product as the area of a box",
                    251.52,
                    495.44,
                    "Take f(x) = sin(x)x² and picture a rectangle with width sin(x) and height x². "
                    "Nudging x by dx changes the width by d(sin x) and the height by d(x²). "
                    "The added area has a strip along the bottom of size sin(x) d(x²), a strip on the side of size x² d(sin x), "
                    "and a corner whose area shrinks like dx², which can be dropped. "
                    "Using d(x²) ≈ 2x dx and d(sin x) ≈ cos(x) dx and dividing by dx gives f′(x) = 2x sin(x) + x² cos(x). "
                    "The same argument works for any two differentiable factors.",
                    "At 330 s a yellow rectangle has its top labelled sin(x) and its side x², above a number line for x. "
                    "At 350 s strips marked d(sin(x)) and d(x²) are added. "
                    "At 420 s the expansion df = sin(x)d(x²) + x²d(sin(x)) shows 2x dx and cos(x) dx beneath its terms.",
                ),
                (
                    "A composition on three number lines",
                    521.92,
                    770.9,
                    "For sin(x²), use three number lines: x on the first, h = x² on the second and sin(h) on the third. "
                    "A small nudge dx at x moves the middle value by dh ≈ 2x dx. "
                    "That moves the last value by d(sin h) ≈ cos(h) dh. "
                    "Substituting back gives d(sin(x²)) ≈ cos(x²) · 2x dx, so the derivative is 2x cos(x²). "
                    "At x = 1.5 the factor is cos(2.25) × 3, about −1.88, so the third value moves opposite to the nudge. "
                    "In general the derivative of g(h(x)) is g′(h(x)) h′(x).",
                    "At 570 s three number lines run from x through x² to sin(x²). "
                    "At 640 s the top line marks x = 1.5 with a nudge dx and the middle value is renamed h. "
                    "At 710 s a note gives the example cos(1.5²)·2(1.5) dx. "
                    "By 760 s the general form is labelled with inner and outer functions.",
                ),
            ],
        ),
        7: (
            "Limits and L'Hôpital's rule",
            [
                (
                    "When a limit exists",
                    293.28,
                    588.64,
                    "Consider ((2 + h)³ − 2³)/h. At h = 0 it reads 0/0 and is undefined, so its graph has a hole there, "
                    "yet the outputs approach 12 from both sides. Restricting h to a small interval around 0, excluding 0, "
                    "squeezes the outputs into a band around 12 that can be made as thin as wanted. "
                    "In epsilon-delta terms, for every ε > 0 some δ > 0 keeps outputs within ε of 12 whenever 0 < |h| < δ. "
                    "A function that tends to 1 from the left and 2 from the right admits no such band. "
                    "With ε = 0.4 no δ works, so it has no limit at 0.",
                    "At 310 s the limit expression is shown above a curved graph. "
                    "At 400 s dotted vertical lines bracket inputs near 0 and the label reads = 12. "
                    "At 430 s a second graph jumps between heights 1 and 2. "
                    "At 550 s horizontal lines mark ε above and below 12 with a δ inset, "
                    "and at 580 s the jump graph is shown with ε = 0.4.",
                ),
                (
                    "A limit from two derivatives",
                    609.1,
                    856.8,
                    "The function sin(πx)/(x² − 1) gives 0/0 at x = 1, though its graph heads toward a definite value there. "
                    "Substituting 1.00001 gives about −1.57. Both top and bottom vanish at 1, "
                    "so compare how each changes over a small step dx away from 1. "
                    "The numerator changes by about cos(π · 1) · π dx = −π dx. The denominator changes by about 2 · 1 · dx = 2 dx. "
                    "Their ratio is −π dx/(2 dx), and the dx cancels. "
                    "These approximations sharpen as dx shrinks, so the limit is exactly −π/2.",
                    "At 620 s the curve oscillates below the expression sin(πx)/(x² − 1). "
                    "At 680 s sin(π1)/(1² − 1) is shown leading to 0/0. "
                    "At 720 s a substitution of 1.00001 gives −1.5708. "
                    "At 760 s the graph of x² − 1 is overlaid with a magnified inset. "
                    "By 850 s the ratio reads −π dx over 2 dx.",
                ),
            ],
        ),
    },
}


def caption_rows(course, directory):
    data = load(directory / "captions.json")
    if course == "gp":
        return [(r["text"], r["start"], round(r["start"] + r["duration"], 3)) for r in data["snippets"]]
    return data


def render(course):
    lessons = []
    for pos, (title, sections) in SECTIONS[course].items():
        directory = CACHE / course / str(pos)
        metadata = load(directory / "meta.json")
        require(metadata["id"] == VIDEOS[course][pos], "Wrong video")
        rows = caption_rows(course, directory)
        url = WATCH + metadata["id"]
        chapters = []
        for name, first, last, text, visual in sections:
            require(any(abs(row[1] - first) < 0.001 for row in rows), f"Unknown start {first}")
            require(any(abs(row[2] - last) < 0.001 for row in rows), f"Unknown end {last}")
            start, end = math.floor(first), math.ceil(last)
            chapters.append(
                dict(
                    title=name,
                    start=start,
                    end=end,
                    text=text,
                    visual=visual,
                    source=f"{url}&t={start}s",
                )
            )
        lessons.append(
            dict(
                id=f"{PREFIX[course]}-{pos:02d}",
                title=title,
                source=url,
                duration=metadata["duration"],
                chapters=chapters,
            )
        )
    return dict(id=course + "-secondpass", title=TITLES[course], lessons=lessons)


def serialized(module):
    return (json.dumps(module, ensure_ascii=False, indent=1) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    output = {name: render(name) for name in SECTIONS}
    for name, module in output.items():
        if options.write:
            (HERE / f"{name}.json").write_bytes(serialized(module))
        print(name, [len(c["text"].split()) for lesson in module["lessons"] for c in lesson["chapters"]])
