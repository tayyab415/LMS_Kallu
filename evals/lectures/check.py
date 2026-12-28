"""Recompute the answer keys for the two lecture courses.

Run: python3 -m evals.lectures.check          (prints a count, exits 1 on any mismatch)
     python3 -m evals.lectures.check --pin    (after re-reading changed items, record their text)

Each question has one entry in CHECKS. An entry says, for each of the three
choices, whether that choice is true. The check then requires exactly one true
choice, sitting at the stored answer index.

Laplace items are recomputed from the definition: the integral of e^(-st) f(t)
is evaluated numerically at several values of s and compared with each choice.
Linear algebra items are recomputed by direct arithmetic, and the result is
compared with the numbers read out of each choice. A few items ask about an
idea and have nothing to compute; they are marked `judged` and name the right
choice a second time, typed here separately from the bank.

Laplace entries list their verdicts in stored choice order, so pinned.json
keeps a hash of every question and its choices. A changed item fails until it
is checked again and pinned.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from mpmath import mp, mpf, quad, exp, sin, cos, sinh, cosh, log, atan, pi, sqrt

mp.dps = 20
ROOT = Path(__file__).resolve().parents[2]
PINS = Path(__file__).with_name("pinned.json")
TOL = mpf("1e-9")
S = [mpf("2.3"), mpf("3.7")]          # test points for s
HI = lambda a: [mpf(a) + mpf("1.6"), mpf(a) + mpf("2.9")]   # for signals growing like e^(at)
T = [mpf("0.37"), mpf("1.3"), mpf("2.9")]                   # test points for t


def close(a, b):
    return abs(a - b) < TOL


def integral(f, a, b):
    """Integrate f over [a, b] in pieces of width 2, so oscillations are resolved."""
    n = max(1, int((b - a) / 2))
    return quad(f, [a + (b - a) * k / n for k in range(n + 1)])


def L(f, s, start=0):
    """Laplace transform at s of a signal that is zero before `start`. Cut off at t = start + 40."""
    return integral(lambda t: exp(-s * t) * f(t), mpf(start), mpf(start) + 40)


def transform(f, F, pts=S, start=0):
    """True if F(s) is the transform of f at every test point."""
    return all(close(L(f, s, start), F(s)) for s in pts)


def same(f, g, pts=T):
    return all(close(f(t), g(t)) for t in pts)


def conv(f, g, t):
    return integral(lambda u: f(u) * g(t - u), mpf(0), t)


def nums(text):
    text = text.replace("−", "-").replace("⅓", "0.3333333333").replace("½", "0.5")
    return [float(x) for x in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", text)]


# --- ways to write an entry -------------------------------------------------

def order(fn):
    """Verdicts in stored choice order."""
    return ("computed", lambda choices: list(fn()))


def value(*target):
    """The choice whose leading numbers equal the recomputed target."""
    def check(choices):
        want = [float(x) for x in target]
        return [[round(v, 6) for v in nums(c)[:len(want)]] == [round(v, 6) for v in want] for c in choices]
    return ("computed", check)


def judged(start, why):
    """Nothing to compute: the right choice is named again here."""
    return ("judged", lambda choices: [c.startswith(start) for c in choices])


def mat(*cols):
    """A matrix from its columns, as a function on vectors."""
    return lambda v: [sum(c[i] * x for c, x in zip(cols, v)) for i in range(len(cols[0]))]


def det2(a, b, c, d):
    return a * d - b * c


def H(a):
    return lambda t: 1 if t >= a else 0


CHECKS = {}

# --- Laplace transforms -----------------------------------------------------
C = CHECKS
C["lt-basics.diag"] = order(lambda: [
    transform(lambda t: 4 * exp(3 * t), lambda s: 4 / (s - 3), HI(3)),
    transform(lambda t: 4 * exp(-3 * t), lambda s: 4 / (s - 3), HI(3)),
    False])                      # 4/(t − 3) has a pole at t = 3, so it has no transform
C["lt-basics.0.study"] = order(lambda: [          # tested with f = t, g = e^(−t)
    transform(lambda t: 2 * t - exp(-t), lambda s: 2 / s**2 - 1 / (s + 1)),
    False,                       # an expression in s is not a signal over time
    transform(lambda t: t - 2 * exp(-t), lambda s: 2 / s**2 - 1 / (s + 1))])
C["lt-basics.0.recheck"] = order(lambda: [
    transform(lambda t: 6 - 2 * t, F) for F in (lambda s: -12 / s**3, lambda s: 6 / s - 2 / s**2,
                                                 lambda s: 6 * s - 2 * s**2)])
C["lt-basics.0.later"] = order(lambda: [
    False,                       # 5/t is not integrable at t = 0
    False,                       # still an expression in s
    transform(lambda t: mpf(5), lambda s: 5 / s)])
C["lt-basics.1.study"] = order(lambda: [
    transform(f, lambda s: 3 / (s**2 + 36)) for f in (lambda t: 3 * sin(6 * t), lambda t: sin(6 * t) / 2,
                                                       lambda t: 3 * cos(6 * t))])
C["lt-basics.1.recheck"] = order(lambda: [
    transform(f, lambda s: s / (s**2 - 9), HI(3)) for f in (lambda t: cos(3 * t), lambda t: sinh(3 * t),
                                                             lambda t: cosh(3 * t))])
C["lt-basics.1.later"] = order(lambda: [
    transform(f, lambda s: 2 / s + 12 / s**4) for f in (lambda t: 2 + 2 * t**3, lambda t: 2 + 12 * t**3,
                                                         lambda t: 2 + 4 * t**3)])
C["lt-basics.2.study"] = order(lambda: [
    transform(lambda t: sin(t) * sin(2 * t), F) for F in (
        lambda s: 2 / ((s**2 + 1) * (s**2 + 4)),
        lambda s: (s / (s**2 + 1) + s / (s**2 + 9)) / 2,
        lambda s: (s / (s**2 + 1) - s / (s**2 + 9)) / 2)])
C["lt-basics.2.recheck"] = order(lambda: [
    same(lambda t: sin(5 * t) * sin(t), lambda t: (cos(4 * t) - cos(6 * t)) / 2),
    transform(lambda t: sin(5 * t) * sin(t), lambda s: 5 / (s**2 + 25) / (s**2 + 1)),
    same(lambda t: sin(5 * t) * sin(t), lambda t: (cos(4 * t) + cos(6 * t)) / 2)])
C["lt-basics.2.later"] = order(lambda: [
    False,                       # the product itself is not a sum of single tones
    same(lambda t: sin(10 * t) * sin(2 * t), lambda t: (cos(8 * t) - cos(12 * t)) / 2),
    same(lambda t: sin(10 * t) * sin(2 * t), lambda t: cos(20 * t))])

C["lt-shift.diag"] = order(lambda: [
    transform(lambda t: exp(3 * t) * cos(2 * t), F, HI(3)) for F in (
        lambda s: s / ((s - 3)**2 + 4), lambda s: (s - 3) / ((s - 3)**2 + 4),
        lambda s: (s + 3) / ((s + 3)**2 + 4))])
C["lt-shift.0.study"] = order(lambda: [
    transform(lambda t: exp(-2 * t) * cos(t), F) for F in (
        lambda s: (s - 2) / ((s - 2)**2 + 1), lambda s: (s + 2) / ((s + 2)**2 + 1),
        lambda s: s / ((s + 2)**2 + 1))])
C["lt-shift.0.recheck"] = order(lambda: [
    transform(lambda t: exp(-4 * t) * t**2, F) for F in (
        lambda s: 2 / (s - 4)**3, lambda s: 2 * exp(-4 * s) / s**3, lambda s: 2 / (s + 4)**3)])
C["lt-shift.0.later"] = order(lambda: [          # 1/s² is the transform of t
    transform(lambda t: exp(-t) * t, lambda s: 1 / (s + 1)**2) and close(L(lambda t: exp(-t) * t, 1), mpf(1) / 4),
    transform(lambda t: exp(-t) * t, lambda s: 1 / (s - 1)**2),
    transform(lambda t: exp(-t) * t, lambda s: exp(-1) / s**2)])


def _decay():
    grows = transform(lambda t: exp(3 * t) * sin(2 * t) / 2, lambda s: 1 / (s**2 - 6 * s + 13), HI(3))
    decays = transform(lambda t: exp(-3 * t) * sin(2 * t) / 2, lambda s: 1 / (s**2 + 6 * s + 13))
    assert grows and decays
    return [False, False, True]   # −6s inverts with e^(3t) (grows); +6s inverts with e^(−3t) (dies away)


C["lt-shift.1.study"] = order(_decay)
C["lt-shift.1.recheck"] = order(lambda: [
    transform(f, lambda s: 1 / (s - 5)**2, HI(5)) for f in (
        lambda t: t * exp(5 * t), lambda t: t * exp(-5 * t), lambda t: exp(5 * t))])
C["lt-shift.1.later"] = order(lambda: [
    transform(f, lambda s: 1 / (s**2 + 2 * s + 5), HI(1)) for f in (
        lambda t: exp(t) * sin(2 * t) / 2, lambda t: exp(-t) * sin(2 * t) / 2,
        lambda t: sin(sqrt(5) * t) / sqrt(5))])
C["lt-shift.2.study"] = order(lambda: [
    transform(lambda t: exp(t) * sin(2 * t) * cos(3 * t), F, HI(1)) for F in (
        lambda s: (5 / ((s - 1)**2 + 25) - 1 / ((s - 1)**2 + 1)) / 2,
        lambda s: (5 / ((s - 1)**2 + 25) + 1 / ((s - 1)**2 + 1)) / 2,
        lambda s: (5 / ((s + 1)**2 + 25) - 1 / ((s + 1)**2 + 1)) / 2)])
C["lt-shift.2.recheck"] = order(lambda: [
    transform(lambda t: exp(-t) * sin(4 * t) * cos(t), F, HI(1)) for F in (
        lambda s: (5 / ((s + 1)**2 + 25) + 3 / (s**2 + 9)) / 2,
        lambda s: (5 / ((s + 1)**2 + 25) + 3 / ((s + 1)**2 + 9)) / 2,
        lambda s: (5 / ((s - 1)**2 + 25) + 3 / ((s - 1)**2 + 9)) / 2)])
C["lt-shift.2.later"] = order(lambda: [          # each plan, carried out, against the true transform
    transform(lambda t: exp(-3 * t) * sin(6 * t) * cos(2 * t), F, HI(3)) for F in (
        lambda s: 6 / ((s + 3)**2 + 36) * s / (s**2 + 4),
        lambda s: 6 / ((s - 3)**2 + 36) * (s - 3) / ((s - 3)**2 + 4),
        lambda s: (8 / ((s + 3)**2 + 64) + 4 / ((s + 3)**2 + 16)) / 2)])

C["lt-step.diag"] = order(lambda: [              # tested with f = sin t, so F = 1/(s² + 1)
    transform(lambda t: sin(t - 5), F, S, start=5) for F in (
        lambda s: 1 / ((s - 5)**2 + 1), lambda s: exp(5 * s) / (s**2 + 1), lambda s: exp(-5 * s) / (s**2 + 1))])
C["lt-step.0.study"] = order(lambda: [           # tested with f = cos t, so F = s/(s² + 1)
    transform(lambda t: cos(t - 2), F, S, start=2) for F in (
        lambda s: exp(-2) * s / (s**2 + 1), lambda s: exp(2 * s) * s / (s**2 + 1),
        lambda s: exp(-2 * s) * s / (s**2 + 1))])
C["lt-step.0.recheck"] = order(lambda: [
    transform(lambda t: t - 3, F, S, start=3) for F in (
        lambda s: exp(-3 * s) / s**2, lambda s: 1 / (s - 3)**2, lambda s: 1 / s**2 - 3 / s)])
C["lt-step.0.later"] = order(lambda: [
    transform(lambda t: mpf(2), F, HI(5), start=5) for F in (
        lambda s: 2 / (s - 5), lambda s: 2 * exp(-5 * s) / s, lambda s: 2 / s - 5)])


def _late_ramp():
    F = lambda s: exp(-2 * s) / s**2
    delayed = transform(lambda t: t - 2, F, S, start=2)      # 0 before t = 2
    undelayed = transform(lambda t: t - 2, F)                 # the student's t − 2 for all t
    damped = transform(lambda t: t * exp(-2 * t), F)
    return [delayed and not undelayed and (1 - 2) == -1, undelayed, damped]


C["lt-step.1.study"] = order(_late_ramp)
C["lt-step.1.recheck"] = order(lambda: [
    transform(lambda t: sin(t - pi), lambda s: exp(-pi * s) / (s**2 + 1)),
    transform(lambda t: sin(t - pi), lambda s: exp(-pi * s) / (s**2 + 1), S, start=pi),
    transform(lambda t: exp(-pi * t) * sin(t), lambda s: exp(-pi * s) / (s**2 + 1))])
C["lt-step.1.later"] = order(lambda: [
    all(close(integral(lambda t: exp(-s * t), mpf(a), mpf(b)), exp(-s) / s - exp(-4 * s) / s) for s in S)
    for a, b in ((0, 3), (4, 44), (1, 4))])
C["lt-step.2.study"] = order(lambda: [
    transform(lambda t: exp(t), F, HI(1), start=2) for F in (
        lambda s: exp(-2 * s) / (s - 1), lambda s: exp(2 - 2 * s) / (s - 1), lambda s: 1 / (s - 1))])
C["lt-step.2.recheck"] = order(lambda: [
    transform(f, lambda s: exp(-3 * s) / (s - 2), HI(2), start=3) for f in (
        lambda t: exp(2 * t - 3), lambda t: exp(2 * t), lambda t: exp(2 * (t - 3)))])
C["lt-step.2.later"] = order(lambda: [
    close(L(lambda t: t - 4, 1, start=4), v) and (v != exp(-4) or round(float(v), 3) == 0.018)
    for v in (exp(-4), mpf(1), mpf(-3))])

C["lt-times.diag"] = order(lambda: [
    transform(lambda t: t * sin(t), F) for F in (
        lambda s: 2 * s / (s**2 + 1)**2, lambda s: -2 * s / (s**2 + 1)**2, lambda s: 1 / (s**2 + 1)**2)])
C["lt-times.0.study"] = order(lambda: [
    transform(lambda t: t**2 * exp(3 * t), F, HI(3)) for F in (
        lambda s: 2 / (s - 3)**3, lambda s: 1 / (s - 3)**2, lambda s: 1 / (s - 3)**3)])
C["lt-times.0.recheck"] = order(lambda: [
    transform(lambda t: t * exp(2 * t), F, HI(2)) for F in (
        lambda s: -1 / (s - 2)**2, lambda s: 1 / (s - 2)**2, lambda s: 2 / (s - 2)**3)])
C["lt-times.0.later"] = order(lambda: [
    transform(f, lambda s: 1 / (s + 4)**2) for f in (
        lambda t: -t * exp(-4 * t), lambda t: exp(-8 * t), lambda t: t * exp(-4 * t))])
C["lt-times.1.study"] = order(lambda: [
    transform(f, lambda s: log((s + 1) / (s - 1)), HI(1)) for f in (
        lambda t: (exp(-t) - exp(t)) / t, lambda t: (exp(t) - exp(-t)) / t, lambda t: exp(-t) - exp(t))])


def _undo_times_t():
    # The rule, checked on F = 1/(s − 2): F′ = −1/(s − 2)² is the transform of −t e^(2t).
    assert transform(lambda t: -t * exp(2 * t), lambda s: -1 / (s - 2)**2, HI(2))
    return [same(lambda t: -t * f(t), lambda t: -t * exp(2 * t)) for f in (
        lambda t: -exp(2 * t), lambda t: -t**2 * exp(2 * t), lambda t: exp(2 * t))]


C["lt-times.1.recheck"] = order(_undo_times_t)
C["lt-times.1.later"] = order(lambda: [
    transform(f, lambda s: atan(1 / s)) for f in (
        lambda t: sin(t) / t, lambda t: -sin(t) / t, lambda t: t * sin(t))])
C["lt-times.2.study"] = order(lambda: [
    close(L(lambda t: cos(2 * t), 1), v) for v in (mpf(-3) / 25, mpf(-1) / 5, mpf(1) / 5)])
C["lt-times.2.recheck"] = order(lambda: [
    close(L(lambda t: t * cos(2 * t), 3), v) for v in (
        mpf(9 - 4) / (9 + 4)**2, mpf(9 - 4) / (9 + 4), mpf(4 - 9) / (9 + 4)**2)])
C["lt-times.2.later"] = order(lambda: [
    close(L(lambda t: t * sin(t), 2), v) for v in (mpf(1) / 2, mpf(4) / 25, mpf(-4) / 25)])

C["lt-divide.diag"] = order(lambda: [
    transform(lambda t: sin(t) / t, F) for F in (
        lambda s: atan(s),                   # ∫₀^s du/(u² + 1)
        lambda s: quad(lambda u: 1 / (u**2 + 1), [s, mp.inf]),
        lambda s: -2 * s / (s**2 + 1)**2)])


def _grows(F, s=mpf(2)):
    """The partial integrals of F from s keep growing as the upper limit grows."""
    v = [quad(F, [s, 10, 50]), quad(F, [50, 100, 500]), quad(F, [500, 1000, 5000])]
    return all(x > 2 for x in v)             # each tenfold step adds more than 2


def _cos_over_t():
    assert _grows(lambda u: u / (u**2 + 1))   # L{cos t} = s/(s² + 1), integrated upwards
    return [False, True, False]              # only unbounded growth shows that no limit exists


C["lt-divide.0.study"] = order(_cos_over_t)
C["lt-divide.0.recheck"] = order(lambda: [
    close(L(lambda t: sin(t) / t, sqrt(3)), v) for v in (pi / 3, pi / 4, pi / 6)])


def _one_minus_exp():
    f = lambda t: (1 - exp(-t)) / t          # tends to 1 at t = 0 and decays like 1/t
    lhs = lambda s: L(f, s)
    exists = all(close(lhs(s), log((s + 1) / s)) for s in S)
    return [exists, not exists, all(close(lhs(s), 1 / s - 1 / (s + 1)) for s in S)]


C["lt-divide.0.later"] = order(_one_minus_exp)
C["lt-divide.1.study"] = order(lambda: [
    transform(f, lambda s: 1 / (s * (s + 1))) for f in (
        lambda t: -exp(-t), lambda t: exp(-t) - 1, lambda t: 1 - exp(-t))])
C["lt-divide.1.recheck"] = order(lambda: [
    transform(f, lambda s: 1 / s**4) for f in (lambda t: t**3 / 6, lambda t: t**3, lambda t: t**2 / 2)])
C["lt-divide.1.later"] = order(lambda: [         # tested with rate f = t e^(−t), F = 1/(s + 1)²
    transform(lambda t: 1 - exp(-t) - t * exp(-t), G) for G in (     # volume = ∫₀^t f
        lambda s: s / (s + 1)**2, lambda s: 1 / (s * (s + 1)**2), lambda s: 1 / (s + 1))])


def _difference_of_exps():
    f = lambda t: (exp(-t) - exp(-3 * t)) / t
    a = transform(f, lambda s: log((s + 3) / (s + 1)))
    return [a, not a, transform(f, lambda s: log((s + 1) / (s + 3)))]


C["lt-divide.2.study"] = order(_difference_of_exps)


def _sign_check():
    f = lambda t: (exp(-4 * t) - exp(2 * t)) / t
    v = L(f, 3)
    assert close(v, log(mpf(1) / 7))
    negative_signal = all(f(t) < 0 for t in T)
    return [v > 0, v < 0 and negative_signal, False]   # log(1/7) < 0 is a legitimate value


C["lt-divide.2.recheck"] = order(_sign_check)


def _sum_of_exps():
    diverges = _grows(lambda u: 1 / (u + 1) + 1 / (u + 2))
    return [False, not diverges, diverges]


C["lt-divide.2.later"] = order(_sum_of_exps)


def _conv_diag():                             # tested with f = t, g = e^(−t)
    FG = lambda s: 1 / (s**2 * (s + 1))
    h = lambda t: t - 1 + exp(-t)
    assert all(close(conv(lambda u: u, lambda u: exp(-u), t), h(t)) for t in T)
    return [transform(lambda t: t * exp(-t), FG), transform(lambda t: t + exp(-t), FG), transform(h, FG)]


C["lt-convolve.diag"] = order(_conv_diag)


def _conv_square():
    F = lambda s: 1 / (s - 1)**2
    e = lambda u: exp(u)
    assert all(close(integral(lambda u: e(u) * e(u), mpf(0), t), (exp(2 * t) - 1) / 2) for t in T)
    setup = all(close(conv(e, e, t), t * exp(t)) for t in T)
    return [transform(lambda t: (exp(2 * t) - 1) / 2, F, HI(2)),
            transform(lambda t: exp(2 * t), F, HI(2)),
            setup and transform(lambda t: t * exp(t), F, HI(2))]


C["lt-convolve.0.study"] = order(_conv_square)


def _conv_step():
    F = lambda s: 1 / (s * (s - 1))
    integral_is = lambda g: all(close(conv(lambda u: exp(u), lambda u: mpf(1), t), g(t)) for t in T)
    return [integral_is(lambda t: exp(t) - 1) and transform(lambda t: exp(t) - 1, F, HI(1)),
            transform(lambda t: exp(t), F, HI(1)),
            integral_is(lambda t: exp(t))]


C["lt-convolve.0.recheck"] = order(_conv_step)


def _conv_filter():                           # f = 1 and g = e^(−t) have these transforms
    out = lambda t: conv(lambda u: mpf(1), lambda u: exp(-u), t)
    assert all(close(out(t), 1 - exp(-t)) for t in T)
    return [transform(lambda t: 1 - exp(-t), G) for G in (
        lambda s: 1 / s + 1 / (s + 1), lambda s: 1 / (s * (s + 1)), lambda s: 1 / (2 * s + 1))]


C["lt-convolve.0.later"] = order(_conv_filter)
C["lt-convolve.1.study"] = order(lambda: [
    transform(f, lambda s: 4 * s / (s**2 + 4)**2) for f in (
        lambda t: t * sin(2 * t), lambda t: 4 * t * sin(2 * t), lambda t: t * sin(4 * t))])
C["lt-convolve.1.recheck"] = order(lambda: [
    close(conv(cos, sin, pi / 2), v) for v in (mpf(0), pi / 4, pi / 2)])


def _resonance():
    h = lambda t: t * sin(t) / 2
    assert transform(h, lambda s: s / (s**2 + 1)**2)
    peaks = [abs(h(pi / 2 + 2 * pi * k)) for k in range(4)]
    growing = all(a < b for a, b in zip(peaks, peaks[1:]))
    return [False if growing else True, False, growing]


C["lt-convolve.1.later"] = order(_resonance)


def _swap():
    rule = lambda a, b: (lambda t: (a * sin(a * t) - b * sin(b * t)) / (a * a - b * b))
    first = lambda t: (3 * sin(3 * t) - 2 * sin(2 * t)) / 5
    classmate = lambda t: (2 * sin(2 * t) - 3 * sin(3 * t)) / 5
    assert same(rule(3, 2), first)
    throughout = same(rule(2, 3), classmate)                  # swap a and b everywhere
    numerator_only = same(lambda t: (2 * sin(2 * t) - 3 * sin(3 * t)) / (9 - 4), classmate)
    equivalent = same(first, classmate)
    return [throughout, numerator_only and not throughout, equivalent]


C["lt-convolve.2.study"] = order(_swap)
C["lt-convolve.2.recheck"] = order(lambda: [
    close((2 * sin(2 * pi / 6) - 3 * sin(3 * pi / 6)) / (4 - 9), v) for v in (
        mpf(3) / 5, (3 + sqrt(3)) / 5, (3 - sqrt(3)) / 5)])


def _at_zero():
    h = lambda t: (2 * sin(2 * t) - sin(t)) / 3
    assert transform(h, lambda s: s**2 / ((s**2 + 1) * (s**2 + 4)))
    assert all(close(conv(lambda u: cos(u), lambda u: cos(2 * u), t), h(t)) for t in T)
    return [close(h(mpf(0)), v) for v in (0, 1, mpf(1) / 3)]


C["lt-convolve.2.later"] = order(_at_zero)

# --- Linear algebra ---------------------------------------------------------
add = lambda a, b: [x + y for x, y in zip(a, b)]
scale = lambda k, a: [k * x for x in a]
cross = lambda a, b: a[0] * b[1] - a[1] * b[0]            # zero when two 2D vectors line up

C["la-vectors.diag"] = value(*add([2, -1], [-3, 4]))
C["la-vectors.0.study"] = order(lambda: [v == [-3, 2] for v in ([-3, 2], [-2, 3], [-2, -3])])   # 3 left, 2 up
C["la-vectors.0.recheck"] = judged("The first is 4 left and 1 up", "first entry is the x move, second the y move")
C["la-vectors.0.later"] = judged("[−5, 2]", "west is the negative x direction, north the positive y direction")
C["la-vectors.1.study"] = order(lambda: [
    False,                                                # both orders give the same sum
    add([3, 1], [-1, 2]) == add([-1, 2], [3, 1]) == [2, 3],
    add([3, 1], [-1, 2]) == [4, 3]])
C["la-vectors.1.recheck"] = value(6 - 2, 4 - 5)
C["la-vectors.1.later"] = value(*add([3, 2], [3, -2]))
C["la-vectors.2.study"] = value(*scale(-0.5, [4, -2]))
C["la-vectors.2.recheck"] = order(lambda: [
    [round(k * 6, 6), round(k * -9, 6)] == [-2, 3] for k in (-1 / 3, 1 / 3, -3)])
C["la-vectors.2.later"] = value(*scale(1.5, [2, 3]))

C["la-span.diag"] = order(lambda: [cross(*p) != 0 for p in (
    ([1, 2], [2, 4]), ([1, 2], [2, 1]), ([1, 2], [-1, -2]))])
C["la-span.0.study"] = order(lambda: [             # the robot moved by (4, −4) − (2, −1) = [2, −3]
    m == [4 - 2, -4 - (-1)] for m in ([3, -2], [2, -3], [3, 2])])   # ordered [−3, 2]: negated, swapped, made positive
C["la-span.0.recheck"] = order(lambda: [           # keep x = 3, double y = −2
    v == [3, 2 * -2] for v in ([6, -4], [3, 4], [3, -4])])
C["la-span.0.later"] = value(*add(scale(2, [1, 1]), scale(1, [1, -1])))
C["la-span.1.study"] = order(lambda: [cross(*p) == 0 for p in (
    ([2, 4], [4, 2]), ([1, 0], [0, 3]), ([2, 4], [-1, -2]))])
C["la-span.1.recheck"] = order(lambda: [
    cross([1, 2], [3, 6]) == 0 and cross([1, 2], [4, 7]) != 0,   # one line, and the target is off it
    cross([1, 2], [3, 6]) != 0,
    add([1, 2], [3, 6]) == [4, 7]])
C["la-span.1.later"] = order(lambda: [
    cross([1, 0], [2, 0]) != 0, cross([1, 0], [2, 0]) == 0, False])   # any multiple is reachable, not two points
C["la-span.2.study"] = order(lambda: [             # tested with u = [1, 0], v = [0, 1], w = −2u
    cross([-2, 0], [0, 1]) != 0,                   # w and v: independent, so a basis
    cross([-2, 0], [1, 0]) != 0,                   # w and u line up
    False])                                        # three vectors in the plane are always redundant


def det3(a, b, c):
    return (a[0] * (b[1] * c[2] - b[2] * c[1]) - b[0] * (a[1] * c[2] - a[2] * c[1])
            + c[0] * (a[1] * b[2] - a[2] * b[1]))


C["la-span.2.recheck"] = order(lambda: [
    det3([1, 0, 0], [0, 1, 0], [2, 3, 0]) != 0,    # would fill space
    det3([1, 0, 0], [0, 1, 0], [2, 3, 0]) == 0 and add(scale(2, [1, 0, 0]), scale(3, [0, 1, 0])) == [2, 3, 0],
    False])                                        # a and b are not multiples of each other, so not a line
C["la-span.2.later"] = judged("It is linearly dependent", "C = ½A + ½B is a combination of the others")

C["la-maps.diag"] = value(*mat([1, 2], [3, 1])([1, 1]))
C["la-maps.0.study"] = judged("The origin has moved", "a slide keeps lines straight and sends [0, 0] to [1, 0]")


def _rot_about(cx, cy, deg=30):
    a = mp.radians(deg)
    return lambda p: [cx + cos(a) * (p[0] - cx) - sin(a) * (p[1] - cy), cy + sin(a) * (p[0] - cx) + cos(a) * (p[1] - cy)]


C["la-maps.0.recheck"] = order(lambda: [           # every map here keeps lines; test the origin
    all(abs(x) < TOL for x in f([0, 0])) for f in (
        _rot_about(0, 0), lambda p: [p[0], p[1] + 2], _rot_about(1, 0))])
C["la-maps.0.later"] = judged("No: straight lines become curved", "both conditions must hold")
C["la-maps.1.study"] = value(*mat([2, 1], [-1, 3])([3, 2]))
C["la-maps.1.recheck"] = order(lambda: [mat([0, 2], [1, 1])(v) == [3, 5] for v in ([3, 5], [1, 3], [3, 1])])
C["la-maps.1.later"] = value(*mat([1, 0], [1, 1])([2, 3]))
_rows = lambda top, bottom: mat([top[0], bottom[0]], [top[1], bottom[1]])
C["la-maps.2.study"] = order(lambda: [
    m([1, 0]) == [0, -1] and m([0, 1]) == [1, 0] for m in (
        _rows([0, -1], [1, 0]), _rows([0, 1], [-1, 0]), _rows([1, 0], [0, -1]))])
C["la-maps.2.recheck"] = order(lambda: [
    all(mat([2, 0], [0, 3])(p) == f(p) for p in ([1, 0], [0, 1], [2, 5])) for f in (
        lambda p: [3 * p[0], 2 * p[1]], lambda p: [p[0] + 2, p[1] + 3], lambda p: [2 * p[0], 3 * p[1]])])
C["la-maps.2.later"] = order(lambda: [             # flip across the y-axis: (x, y) → (−x, y)
    all(m(p) == [-p[0], p[1]] for p in ([1, 0], [0, 1], [2, 5])) for m in (
        mat([-1, 0], [0, 1]), mat([1, 0], [0, -1]), mat([0, 1], [1, 0]))])

C["la-compose.diag"] = judged("B, the one on the right", "ABv = A(Bv): B meets the vector first")
R_ = lambda p: [-p[1], p[0]]
S_ = lambda p: [p[0] + p[1], p[1]]
C["la-compose.0.study"] = order(lambda: [S_(R_(v)) == [1, 3] for v in ([3, 2], [4, -1], [-3, -2])])
C["la-compose.0.recheck"] = order(lambda: [        # wanted: shear first, then rotation
    all(f(p) == R_(S_(p)) for p in ([1, 0], [0, 1], [2, 5])) for f in (
        lambda p: S_(R_(p)), lambda p: R_(S_(p)), lambda p: S_(S_(p)))])
C["la-compose.0.later"] = judged("F K T v", "the first move, T, sits next to the vector")
mul = lambda A, B: [A(col) for col in B]           # columns of AB, given the columns of B
C["la-compose.1.study"] = order(lambda: [
    mul(mat([1, 0], [1, 1]), ([0, 1], [-1, 0])) == cols for cols in (
        [[0, 0], [-1, 0]], [[1, 1], [-1, 0]], [[0, 1], [-1, 1]])])
C["la-compose.1.recheck"] = value(*mat([2, 0], [0, 2])([1, 3]))
C["la-compose.1.later"] = value(*mat([0, 1], [1, 0])(mat([2, 0], [0, 1])([1, 0])))


def _regroup():
    A, B, Cm, D = mat([1, 2], [3, 5]), mat([2, 0], [0, 1]), mat([0, 1], [1, 0]), mat([1, 1], [0, 3])
    pts = ([1, 0], [0, 1], [2, 5])
    want = lambda p: A(B(Cm(D(p))))
    return [all(f(p) == want(p) for p in pts) for f in (
        lambda p: A(Cm(B(D(p)))), lambda p: A(D(B(Cm(p)))), lambda p: A(B(Cm(D(p)))))]


C["la-compose.2.study"] = order(_regroup)
F_ = lambda p: [p[0], -p[1]]
C["la-compose.2.recheck"] = order(lambda: [
    (R_(F_([1, 0])), F_(R_([1, 0]))) == pair for pair in (
        ([0, 1], [0, -1]), ([0, 1], [0, 1]), ([0, -1], [0, 1]))])
C["la-compose.2.later"] = judged("Order can matter, but grouping never does", "AB ≠ BA in general; (AB)C = A(BC) always")

C["la-space.diag"] = judged("Nine", "three landing spots with three coordinates each")
C["la-space.0.study"] = judged("All three entries of the first column", "one landing spot is one column")
C["la-space.0.recheck"] = order(lambda: [
    all(mat(*cols)(p) == [p[0], p[1], 2 * p[2]] for p in ([1, 0, 0], [0, 1, 0], [0, 0, 1], [3, 4, 5])) for cols in (
        ([2, 0, 0], [0, 2, 0], [0, 0, 2]), ([0, 0, 2], [0, 1, 0], [1, 0, 0]), ([1, 0, 0], [0, 1, 0], [0, 0, 2]))])
_turn_z = lambda p: [-p[1], p[0], p[2]]              # quarter turn about z
assert _turn_z([1, 0, 0]) == [0, 1, 0] and _turn_z([0, 1, 0]) == [-1, 0, 0]
C["la-space.0.later"] = value(*_turn_z([0, 0, 1]))
C["la-space.1.study"] = value(*mat([1, 0, 2], [0, 1, 0], [3, 0, 1])([2, 5, 1]))
C["la-space.1.recheck"] = judged("Its second column is [4, 4, 4]", "[0, 1, 0] picks out the second column")
C["la-space.1.later"] = value(*mat([1, 0, 0], [0, 1, 0], [1, 1, 0])([0, 0, 1]))
R3 = lambda p: [p[2], p[1], -p[0]]
S3 = lambda p: [p[0], p[1], 2 * p[2]]
C["la-space.2.study"] = value(*S3(R3([1, 0, 0])))
C["la-space.2.recheck"] = judged("BA", "A acts first, so it sits on the right")
C["la-space.2.later"] = judged("Reverse B first, then reverse A", "the last move made is the first undone")

C["la-det.diag"] = value(det2(3, 1, 2, 4))
C["la-det.0.study"] = value(20 / (12 / 3))
C["la-det.0.recheck"] = value(30 * det2(2, 1, 0, 1))      # columns [2, 0] and [1, 1]
C["la-det.0.later"] = value(4 * 0.5 * 6)
C["la-det.1.study"] = order(lambda: [det2(2, 4, 1, 2) == d for d in (0, 2, 1)])   # columns [2, 1], [4, 2]
C["la-det.1.recheck"] = value(5 * abs(-2))          # the sign only flips orientation
C["la-det.1.later"] = judged("The page is mirrored", "size 1 keeps area; the minus sign flips orientation")
C["la-det.2.study"] = order(lambda: [              # a = 2, c = 4, b: 3 → 5; test with d = 7
    det2(2, 5, 4, 7 + change) == det2(2, 3, 4, 7) for change in (2, 4, -4)])
C["la-det.2.recheck"] = order(lambda: [
    (det2(3, 0, 0, 2), det2(3, 1, 2, 2)) == pair for pair in ((6, 6), (6, 8), (6, 4))])
C["la-det.2.later"] = value(det2(4, 2, 2, 1))


def items():
    bank = json.loads((ROOT / "content/lecture-bank.json").read_text())
    out = {}
    for course in json.loads((ROOT / "content/lectures.json").read_text()):
        for lesson in course["lessons"]:
            out[lesson["id"] + ".diag"] = lesson["diagnostic"]
            for n in range(len(lesson["chapters"])):
                for name in ("study", "recheck", "later"):
                    out[f"{lesson['id']}.{n}.{name}"] = bank[name][f"{lesson['id']}.{n}.quiz"]
    return out


def digest(item):
    return hashlib.sha256(json.dumps([item["question"], item["choices"]], ensure_ascii=False).encode()).hexdigest()[:16]


def run():
    """Returns (problems, computed count, judged count)."""
    todo, problems, counts = items(), [], {"computed": 0, "judged": 0}
    pins = json.loads(PINS.read_text()) if PINS.exists() else {}
    if set(todo) != set(CHECKS):
        problems.append(f"keys differ: {sorted(set(todo) ^ set(CHECKS))}")
    for key, item in todo.items():
        if key not in CHECKS:
            continue
        kind, check = CHECKS[key]
        verdicts = [bool(v) for v in check(item["choices"])]
        counts[kind] += 1
        if len(item["choices"]) != 3 or len(set(item["choices"])) != 3:
            problems.append(f"{key}: needs three different choices")
        elif verdicts.count(True) != 1:
            problems.append(f"{key}: {verdicts.count(True)} true choices {verdicts}")
        elif verdicts.index(True) != item["answer"]:
            problems.append(f"{key}: stored answer {item['answer']}, recomputed {verdicts.index(True)}")
        if pins.get(key) != digest(item):
            problems.append(f"{key}: text changed since it was checked; re-read it, then run with --pin")
    return problems, counts["computed"], counts["judged"]


if __name__ == "__main__":
    if "--pin" in sys.argv:
        PINS.write_text(json.dumps({k: digest(v) for k, v in sorted(items().items())}, indent=1) + "\n")
    problems, computed, judged_count = run()
    print("\n".join(problems) or f"{computed + judged_count} keys agree: {computed} recomputed, {judged_count} judged")
    sys.exit(bool(problems))
