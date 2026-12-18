"""One draw function per scene: draw(g, t, c, T). c = list of cue start times."""
import math
from gfx import *


def P(t, t0, d=0.5):
    return prog(t, t0, d)


def out(t, t1, d=0.4):
    """1 until t1-d, then fades to 0 at t1."""
    return 1 - prog(t, t1 - d, d)


def card(g, box, a=1.0, fill=WHITE, outline=LINE, r=26, width=3):
    with fade(g, a):
        g.rect(box, fill=fill, outline=outline, width=width, r=r)


# ---------------- Part 1 ----------------

def s01(g, t, c, T):
    # opening: two parts
    a0 = P(t, c[0]) * out(t, c[1] + 0.2)
    with fade(g, a0):
        for k, (x, lab, col) in enumerate([(640, "The product", TEAL), (1280, "The market", BLUE)]):
            g.rect((x - 250, 250, x + 250, 700), fill=WHITE, outline=LINE, width=3, r=30)
            with fade(g, 1, WHITE):
                g.circle(x, 400, 90, fill=col)
                g.text((x, 400), str(k + 1), 90, WHITE, "b")
                g.text((x, 580), lab, 50, INK, "b")
    # buyer
    a = P(t, c[2])
    with fade(g, a):
        building(g, 470, 390, 260, BLUE)
        g.text((470, 600), "Government training institute", 38, INK, "b")
    for i in range(22):
        ai = P(t, c[2] + 1.0 + i * 0.07, 0.3)
        if ai <= 0:
            continue
        with fade(g, ai):
            r, k = divmod(i, 11)
            house(g, 150 + k * 58, 680 + r * 74, 44, TEAL)
    with fade(g, P(t, c[2] + 2.6)):
        g.text((440, 820), "about 22 sites", 34, MUTED, "m")
    # classroom + online
    a3 = P(t, c[3])
    with fade(g, a3):
        board(g, 1000, 330, 170)
        for k in range(3):
            person(g, 930 + k * 70, 470, 56, TEAL)
        g.text((1000, 560), "Classroom", 34, INK, "m")
        laptop(g, 1000, 700, 170)
        g.text((1000, 800), "Online", 34, INK, "m")
    a5 = P(t, c[5] + 3.2)
    with fade(g, a5):
        g.rect((820, 220, 1180, 840), outline=ORANGE, width=5, r=30)
        chip(g, 1000, 222, "Our space", 32, WHITE, ORANGE, w="b")
    # iGOT
    a4 = P(t, c[4])
    with fade(g, a4):
        g.circle(1530, 470, 210, fill=BLUE_L)
        g.circle(1530, 470, 210, outline=BLUE, width=5)
        with fade(g, 1, BLUE_L):
            g.text((1530, 420), "iGOT", 72, BLUE, "b")
            g.text((1530, 490), "Karmayogi", 44, BLUE, "m")
            laptop(g, 1530, 580, 90, BLUE, WHITE)
    a5b = P(t, c[5])
    with fade(g, a5b):
        chip(g, 1430, 740, "Free", 32, WHITE, GREEN, w="b")
        chip(g, 1630, 740, "Mandatory", 32, WHITE, BLUE, w="b")
    a5c = P(t, c[5] + 1.5)
    with fade(g, a5c):
        chip(g, 1530, 830, "No classes of its own", 30, INK, WHITE, LINE)


def s02(g, t, c, T):
    A = out(t, c[3] + 0.1)
    with fade(g, P(t, c[0]) * A):
        x = 960
        for i, (L, rest) in enumerate([("L", "earning"), ("M", "anagement"), ("S", "ystem")]):
            xx = 560 + i * 400
            g.text((xx, 230), L, 140, TEAL, "b")
            g.text((xx, 330), L + rest, 40, INK, "m")
    with fade(g, P(t, c[1]) * A):
        # office: filing cabinet
        g.rect((230, 430, 430, 760), fill=GREY, r=12)
        for i in range(3):
            g.rect((250, 450 + i * 103, 410, 535 + i * 103), fill=WHITE, r=8)
            g.rect((305, 485 + i * 103, 355, 497 + i * 103), fill=GREY, r=4)
        g.text((330, 810), "Office", 36, MUTED)
        # library: shelf
        g.rect((1490, 430, 1720, 760), outline=(150, 110, 80), width=8, r=6)
        cols = [BLUE, ORANGE, TEAL, YELLOW, PURPLE, RED, BLUE, TEAL]
        for sh in range(2):
            y0 = 440 + sh * 160
            g.rect((1494, y0 + 150, 1716, y0 + 158), fill=(150, 110, 80))
            for k in range(8):
                g.rect((1505 + k * 26, y0 + 30 + (k % 3) * 10, 1527 + k * 26, y0 + 150), fill=cols[(k + sh) % 8])
        g.text((1605, 810), "Library", 36, MUTED)
        arrow(g, (450, 600), (620, 600), MUTED)
        arrow(g, (1470, 600), (1300, 600), MUTED)
    with fade(g, P(t, c[1] + 1.2) * A):
        g.rect((650, 420, 1270, 800), fill=WHITE, outline=LINE, width=3, r=20)
        g.rect((650, 420, 1270, 470), fill=TEAL, r=20)
        g.rect((650, 450, 1270, 470), fill=TEAL)
        with fade(g, 1, TEAL):
            g.text((960, 446), "One app", 30, WHITE, "b")
    with fade(g, P(t, c[2]) * A, WHITE):
        for i in range(4):
            y = 520 + i * 62
            person(g, 700, y + 8, 40, BLUE)
            g.rect((740, y - 8, 940, y + 8), fill=LINE, r=6)
            if i != 2:
                tick(g, 990, y, 38, GREEN, base=WHITE)
            else:
                cross(g, 990, y, 38, RED)
        # folder
        g.rect((1060, 540, 1220, 680), fill=YELLOW, r=12)
        g.rect((1060, 520, 1130, 560), fill=YELLOW, r=10)
        g.text((1140, 720), "Material", 28, MUTED)
    # spec
    B = P(t, c[3])
    with fade(g, B):
        doc(g, 250, 480, 380, lines=6, accent=ORANGE)
        g.text((250, 720), "The spec", 36, MUTED)
    # line 1 card
    with fade(g, P(t, c[4])):
        g.rect((480, 170, 1800, 500), fill=WHITE, outline=ORANGE, width=4, r=26)
        with fade(g, 1, WHITE):
            chip(g, 590, 225, "Line 1", 32, WHITE, ORANGE, w="b")
            g.text((700, 225), "AI-based LMS", 40, INK, "b", "lm")
            calendar(g, 610, 370, 120, TEAL)
            g.text((610, 465), "Sessions", 26, MUTED)
    items = [(chat, "Chat", BLUE), (speaker, "Voice", ORANGE), (archive_box, "Archive", PURPLE), (plug, "Links", MUTED)]
    for k, (fn, lab, col) in enumerate(items):
        with fade(g, P(t, c[5] + k * 0.9), WHITE):
            x = 830 + k * 220
            fn(g, x, 370, 120, col)
            g.text((x, 465), lab, 26, MUTED)
    with fade(g, P(t, c[6]), WHITE):
        g.circle(1690, 370, 80, fill=ORANGE_L)
        g.text((1690, 355), "x 22", 50, ORANGE, "b")
        g.text((1690, 405), "per year", 24, ORANGE, "m")
    # line 2 card
    with fade(g, P(t, c[7])):
        g.rect((480, 540, 1800, 860), fill=WHITE, outline=BLUE, width=4, r=26)
        with fade(g, 1, WHITE):
            chip(g, 590, 595, "Line 2", 32, WHITE, BLUE, w="b")
            g.text((700, 595), "Cloud hosting", 40, INK, "b", "lm")
            cloud(g, 640, 740, 150, BLUE)
            g.text((640, 750), "IN", 34, WHITE, "b")
            building(g, 900, 760, 120, MUTED)
            g.text((900, 840), "State data centre", 24, MUTED)
            g.text((640, 840), "IT-ministry approved", 24, MUTED)
            g.circle(1690, 720, 80, fill=BLUE_L)
            g.text((1690, 720), "x 3", 50, BLUE, "b")
    with fade(g, P(t, c[8]), WHITE):
        chip(g, 1690, 250, "22 sites?", 26, WHITE, ORANGE, w="b")
        chip(g, 1690, 615, "3 years? 3 setups?", 26, WHITE, BLUE, w="b")


def five_cards(g, t, c, T, cues, extras=True, y0=190, y1=800):
    xs = [100 + i * 350 for i in range(5)]
    for i in range(5):
        x0, x1 = xs[i], xs[i] + 320
        cx = (x0 + x1) / 2
        ap = P(t, cues[i])
        # placeholder
        with fade(g, P(t, c[0]) * (1 - ap)):
            g.rect((x0, y0, x1, y1), outline=GREY, width=3, r=24)
            g.text((cx, (y0 + y1) / 2), str(i + 1), 80, GREY, "b")
        if ap <= 0:
            continue
        with fade(g, ap):
            g.rect((x0, y0 - 20 * (1 - ap), x1, y1 - 20 * (1 - ap)), fill=WHITE, outline=PIECE_COL[i], width=4, r=24)
        with fade(g, ap, WHITE):
            g.circle(cx, y0 + 60, 32, fill=PIECE_COL[i])
            g.text((cx, y0 + 60), str(i + 1), 36, WHITE, "b")
            piece_icon(g, i, cx, y0 + 230, 170)
            g.text((cx, y0 + 380), PIECE_NAME[i], 36, INK, "b")
    return xs


def s03(g, t, c, T):
    cues = [c[1], c[2], c[3], c[6], c[8]]
    xs = five_cards(g, t, c, T, cues)
    y0 = 190
    W_ = 320
    # card 1 extras: QR + tick
    with fade(g, P(t, c[1] + 1.5), WHITE):
        cx = xs[0] + 160
        qr(g, cx - 50, y0 + 500, 90)
        tick(g, cx + 60, y0 + 500, 60, GREEN)
    # card 2: transcript, summary, quiz
    with fade(g, P(t, c[2] + 1.8), WHITE):
        cx = xs[1] + 160
        for k, lab in enumerate(["Transcript", "Summary", "Quiz"]):
            g.text((cx, y0 + 450 + k * 50), lab, 28, PURPLE, "m")
    # card 3: citations
    with fade(g, P(t, c[4]), WHITE):
        cx = xs[2] + 160
        chip(g, cx - 65, y0 + 460, "p. 12", 28, WHITE, BLUE, w="b")
        chip(g, cx + 70, y0 + 460, "23:14", 28, WHITE, BLUE, w="b")
    with fade(g, P(t, c[5]), WHITE):
        cx = xs[2] + 160
        g.rect((cx - 140, y0 + 510, cx + 140, y0 + 580), fill=ORANGE_L, r=16)
        g.text((cx, y0 + 545), "Not in your material", 24, ORANGE, "b")
    # card 4: hinglish + two voices
    with fade(g, P(t, c[6] + 2.0), WHITE):
        cx = xs[3] + 160
        chip(g, cx, y0 + 460, "Hindi + Hinglish", 26, WHITE, ORANGE, w="b")
    with fade(g, P(t, c[7]), WHITE):
        cx = xs[3] + 160
        person(g, cx - 60, y0 + 560, 60, ORANGE)
        person(g, cx + 60, y0 + 560, 60, BLUE)
        headphones(g, cx, y0 + 545, 50, INK)
    # card 5: 22 sites
    with fade(g, P(t, c[8] + 1.5), WHITE):
        cx = xs[4] + 160
        for i in range(22):
            r, k = divmod(i, 8)
            g.rect((cx - 120 + k * 30, y0 + 440 + r * 30, cx - 120 + k * 30 + 22, y0 + 440 + r * 30 + 22), fill=PIECE_COL[4], r=5)
        g.text((cx, y0 + 560), "22 sites, one view", 24, MUTED)
    # highlight active card
    for i, (st, en) in enumerate([(c[1], c[2]), (c[2], c[3]), (c[3], c[6]), (c[6], c[8]), (c[8], T)]):
        if st <= t < en:
            x0 = xs[i]
            with fade(g, P(t, st, 0.3) * out(t, en, 0.3)):
                g.rect((x0 + 40, 820, x0 + 280, 830), fill=PIECE_COL[i], r=5)


def stage_alpha(t, st, en):
    return P(t, st, 0.45) * out(t, en, 0.35)


def s04(g, t, c, T):
    steps = ["Schedule", "Check in", "Record", "Transcribe", "Approve"]
    # step bar
    for i, lab in enumerate(steps):
        x = 360 + i * 300
        on = t >= c[i + 1] - 0.1
        with fade(g, P(t, c[0])):
            if i < 4:
                g.line([(x + 40, 160), (x + 260, 160)], LINE, 6)
            g.circle(x, 160, 30, fill=TEAL if on else WHITE, outline=TEAL if on else GREY, width=4)
            g.text((x, 160), str(i + 1), 30, WHITE if on else GREY, "b")
            g.text((x, 218), lab, 30, INK if on else MUTED, "m")
    # 1 schedule
    with fade(g, stage_alpha(t, c[1], c[2])):
        person(g, 620, 560, 220, BLUE)
        calendar(g, 1150, 540, 400, TEAL, hi=(0, 0) if t > c[1] + 0.5 else None)
        with fade(g, P(t, c[1] + 0.5)):
            chip(g, 1150, 800, "Monday 10:00", 36, WHITE, ORANGE, w="b")
    # 2 QR check in
    with fade(g, stage_alpha(t, c[2], c[3])):
        g.rect((760, 300, 1160, 600), fill=INK, r=16)
        qr(g, 960, 450, 240)
        g.text((960, 640), "Scan to check in", 30, MUTED)
        for k in range(4):
            x = 380 + k * 150 if k < 2 else 1240 + (k - 2) * 150
            person(g, x, 680, 110, TEAL)
            phone(g, x + 40, 690, 60, INK, BLUE_L)
            with fade(g, P(t, c[2] + 1.0 + k * 0.5, 0.3)):
                tick(g, x, 540, 56, GREEN, base=BG)
    # 3 record + upload
    with fade(g, stage_alpha(t, c[3], c[4])):
        board(g, 520, 520, 300)
        person(g, 700, 600, 140, BLUE)
        camera(g, 960, 520, 160, INK)
        blink = (int(t * 2) % 2 == 0)
        g.circle(930, 430, 16, fill=RED if blink else (240, 180, 170))
        g.text((970, 430), "REC", 28, RED, "b", "lm")
        ap = P(t, c[3] + 1.0, 1.0)
        arrow(g, (1080, 520), (1080 + 240 * ap + 1, 520), MUTED, 8, 26)
        cloud(g, 1460, 510, 230, BLUE)
        g.text((1460, 525), "IN", 50, WHITE, "b")
    # 4 transcript, summary, quiz
    with fade(g, stage_alpha(t, c[4], c[5])):
        labs = [("Transcript", BLUE), ("Summary", PURPLE), ("Quiz", ORANGE)]
        for k, (lab, col) in enumerate(labs):
            with fade(g, P(t, c[4] + 0.3 + k * 0.9)):
                x = 560 + k * 400
                g.rect((x - 150, 300, x + 150, 720), fill=WHITE, outline=col, width=4, r=20)
                g.text((x, 770), lab, 36, INK, "b")
                with fade(g, 1, WHITE):
                    if k == 0:
                        for j in range(5):
                            g.text((x - 120, 350 + j * 70), f"{j * 3:02d}:{(j * 17) % 60:02d}", 22, BLUE, "m", "lm")
                            g.rect((x - 40, 343 + j * 70, x + 120, 357 + j * 70), fill=LINE, r=5)
                    elif k == 1:
                        for j in range(5):
                            g.rect((x - 110, 350 + j * 70, x + 110 - (j % 2) * 50, 364 + j * 70), fill=LINE, r=5)
                    else:
                        for j in range(4):
                            g.rect((x - 110, 345 + j * 90, x - 80, 375 + j * 90), outline=ORANGE, width=3, r=6)
                            g.rect((x - 60, 353 + j * 90, x + 110, 367 + j * 90), fill=LINE, r=5)
    # 5 approve
    with fade(g, stage_alpha(t, c[5], T + 1)):
        person(g, 560, 600, 220, BLUE)
        g.rect((820, 300, 1260, 760), fill=WHITE, outline=ORANGE, width=4, r=20)
        with fade(g, 1, WHITE):
            g.text((1040, 350), "Quiz", 36, INK, "b")
            for j in range(3):
                g.rect((870, 410 + j * 80, 900, 440 + j * 80), outline=ORANGE, width=3, r=6)
                g.rect((920, 418 + j * 80, 1200, 432 + j * 80), fill=LINE, r=5)
            pressed = t > c[5] + 1.6
            g.rect((900, 650, 1180, 730), fill=GREEN if pressed else TEAL, r=40)
            g.text((1040, 690), "Approve", 34, WHITE, "b")
        with fade(g, P(t, c[5] + 1.8)):
            tick(g, 1460, 520, 140, GREEN, base=BG)
            g.text((1460, 640), "Then trainees see it", 30, MUTED)


def player(g, box, frac, label, total="1:30:00", col=BLUE):
    x0, y0, x1, y1 = box
    g.rect(box, fill=INK, r=18)
    # picture: board + trainer
    with fade(g, 1, INK):
        board(g, (x0 + x1) / 2 - 60, (y0 + y1) / 2 - 10, (x1 - x0) * 0.45)
        person(g, (x0 + x1) / 2 + 170, (y0 + y1) / 2 + 10, (y1 - y0) * 0.3, BLUE)
    by = y1 - 40
    g.rect((x0 + 30, by - 5, x1 - 30, by + 5), fill=(90, 96, 108), r=5)
    px = x0 + 30 + (x1 - x0 - 60) * frac
    g.rect((x0 + 30, by - 5, px, by + 5), fill=ORANGE, r=5)
    g.circle(px, by, 14, fill=ORANGE)
    g.text((x1 - 30, y0 + 40), f"{label} / {total}", 30, WHITE, "m", "rm")
    # play triangle
    g.poly([(x0 + 40, y0 + 25), (x0 + 40, y0 + 59), (x0 + 68, y0 + 42)], fill=WHITE)


def s05(g, t, c, T):
    A = out(t, c[6] + 0.1)
    with fade(g, P(t, c[0]) * A):
        person(g, 300, 560, 220, ORANGE)
        g.text((300, 760), "Priya", 40, INK, "b")
    with fade(g, P(t, c[0] + 1.2) * out(t, c[1] + 0.3)):
        calendar(g, 640, 450, 200, TEAL)
        cross(g, 640, 480, 150, RED)
        g.text((640, 610), "Missed class", 32, MUTED)
    with fade(g, P(t, c[1]) * A):
        phone(g, 560, 560, 300, INK, WHITE)
        with fade(g, 1, WHITE):
            pulse = 1 + 0.08 * math.sin(t * 6)
            g.circle(560, 640, 44 * pulse, fill=TEAL)
            mic(g, 560, 645, 56, WHITE)
    # question bubble
    with fade(g, P(t, c[2]) * A):
        bubble(g, (150, 180, 1000, 330), [(330, 328), (300, 400), (400, 328)], WHITE, None)
        g.rect((150, 180, 1000, 330), outline=TEAL, width=3, r=28)
        with fade(g, 1, WHITE):
            g.text((575, 230), "\"RTI fee waiver ke baare mein", 36, INK, "m")
            g.text((575, 282), "sir ne kya bataya tha?\"", 36, INK, "m")
    with fade(g, P(t, c[3] + 2.0) * A):
        chip(g, 575, 360, "RTI = Right to Information", 26, INK, YELLOW_L)
    # answer
    with fade(g, P(t, c[4]) * A):
        g.rect((760, 440, 1060, 560), fill=TEAL_L, r=28)
        with fade(g, 1, TEAL_L):
            speaker(g, 840, 500, 70, TEAL)
            g.text((960, 500), "Hindi", 34, TEAL, "b")
    # player
    ap = P(t, c[5])
    with fade(g, ap * A):
        jump = P(t, c[5] + 0.8, 1.2)
        secs = int(jump * (23 * 60 + 14))
        player(g, (1120, 300, 1800, 720), jump * (23 * 60 + 14) / 5400, f"{secs // 60:02d}:{secs % 60:02d}")
        with fade(g, P(t, c[5] + 2.0)):
            chip(g, 1460, 790, "Jumps to 23:14", 34, WHITE, ORANGE, w="b")
    # bus scene
    with fade(g, P(t, c[6])):
        g.rect((0, 760, 1920, 790), fill=LINE)
        bx = 960 + 120 * math.sin(max(0, t - c[6]) * 0.6)
        bus(g, bx, 600, 520, YELLOW)
        person(g, bx - 20, 560, 90, ORANGE)
        headphones(g, bx - 20, 525, 70, INK)
        for k in range(2):
            col = [ORANGE, BLUE][k]
            x = bx - 120 + k * 240
            g.rect((x - 90, 230, x + 90, 330), fill=WHITE, outline=col, width=3, r=24)
            for j in range(7):
                hh = 10 + 30 * abs(math.sin(t * 5 + j + k * 2))
                g.rect((x - 66 + j * 20, 280 - hh / 2, x - 56 + j * 20, 280 + hh / 2), fill=col, r=4)
        g.text((bx, 380), "Audio overview: two voices", 30, MUTED)


def s06(g, t, c, T):
    with fade(g, P(t, c[0])):
        g.rect((90, 150, 1290, 880), fill=WHITE, outline=LINE, width=3, r=24)
        g.rect((90, 150, 1290, 210), fill=TEAL, r=24)
        g.rect((90, 190, 1290, 210), fill=TEAL)
        with fade(g, 1, TEAL):
            g.text((690, 181), "All sites", 32, WHITE, "b")
    for i in range(22):
        with fade(g, P(t, c[0] + 0.6 + i * 0.06, 0.3), WHITE):
            r, k = divmod(i, 6)
            if r == 3:
                k += 1
            x, y = 205 + k * 175, 300 + r * 150
            bars = (0.3 + (i * 37 % 7) / 10, 0.4 + (i * 53 % 6) / 10, 0.2 + (i * 29 % 8) / 10)
            site_tile(g, x, y, 130, TEAL, WHITE, bars)
    kp = [("Classes run", calendar, TEAL), ("Attended", person, BLUE), ("Passed", tick, GREEN)]
    for k, (lab, fn, col) in enumerate(kp):
        with fade(g, P(t, c[1] + k * 0.8)):
            y = 160 + k * 160
            g.rect((1360, y, 1820, y + 135), fill=WHITE, outline=col, width=3, r=20)
            if fn is tick:
                tick(g, 1440, y + 67, 80, GREEN, base=WHITE)
            elif fn is person:
                person(g, 1440, y + 75, 80, col)
            else:
                fn(g, 1440, y + 70, 80, col)
            g.text((1510, y + 67), lab, 36, INK, "b", "lm")
    with fade(g, P(t, c[2])):
        pressed = t > c[2] + 1.2
        g.rect((1340, 690, 1640, 770), fill=ORANGE if not pressed else (200, 96, 56), r=40)
        g.text((1490, 731), "Send to iGOT", 32, WHITE, "b")
        g.circle(1780, 730, 75, fill=BLUE_L, outline=BLUE, width=4)
        g.text((1780, 730), "iGOT", 32, BLUE, "b")
    if t > c[2] + 1.2:
        for k in range(3):
            p = ((t - c[2] - 1.2) * 0.7 + k * 0.33) % 1.0
            with fade(g, min(1, p * 5) * min(1, (1 - p) * 5)):
                doc(g, 1650 + 60 * p, 730 - 40 * math.sin(p * math.pi), 50)
    with fade(g, P(t, c[2] + 2.5)):
        tick(g, 1830, 650, 50, GREEN, base=BG)


# ---------------- Part 2 ----------------

# yes=1, partly=0.5, no=0 ; order: sessions, archive, tutor, voice, india
MATRIX = [
    ("iGOT Karmayogi", [0, 0, .5, 0, 1]),
    ("Zoho Classes 2.0", [0, 0, .5, 0, .5]),
    ("Global LMSs", [.5, 0, .5, 0, .5]),
    ("NotebookLM", [0, 0, 1, .5, .5]),
    ("Teams + Copilot", [.5, .5, .5, 0, .5]),
    ("Sarvam", [0, 0, .5, 1, 1]),
]


def marks_row(g, x, y, vals, s=56, gap=86, base=WHITE, icons=True):
    mk = max(36, int(s * 0.6))
    for i, v in enumerate(vals):
        cx = x + i * gap
        if icons:
            piece_icon(g, i, cx, y, s, PIECE_COL[i] if v == 1 else (GREY if v == 0 else None) or PIECE_COL[i])
        mk_y = y + s * 0.95
        if v == 1:
            tick(g, cx, mk_y, mk, GREEN, base=base)
        elif v == 0.5:
            half(g, cx, mk_y, mk - 4, YELLOW)
        else:
            cross(g, cx, mk_y, mk, GREY)


def comp_card(g, box, name, vals, a, sub_items=()):
    x0, y0, x1, y1 = box
    with fade(g, a):
        g.rect(box, fill=WHITE, outline=LINE, width=3, r=24)
    with fade(g, a, WHITE):
        g.text((x0 + 40, y0 + 55), name, 44, INK, "b", "lm")
        marks_row(g, x0 + 90, y0 + 150, vals, s=70, gap=120)


def s07(g, t, c, T):
    with fade(g, P(t, c[0]) * out(t, c[1] + 0.2)):
        g.circle(960, 450, 160, fill=BLUE)
        g.text((960, 450), "2", 160, WHITE, "b")
        g.text((960, 700), "The market", 60, INK, "b")
    comp_card(g, (120, 150, 900, 860), "iGOT Karmayogi", MATRIX[0][1], P(t, c[1]))
    with fade(g, P(t, c[1] + 1.0), WHITE):
        chip(g, 160, 450, "Free", 30, WHITE, GREEN, w="b", anchor="lm")
        chip(g, 300, 450, "Mandatory", 30, WHITE, BLUE, w="b", anchor="lm")
        chip(g, 540, 450, "1.7 crore+ users", 30, INK, BLUE_L, w="b", anchor="lm")
    with fade(g, P(t, c[2]), WHITE):
        book(g, 230, 545, 80, BLUE)
        g.text((300, 545), "Tutor: its own catalogue only", 30, INK, "m", "lm")
        board(g, 230, 630, 80)
        cross(g, 230, 630, 70, RED)
        g.text((300, 630), "Runs no classes", 30, INK, "m", "lm")
    with fade(g, P(t, c[2] + 3.0), WHITE):
        g.rect((160, 700, 860, 830), fill=TEAL_L, r=20)
        with fade(g, 1, TEAL_L):
            plug(g, 240, 765, 80, TEAL)
            g.text((300, 765), "Connect, don't compete", 36, TEAL, "b", "lm")
    comp_card(g, (1020, 150, 1800, 860), "Zoho Classes 2.0", MATRIX[1][1], P(t, c[3]))
    with fade(g, P(t, c[3] + 1.0), WHITE):
        chip(g, 1060, 450, "Free for govt education", 30, WHITE, GREEN, w="b", anchor="lm")
        chip(g, 1460, 450, "22 languages", 30, INK, BLUE_L, w="b", anchor="lm")
    with fade(g, P(t, c[4]), WHITE):
        mic(g, 1100, 560, 80, GREY)
        cross(g, 1140, 580, 50, RED)
        pin(g, 1260, 560, 70, GREY)
        cross(g, 1290, 580, 50, RED)
        board(g, 1420, 560, 90)
        cross(g, 1450, 580, 50, RED)
        g.text((1500, 560), "Not shown", 28, MUTED, "m", "lm")
    with fade(g, P(t, c[4] + 3.0), WHITE):
        g.rect((1060, 700, 1760, 830), fill=ORANGE_L, r=20)
        with fade(g, 1, ORANGE_L):
            g.poly([(1110, 725), (1200, 725), (1230, 765), (1200, 805), (1110, 805)], fill=ORANGE)
            g.text((1158, 765), "₹0", 34, WHITE, "b")
            g.text((1260, 765), "Price threat", 36, ORANGE, "b", "lm")


def s08(g, t, c, T):
    boxes = [(100, 140, 920, 500), (1000, 140, 1820, 500), (100, 540, 920, 900), (1000, 540, 1820, 900)]
    names = ["Global LMSs", "NotebookLM", "Teams + Copilot", "Sarvam"]
    vals = [MATRIX[2][1], MATRIX[3][1], MATRIX[4][1], MATRIX[5][1]]
    cues = [c[0], c[2], c[4], c[5]]
    # chips per card: (text, fg, bg, cue)
    chips = [
        [("$$$", WHITE, ORANGE, c[1]), ("No Hindi voice tutor", INK, ORANGE_L, c[1] + 0.8), ("Little India hosting", INK, ORANGE_L, c[1] + 1.6)],
        [("Best cited chat", WHITE, GREEN, c[2] + 1.0), ("Hindi audio overviews", INK, TEAL_L, c[2] + 2.0), ("Not in India region", WHITE, RED, c[3])],
        [("Records + recaps", INK, TEAL_L, c[4] + 1.0), ("No Hindi recaps", WHITE, RED, c[4] + 3.0)],
        [("Sovereign Hindi voice", INK, TEAL_L, c[5] + 1.0), ("No LMS", WHITE, RED, c[5] + 3.0), ("Partner", WHITE, TEAL, c[5] + 4.5)],
    ]
    for k in range(4):
        x0, y0, x1, y1 = boxes[k]
        a = P(t, cues[k])
        with fade(g, a):
            g.rect(boxes[k], fill=WHITE, outline=LINE, width=3, r=24)
            g.text((x0 + 36, y0 + 50), names[k], 42, INK, "b", "lm")
            if k == 0:
                g.text((x0 + 330, y0 + 52), "Docebo, Absorb, Cornerstone", 26, MUTED, "m", "lm")
            marks_row(g, x0 + 90, y0 + 130, vals[k], s=62, gap=115)
        x, cy = x0 + 36, y0 + 262
        for (txt, fg, bg, cue) in chips[k]:
            if x + g.tlen(txt, 28, "b") + 34 > x1 - 20:
                x, cy = x0 + 36, cy + 58
            with fade(g, P(t, cue) * a):
                chip(g, x, cy, txt, 28, fg, bg, w="b", anchor="lm")
            x += g.tlen(txt, 28, "b") + 34 + 16


def s09(g, t, c, T):
    x0, colw = 560, 230
    y0, rowh = 245, 78
    with fade(g, P(t, c[0])):
        for i in range(5):
            cx = x0 + i * colw
            piece_icon(g, i, cx, 150, 70)
            g.text((cx, 215), PIECE_NAME[i], 26, INK, "b")
    rows = MATRIX + [("Our product", [1, 1, 1, 1, 1])]
    for r, (name, vals) in enumerate(rows):
        is_us = r == 6
        a = P(t, (c[3] if is_us else c[0] + 0.5 + r * 0.45), 0.4)
        y = y0 + r * rowh + (20 if is_us else 0)
        with fade(g, a):
            g.rect((120, y, 1800, y + rowh - 10), fill=TEAL_L if is_us else WHITE, outline=TEAL if is_us else LINE, width=4 if is_us else 2, r=16)
        base = TEAL_L if is_us else WHITE
        with fade(g, a, base):
            g.text((150, y + rowh / 2 - 5), name, 34, TEAL if is_us else INK, "b", "lm")
            for i, v in enumerate(vals):
                cx, cy = x0 + i * colw, y + rowh / 2 - 5
                if v == 1:
                    tick(g, cx, cy, 52, GREEN, base=base)
                elif v == 0.5:
                    half(g, cx, cy, 46, YELLOW)
                else:
                    cross(g, cx, cy, 50, GREY)
    # legend
    with fade(g, P(t, c[1])):
        ly = 852
        tick(g, 520, ly, 44, GREEN, base=BG)
        g.text((560, ly), "Yes", 30, INK, "m", "lm")
        half(g, 760, ly, 40, YELLOW)
        g.text((800, ly), "Partly", 30, INK, "m", "lm")
        cross(g, 1020, ly, 44, GREY)
        g.text((1060, ly), "No, or not documented", 30, INK, "m", "lm")
    # count of shortfalls
    with fade(g, P(t, c[2])):
        for r, (name, vals) in enumerate(MATRIX):
            short = sum(1 for v in vals if v < 1)
            y = y0 + r * rowh + rowh / 2 - 5
            chip(g, 1720, y, f"{short} gaps", 24, WHITE, ORANGE, w="b")


def s10(g, t, c, T):
    bands = [
        ("Free", "iGOT, Zoho (govt edu), Moodle", 120, GREEN),
        ("₹20k – 2 lakh / yr", "Generic LMS", 240, TEAL),
        ("$20k – 110k / yr", "Docebo, Absorb", 400, BLUE),
        ("₹22,500 / user / yr", "Sarvam, Maharashtra", 560, PURPLE),
    ]
    base_y = 790
    with fade(g, P(t, c[0])):
        g.line([(100, base_y), (1820, base_y)], INK, 4)
        g.text((1810, 130), "Bars not to scale", 24, MUTED, "m", "rm")
    for k, (lab, who, h, col) in enumerate(bands):
        a = P(t, c[k + 1], 0.6)
        x0 = 140 + k * 420
        hh = h * a
        with fade(g, min(1, a * 2)):
            g.rect((x0, base_y - hh, x0 + 360, base_y), fill=col, r=12)
            g.text((x0 + 180, base_y - hh - 50), lab, 38, INK, "b")
            g.text((x0 + 180, base_y + 36), who, 28, MUTED)
            # coins
            for j in range(k + 1):
                g.circle(x0 + 180, base_y - 40 - j * 34, 28, fill=YELLOW, outline=(200, 160, 70), width=3)
    with fade(g, P(t, c[5])):
        g.rect((150, 150, 860, 300), fill=WHITE, outline=TEAL, width=3, r=20)
        with fade(g, 1, WHITE):
            mic(g, 230, 225, 80, TEAL)
            g.text((300, 200), "1 hour of class transcribed", 30, INK, "m", "lm")
            g.text((300, 255), "about ₹35", 40, TEAL, "b", "lm")


def s11(g, t, c, T):
    data = [("Gemini 3.1 Pro", 19.0, BLUE), ("Sarvam Saaras v3", 19.5, BLUE), ("IndicConformer", 20.0, BLUE),
            ("Google Chirp 3", 22.5, GREY), ("Azure", 26.6, GREY), ("Whisper", 32.8, GREY)]
    # left: intro mic -> words, then 10x10 grid
    with fade(g, P(t, c[0]) * out(t, c[2] + 0.2)):
        mic(g, 220, 480, 160, TEAL)
        arrow(g, (320, 480), (430, 480), MUTED)
        doc(g, 520, 480, 160)
    with fade(g, P(t, c[2])):
        cell = 34
        gx, gy = 120, 300
        n_bad = int(19 * min(1, max(0, (t - c[2] - 0.8) / 1.5)))
        bad = set(((i * 37) % 100) for i in range(n_bad))
        for i in range(100):
            r, k = divmod(i, 10)
            g.rect((gx + k * cell, gy + r * cell, gx + k * cell + cell - 6, gy + r * cell + cell - 6),
                   fill=ORANGE if i in bad else LINE, r=5)
        g.text((gx + 167, gy + 370), "100 words", 30, INK, "b")
        if n_bad:
            g.text((gx + 167, gy + 415), f"{n_bad} wrong", 30, ORANGE, "b")
    # chart
    cx0, cx1 = 900, 1780
    scale = (cx1 - cx0) / 35
    top, rowh = 230, 95
    with fade(g, P(t, c[1])):
        g.text((cx0 - 20, 150), "Word error rate on real Hindi speech (%)  · lower is better", 30, INK, "b", "lm")
        g.line([(cx0, top - 10), (cx0, top + 6 * rowh)], INK, 3)
        for v in (0, 10, 20, 30):
            x = cx0 + v * scale
            g.text((x, top + 6 * rowh + 30), str(v), 24, MUTED)
        g.text((cx1, top + 6 * rowh + 70), "Source: IISc/ARTPARK Vaani benchmark, 2026", 22, MUTED, "m", "rm")
    # human band
    with fade(g, P(t, c[5])):
        x10, x13 = cx0 + 10 * scale, cx0 + 13.3 * scale
        g.rect((x10, top - 10, x13, top + 6 * rowh), fill=YELLOW_L)
        g.text((x10 - 6, top - 28), "Humans disagree: 10–13", 26, (170, 130, 40), "b", "lm")
    for i, (name, v, col) in enumerate(data):
        st = c[3] + i * 1.6 if i < 3 else c[4] + (i - 3) * 1.6
        a = P(t, st, 0.8)
        y = top + i * rowh
        with fade(g, min(1, a * 3)):
            g.text((cx0 - 20, y + 35), name, 30, INK, "m", "rm")
            g.rect((cx0, y + 10, cx0 + v * scale * a, y + 62), fill=col, r=8)
            g.text((cx0 + v * scale * a + 14, y + 36), f"{v:g}", 30, INK, "b", "lm")
    with fade(g, P(t, c[6])):
        g.rect((cx0 - 330, top - 5, cx0 + 21 * scale + 60, top + 3 * rowh - 15), outline=TEAL, width=4, r=14)
        chip(g, cx0 + 21 * scale + 150, top + 1.4 * rowh, "Top tier", 28, WHITE, TEAL, w="b")


def s12(g, t, c, T):
    A = out(t, c[4] + 0.1)
    # timeline of copying
    with fade(g, P(t, c[0]) * A):
        x0, x1, y = 160, 1760, 230
        g.line([(x0, y), (x1, y)], INK, 4)
        for m in (0, 6, 12, 18, 24):
            x = x0 + (x1 - x0) * m / 24
            g.rect((x - 2, y - 12, x + 2, y + 12), fill=INK)
            g.text((x, y + 40), f"{m} mo", 26, MUTED)
        xa = x0 + (x1 - x0) * 0.5
        g.rect((xa, y - 50, x1, y - 16), fill=ORANGE_L, r=10)
        g.text(((xa + x1) / 2, y - 33), "Hindi voice gets copied", 26, ORANGE, "b")
        g.text((x0, y - 33), "Now", 28, INK, "b", "lm")
    # search over recordings
    with fade(g, P(t, c[1]) * A):
        g.rect((120, 350, 820, 440), fill=WHITE, outline=TEAL, width=3, r=45)
        with fade(g, 1, WHITE):
            mic(g, 175, 395, 50, TEAL)
            g.text((220, 395), "Ask in Hinglish…", 32, MUTED, "m", "lm")
        player(g, (180, 480, 760, 800), (23 * 60 + 14) / 5400, "23:14")
    # daily work ring
    with fade(g, P(t, c[2]) * A):
        cx, cy = 1150, 620
        g.circle(cx, cy, 170, outline=LINE, width=6)
        items = [(calendar, TEAL, "Sessions"), (qr, INK, "Attendance"), (archive_box, PURPLE, "Archive"), (None, BLUE, "Reports")]
        for k, (fn, col, lab) in enumerate(items):
            ang = -math.pi / 2 + k * math.pi / 2
            x, y = cx + 170 * math.cos(ang), cy + 170 * math.sin(ang)
            g.circle(x, y, 62, fill=WHITE, outline=col, width=4)
            with fade(g, 1, WHITE):
                if fn is qr:
                    qr(g, x, y, 64)
                elif fn is None:
                    for j, hgt in enumerate((20, 40, 30)):
                        g.rect((x - 26 + j * 20, y + 22 - hgt, x - 12 + j * 20, y + 22), fill=col, r=3)
                else:
                    fn(g, x, y, 70, col)
            lx = x + (80 if k == 1 else -80 if k == 3 else 0)
            ly = y + (0 if k in (1, 3) else (-92 if k == 0 else 92))
            g.text((lx, ly), lab, 26, INK, "b", "lm" if k == 1 else "rm" if k == 3 else "mm")
        g.text((cx, cy), "Daily work", 32, MUTED, "b")
    # lock-in
    with fade(g, P(t, c[3]) * A):
        for i in range(22):
            r, k = divmod(i, 6)
            g.rect((1570 + k * 40, 480 + r * 40, 1602 + k * 40, 512 + r * 40), fill=TEAL, r=6)
        arrow(g, (1680, 660), (1680, 735), MUTED)
        g.circle(1680, 795, 50, fill=BLUE_L, outline=BLUE, width=3)
        g.text((1680, 795), "iGOT", 26, BLUE, "b")
        g.text((1680, 875), "Hard to replace", 30, TEAL, "b")
    # next step
    with fade(g, P(t, c[4])):
        person(g, 300, 430, 130, BLUE)
        person(g, 480, 430, 130, ORANGE)
        g.rect((220, 550, 560, 660), fill=WHITE, outline=TEAL, width=3, r=20)
        with fade(g, 1, WHITE):
            g.text((390, 605), "MVP scope", 36, TEAL, "b")
        tick(g, 600, 605, 50, GREEN, base=BG)
        g.text((390, 720), "Agree it first", 28, MUTED)
    weeks = [("Scope + test set", 1, MUTED), ("Archive + tutor", 2, PURPLE), ("Voice", 1, ORANGE), ("Sessions", 1, TEAL), ("Polish", 1, BLUE)]
    with fade(g, P(t, c[5])):
        x0, wk, y = 760, 170, 520
        for k in range(6):
            g.text((x0 + wk * k + wk / 2, y - 50), f"W{k + 1}", 28, MUTED, "b")
        xx = x0
        for k, (lab, n, col) in enumerate(weeks):
            a = P(t, c[5] + 0.2 + k * 0.25, 0.35)
            with fade(g, a):
                g.rect((xx + 4, y, xx + n * wk - 4, y + 120), fill=col, r=14)
                label = lab if n > 1 else lab.split(" + ")[0]
                g.text((xx + n * wk / 2, y + 60), label, 26 if n > 1 else 24, WHITE, "b")
            xx += n * wk
        g.text((x0 + 3 * wk, y + 190), "About 6 weeks to a demo", 36, INK, "b")


DRAW = dict(s01=s01, s02=s02, s03=s03, s04=s04, s05=s05, s06=s06,
            s07=s07, s08=s08, s09=s09, s10=s10, s11=s11, s12=s12)
