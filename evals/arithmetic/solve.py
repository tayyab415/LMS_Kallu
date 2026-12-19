"""Hand-written calculations for selected, fixed quiz templates. No bank keys here."""

from dataclasses import dataclass
from fractions import Fraction as F
import re


@dataclass(frozen=True)
class Item:
    template: str
    question: str
    choices: tuple[str, ...]
    diagram: str = ""


NUMBER = r"[+-]?\d+(?:\.\d+|/\d+)?"
WORDS = {"half": F(1, 2), "one": 1, "two": 2, "second": 2, "three": 3,
         "four": 4, "five": 5, "ten": 10, "thirty": 30}
UNITS = {"": ("", 1), "metres": ("m", 1), "km": ("m", 1000),
         "kilometres": ("m", 1000), "day": ("days", 1), "days": ("days", 1),
         "bars": ("bars", 1)}


def numbers(text):
    return tuple(F(n) for n in re.findall(NUMBER, text.replace("−", "-")))


def word(text, suffix):
    match = re.search(r"\b(" + "|".join(WORDS) + ")" + suffix, text.lower())
    if not match:
        raise ValueError(f"Unknown quantity in {text!r}")
    return WORDS[match[1]]


def label(text, meanings):
    """Translate the named property of an option, independent of its position."""
    value, = (v for phrase, v in meanings.items() if phrase in text)
    return value


def quantity(option):
    if option == "The strip's length in centimetres":
        return None  # The strip is on paper, not the distance on the ground.
    match = re.fullmatch(f"({NUMBER})(?: ([a-z]+))?", option.replace("−", "-"))
    if not match or (match[2] or "") not in UNITS:
        raise ValueError(f"Unknown quantity {option!r}")
    dimension, scale = UNITS[match[2] or ""]
    return dimension, F(match[1]) * scale


def quarter_turns(text):
    text = text.lower()
    if "leave it" in text:
        return 0
    if "half a turn" in text:
        return 2
    count = label(text, {"a quarter turn": 1, "three quarter turns": 3})
    sign = label(text, {" anticlockwise": -1, " clockwise": 1})
    return (sign * count) % 4


def solve(item):
    """Return a derivation and all matching indices. Unsupported forms raise."""
    case, q = item.template, item.question
    xs = numbers(q)

    def select(work, holds):
        return work, tuple(i for i, option in enumerate(item.choices) if holds(option))

    def amount(work, value, unit=""):
        dimension, scale = UNITS[unit]
        target = dimension, value * scale
        return select(f"{work} = {value} {unit}".rstrip(), lambda c: quantity(c) == target)

    if case in ("S.scale.0", "R.scale.0"):
        lo, hi = numbers(item.diagram) if item.diagram else xs
        bars = word(q, r" (?:a )?(?:scale )?bar\b")
        return amount(f"({hi} - {lo}) × {bars}", (hi - lo) * bars, "km")
    if case == "S.scale.1":
        km, = xs
        bars = word(q, r" bars long")
        return amount(f"{bars} × {km}", bars * km, "km")
    if case == "R.scale.1":
        km, length = xs
        return amount(f"{length} / {km}", length / km, "bars")
    if case == "S.scale.2":
        a, b, shortcut = xs
        target = label(q.split(". ")[-1], {"along the path": "walk", "straight line": "direct"})
        if target == "direct":
            return amount("straight distance between ends", shortcut, "km")
        return amount(f"path legs {a} + {b} (shortcut {shortcut})", a + b, "km")
    if case == "S.contours.1":
        lo, hi, _ = xs
        intervals = word(q, r" intervals")
        return amount(f"{intervals} × ({hi} - {lo})", intervals * (hi - lo), "metres")
    if case == "R.contours.1":
        step, start = xs
        n = word(q, r" contour\b") * label(q, {"downhill": -1, "uphill": 1})
        return amount(f"{start} + ({n} × {step})", start + n * step, "metres")
    if case == "R.contours.2":
        a, b = xs
        # Crossing five lines doesn't specify a vertical distance. The gain is shared.
        slope_a, slope_b = 1 / a, 1 / b
        extreme = label(q, {"gentler": min, "steeper": max})
        best = extreme(slope_a, slope_b)
        return select(f"slope / shared rise = {extreme.__name__}(1/{a}, 1/{b}) = {best} per km",
                      lambda c: label(c, {"Path A": slope_a == best and a != b,
                                          "Path B": slope_b == best and a != b,
                                          "Both": a == b}))

    if case == "S.baseline.0":
        height, = xs
        factor = label(q, {"twice": 2, "three times": 3})
        return amount(f"{height} × {factor}", height * factor)
    if case == "S.baseline.1":
        origin, a, b, *_ = xs
        growth = 100 * (b - a) / a
        work = f"lengths {a-origin}, {b-origin}. 100 × ({b} - {a}) / {a} = {growth}%"
        return select(work, lambda c: b == 2 * a if c.startswith("Yes") else
                      c.startswith("No") and b != 2 * a and numbers(c) == (b, growth, a))
    if case in ("R.baseline.0", "R.baseline.1"):
        a, b, _, last = xs
        origin = 0 if "start at zero" in q else last
        ratio = (b - origin) / (a - origin)

        def ratio_holds(c):
            if "almost equal" in c and 1 < ratio < 2:
                raise ValueError("A close ratio needs a definition of 'almost'")
            return label(c, {"same height": 1, "almost equal": 1, "twice": 2,
                             "three times": 3, "stretched more": None}) == ratio

        return select(f"({b} - {origin}) / ({a} - {origin}) = {ratio}", ratio_holds)

    if case == "S.bearing.1":
        # Clockwise quarter turns from the top of a desk. Right = 1.
        initial = label(q, {"your right": 1, "your left": 3})
        turns = quarter_turns(q)
        end = (initial + turns) % 4
        return select(f"({initial} + {turns}) mod 4 = {end} clockwise from top",
                      lambda c: label(c, {"Away": 0, "Towards": 2, "left": 3}) == end)
    if case in ("R.bearing.1", "R.bearing.2"):
        if case == "R.bearing.1":
            initial = 1  # east on a north-up map
            end = label(q, {"bottom": 2, "top": 0})
        else:
            initial = label(q, {"is right of": 1, "is left of": 3})
            end = label(q.split(" and ")[0], {"your right": 1, "your left": 3})
        delta = (end - initial) % 4
        return select(f"({end} - {initial}) mod 4 = {delta} clockwise quarter turns",
                      lambda c: quarter_turns(c) == delta)

    if case in ("S.mirror.1", "R.mirror.1"):
        angle, = xs
        surface = "from the mirror's surface" in q
        target = 90 - angle if surface else angle

        def reflects(c):
            if case == "S.mirror.1" and not re.fullmatch(
                    rf"It leaves {NUMBER}° from the (normal|surface) on the (same|other) side\.", c):
                raise ValueError("Unrecognised statement about the reflected ray")
            candidate, = numbers(c)
            if "from the surface" in c:
                candidate = 90 - candidate
            return candidate == target and "other side" in c

        source = f"90° - {angle}° = " if surface else ""
        return select(f"reflection = incidence = {source}{target}° from normal, opposite side", reflects)
    if case == "S.mirror.2":
        before, after = xs
        move = (after > before) - (after < before)
        return select(f"reflection {before}° to {after}°, change {after-before}°",
                      lambda c: numbers(c) == (after,) and
                      label(c, {"moves in": -1, "moves out": 1, "stays": 0}) == move)

    if case in ("S.aperture.1", "R.aperture.1"):
        a, b = xs[:2]
        sizes = {a: 1 / a, b: 1 / b}

        def wider(c):
            if "equal" in c:
                return sizes[a] == sizes[b]
            if "bigger number" in c:
                return sizes[max(a, b)] > sizes[min(a, b)]
            stop, = numbers(c)
            if stop not in sizes or sizes[a] == sizes[b]:
                return False
            extreme = label(c, {"wider": max, "narrower": min})
            return sizes[stop] == extreme(sizes.values())

        return select(f"diameter / focal length = 1/({a}) vs 1/({b}) = {1/a} vs {1/b}", wider)
    if case == "R.shutter.1":
        a, b = xs
        choose = label(q, {"more blur": max, "less blur": min})

        def blur(c):
            if "Both" in c:
                return a == b
            photo = label(c, {"Photo A": a, "Photo B": b})
            duration = label(c, {"longer": max, "shorter": min})
            return a != b and photo == choose(a, b) == duration(a, b)

        return select(f"same speed, blur A/B = ({a}) / ({b}) = {a/b}, take {choose.__name__}", blur)
    if case == "R.rotation.2":
        minutes = word(q, r"-minute")
        return select(f"fixed camera and minutes > {minutes} at constant angular speed",
                      lambda c: "camera still" in c and word(c, r" minutes") > minutes)

    if case in ("S.rates.0", "S.rates.1", "R.rates.1"):
        n, a, m, b = xs
        x, y = 100 * n / a, 100 * m / b

        def rate(c):
            if case == "S.rates.1":
                if not re.fullmatch(rf"Compare their (percentages|losses|wins): {NUMBER}%? and {NUMBER}%?\.", c):
                    raise ValueError("Unrecognised statement about the comparison")
                return "percentages" in c and numbers(c) == (x, y)
            if "Group A" in c:
                return x > y and (case != "S.rates.0" or numbers(c) == (n, a))
            if "Group B" in c:
                return y > x and (case != "S.rates.0" or numbers(c) == (m,))
            return x == y and (numbers(c) == (x,) if "percent" in c else "same share" in c)

        return select(f"100 × {n}/{a} = {x}%, 100 × {m}/{b} = {y}%", rate)

    if case in ("S.trend.0", "R.trend.0"):
        gaps = tuple(b - a for a, b in zip(xs, xs[1:]))
        work = "successive day gaps " + ", ".join(map(str, gaps))
        if case == "S.trend.0":
            if len(set(gaps)) != 1:
                return work, ()
            return amount(work, gaps[0], "days")
        return select(work, lambda c: gaps == (1,) * len(gaps) if "one day" in c else
                      "dates are" in c and numbers(c) == gaps)
    if case in ("S.trend.1", "R.trend.1", "R.trend.2"):
        a, b = xs[0], xs[1] if case == "R.trend.1" else xs[-1]
        change = b - a
        work = f"{b} - {a}"
        if case == "S.trend.1":
            if label(q, {"rises": 1, "falls": -1}) * change <= 0:
                raise ValueError("Direction contradicts endpoints")
            return amount(work, change)
        if case == "R.trend.1":
            reported = xs[2]
            return select(f"{work} = {change}, reported {reported}",
                          lambda c: "fell by" in c and numbers(c) == (-change,) and reported == -change)
        return select(f"{work} = {change}", lambda c: label(c, {
            "overall fall": change < 0, "overall rise": change > 0, "No change": change == 0}))
    raise ValueError(f"Unsupported template {case}")
