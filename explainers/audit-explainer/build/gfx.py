"""Drawing helpers: fading colours, fonts, icons."""
import math
from PIL import Image, ImageFont

W, H = 1920, 1080
BG = (246, 244, 239)
WHITE = (255, 255, 255)
INK = (38, 46, 58)
MUTED = (112, 120, 132)
LINE = (214, 216, 220)
TEAL = (38, 150, 136)
TEAL_L = (205, 234, 229)
BLUE = (62, 116, 168)
BLUE_L = (214, 228, 242)
ORANGE = (226, 120, 72)
ORANGE_L = (250, 224, 208)
YELLOW = (232, 190, 92)
YELLOW_L = (250, 238, 205)
RED = (204, 82, 74)
GREEN = (72, 160, 92)
GREY = (176, 180, 186)
SKIN = (222, 184, 150)
PURPLE = (128, 104, 170)

FONT = "/System/Library/Fonts/HelveticaNeue.ttc"
_fc = {}


def font(size, w="r"):
    idx = {"r": 0, "b": 1, "m": 10}[w]
    k = (size, idx)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FONT, size, index=idx)
    return _fc[k]


def ease(p):
    p = max(0.0, min(1.0, p))
    return 1 - (1 - p) ** 3


def prog(t, t0, d=0.5):
    return ease((t - t0) / d)


class Ctx:
    """Draws on img. Partial fades snapshot the frame and blend back on exit."""

    def __init__(self, img, d):
        self.img = img
        self.d = d
        self.skip = 0
        self.stack = []

    @property
    def base(self):
        return BG

    def c(self, col):
        return tuple(int(v) for v in col)

    # primitives
    def rect(self, box, fill=None, outline=None, width=1, r=0):
        if self.skip:
            return
        x0, y0, x1, y1 = box
        if x1 <= x0 or y1 <= y0:
            return
        kw = {}
        if fill is not None:
            kw["fill"] = self.c(fill)
        if outline is not None:
            kw["outline"] = self.c(outline)
            kw["width"] = int(width)
        if r:
            self.d.rounded_rectangle(box, radius=min(r, (x1 - x0) / 2, (y1 - y0) / 2), **kw)
        else:
            self.d.rectangle(box, **kw)

    def circle(self, x, y, r, fill=None, outline=None, width=1):
        if self.skip:
            return
        kw = {}
        if fill is not None:
            kw["fill"] = self.c(fill)
        if outline is not None:
            kw["outline"] = self.c(outline)
            kw["width"] = int(width)
        self.d.ellipse((x - r, y - r, x + r, y + r), **kw)

    def line(self, pts, col, width=4):
        if self.skip:
            return
        self.d.line(pts, fill=self.c(col), width=int(width), joint="curve")

    def poly(self, pts, fill=None, outline=None, width=1):
        if self.skip:
            return
        kw = {}
        if fill is not None:
            kw["fill"] = self.c(fill)
        if outline is not None:
            kw["outline"] = self.c(outline)
            kw["width"] = int(width)
        self.d.polygon(pts, **kw)

    def arc(self, box, a0, a1, col, width=4):
        if self.skip:
            return
        self.d.arc(box, a0, a1, fill=self.c(col), width=int(width))

    def text(self, xy, s, size=40, col=INK, w="r", anchor="mm"):
        if self.skip:
            return
        self.d.text(xy, s, font=font(int(size), w), fill=self.c(col), anchor=anchor)

    def tlen(self, s, size=40, w="r"):
        return font(int(size), w).getlength(s)


class fade:
    """with fade(ctx, a): draw at opacity a. base is ignored (kept for old calls)."""

    def __init__(self, ctx, a, base=None):
        self.g, self.a = ctx, max(0.0, min(1.0, a))

    def __enter__(self):
        g = self.g
        if g.skip or self.a <= 0.002:
            g.skip += 1
            self.mode = "skip"
        elif self.a >= 0.998:
            self.mode = "full"
        else:
            self.mode = "blend"
            self.snap = g.img.copy()
        return g

    def __exit__(self, *e):
        g = self.g
        if self.mode == "skip":
            g.skip -= 1
        elif self.mode == "blend":
            g.img.paste(Image.blend(self.snap, g.img, self.a))


# ---------- icons (x, y = centre, s = size) ----------

def person(g, x, y, s, col=TEAL, head=SKIN):
    g.rect((x - s * 0.42, y - s * 0.05, x + s * 0.42, y + s * 0.62), fill=col, r=s * 0.3)
    g.circle(x, y - s * 0.32, s * 0.24, fill=head)


def phone(g, x, y, s, col=INK, screen=WHITE):
    w, h = s * 0.52, s
    g.rect((x - w / 2, y - h / 2, x + w / 2, y + h / 2), fill=col, r=s * 0.09)
    g.rect((x - w / 2 + s * 0.05, y - h / 2 + s * 0.1, x + w / 2 - s * 0.05, y + h / 2 - s * 0.1), fill=screen, r=s * 0.03)


def qr(g, x, y, s, col=INK, bg=WHITE):
    g.rect((x - s / 2, y - s / 2, x + s / 2, y + s / 2), fill=bg)
    n = 11
    c = s / (n + 2)
    x0, y0 = x - s / 2 + c, y - s / 2 + c
    pat = [0x7f, 0x41, 0x5d, 0x5d, 0x5d, 0x41, 0x7f]

    def finder(ix, iy):
        for r in range(7):
            for k in range(7):
                if pat[r] >> (6 - k) & 1:
                    g.rect((x0 + (ix + k) * c, y0 + (iy + r) * c, x0 + (ix + k + 1) * c, y0 + (iy + r + 1) * c), fill=col)
    for r in range(n):
        for k in range(n):
            if (r < 7 and k < 7) or (r < 7 and k > n - 8) or (r > n - 8 and k < 7):
                continue
            if (r * 7 + k * 13 + r * k) % 3 == 0:
                g.rect((x0 + k * c, y0 + r * c, x0 + (k + 1) * c, y0 + (r + 1) * c), fill=col)
    # small finders (scaled 7 into corner areas)
    for ix, iy in [(0, 0), (n - 7, 0), (0, n - 7)]:
        finder(ix, iy)


def building(g, x, y, s, col=BLUE, base=None):
    # government building: pediment, columns, steps
    w = s
    g.poly([(x - w * 0.55, y - s * 0.28), (x, y - s * 0.58), (x + w * 0.55, y - s * 0.28)], fill=col)
    g.rect((x - w * 0.5, y - s * 0.28, x + w * 0.5, y - s * 0.2), fill=col)
    for i in range(5):
        cx = x - w * 0.4 + i * w * 0.2
        g.rect((cx - s * 0.045, y - s * 0.2, cx + s * 0.045, y + s * 0.26), fill=col)
    g.rect((x - w * 0.55, y + s * 0.26, x + w * 0.55, y + s * 0.34), fill=col)
    g.rect((x - w * 0.62, y + s * 0.34, x + w * 0.62, y + s * 0.42), fill=col)


def house(g, x, y, s, col=BLUE):
    g.poly([(x - s * 0.5, y - s * 0.05), (x, y - s * 0.5), (x + s * 0.5, y - s * 0.05)], fill=col)
    g.rect((x - s * 0.36, y - s * 0.08, x + s * 0.36, y + s * 0.42), fill=col)
    g.rect((x - s * 0.1, y + s * 0.12, x + s * 0.1, y + s * 0.42), fill=WHITE)


def cloud(g, x, y, s, col=BLUE):
    g.circle(x - s * 0.28, y + s * 0.05, s * 0.24, fill=col)
    g.circle(x + s * 0.02, y - s * 0.1, s * 0.32, fill=col)
    g.circle(x + s * 0.3, y + s * 0.06, s * 0.22, fill=col)
    g.rect((x - s * 0.5, y + s * 0.04, x + s * 0.52, y + s * 0.28), fill=col, r=s * 0.12)


def calendar(g, x, y, s, col=TEAL, base=WHITE, hi=None):
    g.rect((x - s / 2, y - s * 0.42, x + s / 2, y + s * 0.5), fill=base, outline=col, width=max(3, int(s * 0.04)), r=s * 0.08)
    g.rect((x - s / 2, y - s * 0.42, x + s / 2, y - s * 0.18), fill=col, r=s * 0.08)
    g.rect((x - s / 2, y - s * 0.26, x + s / 2, y - s * 0.18), fill=col)
    for k in (-0.25, 0.25):
        g.rect((x + k * s - s * 0.03, y - s * 0.52, x + k * s + s * 0.03, y - s * 0.34), fill=INK, r=s * 0.02)
    cw = s * 0.8 / 4
    for r in range(3):
        for k in range(4):
            cx0 = x - s * 0.4 + k * cw
            cy0 = y - s * 0.1 + r * s * 0.18
            f = LINE
            if hi == (r, k):
                f = ORANGE
            g.rect((cx0 + 4, cy0 + 4, cx0 + cw - 4, cy0 + s * 0.18 - 4), fill=f, r=4)


def doc(g, x, y, s, col=INK, lines=5, base=WHITE, accent=None):
    w, h = s * 0.76, s
    g.rect((x - w / 2, y - h / 2, x + w / 2, y + h / 2), fill=base, outline=GREY, width=3, r=s * 0.05)
    for i in range(lines):
        ly = y - h / 2 + h * 0.2 + i * h * 0.14
        lw = w * (0.7 if i % 3 == 2 else 0.8)
        c = accent if (accent and i == 1) else LINE
        g.rect((x - w * 0.4, ly, x - w * 0.4 + lw, ly + max(4, s * 0.045)), fill=c, r=3)


def tick(g, x, y, s, col=GREEN, ring=True, base=WHITE):
    if ring:
        g.circle(x, y, s / 2, fill=col)
        c2 = base
    else:
        c2 = col
    w = max(4, int(s * 0.12))
    g.line([(x - s * 0.22, y + s * 0.01), (x - s * 0.05, y + s * 0.18), (x + s * 0.24, y - s * 0.16)], c2, w)


def cross(g, x, y, s, col=GREY, ring=False):
    w = max(4, int(s * 0.1))
    if ring:
        g.circle(x, y, s / 2, outline=col, width=w)
    k = s * 0.2
    g.line([(x - k, y - k), (x + k, y + k)], col, w)
    g.line([(x - k, y + k), (x + k, y - k)], col, w)


def half(g, x, y, s, col=YELLOW):
    if g.skip:
        return
    g.circle(x, y, s / 2, outline=col, width=max(4, int(s * 0.1)))
    g.d.pieslice((x - s / 2, y - s / 2, x + s / 2, y + s / 2), 90, 270, fill=g.c(col))


def mic(g, x, y, s, col=TEAL):
    g.rect((x - s * 0.16, y - s * 0.45, x + s * 0.16, y + s * 0.1), fill=col, r=s * 0.16)
    g.arc((x - s * 0.28, y - s * 0.3, x + s * 0.28, y + s * 0.26), 0, 180, col, max(3, int(s * 0.06)))
    g.rect((x - s * 0.03, y + s * 0.26, x + s * 0.03, y + s * 0.42), fill=col)
    g.rect((x - s * 0.18, y + s * 0.4, x + s * 0.18, y + s * 0.46), fill=col, r=3)


def waves(g, x, y, s, col=TEAL, n=3):
    for i in range(n):
        r = s * (0.25 + i * 0.22)
        g.arc((x - r, y - r, x + r, y + r), -45, 45, col, max(3, int(s * 0.07)))


def speaker(g, x, y, s, col=TEAL):
    g.rect((x - s * 0.4, y - s * 0.14, x - s * 0.2, y + s * 0.14), fill=col)
    g.poly([(x - s * 0.2, y - s * 0.14), (x + s * 0.02, y - s * 0.34), (x + s * 0.02, y + s * 0.34), (x - s * 0.2, y + s * 0.14)], fill=col)
    waves(g, x + s * 0.02, y, s * 0.8, col, 2)


def archive_box(g, x, y, s, col=PURPLE):
    g.rect((x - s * 0.5, y - s * 0.3, x + s * 0.5, y - s * 0.1), fill=col, r=s * 0.04)
    g.rect((x - s * 0.44, y - s * 0.1, x + s * 0.44, y + s * 0.42), fill=col, r=s * 0.04)
    g.rect((x - s * 0.14, y + s * 0.02, x + s * 0.14, y + s * 0.1), fill=WHITE, r=4)
    # film strip peeking out
    g.rect((x - s * 0.3, y - s * 0.52, x + s * 0.1, y - s * 0.3), fill=INK, r=4)
    for i in range(4):
        fx = x - s * 0.26 + i * s * 0.1
        g.rect((fx, y - s * 0.49, fx + s * 0.05, y - s * 0.45), fill=WHITE)


def book(g, x, y, s, col=BLUE):
    g.rect((x - s * 0.46, y - s * 0.36, x - s * 0.02, y + s * 0.36), fill=col, r=s * 0.05)
    g.rect((x + s * 0.02, y - s * 0.36, x + s * 0.46, y + s * 0.36), fill=col, r=s * 0.05)
    for i in range(3):
        ly = y - s * 0.2 + i * s * 0.14
        g.rect((x - s * 0.38, ly, x - s * 0.1, ly + s * 0.04), fill=WHITE)
        g.rect((x + s * 0.1, ly, x + s * 0.38, ly + s * 0.04), fill=WHITE)


def pin(g, x, y, s, col=ORANGE):
    g.circle(x, y - s * 0.15, s * 0.3, fill=col)
    g.poly([(x - s * 0.26, y - s * 0.02), (x + s * 0.26, y - s * 0.02), (x, y + s * 0.45)], fill=col)
    g.circle(x, y - s * 0.15, s * 0.12, fill=WHITE)


def plug(g, x, y, s, col=MUTED):
    g.rect((x - s * 0.3, y - s * 0.15, x + s * 0.3, y + s * 0.3), fill=col, r=s * 0.08)
    g.rect((x - s * 0.18, y - s * 0.42, x - s * 0.08, y - s * 0.15), fill=col)
    g.rect((x + s * 0.08, y - s * 0.42, x + s * 0.18, y - s * 0.15), fill=col)
    g.rect((x - s * 0.05, y + s * 0.3, x + s * 0.05, y + s * 0.5), fill=col)


def chat(g, x, y, s, col=BLUE):
    g.rect((x - s * 0.48, y - s * 0.34, x + s * 0.48, y + s * 0.22), fill=col, r=s * 0.16)
    g.poly([(x - s * 0.25, y + s * 0.18), (x - s * 0.32, y + s * 0.44), (x - s * 0.02, y + s * 0.2)], fill=col)
    for i in range(3):
        g.circle(x - s * 0.22 + i * s * 0.22, y - s * 0.06, s * 0.06, fill=WHITE)


def headphones(g, x, y, s, col=INK):
    g.arc((x - s * 0.42, y - s * 0.45, x + s * 0.42, y + s * 0.4), 180, 360, col, max(4, int(s * 0.09)))
    g.rect((x - s * 0.5, y - s * 0.05, x - s * 0.28, y + s * 0.32), fill=col, r=s * 0.08)
    g.rect((x + s * 0.28, y - s * 0.05, x + s * 0.5, y + s * 0.32), fill=col, r=s * 0.08)


def laptop(g, x, y, s, col=INK, screen=BLUE_L):
    g.rect((x - s * 0.42, y - s * 0.36, x + s * 0.42, y + s * 0.18), fill=col, r=s * 0.04)
    g.rect((x - s * 0.36, y - s * 0.3, x + s * 0.36, y + s * 0.12), fill=screen)
    g.poly([(x - s * 0.54, y + s * 0.3), (x - s * 0.44, y + s * 0.2), (x + s * 0.44, y + s * 0.2), (x + s * 0.54, y + s * 0.3)], fill=col)


def board(g, x, y, s, col=TEAL):
    g.rect((x - s * 0.5, y - s * 0.32, x + s * 0.5, y + s * 0.22), fill=(60, 96, 88), outline=(140, 110, 80), width=max(3, int(s * 0.04)))
    g.line([(x - s * 0.36, y - s * 0.15), (x + s * 0.1, y - s * 0.15)], WHITE, max(2, int(s * 0.03)))
    g.line([(x - s * 0.36, y - s * 0.03), (x + s * 0.25, y - s * 0.03)], WHITE, max(2, int(s * 0.03)))


def camera(g, x, y, s, col=INK):
    g.rect((x - s * 0.45, y - s * 0.25, x + s * 0.2, y + s * 0.25), fill=col, r=s * 0.08)
    g.poly([(x + s * 0.2, y - s * 0.05), (x + s * 0.5, y - s * 0.25), (x + s * 0.5, y + s * 0.25), (x + s * 0.2, y + s * 0.05)], fill=col)


def bus(g, x, y, s, col=YELLOW):
    g.rect((x - s * 0.6, y - s * 0.3, x + s * 0.6, y + s * 0.25), fill=col, r=s * 0.08)
    for i in range(4):
        wx = x - s * 0.5 + i * s * 0.27
        g.rect((wx, y - s * 0.22, wx + s * 0.2, y - s * 0.02), fill=BLUE_L, r=4)
    g.circle(x - s * 0.36, y + s * 0.27, s * 0.1, fill=INK)
    g.circle(x + s * 0.36, y + s * 0.27, s * 0.1, fill=INK)


def site_tile(g, x, y, s, col=TEAL, base=WHITE, bars=(0.6, 0.9, 0.4)):
    g.rect((x - s / 2, y - s / 2, x + s / 2, y + s / 2), fill=base, outline=LINE, width=2, r=s * 0.12)
    house(g, x - s * 0.2, y - s * 0.12, s * 0.32, col)
    for i, b in enumerate(bars):
        bx = x + s * 0.02 + i * s * 0.13
        g.rect((bx, y + s * 0.32 - b * s * 0.5, bx + s * 0.09, y + s * 0.32), fill=col if i != 1 else BLUE, r=2)
    g.circle(x - s * 0.2, y + s * 0.26, s * 0.06, fill=GREEN)


def arrow(g, p0, p1, col=MUTED, width=5, head=18):
    (x0, y0), (x1, y1) = p0, p1
    g.line([p0, p1], col, width)
    ang = math.atan2(y1 - y0, x1 - x0)
    a1, a2 = ang + 2.6, ang - 2.6
    g.poly([(x1, y1), (x1 + head * math.cos(a1), y1 + head * math.sin(a1)), (x1 + head * math.cos(a2), y1 + head * math.sin(a2))], fill=col)


def chip(g, x, y, s, size=30, fg=INK, bg=WHITE, outline=None, w="m", anchor="mm"):
    tw = g.tlen(s, size, w)
    pad = size * 0.6
    hh = size * 0.85
    if anchor == "lm":
        x = x + tw / 2 + pad
    g.rect((x - tw / 2 - pad, y - hh, x + tw / 2 + pad, y + hh), fill=bg, outline=outline, width=3, r=hh)
    g.text((x, y + 1), s, size, fg, w)
    return tw + 2 * pad


def bubble(g, box, tail, fill=WHITE, outline=None):
    g.rect(box, fill=fill, outline=outline, width=3, r=28)
    g.poly(tail, fill=fill)


# five pieces icons, by index
PIECE_COL = [TEAL, PURPLE, BLUE, ORANGE, (90, 130, 80)]
PIECE_NAME = ["Sessions", "Archive", "Grounded tutor", "Hindi voice", "India hosting"]


def piece_icon(g, i, x, y, s, col=None):
    c = col or PIECE_COL[i]
    if i == 0:
        calendar(g, x, y, s * 0.9, c)
    elif i == 1:
        archive_box(g, x, y + s * 0.05, s * 0.85, c)
    elif i == 2:
        book(g, x, y, s, c)
        pin(g, x + s * 0.36, y - s * 0.3, s * 0.42, ORANGE if col is None else c)
    elif i == 3:
        mic(g, x - s * 0.15, y, s * 0.9, c)
        waves(g, x + s * 0.02, y - s * 0.1, s * 0.6, c, 2)
    elif i == 4:
        cloud(g, x, y, s * 0.9, c)
        g.text((x + s * 0.02, y + s * 0.06), "IN", int(s * 0.26), WHITE, "b")
