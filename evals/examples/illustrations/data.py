"""Worked examples for reading bars, rates and changes over time."""
from functools import lru_cache
from math import cos, pi, sin

from PIL import Image, ImageDraw

from .pen import (
    BLUE, CORAL, GOLD, INK, MINT, MUTED, SLATE, WHITE,
    arrow, box, dash, dot, ease, font, lerp, line, text,
)


def _phase(t, start, end):
    return ease((t - start) / (end - start))


def _fade(colour, amount):
    return colour + f"{round(255 * amount):02x}"


@lru_cache(maxsize=64)
def _letters(s, size, anchor):
    face = font(size, True)
    x, y, right, bottom = face.getbbox(s, anchor=anchor)
    mask = Image.new("L", (right - x, bottom - y))
    ImageDraw.Draw(mask).text((-x, -y), s, font=face, fill=255, anchor=anchor)
    return mask, x, y


def _reveal(d, x, y, s, size, colour, alpha, anchor="mm"):
    # Pillow's RGB text path ignores fill alpha. Scale the glyph mask instead.
    if alpha <= 0:
        return
    if alpha >= 1:
        text(d, x, y, s, size, colour, anchor, True)
        return
    mask, dx, dy = _letters(s, size, anchor)
    d.bitmap((round(x + dx), round(y + dy)), mask.point(lambda v: v * alpha), colour)


def _bar(d, x, width, bottom, top, colour, fill):
    # The outline gives the actual height even while the colour is wiping on.
    left, right = x - width // 2, x + width // 2 - 1
    d.rectangle((left, top, right, bottom - 1), _fade(colour, .13), colour, 3)
    y = round(lerp(bottom, top, fill))
    if y < bottom:
        d.rectangle((left, y, right, bottom - 1), colour)


def _measure(d, x, a, b, label, t, colour=GOLD):
    if t <= 0:
        return
    y = lerp(a, b, t)
    line(d, [(x - 7, a), (x + 7, a)], colour, 3)
    line(d, [(x, a), (x, y)], colour, 3)
    line(d, [(x - 7, y), (x + 7, y)], colour, 3)
    _reveal(d, x + 15, (a + b) / 2, label, 27, colour, _phase(t, .6, 1), "lm")


def _pairs(d, beat, t):
    base, unit = 448, 68
    for i in range(5):
        y = base - i * unit
        line(d, [(85, y), (655, y)], SLATE if not i else _fade(SLATE, .5), 2)
        if i % 2 == 0:
            text(d, 70, y, i * 10, 26, MUTED, "rm")
    line(d, [(85, 168), (85, base), (655, base)], MUTED, 3)
    for k, (x, n, colour) in enumerate(((154, 1, BLUE), (438, 3, MINT))):
        fill = 1 if beat else _phase(t, .34 * k, .62 + .34 * k)
        y = base - n * unit
        for j in range(2):
            cx, top = x + 100 * j, y - unit * j
            _bar(d, cx, 76, base, top, colour, fill)
            text(d, cx, top - 26, (n + j) * 10, 31, WHITE, bold=True)
        if not beat:
            continue
        gap = 1 if beat == 2 else _phase(t, .14 * k, .6 + .14 * k)
        d.rectangle((x + 62, y - unit, x + 137, y - 1), _fade(GOLD, gap))
        dash(d, (x + 38, y), (x + 62, y), WHITE, 2, 9)
        _measure(d, x + 154, y, y - unit, "+10", gap)
        show = _phase(beat + t, 1.3 + k, 1.97 + k)
        if show:
            # Split the original thirty into the three ten-unit pieces.
            for i in range(1, n):
                for left in (x - 38, x + 62):
                    h = base - i * unit
                    line(d, [(left, h), (left + 75 * show, h)], INK, 3)
            line(d, [(x - 38, 465), (x - 38, 477), (x + 137, 477), (x + 137, 465)],
                 _fade(colour, show), 3)
            _reveal(d, x + 50, 513, ("100% more", "1/3 more")[k], 31, colour, show)


def _cropped(d, beat, t):
    # Keep the lower tick unknown until the learner has measured both gaps.
    base, unit = 450, 132
    answer = _phase(t, .45, .86) if beat == 2 else 0
    for i in range(5):
        y = base - i * unit // 2
        if i % 2 == 0:
            line(d, [(128, y), (630, y)], SLATE, 2)
        line(d, [(117 if i % 2 == 0 else 122, y), (128, y)], MUTED, 3)
        if i in (2, 4):
            text(d, 103, y, 110 + i * 5, 31, WHITE, "rm", True)
    line(d, [(128, 153), (128, base), (630, base)], MUTED, 3)
    _reveal(d, 103, base, "?", 36, GOLD, 1 - 2 * answer, "rm")
    _reveal(d, 103, base, "110", 31, GOLD, 2 * answer - 1, "rm")
    for j, x in enumerate((249, 476)):
        top = base - unit * (j + 1)
        fill = 1 if beat else _phase(t, j * .27, .68 + j * .27)
        _bar(d, x, 112, base, top, BLUE, fill)
        if beat:
            p = 1 if beat == 2 else _phase(t, .42 * (1 - j), 1 - .42 * j)
            d.rectangle((x - 56, top, x + 55, top + unit - 1), _fade(GOLD, p))
            _measure(d, x + 79, top, top + unit, "10", p)
    if beat:
        dash(d, (305, base - unit), (420, base - unit), MUTED, 2)
    if beat == 2:
        arrow(d, (160, 318), (160, 318 + unit * _phase(t, 0, .65)), GOLD, 5)
        _reveal(d, 352, 513, "120 − 10 = 110", 37, GOLD, answer)


def _ruler(d, beat, t):
    base, cm = 464, 29
    y9, y10 = base - 9 * cm, base - 10 * cm
    line(d, [(69, base), (635, base)], MUTED, 3)
    for j, (x, y) in enumerate(((199, y9), (505, y10))):
        fill = 1 if beat else _phase(t, .19 * j, .77 + .19 * j)
        _bar(d, x, 126, base, y, MINT, fill)
        text(d, x, y - 26, 90 + j * 10, 32, WHITE, bold=True)
        _reveal(d, x, 335, f"{9 + j} cm", 31, INK, _phase(fill, .65, .94))
    # The scale is a drawing of a ruler, independent of the display's pixel density.
    box(d, 316, y10 - 16, 388, base + 16, "#E0E9F8", 8)
    for i in range(21):
        y = base - round(cm * i / 2)
        tick = 13 if i % 2 == 0 else 7
        for edge, side in ((316, 1), (388, -1)):
            line(d, [(edge, y), (edge + side * tick, y)], INK, 3 if i % 2 == 0 else 2)
        if i % 10 == 0:
            text(d, 352, y, i // 2, 25, INK, bold=True)
    if beat:
        p = 1 if beat == 2 else _phase(t, 0, .75)
        d.rectangle((442, y10, 567, y9 - 1), _fade(GOLD, p))
        dash(d, (262, y9), (316, y9), GOLD, 3)
        dash(d, (388, y9), (442, y9), GOLD, 3)
        _measure(d, 585, y9, y10, "1 cm" if beat == 1 else "+10", p)
        reveal = _phase(t, .3, 1)
        if beat == 1:
            _reveal(d, 352, 520, "1 cm ÷ 9 cm = 1/9", 34, GOLD, reveal)
        else:
            text(d, 316, 520, "10 ÷ 90", 34, WHITE, "rm", True)
            # The shared typeface has no approximation sign.
            for y in (516, 525):
                line(d, [(336 + i, y - 3 * sin(2 * pi * i / 26)) for i in range(27)],
                     _fade(GOLD, reveal), 3)
            _reveal(d, 383, 520, "11%", 38, GOLD, reveal, "lm")


def _rosters(d, beat, t):
    lost = (0, _phase(t, .05, .67), 1 - _phase(t, .05, .67))[beat]
    for j, (x, name, colour, count) in enumerate(((192, "Blue", BLUE, 8), (512, "Red", CORAL, 6))):
        missing = lost if j else 0
        box(d, x - 132, 154, x + 132, 422, INK, 17, SLATE)
        box(d, x - 132, 154, x + 132, 209, colour, 16)
        d.rectangle((x - 132, 183, x + 132, 209), colour)
        for cx in (x - 92, x + 92):
            dot(d, cx, 170, 8, INK)
            box(d, cx - 4, 142, cx + 4, 171, MUTED, 4)
        text(d, x, 180, name, 30, INK, bold=True)
        dash(d, (x - 124, 316), (x + 124, 316), SLATE, 2, 12)
        for i in range(20):
            # Completed entries stay on the retained half of each start list.
            alpha = 1 if i < 10 else 1 - missing
            cx = x - 96 + 48 * (i % 5) + (17 * missing if i >= 10 else 0)
            cy = 243 + 47 * (i // 5) + (6 if i >= 10 else 0)
            done = i < count
            amount = _phase(t, i * .08, i * .08 + .36) if not beat and done else 1
            dot(d, cx, cy, 16, INK, _fade(colour if done else SLATE, alpha), 3)
            if done and amount:
                dot(d, cx, cy, round(16 * amount), colour)
                line(d, [(cx - 8, cy), (cx - 2, cy + 6), (cx + 9, cy - 7)],
                     _fade(INK, amount), 4)
        _reveal(d, x, 368, "10 missing", 28, GOLD, _phase(missing, .8, 1))
        total = 10 if missing >= .5 else 20
        rate = 100 * count // total
        show = _phase(missing, .4, .95) if beat == 1 else _phase(beat + t, 2.26, 2.82)
        if j and beat == 2:
            show = 1
        _reveal(d, x - 65 * show, 464, f"{count} / {total}", 34, WHITE, abs(1 - 2 * missing))
        if show:
            tone = GOLD if total == 10 else colour
            alpha = abs(1 - 2 * missing) * _phase(show, .45, .95)
            _reveal(d, x + 116, 464, f"{rate}%", 36, tone, alpha, "rm")
            d.rectangle((x - 120, 502, x + 119, 516), _fade(SLATE, alpha))
            end = x - 120 + round(240 * rate / 100)
            d.rectangle((x - 120, 502, end - 1, 516), _fade(tone, alpha))


def _fraction(d, x, y, top, bottom, width, alpha=1):
    _reveal(d, x, y - 36, top, 37, MINT, alpha)
    line(d, [(x - width / 2, y), (x + width / 2, y)], _fade(MUTED, alpha), 3)
    _reveal(d, x, y + 35, bottom, 37, WHITE, alpha)


def _percentage(d, beat, t):
    # One square of 25 becomes four copies. Each one keeps its nine checks.
    p = (0, t, 1 - t)[beat]
    shrink = _phase(p, 0, .35)
    pitch = lerp(64, 31, shrink)
    for q in range(4):
        alpha = 1 if not q else _phase(p, .24 + q * .12, .52 + q * .12)
        if not alpha:
            continue
        for i in range(25):
            x = 46 + (q % 2) * 165 + (i % 5 + .5) * pitch
            y = 186 + (q // 2) * 165 + (i // 5 + .5) * pitch
            r = pitch * .415
            passed = i < 9
            fill = _phase(t, i * .07, .34 + i * .07) if not beat else 1
            box(d, x - r, y - r, x + r, y + r,
                _fade(MINT, alpha * fill) if passed else _fade(SLATE, alpha * .46),
                round(r * .24), _fade(MINT if passed else SLATE, alpha))
            if passed:
                line(d, [(x - .55 * r, y), (x - .15 * r, y + .38 * r), (x + .55 * r, y - .4 * r)],
                     _fade(INK, alpha * fill), round(.21 * r))
    if not beat:
        _fraction(d, 516, 301, "9", "25", 90)
        text(d, 516, 439, "?%", 45, GOLD, bold=True)
    elif beat == 1:
        _fraction(d, 448, 283, "9 × 4", "25 × 4", 116)
        a = _phase(t, .45, .87)
        _reveal(d, 540, 283, "=", 38, MUTED, a)
        _fraction(d, 613, 283, "36", "100", 82, a)
        _reveal(d, 527, 436, "36%", 53, GOLD, _phase(t, .64, 1))
    else:
        text(d, 519, 295, "36% × 25", 38, WHITE, bold=True)
        _reveal(d, 519, 388, "= 9", 55, MINT, _phase(t, .31, .9))


def _finishers(d, beat, t):
    for x, name, colour, total in ((188, "Red", CORAL, 15), (516, "Blue", BLUE, 24)):
        text(d, x, 156, name, 32, colour, bold=True)
        y, radius = 310, 109
        rect = (x - radius, y - radius, x + radius, y + radius)
        d.arc(rect, 0, 360, SLATE, 24)
        extent = 360 * 12 / total
        d.arc(rect, -90, -90 + extent, _fade(colour, .5), 24)
        if beat or t:
            d.arc(rect, -90, -90 + extent * (1 if beat else t), colour, 24)
        splits = (1, 1 - _phase(t, 0, .8), 0)[beat]
        if splits:
            for i in range(total):
                a = 2 * pi * i / total
                line(d, [(x + r * sin(a), y - r * cos(a)) for r in (84, 110)], _fade(INK, splits), 4)
        show = (0, _phase(t, 0, .87), 1)[beat]
        text(d, x, y + 32 * show, f"12 / {total}", 30, WHITE, bold=True)
        _reveal(d, x, y - 19, f"{1200 // total}%", 46, colour, _phase(show, .56, 1))
        if beat == 2:
            for i in range(12):
                left = x - 106 + 18 * i
                box(d, left, 488, left + 13, 515, _fade(colour, _phase(t, i * .05, .3 + i * .05)), 3)
            _reveal(d, x, 451, "12", 30, colour, _phase(t, .35, .80))
    if beat == 2:
        _reveal(d, 352, 500, "=", 45, GOLD, _phase(t, .55, .98))


def _trace(d, a, b, t, colour):
    end = (lerp(a[0], b[0], t), lerp(a[1], b[1], t))
    if t < 1:
        line(d, [a, b], _fade(colour, .35), 4)
    line(d, [a, end], colour, 7)


def _river(d, beat, t):
    # Positions measure change from the start, never an absolute river depth.
    origin, day, base, cm = 110, 86, 424, 30
    pts = [(origin + day * days, base - cm * rise) for days, rise in ((0, 0), (2, 4), (6, 8))]
    text(d, 46, 145, "Rise (cm)", 26, MUTED, "lm")
    for h in (0, 4, 8):
        y = base - h * cm
        text(d, 83, y, h, 26, MUTED, "rm")
        line(d, [(origin, y), (626, y)], SLATE, 2)
    line(d, [(origin, 174), (origin, base), (641, base)], MUTED, 3)
    d.polygon(pts + [(626, base)], _fade(BLUE, .12))
    for i, colour in enumerate((MINT, BLUE)):
        a, b = pts[i:i + 2]
        dash(d, (b[0], b[1]), (b[0], base), SLATE, 2)
        p = 1 if beat else _phase(t, .44 * i, .55 + .44 * i)
        _trace(d, a, b, p, colour)
        x, y = ((184, 272), (390, 213))[i]
        q = _phase(t, .27 * i, .69 + .27 * i) if beat == 2 else 0
        _reveal(d, x, y, "+4 cm", 28, colour, _phase(p, .4, .93) * (1 - 2 * q))
        if beat:
            span = 1 if beat == 2 else _phase(t, i * .31, .64 + i * .31)
            left, right = a[0], b[0]
            line(d, [(left, 476), (left, 487), (lerp(left, right, span), 487)], colour, 3)
            line(d, [(right, 487), (right, 476)], _fade(colour, span), 3)
            _reveal(d, (left + right) / 2, 518, f"{(right - left) // day} days", 28, colour, span)
        if beat == 2:
            # Two equal horizontal runs make the average daily gains comparable.
            left, y0 = a
            rate = (2, 1)[i]
            line(d, [(left, y0), (left + day, y0)], _fade(GOLD, q), 3)
            arrow(d, (left + day, y0), (left + day, y0 - cm * rate * q), GOLD, 4, 13)
            _reveal(d, x, y, f"{rate} cm/day", 28, GOLD, 2 * q - 1)
    if beat:
        for i in range(7):
            x = origin + i * day
            line(d, [(x, base), (x, base + 10)], MUTED, 3)
            if i in (0, 2, 6):
                text(d, x, 452, i, 25, WHITE)
    for point, colour in zip(pts, (MINT, BLUE, BLUE)):
        dot(d, *point, 10, INK, colour, 5)


def _changes(d, beat, t):
    pts = [(135 + 193 * i, 431 - 22 * (v - 20)) for i, v in enumerate((20, 26, 31))]
    line(d, [(85, 159), (85, 455)], MUTED, 3)
    for i in range(12):
        y = 431 - 22 * i
        line(d, [(77, y), (85, y)], MUTED, 2)
        if i in (0, 6, 11):
            line(d, [(87, y), (620, y)], _fade(SLATE, .5), 2)
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        p = 1 if beat else _phase(t, .45 * i, .54 + .45 * i)
        _trace(d, a, b, p, MINT)
    for i, (x, y) in enumerate(pts):
        dot(d, x, y, 11, INK, MINT, 5)
        text(d, x, y - 34, (20, 26, 31)[i], 32, WHITE, bold=True)
    if not beat:
        for (x, y), label in zip(pts, ("Start", "Step 1", "Step 2")):
            text(d, x, 509, label, 28, MUTED)
    elif beat == 1:
        for i, label in enumerate(("+6", "+5")):
            a, b = pts[i:i + 2]
            dash(d, (a[0] + 14, a[1]), (b[0] + 24, a[1]), SLATE, 3)
            _measure(d, b[0] + 24, a[1], b[1], label, _phase(t, i * .33, .54 + i * .33))
        _reveal(d, 352, 510, "6 + 5 = 11", 38, GOLD, _phase(t, .65, 1))
    else:
        for x, y in (pts[0], pts[-1]):
            dash(d, (x + 14, y), (568, y), MUTED, 2)
        _measure(d, 568, pts[0][1], pts[-1][1], "+11", _phase(t, 0, .79))
        _reveal(d, 352, 510, "31 − 20 = 11", 38, GOLD, _phase(t, .44, 1))


def _pond(d, beat, t):
    base, cm = 494, 21
    high, low, final = (base - cm * h for h in (14, 9, 12))
    fall = 1 if beat else _phase(t, .03, .47)
    rise = 1 if beat else _phase(t, .51, .98)
    water = round(high + 5 * cm * fall - 3 * cm * rise)

    # The banks taper linearly, so the moving water stays against both sides.
    def banks(y):
        return 146 + (y - 158) / 5, 464 - (y - 158) / 5

    left, right = banks(water)
    bottom_left, bottom_right = banks(base)
    d.polygon([(129, 158), (146, 158), (bottom_left, base), (bottom_right, base),
               (464, 158), (485, 158), (454, 362), (413, 515), (199, 515), (151, 345)],
              "#837385")
    for x in (140, 475):
        d.polygon([(x - 8, 163), (x - 11, 139), (x - 3, 151), (x, 131),
                   (x + 4, 150), (x + 16, 138), (x + 8, 163)], "#79B691")
    d.polygon([(left, water), (right, water), (bottom_right, base), (bottom_left, base)],
              "#24658A")
    for i in range(1, 5):
        y = water + (base - water) * i / 5
        x1, x2 = banks(y)
        d.polygon([(x1, y), (x2, y), (bottom_right, base), (bottom_left, base)], _fade(INK, .16))
    for x, y, r in ((254, 411, 7), (271, 380, 4), (357, 454, 5), (367, 431, 8)):
        dot(d, x, y, r, None, _fade(BLUE, .65), 2)
    if beat == 2:
        # Only the hypothetical addition is hatched. Keep the surface at 12 cm.
        extra = _phase(t, 0, .63) * (final - high)
        for x in range(170, 420, 17):
            line(d, [(x, final - 3), (x + extra / 2, final - 3 - extra * .85)], GOLD, 3)
    line(d, [(left, water), (right, water)], MINT, 5)
    dash(d, (banks(high)[0], high), (503, high), GOLD, 3)
    for x, h in ((391, 76), (406, 104), (420, 87)):
        line(d, [(427, 342), (x, 342 - h)], "#62B6AA", 5)
        box(d, x - 5, 314 - h, x + 5, 348 - h, "#F8AC70", 5)
    # A floating leaf follows the observed surface, including the five cm drop.
    d.pieslice((215, water - 7, 282, water + 6), 17, 343, "#90D687")
    for x, y in ((232, -15), (246, -21), (260, -15)):
        d.ellipse((x - 7, water + y, x + 7, water - 3), "#F9C6DD")
    dot(d, 246, water - 6, 5, GOLD)
    for i, x in enumerate((232, 317, 358)):
        y = water + (14, 27, 11)[i]
        line(d, [(x, y), (x + 30, y)], "#81CDDF", 3)
    line(d, [(119, 158), (119, base), (bottom_left, base)], MUTED, 3)
    for i in range(15):
        y = base - i * cm
        line(d, [(109, y), (119, y)], MUTED, 2)
    text(d, 103, base, "0", 26, MUTED, "rm")
    for y, h, alpha in ((high, 14, 1), (low, 9, fall if not beat else 0), (final, 12, rise)):
        if alpha:
            _reveal(d, 104, y, f"{h} cm", 25, WHITE, alpha, "rm")
            dash(d, (119, y), (banks(y)[0], y), _fade(MUTED, alpha), 2, 9)
    if beat == 0:
        dash(d, (banks(low)[1], low), (576, low), _fade(SLATE, fall), 2)
        arrow(d, (502, high), (502, lerp(high, low, fall)), CORAL, 5)
        _reveal(d, 498, 339, "−5", 31, CORAL, fall)
        arrow(d, (576, low), (576, lerp(low, final, rise)), MINT, 5)
        _reveal(d, 609, 274, "+3", 31, MINT, rise)
    else:
        dash(d, (right, final), (503, final), MINT, 3)
        _measure(d, 503, final, high, "2 cm" if beat == 1 else "+2 cm",
                 _phase(t, 0, .8) if beat == 1 else 1)
        if beat == 2:
            p = _phase(t, .44, 1)
            arrow(d, (308, high), (308, high - 61 * p), MINT, 5)
            _reveal(d, 330, 151, "> 14 cm", 28, MINT, p, "lm")


_SCENES = {
    "baseline": (_pairs, _cropped, _ruler),
    "rates": (_rosters, _percentage, _finishers),
    "trend": (_river, _changes, _pond),
}


def draw_scene(d, lid, topic, beat, t):
    _SCENES[lid][topic](d, beat, t)
