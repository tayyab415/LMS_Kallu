"""Write gp.json and threeblue.json for the sealed transfer set.

Section text is our paraphrase of the timed captions; maths was recomputed (see check.py).
Visual strings record only what was seen in public storyboard previews (tiles.py); empty if none.
Grading notes live in grading-notes.json, not here.

    python3 -I evals/transfer/sources/build.py
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
YT = "https://www.youtube.com/watch?v={}"


def ch(vid, title, start, end, text, visual=""):
    return {"title": title, "start": start, "end": end, "text": text, "visual": visual,
            "source": f"{YT.format(vid)}&t={start}s"}


GP = {"id": "gp-transfer", "title": "Dr Gajendra Purohit · Laplace Transform 2.O (lectures 7–9)", "lessons": [
    {"id": "gpt-07", "title": "Laplace transform of a periodic function", "source": YT.format("MM3vi7mQ60U"),
     "duration": 784, "chapters": [
        ch("MM3vi7mQ60U", "One period is enough", 34, 236,
           "If f repeats with period T, so f(t + T) = f(t), its transform needs only one period: "
           "L{f} = [1/(1 − e^(−sT))] ∫₀^T e^(−st) f(t) dt. Capital T is the period; small t is the variable. "
           "Example: f(t) = sin t for 0 < t < π and 0 for π < t < 2π, repeating, so T = 2π. "
           "The integral over 0 to π is (1 + e^(−πs))/(s² + 1). Since 1 − e^(−2πs) = (1 − e^(−πs))(1 + e^(−πs)), "
           "the result simplifies to 1/[(s² + 1)(1 − e^(−πs))].",
           "VISUAL1"),
        ch("MM3vi7mQ60U", "Piecewise over one period", 236, 449,
           "f(t) = 3t on 0 < t < 2 and 6 on 2 < t < 4, with period 4. If a piecewise rule were given all the way to infinity, "
           "you would use the ordinary definition or unit steps. Here it is given only up to 4 and then repeats, so use the periodic formula with T = 4. "
           "Split the integral at 2 and integrate 3t e^(−st) by parts. The e^(−2s)/s terms cancel, leaving "
           "L{f} = [3/s² − 3e^(−2s)/s² − 6e^(−4s)/s] / (1 − e^(−4s)).",
           "VISUAL2"),
    ]},
    {"id": "gpt-08", "title": "Change of scale property", "source": YT.format("NKVvqQPCdv0"),
     "duration": 511, "chapters": [
        ch("NKVvqQPCdv0", "Scaling time", 45, 114,
           "If L{f(t)} = F(s), then for a > 0, L{f(at)} = (1/a) F(s/a): wherever s appears in F, write s/a, then multiply by 1/a. "
           "Check with a known pair. L{sin t} = 1/(s² + 1). For sin 3t, a = 3, so the rule gives (1/3) · 1/((s/3)² + 1) = (1/3) · 9/(s² + 9) = 3/(s² + 9). "
           "That matches the standard result for sin 3t.",
           "VISUAL3"),
        ch("NKVvqQPCdv0", "Scale first, then shift", 408, 476,
           "Given L{f(t)} = (1/s) e^(−1/s), find L{e^(−t) f(3t)}. Do it in two steps. "
           "First the change of scale with a = 3: (1/3) F(s/3) = (1/3) · (3/s) · e^(−3/s) = (1/s) e^(−3/s). "
           "Then the first shifting theorem for the factor e^(−t): replace s by s + 1. "
           "The result is [1/(s + 1)] e^(−3/(s + 1)).",
           "VISUAL4"),
    ]},
    {"id": "gpt-09", "title": "Solving ordinary differential equations", "source": YT.format("KaRx67h5xzk"),
     "duration": 1449, "chapters": [
        ch("KaRx67h5xzk", "Transform, solve for Y, invert", 50, 346,
           "Take the transform of both sides, using L{y′} = sY − y(0) and L{y″} = s²Y − s y(0) − y′(0), where Y = L{y}. "
           "Example: y″ − 2y′ + y = e^t with y(0) = 2, y′(0) = −1. This gives (s − 1)² Y − 2s + 5 = 1/(s − 1). "
           "So Y = 1/(s − 1)³ + (2s − 5)/(s − 1)². Write 2s − 5 as 2(s − 1) − 3 to split it: Y = 1/(s − 1)³ + 2/(s − 1) − 3/(s − 1)². "
           "Inverting gives y = e^t (t²/2 − 3t + 2).",
           "VISUAL5"),
        ch("KaRx67h5xzk", "When y′(0) is not given", 346, 720,
           "If y′(0) is missing but another condition is given, call y′(0) = k, solve, then use the extra condition to find k. "
           "Example: y″ + 9y = cos 2t, y(0) = 1, y(π/2) = −1. Then (s² + 9) Y = s/(s² + 4) + s + k. "
           "Using L⁻¹{s/((s² + a²)(s² + b²))} = (cos at − cos bt)/(b² − a²), y = (cos 2t − cos 3t)/5 + cos 3t + (k/3) sin 3t. "
           "At t = π/2 this gives −1/5 − k/3 = −1, so k = 12/5 and y = (cos 2t)/5 + (4/5) cos 3t + (4/5) sin 3t.",
           "VISUAL6"),
    ]},
]}

TB = {"id": "threeblue-transfer", "title": "3Blue1Brown · Essence of linear algebra (chapters 7–9)", "lessons": [
    {"id": "tbt-07", "title": "Inverse matrices, column space and null space", "source": YT.format("uQhTuRlWMxw"),
     "duration": 728, "chapters": [
        ch("uQhTuRlWMxw", "Playing the transformation backwards", 231, 336,
           "A linear system can be written Ax = v: find the vector x that the transformation A sends to v. "
           "If det A is not zero, space is not squashed flat, so exactly one x works. "
           "You find it by running the transformation in reverse. That reverse is its own linear transformation, the inverse A⁻¹. "
           "Example: the inverse of a 90° counterclockwise rotation is a 90° clockwise rotation. "
           "The inverse of a shear that pushes j-hat one unit right pushes it one unit left. "
           "A⁻¹A is the identity, with columns (1, 0) and (0, 1), so x = A⁻¹v.",
           "VISUAL7"),
        ch("uQhTuRlWMxw", "Rank, column space and null space", 482, 653,
           "Rank is the number of dimensions in a transformation's output. A 3×3 matrix that squashes space onto a plane has rank 2; onto a line, rank 1. "
           "The set of all outputs is the column space: the span of the matrix's columns, since the columns are where the basis vectors land. "
           "Full rank means rank equals the number of columns. The zero vector is always in the column space. "
           "The null space (kernel) is the set of vectors that land on zero. For a full-rank matrix it holds only the zero vector. "
           "When v = 0, the null space is the full set of solutions of Ax = v.",
           "VISUAL8"),
    ]},
    {"id": "tbt-08", "title": "Nonsquare matrices", "source": YT.format("v8VSDg_WQlA"),
     "duration": 267, "chapters": [
        ch("v8VSDg_WQlA", "From two dimensions to three", 44, 156,
           "A transformation can take 2D vectors to 3D vectors. It is linear if grid lines stay parallel and evenly spaced and the origin stays fixed. "
           "As before, the columns of its matrix record where the basis vectors land. "
           "If i-hat lands on (2, −1, −2) and j-hat on (0, 1, 1), the matrix has 3 rows and 2 columns, so it is 3×2. "
           "Its column space is a plane through the origin in 3D. It is still full rank, because that plane has as many dimensions as the input space: two.",
           "VISUAL9"),
        ch("v8VSDg_WQlA", "Reading the shape of a matrix", 157, 238,
           "The number of columns gives the input dimension, one column per basis vector. The number of rows gives how many coordinates each landing spot needs: the output dimension. "
           "So a 2×3 matrix maps 3D space onto 2D. A map from 2D to the number line uses a 1×2 matrix, and each column holds a single number, where that basis vector lands. "
           "For such maps, linearity means a line of evenly spaced dots stays evenly spaced on the number line.",
           "VISUAL10"),
    ]},
    {"id": "tbt-09", "title": "Dot products and duality", "source": YT.format("LyGKycYT2v0"),
     "duration": 851, "chapters": [
        ch("LyGKycYT2v0", "Dot product as projection", 51, 129,
           "For two lists of the same length, the dot product multiplies matching coordinates and adds: (1, 2)·(3, 4) = 1·3 + 2·4 = 11. "
           "Geometrically, project w onto the line through the origin and v, then multiply the projection's length by v's length. "
           "If the projection points opposite to v, the result is negative. "
           "So the dot product is positive when the vectors point roughly the same way, zero when they are perpendicular, and negative when they point roughly opposite ways.",
           "VISUAL11"),
        ch("LyGKycYT2v0", "Projection is a dot product with u-hat", 448, 630,
           "Place a copy of the number line diagonally through the origin. Let u-hat be the unit vector whose tip sits at 1. "
           "Projecting 2D vectors onto this line gives a linear map from vectors to numbers, so it has a 1×2 matrix. "
           "By symmetry, i-hat lands on u-hat's x-coordinate and j-hat on its y-coordinate, because both are unit vectors. "
           "So the matrix entries are u-hat's coordinates. Applying the map is the same as taking a dot product with u-hat. "
           "That is why a dot product with a unit vector gives the length of the projection onto its line.",
           "VISUAL12"),
    ]},
]}

VISUALS = json.loads((HERE / "visuals.json").read_text()) if (HERE / "visuals.json").exists() else {}


def fill(mod):
    for les in mod["lessons"]:
        for c in les["chapters"]:
            c["visual"] = VISUALS.get(c["visual"], "") if c["visual"].startswith("VISUAL") else c["visual"]
    return mod


if __name__ == "__main__":
    for name, mod in (("gp", GP), ("threeblue", TB)):
        (HERE / f"{name}.json").write_text(json.dumps(fill(mod), ensure_ascii=False, indent=1) + "\n")
    print("wrote gp.json threeblue.json")
