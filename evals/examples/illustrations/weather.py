"""Wind, condensation and rainfall. The same colours and landmarks persist across steps."""
from math import cos, pi, sin

from .pen import (
    CORAL, GOLD, INK, MINT, MUTED, SLATE, WHITE,
    arrow, box, dash, dot, ease, lerp, line, text,
)

WATER = "#66CEFF"
LEAF = "#60C8A2"


def _house(d, x, y, r, roof=CORAL):
    box(d, x-r, y-r*1.35, x+r, y, "#FFEBC7", 2)
    d.polygon([(x-r*1.28, y-r*1.26), (x, y-r*2.08), (x+r*1.28, y-r*1.26)], fill=roof)
    d.rectangle((x-r*.65, y-r*.88, x-r*.18, y), fill="#755358")
    d.rectangle((x+r*.18, y-r*.88, x+r*.66, y-r*.41), fill="#38658B")


def _tree(d, x, y, r, colour=LEAF):
    line(d, [(x, y), (x, y-r*1.7)], "#C09A72", 4)
    for h in (1.26, 2.12):
        d.polygon([(x, y-r*(h+1.5)), (x-r, y-r*(h-.5)), (x+r, y-r*(h-.5))], fill=colour)


def _cloud(d, x, y, r, colour=WHITE):
    for a, b, s in ((-.99, 0, .65), (-.28, -.38, 1), (.61, -.21, .78), (1.14, .08, .55)):
        dot(d, x+a*r, y+b*r, s*r, colour)
    box(d, x-r*1.14, y, x+r*1.14, y+r*.63, colour, r*.28)


def _flow(d, points, colour=MINT):
    """Put one arrowhead tangent to the end of a curved wind path."""
    line(d, points[:-1], colour, 5)
    arrow(d, points[-2], points[-1], colour, 5, 19)


def _balloon(d, x, y):
    for side in (-1, 1):
        line(d, [(x+side*19, y+26), (x+side*10, y+57)], MUTED, 3)
    box(d, x-12, y+52, x+12, y+68, "#C27C48", 5)
    line(d, [(x-13, y+52), (x+13, y+52)], GOLD, 5)
    for r, colour in ((42, CORAL), (28, GOLD), (12, "#E66857")):
        d.ellipse((x-r, y-47, x+r, y+31), fill=colour)
        d.polygon([(x-.87*r, y+10), (x+.87*r, y+10),
                   (x+.30*r, y+40), (x-.30*r, y+40)], fill=colour)


def _trips(d, beat, t):
    # The two lanes record successive trips. Only the active trip carries the balloon.
    returning = beat == 1 or t >= .5
    travel = 1-t if beat == 1 else sin(pi*t)
    x = lerp(154, 550, travel)
    d.polygon([(40, 524), (40, 506), (175, 480), (380, 508), (518, 478),
               (664, 504), (664, 524)], fill="#285760")
    d.polygon([(40, 524), (40, 509), (204, 496), (398, 513), (664, 497), (664, 524)], fill="#387F73")
    _house(d, 154, 500, 21)
    for px, py, r in ((99, 508, 13), (120, 502, 9), (529, 497, 10), (553, 494, 15), (575, 494, 9)):
        _tree(d, px, py, r)
    for cx, name, active, colour in ((72, "W", not returning, MINT), (632, "E", returning, GOLD)):
        dot(d, cx, 294, 28, INK, colour if active else SLATE, 3)
        text(d, cx, 294, name, 28, colour if active else MUTED, bold=True)

    if beat == 1:
        text(d, 352, 154, "East wind", 29, GOLD, bold=True)
        arrow(d, (551, 198), (153, 198), GOLD, 6, 24)
        for dy, dx in ((-21, 0), (0, 25), (21, 8)):
            if x+61 < 590:
                line(d, [(x+61, 287+dy), (min(590, x+93+dx), 287+dy)], GOLD, 3)
    else:
        arrow(d, (153, 195), (551, 195), MINT, 6, 24)
        text(d, 352, 155, "Outward" if beat == 0 else "West wind", 28, MINT, bold=True)
        if returning or beat == 2:
            arrow(d, (551, 394), (153, 394), GOLD, 6, 24)
            text(d, 352, 433, "Return" if beat == 0 else "East wind", 28, GOLD, bold=True)
        dot(d, lerp(187, 517, travel), 394 if returning else 195, 8, WHITE)
    text(d, 85, 367, "Start", 25, MUTED)
    line(d, [(125, 367), (154, 367)], MUTED, 2)
    dot(d, 154, 367, 6, GOLD)
    _balloon(d, x, 290-18*sin(pi*travel))


def _flags(d, beat, t):
    # Plan view. Rotate the whole flag about its fixed pin, including the wave.
    for noon, cx in enumerate((190, 514)):
        cy = 323
        text(d, cx, 153, ("Morning", "Noon")[noon], 28, WHITE, bold=True)
        dot(d, cx, cy, 132, (12, 25, 46, 118), SLATE, 2)
        for i in range(16):
            if i % 4:
                a = i*pi/8
                line(d, [(cx+r*cos(a), cy+r*sin(a)) for r in (118, 127)], SLATE, 2)
        for i, name in enumerate("NESW"):
            a = (i-1)*pi/2
            active = (i == (noon+3) % 4) if beat else (i == noon+1)
            text(d, cx+109*cos(a), cy+109*sin(a), name, 26, MINT if active else MUTED, bold=True)

        def cloth(u, v):
            v += 7*(u/82)*sin(u/15-3*pi*(beat+t))
            return (cx-v, cy+u) if noon else (cx+u, cy+v)

        for start, stop, colour in ((0, 54, CORAL), (54, 65, "#FFF0C4"), (65, 82, "#EF7663")):
            edge = list(range(start, stop, 3)) + [stop]
            d.polygon([cloth(u, -20) for u in edge] + [cloth(u, 20) for u in reversed(edge)], fill=colour)
        line(d, [cloth(0, -26), cloth(0, 26)], WHITE, 5)
        dot(d, cx, cy, 8, GOLD, INK, 2)
        if beat:
            arrow(d, (cx, cy-82) if noon else (cx-82, cy),
                  (cx, cy-19) if noon else (cx-19, cy), MINT, 5, 17)
            dot(d, cx if noon else cx-82+38*t, cy-82+38*t if noon else cy, 5, WHITE)
        if beat < 2:
            labels = ("From W", "From N") if beat else ("East", "South")
            text(d, cx, 505, labels[noon], 28, MINT, bold=True)
    if beat == 2:
        box(d, 212, 477, 492, 538, "#FFEED4", 9)
        text(d, 323, 507, "West all day", 26, INK)
        for sign in (1, -1):
            line(d, [(433, 507-14*sign), (461, 507+14*sign)], "#B73531", 6)


def _coast(d, beat, t):
    box(d, 45, 144, 659, 528, "#18567A", 25)
    box(d, 392, 144, 659, 528, "#24554E", 25)
    shore = [(319, 144), (322, 184), (296, 233), (306, 259), (349, 298),
             (369, 346), (356, 397), (302, 442), (298, 475), (335, 528)]
    d.polygon(shore+[(444, 528), (444, 144)], fill="#24554E")
    line(d, [(x-10, y) for x, y in shore], "#388EA2", 16)
    line(d, shore, "#ECD4A0", 8)
    for x, y in ((92, 247), (209, 243), (222, 382), (88, 420), (162, 470), (246, 489)):
        line(d, [(x+i, y+4*sin(i*pi/16)) for i in range(-24, 25, 3)], "#67B9CE", 3)
    for x, y, r in ((405, 233, 17), (450, 217, 10), (607, 462, 13), (574, 472, 10), (432, 443, 15)):
        _tree(d, x, y, r)
    _house(d, 550, 307, 23)
    _house(d, 593, 355, 19, GOLD)
    _house(d, 531, 395, 18)
    text(d, 149, 192, "Sea", 30, WHITE, bold=True)
    text(d, 551, 192, "Town", 30, WHITE, bold=True)
    arrow(d, (149, 327), (510, 327), WHITE, 8, 30)
    dot(d, 149, 327, 8, WHITE)
    dot(d, 514, 327, 8, WHITE)
    if beat < 2:
        # The reader traces backwards in step two. The arrow always points inland.
        dot(d, lerp(149, 514, 1-t if beat else t), 327, 23, None, GOLD, 5)
    else:
        dot(d, 149, 327, 24, None, GOLD, 5)
        dot(d, lerp(191, 465, t), 327, 9, GOLD, INK, 2)


def _thermometer(d, x, y, heat):
    box(d, x-10, y-43, x+10, y+25, INK, 10, WHITE, 3)
    dot(d, x, y+29, 16, INK, WHITE, 3)
    colour = (round(116+139*heat), round(205-65*heat), round(255-129*heat))
    box(d, x-4, y+18-51*heat, x+4, y+31, colour, 4)
    dot(d, x, y+29, 10, colour)


def _rising(d, beat, t):
    x = 233
    y = lerp(431, 216, t)
    r = lerp(46, 79, t)
    colour = tuple(round(lerp(a, b, t)) for a, b in zip((255, 166, 117), (125, 207, 255)))
    line(d, [(52, 512), (652, 512)], LEAF, 5)
    _tree(d, 78, 509, 17)
    _tree(d, 108, 509, 11)
    line(d, [(637, 164), (637, 511)], SLATE, 8)
    for i, level in enumerate((216, 431)):
        dash(d, (88, level), (352, level), SLATE, 2)
        line(d, [(605, level), (637, level)], SLATE, 6)
        active = abs(level-y) < r
        box(d, 575, level-55, 628, level+55, "#273F5C", 14, colour if active else SLATE, 3)
        _thermometer(d, 601, level, .91 if i else .23)
        label = (("Upper", "Lower"), ("Less pressure", "More pressure"), ("Cooler", "Warm"))[beat][i]
        text(d, 461, level, label, 26, (WATER, CORAL)[i] if beat == 2 else WHITE, bold=True)
    if beat == 1:
        # Shorter inward arrows at the top indicate the smaller ambient pressure.
        for level, radius, length in ((431, 46, 59), (216, 79, 29)):
            for side in (-1, 1):
                end = x+side*(radius+9)
                arrow(d, (end+side*length, level), (end, level), GOLD, 4, 14)
    else:
        arrow(d, (62, 402), (62, 244), MINT, 5, 20)
    if t > .55:
        opacity = ease((t-.55)/.32)
        dot(d, x, 431, 46, (35, 52, 75, int(255*opacity)), (255, 161, 126, int(175*opacity)), 3)
    dot(d, x, y, r, "#1B3451", colour, 4)
    dot(d, x, y, r-4, (*colour, 39))
    for i in range(17):
        a = 2.4*i+.22*t
        scale = r*(i/24)**.5
        dot(d, x+scale*cos(a), y+scale*sin(a), 3.5, colour)


def _bead(d, x, y, r):
    dot(d, x, y, r, "#52BDED", "#ACE9FF", 2)
    dot(d, x-r*.28, y-r*.30, r*.25, WHITE)


def _snowflake(d, x, y):
    for i in range(6):
        a = i*pi/3
        line(d, [(x, y), (x+28*cos(a), y+28*sin(a))], WATER, 4)
        for s in (-1, 1):
            line(d, [(x+16*cos(a), y+16*sin(a)),
                     (x+16*cos(a)+10*cos(a+s*.8), y+16*sin(a)+10*sin(a+s*.8))], WATER, 3)


def _condensation(d, beat, t):
    # Closed tank. Each ring or bead accounts for 1 g, including in the collection cup.
    box(d, 58, 193, 407, 505, "#203C58", 28, "#92C3DD", 5)
    box(d, 72, 202, 393, 491, "#19344F", 19, "#436581", 2)
    box(d, 49, 178, 416, 208, "#5B7A98", 7, "#ACCADE", 3)
    for x in range(68, 407, 47):
        dot(d, x, 193, 5, INK, "#C7D6E9", 2)
    for x in (87, 323):
        box(d, x, 505, x+55, 522, SLATE, 5)
    box(d, 192, 147, 274, 180, None, 10, "#ACCADE", 6)
    line(d, [(187, 178), (279, 178)], "#ACCADE", 3)
    if beat == 1:
        _snowflake(d, 351, 148)
    cup = [(122, 416), (135, 474), (331, 474), (344, 416)]
    d.polygon(cup, fill=(154, 217, 253, 24))
    line(d, cup, "#9CC8E1", 4)
    for x in (122, 344):
        line(d, [(x-7, 416), (x+7, 416)], "#9CC8E1", 4)

    # The three markers change phase together, in sync with the two readouts.
    cool = (0, t, 1)[beat]
    collect = t if beat == 2 else 0
    liquid = 3 if cool >= .4 else 0
    for i, (x, y) in enumerate(((109, 251), (192, 251), (274, 251), (357, 251),
                                (150, 312), (233, 312), (316, 312),
                                (111, 371), (233, 371), (355, 371))):
        a = i+pi*(beat+t)
        if i >= 7:
            j = i-7
            x = lerp(x, 171+62*j, cool)
            if liquid:
                down = ease((collect-.09*j)/.81)
                _bead(d, x, lerp(y+4*sin(a), 454, down), 14+3*ease((cool-.4)/.3))
                continue
            x -= 9*cos(a)*ease(cool/.4)
            y -= 5*sin(a)*ease(cool/.4)
        dot(d, x+9*cos(a), y+9*sin(a), 14, None, MINT, 4)

    text(d, 553, 193, "10 g total", 29, WHITE, bold=True)
    line(d, [(452, 231), (654, 231)], SLATE, 2)
    for row, (state, count, colour) in enumerate((("Vapour", 10-liquid, MINT), ("Liquid", liquid, WATER))):
        y = 283+125*row
        if row:
            _bead(d, 470, y, 14)
        else:
            dot(d, 470, y, 13, None, MINT, 4)
        text(d, 502, y, state, 27, WHITE, "lm")
        text(d, 502, y+45, f"{count} g", 34, colour, "lm", True)


def _jar(d, x, mist, t):
    glass = "#AED8E9"
    # The sealed lid and the glass stay fixed while the contents change.
    box(d, x-69, 224, x+69, 282, "#294963", 16, glass, 3)
    box(d, x-93, 249, x+93, 447, "#264660", 30, glass, 4)
    line(d, [(x-65, 250), (x+65, 250)], "#42617A", 4)
    if mist:
        box(d, x-87, 255, x+87, 441, (210, 236, 248, int(138*mist)), 26)
        for i in range(33):
            px = x-66+((i*53) % 132)+5*sin(i+t*pi)
            py = 277+((i*31) % 139)+7*cos(3*i+t*pi)
            dot(d, px, py, 15+i%5, (221, 245, 255, int(31*mist)))
            dot(d, px, py, 2+i%3, (250, 253, 255, int(208*mist)))
    # A ribbon of sunlight passes through both jars. The mist also scatters it.
    direction = 1 if x > 352 else -1
    d.polygon([(x-88*direction, 274), (x-88*direction, 317),
               (x+88*direction, 408), (x+88*direction, 365)], fill=(255, 230, 143, 38))
    # Follow a short glint through the glass, fading as light scatters.
    px = lerp(-78, 78, t)
    glint = (255, 243, 175, int(243*(1-mist*ease((t-.4)/.2))))
    line(d, [(x+direction*u, 341+u*.52) for u in (px-10, px+10)], glint, 5)
    if mist:
        for a in (-1.2, -.49, 1.16, 2.47):
            arrow(d, (x+16*cos(a), 338+16*sin(a)), (x+70*cos(a), 338+70*sin(a)),
                  (255, 249, 204, int(250*mist)), 4, 15)
    box(d, x-77, 210, x+77, 239, "#738FA9", 8, "#D3E8F3", 3)
    for dx in range(-64, 68, 12):
        line(d, [(x+dx, 216), (x+dx, 233)], "#3F627D", 3)
    box(d, x-78, 275+10*t, x-72, 363+10*t, "#D4EDF3", 3)
    box(d, x-78, 381+10*t, x-72, 398+10*t, "#D4EDF3", 3)
    line(d, [(x-65, 432), (x+65, 432)], "#83AABA", 3)


def _jars(d, beat, t):
    mist = (0, ease(t), 1)[beat]
    for side in (-1, 1):
        d.polygon([(352, 169), (352+side*104, 274), (352+side*104, 317)],
                  fill=(255, 225, 155, 50))
    for i in range(12):
        a = i*pi/6
        line(d, [(352+r*cos(a), 169+r*sin(a)) for r in (32, 43)], GOLD, 4)
    dot(d, 352, 169, 24, GOLD)
    if beat == 1:
        _snowflake(d, 544, 162)
    for x in (160, 544):
        _jar(d, x, mist if x == 544 else 0, t)
        box(d, x-112, 452, x+112, 462, MUTED, 5)
    if beat == 1:
        text(d, 160, 508, "Clear", 27, WHITE, bold=True)
        if t > .28:
            text(d, 544, 508, "Misty", 27, WATER, bold=True)
    else:
        # Identical containers on a level balance, including after condensation.
        for x in (160, 544):
            line(d, [(x, 462), (x, 469)], MUTED, 8)
        line(d, [(160, 469), (544, 469)], GOLD, 7)
        d.polygon([(352, 470), (311, 528), (393, 528)], fill="#6987A4")
        dot(d, 352, 469, 10, GOLD, INK, 2)
        text(d, 352, 319, "Water mass", 26, WHITE)
        text(d, 352, 363, "=", 57, GOLD, bold=True)


def _fields(d, beat, t):
    for flat, offset in enumerate((0, 218)):
        ground = 278+offset
        box(d, 43, ground, 661, ground+42, "#295F58", 6)
        for x in range(50, 645, 54):
            line(d, [(x+18, ground+6), (x, ground+35)], "#428774", 7)
        for x in range(68, 648, 54):
            for side in (-1, 1):
                line(d, [(x, ground+16), (x+side*5, ground+7), (x+side*11, ground+4)], LEAF, 3)
        _house(d, 138, ground, 15)
        _tree(d, 98, ground, 11)
        _tree(d, 79, ground, 8)
        if not flat:
            hill = [(266, 278), (343, 266), (384, 246), (480, 198),
                    (549, 179), (619, 182), (661, 192)]
            d.polygon(hill+[(661, 318), (465, 318), (351, 295)], fill="#326A69")
            d.polygon([(384, 246), (480, 198), (549, 179), (502, 223), (444, 242),
                       (407, 288), (324, 279)], fill="#478D77")
            line(d, hill, LEAF, 4)
            _tree(d, 610, 181, 13)
            _tree(d, 633, 185, 9)
            if beat == 2:
                for i, (x, y, size) in enumerate(((336, 258, 14), (378, 241, 17), (425, 218, 20),
                                                  (473, 196, 18), (515, 181, 15))):
                    r = size*ease(2*t-.25*i)
                    if r > 1:
                        _cloud(d, x, y, r, "#DBF1FF")

        def air(x):
            return x, ground-56-(0 if flat else 84*ease((x-262)/285))

        end = (145+120*t, 265+308*t, 573)[beat]
        _flow(d, [air(x) for x in range(59, int(end-28), 8)] + [air(end-28), air(end)])
        dot(d, *air(68+(end-99)*t if beat == 2 else end-31), 7, WHITE)
    line(d, [(46, 338), (658, 338)], SLATE, 2)


def _ridge(d, top):
    base = top+164
    edge = [(45, base), (217, base), (283, base-21), (341, base-53), (394, base-65),
            (454, base-48), (488, base-26), (563, base), (659, base)]
    d.polygon(edge+[(659, base+23), (45, base+23)], fill="#2E6965")
    d.polygon([edge[4], *edge[5:], (659, base+23), (376, base+23), (403, base-18)], fill="#73544B")
    d.polygon([edge[4], (325, base-5), (308, base+23), (272, base+23), edge[3]], fill="#46897D")
    line(d, edge[:5], LEAF, 4)
    line(d, edge[4:], "#D99E66", 4)
    _flow(d, [(58, base-42), (224, base-42), (266, base-49), (333, base-80),
              (394, base-92), (453, base-80), (527, base-48), (570, base-42), (640, base-42)])


def _streams(d, beat, t):
    # One marker per unit of water. Split off the first four only in the upper lane.
    climb = t if beat == 0 else 1
    fall = (0, t, 1)[beat]
    cross = t if beat == 2 else 0
    for lower, top in enumerate((125, 343)):
        _ridge(d, top)
        x = 61+94*climb+288*cross
        y = top+96-38*climb-9*sin(pi*cross)+5*ease((cross-.56)/.44)
        lost = 0 if lower or fall == 0 else 4
        for i in range(10):
            if i < lost:
                px, py = 155+21*i, lerp(top+58, top+151, fall)
                d.polygon([(px-8, py), (px, py-17), (px+8, py)], fill=WATER)
                _bead(d, px, py, 8)
            elif lower and beat:
                _bead(d, x+21*i, y+4*fall*sin(1.8*i+pi*(beat-1+t)), 8)
            else:
                dot(d, x+21*i, y, 8, WATER, "#BAEBFE", 2)
        text(d, x+10.5*(9+lost), y-31, f"{10-lost} units", 26, WHITE, bold=True)
        if lost:
            text(d, 92, top+145, "4 units", 25, WATER, bold=True)
    line(d, [(46, 328), (658, 328)], SLATE, 2)


def _towns(d, beat, t):
    west = [(44, 475), (164, 475), (222, 442), (287, 353), (350, 293)]
    east = [(350, 293), (414, 349), (449, 398), (527, 475), (660, 475)]
    d.polygon(west+[(372, 499), (44, 499)], fill="#326961")
    d.polygon(east+[(660, 499), (347, 499), (324, 423)], fill="#85573E")
    d.polygon([(350, 293), (324, 423), (242, 475), (272, 428)], fill="#448D76")
    d.polygon([(350, 293), (414, 349), (449, 398), (427, 427)], fill="#B0784F")
    line(d, west, LEAF, 5)
    line(d, east, "#E5B372", 5)
    for i, x in enumerate((140, 564)):
        _tree(d, x-77, 475, 12, "#A4B76F" if i else LEAF)
        _tree(d, x+71, 475, 10, "#A4B76F" if i else LEAF)
        _house(d, x-40, 475, 16, GOLD)
        _house(d, x+32, 475, 18)
        _house(d, x-7, 475, 24, CORAL if i == 0 else GOLD)
        text(d, x, 530, ("Town A", "Town B")[i], 26, WHITE, bold=True)
    if beat != 1:
        for x, count in ((144, 12), (560, 3)):
            text(d, x, 157, f"{count} days", 30, GOLD if count == 3 and beat == 2 else WHITE, bold=True)
            for i in range(count):
                px = x+(i % 4-(min(4, count)-1)/2)*48
                py = 211+36*(i//4)
                _cloud(d, px, py, 11, WHITE if beat or i < count*t else "#6883A1")
    if beat:
        # The same parcel follows the descending path and changes from cool to warm.
        def descent(f):
            return 342+204*f, 231+157*ease(f*.85)
        path = [descent(i/24) for i in range(22)]+[descent(1)]
        _flow(d, path, GOLD)
        if beat == 1:
            _cloud(d, 182, 297, 38, "#BFDCF1")
            _cloud(d, 220, 266, 26)
            text(d, 186, 170, "Cooler", 28, WATER, bold=True)
            text(d, 526, 170, "Warmer", 28, GOLD, bold=True)
            _thermometer(d, 574, 275, .25+.68*t)
        dot(d, *descent(.81*t), 12, (round(103+152*t), 208, round(255-143*t)), INK, 2)


def draw_scene(d, lid, topic, beat, t):
    scenes = {
        "winds": (_trips, _flags, _coast),
        "clouds": (_rising, _condensation, _jars),
        "rain": (_fields, _streams, _towns),
    }
    scenes[lid][topic](d, beat, t)
