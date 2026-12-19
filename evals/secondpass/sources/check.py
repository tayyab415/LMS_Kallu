"""Independent symbolic calculations for each of the twelve sections, offline.

No parsing of prose or inference from image pixels. Each equality is a separate
check. Use validate.py for the data binding.
"""

from collections import Counter
import sympy as sp

E, I, oo = sp.exp, sp.integrate, sp.oo
sin, cos, pi, sqrt = sp.sin, sp.cos, sp.pi, sp.sqrt
n, lam = sp.symbols("n lambda", positive=True)
x, h, dx = sp.symbols("x h dx", real=True)
a, b = sp.symbols("a b", real=True)
counts = Counter()


def equal(section, label, lhs, rhs):
    if lhs != rhs:
        delta = sp.simplify(lhs - rhs)
        if delta != 0:
            raise AssertionError(f"{section}: {label}: {lhs} != {rhs}")
    counts[section] += 1


def near(section, label, value, target, tol):
    if abs(float(value) - target) > tol:
        raise AssertionError(f"{section}: {label}: {float(value)} vs {target}")
    counts[section] += 1


def poisson(k, rate):
    return E(-rate) * rate**k / sp.factorial(k)


def probability_examples():
    k = "gp.5.1"
    equal(k, "falling factor limit", sp.limit((1 - 1 / n) * (1 - 2 / n) * (1 - 3 / n), n, oo), 1)
    equal(k, "exponential limit", sp.limit((1 - lam / n) ** n, n, oo), E(-lam))
    equal(k, "leftover power", sp.limit((1 - lam / n) ** (-3), n, oo), 1)
    for xx in (0, 2, 5):
        exact = sp.binomial(n, xx) * (lam / n) ** xx * (1 - lam / n) ** (n - xx)
        equal(k, f"binomial limit x={xx}", sp.limit(exact, n, oo), poisson(xx, lam))
    j = sp.Symbol("j", integer=True, nonnegative=True)
    equal(k, "probabilities sum to one", sp.summation(lam**j / sp.factorial(j), (j, 0, oo)) * E(-lam), 1)

    k = "gp.5.2"
    equal(k, "first rate", sp.Integer(10) * sp.Rational(1, 10), 1)
    equal(k, "exactly two", poisson(2, 1), 1 / (2 * E(1)))
    near(k, "rounded value", poisson(2, 1), 0.18, 0.005)
    equal(k, "second rate", sp.Integer(200) * sp.Rational(2, 100), 4)
    terms = sum(sp.Integer(4) ** i / sp.factorial(i) for i in range(6))
    equal(k, "listed terms", terms, 1 + 4 + sp.Rational(16, 2) + sp.Rational(64, 6) + sp.Rational(256, 24) + sp.Rational(1024, 120))
    equal(k, "at most five", sum(poisson(i, 4) for i in range(6)), sp.Rational(643, 15) * E(-4))
    near(k, "decimal", sp.Rational(643, 15) * E(-4), 0.785, 0.0005)
    exact = sum(sp.binomial(200, i) * sp.Rational(2, 100) ** i * sp.Rational(98, 100) ** (200 - i) for i in range(6))
    near(k, "binomial agrees closely", exact - sp.Rational(643, 15) * E(-4), 0.0, 0.005)

    k = "gp.12.1"
    lo, hi = sp.symbols("lo hi", real=True)
    f = 1 / (hi - lo)
    equal(k, "total mass", I(f, (x, lo, hi)), 1)
    mean = I(x * f, (x, lo, hi))
    equal(k, "mean", mean, (lo + hi) / 2)
    second = I(x**2 * f, (x, lo, hi))
    equal(k, "second moment", second, (lo**2 + lo * hi + hi**2) / 3)
    equal(k, "common denominator", second - mean**2, (lo**2 - 2 * lo * hi + hi**2) / 12)
    equal(k, "variance", second - mean**2, (hi - lo) ** 2 / 12)
    equal(k, "standard deviation", sp.sqrt((hi - lo) ** 2 / 12).subs({lo: 0, hi: 6}), 6 / sqrt(12))

    k = "gp.12.2"
    density = sp.Rational(1, 4)
    equal(k, "density", 1 / (2 - (-2)), density)
    solved = sp.solve_univariate_inequality(sp.Abs(x - 1) >= sp.Rational(1, 2), x, relational=False)
    equal(k, "event", solved, sp.Union(sp.Interval(-oo, sp.Rational(1, 2)), sp.Interval(sp.Rational(3, 2), oo)))
    inside = solved.intersect(sp.Interval(-2, 2))
    equal(k, "pieces", inside, sp.Union(sp.Interval(-2, sp.Rational(1, 2)), sp.Interval(sp.Rational(3, 2), 2)))
    equal(k, "first piece", I(density, (x, -2, sp.Rational(1, 2))), sp.Rational(5, 8))
    equal(k, "second piece", I(density, (x, sp.Rational(3, 2), 2)), sp.Rational(1, 8))
    equal(k, "middle gap", I(density, (x, sp.Rational(1, 2), sp.Rational(3, 2))), sp.Rational(1, 4))
    equal(k, "answer", sp.Rational(5, 8) + sp.Rational(1, 8), sp.Rational(3, 4))
    equal(k, "complement", 1 - I(density, (x, sp.Rational(1, 2), sp.Rational(3, 2))), sp.Rational(3, 4))

    k = "gp.13.1"
    t = sp.Symbol("t", positive=True)
    f = E(-t / 2) / 2
    equal(k, "density mass", I(f, (t, 0, oo)), 1)
    equal(k, "beyond two", I(f, (t, 2, oo)), 1 / E(1))
    equal(k, "beyond ten", I(f, (t, 10, oo)), E(-5))
    equal(k, "beyond nine", I(f, (t, 9, oo)), E(-sp.Rational(9, 2)))
    equal(k, "conditional", E(-5) / E(-sp.Rational(9, 2)), 1 / sqrt(E(1)))
    equal(k, "ratio as exponent", E(-5) / E(-sp.Rational(9, 2)), E(-sp.Rational(1, 2)))

    k = "gp.13.2"
    f = E(-t / 3) / 3
    equal(k, "mean three", I(t * f, (t, 0, oo)), 3)
    equal(k, "mass", I(f, (t, 0, oo)), 1)
    equal(k, "within three", I(f, (t, 0, 3)), 1 - E(-1))
    equal(k, "three to five", I(f, (t, 3, 5)), E(-1) - E(-sp.Rational(5, 3)))


def calculus_examples():
    k = "threeblue.3.1"
    s = sp.Symbol("s", positive=True)
    equal(k, "area change", (s + dx) ** 2 - s**2, 2 * s * dx + dx**2)
    equal(k, "strips at 3", 2 * sp.Integer(3) * sp.Rational(1, 100), sp.Rational(6, 100))
    equal(k, "corner", sp.Rational(1, 100) ** 2, sp.Rational(1, 10000))
    equal(k, "ratio limit", sp.limit(((s + dx) ** 2 - s**2) / dx, dx, 0), 2 * s)
    equal(k, "rate at 3", sp.diff(x**2, x).subs(x, 3), 6)
    equal(k, "rate at 5", sp.diff(x**2, x).subs(x, 5), 10)
    equal(k, "flat at origin", sp.diff(x**2, x).subs(x, 0), 0)

    k = "threeblue.3.2"
    th, d = sp.symbols("theta d", real=True)
    equal(k, "unit circle", cos(th) ** 2 + sin(th) ** 2, 1)
    equal(k, "chord over arc", sp.limit((sin(th + d) - sin(th)) / d, d, 0), cos(th))
    tangent = sp.Matrix([-sin(th), cos(th)])
    equal(k, "step direction is unit length", sp.simplify(tangent.dot(tangent)), 1)
    equal(k, "vertical part of unit step", tangent[1], cos(th))
    equal(k, "slope at zero", sp.diff(sin(th), th).subs(th, 0), 1)
    equal(k, "flat at peak", sp.diff(sin(th), th).subs(th, pi / 2), 0)

    k = "threeblue.4.1"
    f = sin(x) * x**2
    width, height = sp.Function("w")(x), sp.Function("v")(x)
    grow = (width + sp.diff(width, x) * dx) * (height + sp.diff(height, x) * dx) - width * height
    equal(k, "three new pieces", sp.expand(grow), sp.expand(width * sp.diff(height, x) * dx + height * sp.diff(width, x) * dx + sp.diff(width, x) * sp.diff(height, x) * dx**2))
    equal(k, "corner vanishes", sp.limit(sp.diff(width, x) * sp.diff(height, x) * dx, dx, 0), 0)
    equal(k, "derivative", sp.diff(f, x), 2 * x * sin(x) + x**2 * cos(x))
    equal(k, "general", sp.diff(width * height, x), width * sp.diff(height, x) + height * sp.diff(width, x))

    k = "threeblue.4.2"
    equal(k, "derivative", sp.diff(sin(x**2), x), 2 * x * cos(x**2))
    factor = cos(sp.Rational(9, 4)) * 3
    equal(k, "factor at 1.5", sp.diff(sin(x**2), x).subs(x, sp.Rational(3, 2)), factor)
    near(k, "decimal", factor, -1.88, 0.005)
    equal(k, "negative", factor.is_negative, True)
    g, hh = sp.Function("g"), sp.Function("hh")
    equal(k, "general", sp.diff(g(hh(x)), x), sp.Subs(sp.Derivative(g(x), x), x, hh(x)).doit() * sp.diff(hh(x), x))

    k = "threeblue.7.1"
    q = ((2 + h) ** 3 - 2**3) / h
    equal(k, "undefined at zero", q.subs(h, 0), sp.nan)
    equal(k, "simplified", sp.cancel(q), h**2 + 6 * h + 12)
    equal(k, "two sided", (sp.limit(q, h, 0, "+"), sp.limit(q, h, 0, "-")), (12, 12))
    # For 0 < |h| < 1, |q - 12| = |h||h + 6| <= 7|h|, so delta = min(1, eps/7) works.
    equal(k, "bound", sp.factor(sp.cancel(q) - 12), h * (h + 6))
    near(k, "delta check", max(abs(float(sp.cancel(q).subs(h, v)) - 12) for v in (0.0013, -0.0013, 0.0009)), 0, 0.01)
    # A model jump: 1 + h for h < 0 and 2 + h for h > 0.
    equal(k, "left side", sp.limit(1 + h, h, 0, "-"), 1)
    equal(k, "right side", sp.limit(2 + h, h, 0, "+"), 2)
    equal(k, "gap exceeds twice epsilon", 2 - 1 > 2 * sp.Rational(2, 5), True)

    k = "threeblue.7.2"
    top, bottom = sin(pi * x), x**2 - 1
    equal(k, "zero over zero", (top.subs(x, 1), bottom.subs(x, 1)), (0, 0))
    near(k, "nearby value", (top / bottom).subs(x, sp.Rational(100001, 100000)), -1.5708, 0.0001)
    equal(k, "top derivative", sp.diff(top, x).subs(x, 1), -pi)
    equal(k, "bottom derivative", sp.diff(bottom, x).subs(x, 1), 2)
    equal(k, "limit", sp.limit(top / bottom, x, 1), -pi / 2)
    near(k, "rounded", -pi / 2, -1.57, 0.001)


def verify():
    counts.clear()
    probability_examples()
    calculus_examples()
    if len(counts) != 12:
        raise ValueError("Missing mathematical checks")
    return dict(counts)


if __name__ == "__main__":
    report = verify()
    print(f"{sum(report.values())} mathematical checks passed in {len(report)} sections")
