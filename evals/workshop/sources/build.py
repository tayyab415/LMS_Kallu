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
    "gp": "Dr Gajendra Purohit · Laplace Transform 2.O (lectures 10–12)",
    "threeblue": "3Blue1Brown · Essence of linear algebra (chapters 10–12)",
}
PREFIX = {"gp": "gpw", "threeblue": "tbw"}

# Each pair of decimal seconds is the first caption start and last caption end.
# Previews have their own times in previews.json. See AUDIT.md for editorial decisions.
SECTIONS = {
    "gp": {
        10: (
            "Transforming first-order partial differential equations",
            [
                (
                    "How the initial value enters the equation",
                    214.84,
                    524.92,
                    "Let U(x,s) be the Laplace transform of u(x,t) over t ≥ 0. Assume the transforms exist and we can "
                    "differentiate under the integral. Then u_x becomes U_x and u_t becomes sU − u(x,0). "
                    "For u_x = 2u_t + u with u(x,0) = 6e^(−3x) on x ≥ 0, this gives U_x − (2s + 1)U = −12e^(−3x). "
                    "Multiplying by e^(−(2s+1)x) turns the left side into a product derivative. "
                    "For real s > 0, requiring U to stay bounded as x grows rules out the term C(s)e^((2s+1)x). "
                    "That leaves U = 6e^(−3x)/(s + 2), so u(x,t) = 6e^(−3x−2t).",
                    "Around 260 s the slide puts the initial value above a printed transform calculation. "
                    "By 510 s handwritten work extends down both sides of the slide.",
                ),
                (
                    "An integrating factor that depends on position",
                    531.08,
                    725.32,
                    "In a Laplace transform over time, x acts as a constant. A source x transforms to x/s, "
                    "while the factor x multiplying u_x stays outside the transform. "
                    "For u_t + x u_x = x with u(x,0) = u(0,t) = 0, the transform U satisfies sU + xU_x = x/s. "
                    "For x > 0 and real s > 0, divide by x and multiply by x^s to get (x^s U)_x = x^s/s. "
                    "Boundedness near zero removes the integration term C(s)/x^s. "
                    "Thus U = x/[s(s + 1)] = x/s − x/(s + 1), giving u(x,t) = x(1 − e^(−t)).",
                    "At about 620 s the equation appears beside a blue 1. The right side of the board shows "
                    "the transformed equation. By 680 s the integrating factor and integration steps fill the left side.",
                ),
            ],
        ),
        11: (
            "The heat equation on a finite interval",
            [
                (
                    "A cosine with two different end conditions",
                    385.20,
                    563.58,
                    "A cosine can describe a rod insulated at the left end and held at zero temperature at the right. "
                    "The slope vanishes at the insulated end. "
                    "For u_t = 3u_xx on 0 < x < π/2, let u_x(0,t) = 0 and u(π/2,t) = 0. "
                    "The initial profile 30 cos(5x) fits both ends. Its second derivative is −25 times the profile, "
                    "so the time transform U satisfies sU − 30 cos(5x) = −75U for this mode. "
                    "Dividing by s + 75 gives U = 30 cos(5x)/(s + 75). The inverse transform gives "
                    "u(x,t) = 30 cos(5x)e^(−75t). The shape stays the same while the amplitude falls.",
                    "At about 400 s the board shows a cosine profile and a derivative in the line of boundary conditions. "
                    "Near 540 s a fraction with a cosine in the numerator appears below the handwritten work on the left.",
                ),
                (
                    "The steady temperature and the part that decays",
                    568.98,
                    857.28,
                    "For u_t = u_xx on 0 < x < 1, hold the ends at u(0,t) = 1 and u(1,t) = 2. "
                    "The straight line 1 + x fits both values and has zero second derivative, so it stays fixed. "
                    "The initial profile adds sin(πx) cos(πx) to that line. This product equals ½ sin(2πx), "
                    "which vanishes at both ends. Its second derivative multiplies it by −4π², so the solution is "
                    "u(x,t) = 1 + x + ½ sin(2πx)e^(−4π²t). At x = ½ the sine is zero. "
                    "The midpoint stays at 3/2 throughout.",
                    "Around 590 s the slide shows the initial profile and the two end values at the top. "
                    "At about 850 s the instructor has circled the midpoint coordinates in the first expression.",
                ),
            ],
        ),
        12: (
            "The wave equation with boundary motion or a driving force",
            [
                (
                    "A moving end sends a delayed ramp",
                    44.46,
                    421.50,
                    "A string on x ≥ 0 obeys u_tt = c²u_xx with speed c > 0. Initially the interior has zero "
                    "displacement and velocity. Its left end moves as u(0,t) = t. For real s > 0 the time transform "
                    "satisfies c²U_xx = s²U. Boundedness as x grows keeps only the decaying exponential. "
                    "Since U(0,s) = 1/s², we get U(x,s) = e^(−sx/c)/s². The exponential delays the ramp by x/c. "
                    "At position x the displacement is zero until t = x/c, then equals t − x/c. "
                    "The slope changes abruptly at the wavefront.",
                    "",
                ),
                (
                    "A force proportional to position and time",
                    722.34,
                    963.06,
                    "For u_tt − u_xx = xt on the whole line, take zero initial displacement and velocity. "
                    "The Laplace transform in time turns xt into x/s² and the equation into s²U − U_xx = x/s². "
                    "A term linear in x has zero second spatial derivative, so U = x/s⁴ solves this equation. "
                    "The inverse transform of 1/s⁴ is t³/6. Thus u(x,t) = xt³/6. "
                    "Its second time derivative is xt, and both u and u_t vanish at t = 0. "
                    "At x = 2 and t = 3 the displacement is 2 × 27/6 = 9.",
                    "",
                ),
            ],
        ),
    },
    "threeblue": {
        10: (
            "Cross products in the plane and in space",
            [
                (
                    "Signed area from two columns",
                    157.14,
                    249.74,
                    "A linear map with columns v and w takes the unit square to a parallelogram with those sides. "
                    "In the usual orientation of the plane, det[v w] gives its signed area. A negative sign means "
                    "the map reversed orientation. For v = (−3, 1) and w = (2, 1), the determinant is "
                    "(−3) × 1 − 2 × 1 = −5. The parallelogram covers 5 square units. "
                    "Exchanging the columns reverses the sign and leaves that area unchanged.",
                    "Around 225 s the yellow arrow has coordinates (−3, 1). Near 245 s a shaded parallelogram "
                    "is marked 5 above a determinant calculation ending in −5.",
                ),
                (
                    "The direction of a cross product",
                    298.10,
                    399.68,
                    "In right-handed three-dimensional space, the cross product of two nonzero, nonparallel vectors is "
                    "perpendicular to both. Its length is the area of their parallelogram. "
                    "When the fingers of your right hand curl "
                    "from the first direction to the second through the smaller angle, your thumb points along the result. "
                    "With v = (0, 0, 2) and w = (0, 2, 0), "
                    "the sides form a square of area 4. Going from positive z toward positive y gives negative x, "
                    "so v × w = (−4, 0, 0).",
                    "At about 355 s a hand outline appears beside the axes. Near 370 s the vector (0, 0, 2) "
                    "stands upright. A blue square and then a red arrow appear in the later previews.",
                ),
            ],
        ),
        11: (
            "Why the determinant gives the cross product",
            [
                (
                    "Reading a vector from the coefficients",
                    375.34,
                    529.26,
                    "Fix v and w in right-handed Euclidean three-space and vary the first column u = (x, y, z). "
                    "The determinant det[u v w] is linear in u. Collecting the coefficients of x, y and z gives "
                    "the unique vector p for which p · u equals that determinant for every u. "
                    "For example, take v = (1, 2, 0) and w = (0, 1, 3). Expanding along the first column "
                    "gives 6x − 3y + z. Thus p = (6, −3, 1), the cross product v × w.",
                    "Near 380 s a brace marks the variable first column. At about 480 s the expansion appears "
                    "below the determinant. Around 505 s the three coordinates of p are listed separately.",
                ),
                (
                    "Signed volume from perpendicular height",
                    576.42,
                    710.30,
                    "For independent vectors v and w in right-handed Euclidean three-space, the base has area |v × w|. "
                    "Measure height along the unit normal pointing in the direction of v × w. "
                    "Multiplying the base area by the signed height of u gives det[u v w] = (v × w) · u. "
                    "Take v = (2, 0, 0), w = (0, 3, 0) and u = (4, 5, −2). "
                    "The base covers 6 square units and its normal points upward along z. "
                    "The signed height is −2, so the signed volume is −12. The solid occupies 12 cubic units.",
                    "Around 640 s a white arrow rises from the corner of a blue parallelogram next to a red "
                    "perpendicular line. The text above multiplies the base area by a perpendicular component.",
                ),
            ],
        ),
        12: (
            "Recovering the input of a linear transformation",
            [
                (
                    "When dot products recover the coordinates",
                    194.18,
                    323.76,
                    "Let a real square matrix Q send an input to b. If its columns are mutually perpendicular "
                    "unit vectors, dotting b with each column recovers the corresponding input coordinate. "
                    "Each column has dot product 1 with itself and 0 with the others, so only its own coefficient "
                    "survives. For a 30° counterclockwise rotation, the columns are (√3/2, 1/2) and (−1/2, √3/2). "
                    "With b = (1, 2), the first dot product gives x = √3/2 + 1. The second gives y = √3 − 1/2.",
                    "Near 310 s a rotation matrix appears beside the output (1, 2). Around 320 s the grid "
                    "tilts and the upper right shows x as a dot product with the first column.",
                ),
                (
                    "Cramer's rule as a ratio of signed areas",
                    472.04,
                    646.50,
                    "Suppose A has columns a and b and sends (x, y) to r. The map multiplies every signed area "
                    "by D = det[a b]. For u = (x, y), the signed areas det[u (0, 1)] = x and "
                    "det[(1, 0) u] = y become det[r b] and det[a r]. Dividing by D ≠ 0 recovers x and y. "
                    "For a = (2, 0), b = (−1, 1) and r = (4, 2), D = 2. Replacing the first column gives "
                    "4 × 1 − (−1) × 2 = 6, so x = 3. Replacing the second gives 2 × 2 − 4 × 0 = 4, so y = 2.",
                    "At about 625 s the grid shows a shaded parallelogram and the calculation x = 6/2 = 3. "
                    "At about 640 s the highlighted ratio gives y = 4/2 = 2.",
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
                id=f"{PREFIX[course]}-{pos}",
                title=title,
                source=url,
                duration=metadata["duration"],
                chapters=chapters,
            )
        )
    return dict(id=course + "-workshop", title=TITLES[course], lessons=lessons)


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
