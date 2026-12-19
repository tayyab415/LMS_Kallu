"""Recompute every result stated in gp.json and threeblue.json (sympy). Exit 1 on any mismatch.

    python3 -I evals/transfer/sources/check.py
"""
import sys

import sympy as sp

s, t = sp.symbols("s t", positive=True)
k = sp.Symbol("k")
E = sp.exp
ok = []


def same(name, a, b):
    good = sp.simplify(a - b) == 0
    ok.append(good)
    print("PASS" if good else "FAIL", name)


def lap(f):
    return sp.laplace_transform(f, t, s, noconds=True)


# gpt-07 periodic, T = 2π, half-wave sine
I1 = sp.integrate(E(-s * t) * sp.sin(t), (t, 0, sp.pi))
same("periodic one-period integral", I1, (1 + E(-sp.pi * s)) / (s**2 + 1))
same("periodic sine result", I1 / (1 - E(-2 * sp.pi * s)), 1 / ((s**2 + 1) * (1 - E(-sp.pi * s))))
# gpt-07 piecewise, T = 4
I2 = sp.integrate(3 * t * E(-s * t), (t, 0, 2)) + sp.integrate(6 * E(-s * t), (t, 2, 4))
same("piecewise numerator", I2, 3 / s**2 - 3 * E(-2 * s) / s**2 - 6 * E(-4 * s) / s)
# brute check of periodic formula against a long truncated sum (numerical, s = 1.3)
sv = sp.Rational(13, 10)
num = sum(sp.integrate(3 * (t - 4 * n) * E(-sv * t), (t, 4 * n, 4 * n + 2)) +
          sp.integrate(6 * E(-sv * t), (t, 4 * n + 2, 4 * n + 4)) for n in range(12))
closed = (I2 / (1 - E(-4 * s))).subs(s, sv)
ok.append(abs(float(num - closed)) < 1e-9); print("PASS" if ok[-1] else "FAIL", "periodic formula numeric")
# gpt-08 change of scale
same("sin 3t by scaling", sp.Rational(1, 3) * (1 / ((s / 3) ** 2 + 1)), 3 / (s**2 + 9))
same("sin 3t direct", lap(sp.sin(3 * t)), 3 / (s**2 + 9))
F = lambda z: (1 / z) * E(-1 / z)
G = sp.Rational(1, 3) * F(s / 3)
same("f(3t)", G, E(-3 / s) / s)
same("e^-t f(3t)", G.subs(s, s + 1), E(-3 / (s + 1)) / (s + 1))
# gpt-09 ODE 1
y = sp.Function("y")
sol1 = E(t) * (t**2 / 2 - 3 * t + 2)
same("ODE1 residual", sp.diff(sol1, t, 2) - 2 * sp.diff(sol1, t) + sol1, E(t))
same("ODE1 y(0)", sol1.subs(t, 0), 2)
same("ODE1 y'(0)", sp.diff(sol1, t).subs(t, 0), -1)
Y1 = 1 / (s - 1) ** 3 + (2 * s - 5) / (s - 1) ** 2
same("ODE1 Y split", Y1, 1 / (s - 1) ** 3 + 2 / (s - 1) - 3 / (s - 1) ** 2)
same("ODE1 transform", lap(sol1), Y1)
# gpt-09 ODE 2
same("convolution pair", sp.Rational(1, 5) * (lap(sp.cos(2 * t)) - lap(sp.cos(3 * t))), s / ((s**2 + 9) * (s**2 + 4)))
yk = (sp.cos(2 * t) - sp.cos(3 * t)) / 5 + sp.cos(3 * t) + k / 3 * sp.sin(3 * t)
kk = sp.solve(sp.Eq(yk.subs(t, sp.pi / 2), -1), k)[0]
same("ODE2 k", kk, sp.Rational(12, 5))
sol2 = sp.cos(2 * t) / 5 + sp.Rational(4, 5) * sp.cos(3 * t) + sp.Rational(4, 5) * sp.sin(3 * t)
same("ODE2 y", yk.subs(k, kk), sol2)
same("ODE2 residual", sp.diff(sol2, t, 2) + 9 * sol2, sp.cos(2 * t))
same("ODE2 y(0)", sol2.subs(t, 0), 1)
same("ODE2 y'(0)=k", sp.diff(sol2, t).subs(t, 0), kk)
same("ODE2 boundary", sol2.subs(t, sp.pi / 2), -1)

# threeblue
M = sp.Matrix
R = M([[0, -1], [1, 0]]); ok.append(R.inv() == M([[0, 1], [-1, 0]])); print("PASS" if ok[-1] else "FAIL", "rotation inverse is clockwise")
Sh = M([[1, 1], [0, 1]]); ok.append(Sh.inv() == M([[1, -1], [0, 1]])); print("PASS" if ok[-1] else "FAIL", "shear inverse")
A = M([[2, 0], [-1, 1], [-2, 1]])
ok.append(A.shape == (3, 2) and A.rank() == 2); print("PASS" if ok[-1] else "FAIL", "3x2 full rank")
B = M([[2, -2], [1, -1]]); ok.append(B.rank() == 1 and B.det() == 0); print("PASS" if ok[-1] else "FAIL", "on-screen rank-1 example")
ok.append(M([[3, 1, 4], [1, 5, 9]]).shape == (2, 3)); print("PASS", "2x3 shape")
same("dot (1,2).(3,4)", M([1, 2]).dot(M([3, 4])), 11)
same("dot four entries", M([6, 2, 8, 3]).dot(M([1, 8, 5, 3])), 71)
u = M([sp.cos(sp.pi / 6), sp.sin(sp.pi / 6)]); v = M([4, 3])
proj = v.dot(u)  # signed length of projection onto span(u)
same("projection = dot with unit u", (v.T * u)[0], proj)
same("1x2 map i->1, j->-2 on (4,3)", (M([[1, -2]]) * M([4, 3]))[0], -2)

print(f"{sum(ok)}/{len(ok)} checks passed")
sys.exit(0 if all(ok) else 1)
