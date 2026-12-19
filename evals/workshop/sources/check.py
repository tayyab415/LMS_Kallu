"""Independent symbolic calculations for each of the twelve sections, offline.

No parsing of prose or inference from image pixels. Each equality is a separate
check and a matrix equality counts once. Use validate.py for the data binding.
"""

from collections import Counter
import sympy as sp

M, D, E = sp.Matrix, sp.diff, sp.exp
sin, cos, pi, oo = sp.sin, sp.cos, sp.pi, sp.oo
s, t, x, c = sp.symbols("s t x c", positive=True)
z = sp.Symbol("z", real=True)
counts = Counter()


def equal(section, label, lhs, rhs):
    if lhs != rhs:
        delta = sp.simplify(lhs - rhs)
        valid = delta.is_zero_matrix if isinstance(delta, sp.MatrixBase) else delta == 0
        if not valid:
            raise AssertionError(f"{section}: {label}: {lhs} != {rhs}")
    counts[section] += 1


def lap(f):
    return sp.laplace_transform(f, t, s, noconds=True)


def differential_examples():
    # Time transform and integration in x. Check the original PDE first.
    k = "gp.10.1"
    u = 6 * E(-3 * x - 2 * t)
    U = 6 * E(-3 * x) / (s + 2)
    equal(k, "original equation", D(u, x), 2 * D(u, t) + u)
    equal(k, "initial profile", u.subs(t, 0), 6 * E(-3 * x))
    equal(k, "transform", lap(u), U)
    equal(k, "transform derivative in x", lap(D(u, x)), D(U, x))
    equal(k, "transform derivative in t", lap(D(u, t)), s * U - u.subs(t, 0))
    equal(k, "transformed equation", D(U, x) - (2 * s + 1) * U, -12 * E(-3 * x))
    f = sp.Function("F")(x)
    factor = E(-(2 * s + 1) * x)
    equal(k, "product rule", D(factor * f, x), factor * (D(f, x) - (2 * s + 1) * f))
    growing = 1 / factor
    equal(k, "homogeneous equation", D(growing, x) - (2 * s + 1) * growing, 0)
    equal(k, "growing branch", sp.limit(growing, x, oo), oo)
    equal(k, "remaining branch", sp.limit(U, x, oo), 0)

    k = "gp.10.2"
    u, U = x * (1 - E(-t)), x / (s * (s + 1))
    equal(k, "source", lap(x), x / s)
    equal(k, "equation", D(u, t) + x * D(u, x), x)
    equal(k, "initial value", u.subs(t, 0), 0)
    equal(k, "left end", u.subs(x, 0), 0)
    equal(k, "transform", lap(u), U)
    equal(k, "transformed equation", s * U + x * D(U, x), x / s)
    equal(k, "product rule", D(x**s * f, x), x**s * (D(f, x) + s * f / x))
    equal(k, "integrating factor", D(x**s * U, x), x**s / s)
    equal(k, "homogeneous equation", D(x ** (-s), x) + s * x ** (-s) / x, 0)
    equal(k, "bounded continuation", sp.limit(U, x, 0, dir="+"), 0)
    equal(k, "singular branch", sp.limit(x ** (-s), x, 0, dir="+"), oo)
    equal(k, "partial fractions", U, x / s - x / (s + 1))

    k = "gp.11.1"
    profile = 30 * cos(5 * x)
    u, U = profile * E(-75 * t), profile / (s + 75)
    equal(k, "curvature", D(profile, x, 2), -25 * profile)
    equal(k, "heat equation", D(u, t), 3 * D(u, x, 2))
    equal(k, "initial value", u.subs(t, 0), profile)
    equal(k, "insulation", D(u, x).subs(x, 0), 0)
    equal(k, "temperature", u.subs(x, pi / 2), 0)
    equal(k, "transform", lap(u), U)
    equal(k, "transformed equation", s * U - profile, 3 * D(U, x, 2))
    equal(k, "coefficient", s * U - profile, -75 * U)
    equal(k, "amplitude falls", D(30 * E(-75 * t), t).is_negative, True)
    # Homogeneous transformed remainder A cosh(rx) + B sinh(rx):
    # the two zero boundary data determine it when their determinant is nonzero.
    r = sp.sqrt(s / 3)
    boundary = M([[0, r], [sp.cosh(r * pi / 2), sp.sinh(r * pi / 2)]])
    equal(k, "no residual homogeneous term", boundary.det().is_negative, True)

    k = "gp.11.2"
    line, mode = 1 + x, sin(2 * pi * x) / 2
    u = line + mode * E(-4 * pi**2 * t)
    equal(k, "line", D(line, x, 2), 0)
    equal(k, "double angle", sin(pi * x) * cos(pi * x), mode)
    equal(k, "curvature", D(mode, x, 2), -4 * pi**2 * mode)
    equal(k, "heat equation", D(u, t), D(u, x, 2))
    equal(k, "initial value", u.subs(t, 0), line + sin(pi * x) * cos(pi * x))
    equal(k, "left end", u.subs(x, 0), 1)
    equal(k, "right end", u.subs(x, 1), 2)
    equal(k, "midpoint", u.subs(x, sp.S.Half), sp.Rational(3, 2))
    equal(k, "steady limit", sp.limit(u, t, oo), line)
    equal(k, "time transform", lap(u), line / s + mode / (s + 4 * pi**2))

    k = "gp.12.1"
    delay = x / c
    U = E(-s * delay) / s**2
    ramp = (t - delay) * sp.Heaviside(t - delay)
    equal(k, "ramp transform", lap(t), 1 / s**2)
    equal(k, "boundary in transform", U.subs(x, 0), 1 / s**2)
    equal(k, "decaying branch", sp.limit(U, x, oo), 0)
    equal(k, "growing branch", sp.limit(E(s * delay), x, oo), oo)
    equal(k, "spatial equation", c**2 * D(U, x, 2), s**2 * U)
    direct = sp.integrate((t - delay) * E(-s * t), (t, delay, oo))
    equal(k, "integral after arrival", direct, U)
    equal(k, "boundary in time", ramp.subs(x, 0), t)
    equal(k, "initial displacement in interior", ramp.subs(t, 0), 0)
    equal(k, "initial velocity in interior", D(ramp, t).subs(t, 0), 0)
    equal(k, "pre-arrival", ramp.subs(t, delay / 2), 0)
    equal(k, "arrival", ramp.subs(t, delay), 0)
    equal(k, "post-arrival", ramp.subs(t, delay + t), t)
    equal(k, "slope jump", D(t - delay, t) - D(sp.S.Zero, t), 1)
    # The two distributional second derivatives at the front cancel.
    equal(k, "wave equation including front", D(ramp, t, 2) - c**2 * D(ramp, x, 2), 0)

    k = "gp.12.2"
    # Unrestricted real position, independently evaluated via the wave integral.
    u, U = z * t**3 / 6, z / s**4
    equal(k, "transform of forcing", lap(z * t), z / s**2)
    equal(k, "transformed equation", s**2 * U - D(U, z, 2), z / s**2)
    equal(k, "cubic transform", lap(t**3 / 6), 1 / s**4)
    equal(k, "solution transform", lap(u), U)
    equal(k, "spatial derivative", D(u, z, 2), 0)
    equal(k, "time derivative", D(u, t, 2), z * t)
    equal(k, "wave equation", D(u, t, 2) - D(u, z, 2), z * t)
    equal(k, "initial displacement", u.subs(t, 0), 0)
    equal(k, "initial velocity", D(u, t).subs(t, 0), 0)
    equal(k, "point value", u.subs({z: 2, t: 3}), 9)
    tau, xi = sp.symbols("tau xi", real=True)
    cone = sp.integrate(xi * tau / 2, (xi, z - (t - tau), z + (t - tau)), (tau, 0, t))
    equal(k, "independent Duhamel integral", cone, u)


def linear_examples():
    k = "threeblue.10.1"
    a, b, d, e, i, j, m, n = sp.symbols("a b d e i j m n", real=True)
    v, w = M([a, b]), M([d, e])
    A = M.hstack(v, w)
    equal(k, "unit square images", A * M([[1, 0, 1], [0, 1, 1]]), M.hstack(v, w, v + w))
    equal(k, "determinant", A.det(), a * e - b * d)
    equal(k, "area squared", v.dot(v) * w.dot(w) - v.dot(w) ** 2, A.det() ** 2)
    equal(k, "order", M.hstack(w, v).det(), -A.det())
    example = M([[-3, 2], [1, 1]])
    equal(k, "orientation", example.det(), -5)
    equal(k, "area", abs(example.det()), 5)
    equal(k, "reversed order", M.hstack(example[:, 1], example[:, 0]).det(), 5)

    k = "threeblue.10.2"
    v, w = M([a, b, d]), M([e, i, j])
    p = v.cross(w)
    equal(k, "perpendicular to first", p.dot(v), 0)
    equal(k, "perpendicular to second", p.dot(w), 0)
    equal(k, "area squared", p.dot(p), v.dot(v) * w.dot(w) - v.dot(w) ** 2)
    equal(k, "orientation", M.hstack(v, w, p).det(), p.dot(p))
    V, W = M([0, 0, 2]), M([0, 2, 0])
    equal(k, "equal lengths", (V.norm(), W.norm()), (2, 2))
    equal(k, "right angle", V.dot(W), 0)
    equal(k, "square area", V.cross(W).norm(), 4)
    equal(k, "direction", V.cross(W), M([-4, 0, 0]))

    k = "threeblue.11.1"
    X, Y, Z = sp.symbols("X Y Z", real=True)
    u, other = M([X, Y, Z]), M(sp.symbols("r1:4", real=True))

    def volume(first):
        return M.hstack(first, v, w).det()

    equal(k, "linear first column", volume(m * u + n * other), m * volume(u) + n * volume(other))
    equal(k, "unique coefficients", M([volume(sp.eye(3)[:, q]) for q in range(3)]), p)
    equal(k, "dot identity", volume(u), p.dot(u))
    V, W = M([1, 2, 0]), M([0, 1, 3])
    poly = M.hstack(u, V, W).det()
    equal(k, "expansion", poly, 6 * X - 3 * Y + Z)
    equal(k, "coefficients", M([poly.coeff(q) for q in u]), M([6, -3, 1]))
    equal(k, "cross product", V.cross(W), M([6, -3, 1]))

    k = "threeblue.11.2"
    # For independent v, w, |p| > 0.
    equal(k, "signed height times area", p.norm() * u.dot(p / p.norm()), volume(u))
    V, W, T = M([2, 0, 0]), M([0, 3, 0]), M([4, 5, -2])
    N = V.cross(W)
    equal(k, "base area", N.norm(), 6)
    equal(k, "unit normal", N / N.norm(), M([0, 0, 1]))
    equal(k, "signed height", T.dot(N / N.norm()), -2)
    equal(k, "signed volume", M.hstack(T, V, W).det(), -12)
    equal(k, "ordinary volume", abs(T.dot(N)), 12)

    k = "threeblue.12.1"
    angle = sp.Symbol("theta", real=True)
    Q = M([[cos(angle), -sin(angle)], [sin(angle), cos(angle)]])
    equal(k, "rotation preserves dot products", Q.T * Q, sp.eye(2))
    equal(k, "all inputs", Q.T * (Q * M([X, Y])), M([X, Y]))
    Q = Q.subs(angle, pi / 6)
    equal(k, "columns", Q, M([[sp.sqrt(3), -1], [1, sp.sqrt(3)]]) / 2)
    target = M([1, 2])
    xy = M([1 + sp.sqrt(3) / 2, sp.sqrt(3) - sp.S.Half])
    equal(k, "first dot product", Q[:, 0].dot(target), xy[0])
    equal(k, "second dot product", Q[:, 1].dot(target), xy[1])
    equal(k, "forward substitution", Q * xy, target)
    equal(k, "direct solve", Q.LUsolve(target), xy)

    k = "threeblue.12.2"
    first, second = sp.eye(2)[:, 0], sp.eye(2)[:, 1]
    vector = M([X, Y])
    equal(k, "x signed area", M.hstack(vector, second).det(), X)
    equal(k, "y signed area", M.hstack(first, vector).det(), Y)
    B = M([[i, j], [m, n]])
    equal(k, "all signed areas", (A * B).det(), A.det() * B.det())
    equal(k, "first column", M.hstack(A * vector, A[:, 1]).det(), X * A.det())
    equal(k, "second column", M.hstack(A[:, 0], A * vector).det(), Y * A.det())
    A, rhs = M([[2, -1], [0, 1]]), M([4, 2])
    Dx, Dy = M.hstack(rhs, A[:, 1]).det(), M.hstack(A[:, 0], rhs).det()
    equal(k, "denominator", A.det(), 2)
    equal(k, "first numerator", Dx, 6)
    equal(k, "second numerator", Dy, 4)
    equal(k, "ratios", M([Dx, Dy]) / A.det(), M([3, 2]))
    equal(k, "direct solve", A.LUsolve(rhs), M([3, 2]))
    equal(k, "forward substitution", A * M([3, 2]), rhs)


def verify():
    counts.clear()
    differential_examples()
    linear_examples()
    if len(counts) != 12:
        raise ValueError("Missing mathematical checks")
    return dict(counts)


if __name__ == "__main__":
    report = verify()
    print(f"{sum(report.values())} mathematical checks passed in {len(report)} sections")
