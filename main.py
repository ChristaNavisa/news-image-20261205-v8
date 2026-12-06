# Saturday 5 December 2026 — The World in One Day (V8)
# Fresh generator, written in this session. Stdlib only: draws a 1024x1024
# newspaper front page (PNG) with embedded bitmap fonts from fontdata.py.
# Usage: MAKEFUN_OUTPUT_DIR=out python3 main.py   (VARIANT env picks a layout)
import base64
import os
import random
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fontdata import FONTS

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
NAVY = (18, 34, 66)
NAVY2 = (12, 24, 48)
GOLD = (198, 158, 40)
GOLD_L = (233, 197, 108)
PAPER = (244, 239, 228)
CREAM = (250, 246, 236)
INK = (24, 24, 22)
RED = (176, 32, 32)
GREEN = (28, 110, 58)
BLUE = (34, 86, 158)
TEAL = (16, 110, 102)
BROWN = (146, 90, 32)
PURPLE = (108, 66, 138)
GREY = (96, 96, 90)
LGREY = (200, 196, 186)
WHITE = (255, 255, 255)
SKY = (168, 200, 224)

PALETTES = [
    {"mast": NAVY, "mast2": NAVY2, "accent": GOLD, "accent_l": GOLD_L,
     "paper": PAPER, "panel": CREAM},
    {"mast": (14, 64, 62), "mast2": (9, 44, 43), "accent": (216, 178, 74),
     "accent_l": (240, 210, 130), "paper": (240, 242, 236),
     "panel": (248, 250, 244)},
    {"mast": (74, 22, 30), "mast2": (52, 14, 20), "accent": (206, 168, 60),
     "accent_l": (236, 202, 120), "paper": (246, 240, 232),
     "panel": (252, 248, 240)},
]

STATUS_COLOR = {"CONFIRMED": GREEN, "OFFICIAL": BLUE, "REPORTED": BROWN,
                "CLAIM": PURPLE}


def variant_params(n):
    """15 variants: palette x masthead x texture x lead emphasis."""
    pal = n % 3
    mast = (n // 3) % 2
    tex = (n // 6) % 2
    lead = n // 12  # 0 normal, 1 taller scenes
    return {"pal": pal, "mast": mast, "tex": tex, "lead": lead}


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = c

    def vgrad(self, x, y, w, h, c1, c2):
        for yy in range(h):
            t = yy / max(1, h - 1)
            c = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
            self.rect(x, y + yy, w, 1, c)

    def hgrad(self, x, y, w, h, c1, c2):
        for xx in range(w):
            t = xx / max(1, w - 1)
            c = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
            self.rect(x + xx, y, 1, h, c)

    def hline(self, x, y, w, c):
        self.rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.rect(x, y, 1, h, c)

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            self.set(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.rect(cx - dx, cy + dy, 2 * dx + 1, 1, c)

    def ring(self, cx, cy, r, c, th=2):
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                d = (dx * dx + dy * dy) ** 0.5
                if r - th < d <= r:
                    self.set(cx + dx, cy + dy, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for dy in range(-ry, ry + 1):
            dx = int(rx * (1 - (dy * dy) / (ry * ry)) ** 0.5) if ry else 0
            self.rect(cx - dx, cy + dy, 2 * dx + 1, 1, c)

    def poly(self, pts, c):
        pts = [(int(a), int(b)) for a, b in pts]
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.rect(int(xs[k]), y, max(1, int(xs[k + 1]) - int(xs[k])), 1, c)

    def rrect(self, x, y, w, h, r, c):
        self.rect(x + r, y, w - 2 * r, h, c)
        self.rect(x, y + r, w, h - 2 * r, c)
        for cx, cy in ((x + r, y + r), (x + w - r - 1, y + r),
                       (x + r, y + h - r - 1), (x + w - r - 1, y + h - r - 1)):
            self.circle(cx, cy, r, c)

    def speckle(self, x, y, w, h, seed, n, c, amp=14):
        rnd = random.Random(seed)
        for _ in range(n):
            xx = x + rnd.randrange(w)
            yy = y + rnd.randrange(h)
            d = rnd.randrange(-amp, amp + 1)
            cc = tuple(max(0, min(255, v + d)) for v in c)
            self.set(xx, yy, cc)

    def frame(self, x, y, w, h, c, th=1):
        self.rect(x, y, w, th, c)
        self.rect(x, y + h - th, w, th, c)
        self.rect(x, y, th, h, c)
        self.rect(x + w - th, y, th, h, c)


# ---------------------------------------------------------------- text
def _glyph(font, ch):
    f = FONTS[font]
    g = f["glyphs"].get(ord(ch))
    if g is None:
        g = f["glyphs"].get(ord("?"))
    return g


def text_w(font, s):
    return sum(_glyph(font, ch)[0] for ch in s)


def draw_text(cv, font, x, ybase, s, c):
    """Draw string with baseline at ybase (top of caps ~ ybase-ascent)."""
    f = FONTS[font]
    asc = f["ascent"]
    pen = x
    for ch in s:
        g = _glyph(font, ch)
        if len(g) == 4:
            adv, w, h, b85 = g[0], 0, 0, ""
            dx = dy = 0
        else:
            adv, w, h, dx, dy, b85 = g
        if w and h:
            raw = base64.b85decode(b85.encode())
            top = ybase - asc + dy
            left = pen + dx
            bit = 0
            for yy in range(h):
                for xx in range(w):
                    byte = raw[bit >> 3]
                    on = (byte >> (7 - (bit & 7))) & 1
                    bit += 1
                    if on:
                        cv.set(left + xx, top + yy, c)
        pen += adv
    return pen


def text_h(font):
    f = FONTS[font]
    return f["ascent"] + f["descent"]


def wrap(font, s, maxw):
    words = s.split(" ")
    lines, cur = [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if text_w(font, trial) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def draw_para(cv, font, x, ytop, s, maxw, c, leading=None):
    lh = leading or int(text_h(font) * 1.18)
    y = ytop
    for ln in wrap(font, s, maxw):
        draw_text(cv, font, x, y + FONTS[font]["ascent"], ln, c)
        y += lh
    return y


def badge(cv, x, y, s, c):
    w = text_w("sansbold11", s) + 12
    cv.rrect(x, y, w, 15, 3, c)
    draw_text(cv, "sansbold11", x + 6, y + 12, s, WHITE)
    return w

# ---------------------------------------------------------------- scenes
def _sun(cv, x, y, r, c=(232, 176, 60)):
    cv.circle(x, y, r, c)
    cv.ring(x, y, r + 3, (232, 200, 110), 2)


def _cloud(cv, x, y, s, c=(255, 255, 255)):
    cv.ellipse(x, y, s, s // 3, c)
    cv.ellipse(x + s // 2, y - s // 4, s // 2, s // 4, c)
    cv.ellipse(x - s // 2, y - s // 6, s // 2, s // 4, c)


def _smoke(cv, x, y, n, seed, c=(90, 90, 92)):
    rnd = random.Random(seed)
    for i in range(n):
        r = 4 + rnd.randrange(7)
        cv.circle(x + rnd.randrange(-14, 15), y - i * 6, r, c)


def scene_city(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (58, 74, 110), (196, 150, 96))
    _sun(cv, x + w - 22, y + 18, 9)
    rnd = random.Random(seed)
    base = y + h
    # skyline, back row
    bx = x + 4
    while bx < x + w - 8:
        bw = rnd.randrange(14, 30)
        bh = rnd.randrange(28, 58)
        cv.rect(bx, base - bh, bw, bh, (52, 58, 84))
        bx += bw + 2
    # front row with lit windows
    bx = x + 2
    while bx < x + w - 6:
        bw = rnd.randrange(18, 34)
        bh = rnd.randrange(18, 44)
        cv.rect(bx, base - bh, bw, bh, (30, 34, 54))
        for wy in range(base - bh + 5, base - 4, 9):
            for wx in range(bx + 4, bx + bw - 4, 8):
                if rnd.random() < 0.45:
                    cv.rect(wx, wy, 3, 4, (240, 200, 90))
        bx += bw + 3
    _smoke(cv, x + w // 3, base - 46, 4, seed + 1)
    cv.rect(x, base - 4, w, 4, (24, 26, 40))


def scene_desert(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (240, 196, 130), (214, 158, 92))
    _sun(cv, x + w // 2, y + 20, 12)
    cv.poly([(x, y + h * 0.55), (x + w * 0.45, y + h * 0.35),
             (x + w, y + h * 0.6), (x + w, y + h), (x, y + h)],
            (196, 132, 66))
    cv.poly([(x, y + h * 0.72), (x + w * 0.5, y + h * 0.55),
             (x + w, y + h * 0.75), (x + w, y + h), (x, y + h)],
            (172, 108, 52))
    # mine headframe
    hx = x + w - 46
    cv.line(hx, y + h - 6, hx, y + h - 58, (40, 30, 22))
    cv.line(hx + 26, y + h - 6, hx + 26, y + h - 58, (40, 30, 22))
    cv.line(hx, y + h - 58, hx + 13, y + h - 72, (40, 30, 22))
    cv.line(hx + 26, y + h - 58, hx + 13, y + h - 72, (40, 30, 22))
    cv.line(hx, y + h - 40, hx + 26, y + h - 40, (40, 30, 22))
    cv.circle(hx + 13, y + h - 66, 4, (30, 22, 16))
    # conveyor + trucks
    cv.line(x + 8, y + h - 14, x + w // 2, y + h - 30, (52, 38, 24))
    cv.rect(x + 10, y + h - 24, 18, 10, (120, 84, 40))
    cv.circle(x + 15, y + h - 12, 3, (20, 20, 20))
    cv.circle(x + 24, y + h - 12, 3, (20, 20, 20))
    cv.speckle(x, y + h - 20, w, 20, seed, 60, (120, 80, 40))


def scene_court(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (150, 168, 196), (214, 206, 188))
    _sun(cv, x + 20, y + 16, 8)
    # courthouse: pediment + columns
    cx, cw = x + w // 2, int(w * 0.72)
    cv.poly([(cx - cw // 2, y + 34), (cx + cw // 2, y + 34),
             (cx, y + 14)], (226, 220, 204))
    cv.rect(cx - cw // 2, y + 34, cw, 8, (200, 192, 172))
    for i in range(5):
        colx = cx - cw // 2 + 6 + i * (cw - 12) // 4
        cv.rect(colx, y + 42, 7, h - 52, (238, 232, 214))
        cv.rect(colx - 2, y + 42, 11, 4, (210, 202, 182))
    cv.rect(cx - cw // 2, y + h - 12, cw, 12, (180, 172, 152))
    # flag pole + flag
    cv.vline(x + w - 16, y + 10, h - 22, (60, 60, 60))
    cv.poly([(x + w - 16, y + 10), (x + w - 16, y + 22),
             (x + w - 2, y + 16)], (176, 32, 32))
    # steps
    for i in range(3):
        cv.rect(x + 8, y + h - 10 - i * 3, w - 16, 3, (160, 152, 132))


def scene_tents(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (96, 110, 130), (150, 164, 176))
    for cx in (x + w // 4, x + w // 2, x + 3 * w // 4):
        _cloud(cv, cx, y + 12, 16, (220, 224, 228))
    rnd = random.Random(seed)
    for i in range(30):
        rx = x + rnd.randrange(w)
        ry = y + 26 + rnd.randrange(h // 2)
        cv.line(rx, ry, rx - 3, ry + 12, (210, 220, 230))
    base = y + h
    th = min(42, h - 10)
    for i, tx in enumerate((x + 8, x + w // 2 - 16, x + w - 44)):
        c = (226, 214, 180) if i % 2 == 0 else (200, 190, 160)
        cv.poly([(tx, base - 8), (tx + 18, base - 8 - th), (tx + 36, base - 8)], c)
        cv.line(tx + 18, base - 8 - th, tx + 18, base - 8, (120, 108, 84))
    cv.rect(x, base - 8, w, 8, (120, 118, 110))
    cv.speckle(x, base - 8, w, 8, seed, 40, (90, 100, 100))


def scene_drone(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (70, 80, 100), (190, 150, 110))
    _sun(cv, x + w - 20, y + 16, 8, (240, 200, 120))
    # drone silhouette
    dx, dy = x + w // 2, y + h // 3
    cv.rect(dx - 16, dy - 3, 32, 6, (28, 28, 30))
    cv.line(dx - 20, dy - 8, dx - 8, dy - 2, (28, 28, 30))
    cv.line(dx + 20, dy - 8, dx + 8, dy - 2, (28, 28, 30))
    cv.circle(dx - 22, dy - 9, 3, (28, 28, 30))
    cv.circle(dx + 22, dy - 9, 3, (28, 28, 30))
    cv.circle(dx, dy + 8, 3, (60, 40, 30))
    # explosion burst bottom right
    ex, ey = x + w - 30, y + h - 22
    for r, c in ((16, (240, 160, 40)), (10, (240, 90, 30)), (5, (250, 220, 120))):
        cv.circle(ex, ey, r, c)
    if h >= 60:
        _smoke(cv, ex, ey - 18, 4, seed)
    # ground + ruined wall
    cv.rect(x, y + h - 12, w, 12, (70, 60, 50))
    cv.rect(x + 10, y + h - 34, 26, 22, (110, 96, 78))
    cv.rect(x + 14, y + h - 30, 6, 6, (40, 34, 28))


def scene_missile(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (52, 66, 104), (140, 150, 170))
    _cloud(cv, x + w // 3, y + 14, 14)
    _cloud(cv, x + 2 * w // 3, y + 30, 11)
    # missile arc with trail
    mx, my = x + w // 2, y + h // 3
    for i in range(14):
        t = i / 13
        cv.circle(int(x + 8 + t * (mx - x - 8)), int(y + h - 14 - t * t * (h - 30)),
                  2, (230, 230, 230))
    cv.poly([(mx - 4, my + 8), (mx, my - 12), (mx + 4, my + 8)], (200, 200, 200))
    cv.poly([(mx - 6, my + 8), (mx - 10, my + 16), (mx - 4, my + 10)], (176, 32, 32))
    cv.poly([(mx + 6, my + 8), (mx + 10, my + 16), (mx + 4, my + 10)], (176, 32, 32))
    # city below
    rnd = random.Random(seed)
    bx = x + 4
    while bx < x + w - 6:
        bw = rnd.randrange(12, 22)
        bh = rnd.randrange(12, 30)
        cv.rect(bx, y + h - bh, bw, bh, (44, 48, 66))
        bx += bw + 2
    cv.rect(x, y + h - 4, w, 4, (30, 32, 44))


def scene_sea(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h * 3 // 5, (150, 186, 214), (214, 226, 232))
    _sun(cv, x + 18, y + 14, 9)
    _cloud(cv, x + 2 * w // 3, y + 12, 13)
    sea = (36, 84, 120)
    cv.rect(x, y + h * 3 // 5, w, h * 2 // 5, sea)
    for i in range(4):
        yy = y + h * 3 // 5 + 6 + i * 8
        cv.hline(x + (i * 17) % 30, yy, w - 30, (120, 170, 200))
    # tanker
    tx, ty = x + w // 6, y + h * 3 // 5 - 16
    cv.rect(tx, ty + 12, int(w * 0.62), 12, (120, 40, 32))
    cv.rect(tx + 8, ty, 22, 12, (200, 200, 200))
    cv.rect(tx + 34, ty + 4, 6, 8, (200, 200, 200))
    if h >= 60:
        _smoke(cv, tx + 40, ty - 4, 3, seed, (70, 70, 70))
    # second tanker, far
    tx2 = x + int(w * 0.72)
    cv.rect(tx2, y + h - 26, 30, 8, (90, 30, 26))
    cv.rect(tx2 + 4, y + h - 32, 10, 6, (180, 180, 180))


def scene_vote(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (196, 178, 140), (232, 214, 178))
    # ballot drums in a row (height-relative so nothing pokes above the panel)
    cols = [(52, 110, 160), (176, 60, 50), (40, 130, 70), (210, 160, 40)]
    dw = w // 5
    dtop = y + h - 24
    for i, c in enumerate(cols):
        dx = x + 6 + i * (dw + 4)
        cv.rect(dx, dtop, dw, 22, c)
        cv.ellipse(dx, dtop - 4, dw // 2, 5, (230, 230, 220))
        cv.circle(dx + dw // 2, dtop - 2, 4, (30, 30, 30))
        # marble above drum
        cv.circle(dx + dw // 2, dtop - 12, 5,
                  (240, 240, 240) if i % 2 else (90, 160, 220))
        cv.circle(dx + dw // 2 - 2, dtop - 14, 2, WHITE)
    # bell line + sun
    cv.line(x + 8, y + 4, x + w - 8, y + 4, (120, 100, 60))
    _sun(cv, x + w - 18, y + 12, 6, (240, 190, 80))
    cv.rect(x, y + h - 4, w, 4, (140, 120, 80))


def scene_convoy(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (140, 170, 200), (220, 200, 160))
    _sun(cv, x + 18, y + 14, 9)
    cv.poly([(x, y + h * 0.45), (x + w * 0.4, y + h * 0.3),
             (x + w, y + h * 0.42), (x + w, y + h * 0.55),
             (x, y + h * 0.6)], (120, 140, 110))
    # road
    cv.poly([(x, y + h - 6), (x + w * 0.3, y + h * 0.55),
             (x + w * 0.7, y + h * 0.55), (x + w, y + h - 6)],
            (70, 70, 72))
    for i in range(4):
        t = i / 3
        cv.rect(int(x + w * (0.32 + 0.1 * t)), int(y + h - 10 - t * 18), 8, 3,
                (240, 220, 80))
    # convoy cars
    for i, cx in enumerate((x + w // 4, x + w // 2, x + 3 * w // 4)):
        cy = y + h - 20 - i * 3
        cv.rect(cx, cy, 30, 10, (30, 30, 34) if i != 1 else (160, 30, 30))
        cv.rect(cx + 5, cy - 5, 18, 6, (40, 60, 90) if i != 1 else (120, 40, 40))
        cv.circle(cx + 7, cy + 11, 3, (16, 16, 16))
        cv.circle(cx + 23, cy + 11, 3, (16, 16, 16))
    # crowd dots
    rnd = random.Random(seed)
    for _ in range(18):
        cv.circle(x + rnd.randrange(w), y + h * 3 // 5 + rnd.randrange(10),
                  2, (40, 40, 44))


def scene_space(cv, x, y, w, h, seed, pal):
    cv.rect(x, y, w, h, (10, 12, 28))
    rnd = random.Random(seed)
    for _ in range(46):
        sx, sy = x + rnd.randrange(w), y + rnd.randrange(h)
        cv.set(sx, sy, (255, 255, 255))
        if rnd.random() < 0.3:
            cv.set(sx + 1, sy, (200, 200, 220))
    # asteroid rock
    ax, ay = x + w // 2, y + h // 2 + 6
    cv.poly([(ax - 26, ay - 6), (ax - 12, ay - 20), (ax + 10, ay - 18),
             (ax + 26, ay - 4), (ax + 18, ay + 12), (ax - 4, ay + 18),
             (ax - 24, ay + 8)], (150, 140, 128))
    cv.circle(ax - 8, ay - 6, 4, (110, 102, 92))
    cv.circle(ax + 12, ay + 4, 3, (110, 102, 92))
    # probe with panels
    px, py = x + w // 5, y + h // 4
    cv.rect(px - 14, py - 2, 12, 4, (180, 180, 190))
    cv.rect(px + 4, py - 2, 12, 4, (180, 180, 190))
    cv.rect(px - 3, py - 4, 8, 8, (220, 220, 220))
    cv.line(px + 2, py + 4, ax - 20, ay - 14, (200, 200, 200))
    cv.circle(ax - 20, ay - 14, 2, (240, 200, 80))


def scene_road(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (170, 200, 180), (220, 210, 180))
    cv.poly([(x, y + h * 0.4), (x + w * 0.45, y + h * 0.3),
             (x + w, y + h * 0.45), (x + w, y + h * 0.6),
             (x, y + h * 0.65)], (110, 150, 100))
    cv.poly([(x, y + h - 4), (x + w * 0.35, y + h * 0.5),
             (x + w * 0.65, y + h * 0.5), (x + w, y + h - 4)],
            (80, 80, 82))
    cv.rect(x + w // 2 - 3, y + h * 2 // 3, 6, 4, (240, 230, 140))
    # bus
    bx, by = x + w // 6, y + h - 34
    cv.rect(bx, by, 44, 20, (200, 160, 40))
    cv.rect(bx + 4, by + 4, 34, 7, (170, 210, 230))
    cv.circle(bx + 10, by + 21, 4, (16, 16, 16))
    cv.circle(bx + 34, by + 21, 4, (16, 16, 16))
    # taxi
    tx, ty = x + w - 52, y + h - 30
    cv.rect(tx, ty, 34, 14, (240, 200, 40))
    cv.rect(tx + 6, ty - 6, 20, 7, (40, 60, 90))
    cv.circle(tx + 8, ty + 15, 3, (16, 16, 16))
    cv.circle(tx + 26, ty + 15, 3, (16, 16, 16))
    cv.line(bx + 44, by + 10, tx, ty + 7, (200, 60, 40))


def scene_football(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (120, 170, 110), (60, 130, 70))
    # pitch stripes
    for i in range(5):
        if i % 2 == 0:
            cv.rect(x, y + i * h // 5, w, h // 5, (70, 140, 78))
    # centre line + circle
    cv.vline(x + w // 2, y, h, (240, 240, 240))
    cv.ring(x + w // 2, y + h // 2, 14, (240, 240, 240), 1)
    # goal
    cv.rect(x + w - 26, y + h // 3, 20, h // 3, (240, 240, 240))
    cv.rect(x + w - 24, y + h // 3 + 2, 16, h // 3 - 4, (90, 160, 90))
    # ball + players
    cv.circle(x + w // 2 + 8, y + h // 2 + 4, 5, WHITE)
    cv.circle(x + w // 2 + 8, y + h // 2 + 4, 2, (20, 20, 20))
    for px, py, c in ((x + w // 4, y + h // 2, (20, 60, 160)),
                      (x + 3 * w // 5, y + h // 3, (180, 30, 30)),
                      (x + 3 * w // 5, y + 2 * h // 3, (20, 60, 160))):
        cv.circle(px, py, 4, c)
        cv.rect(px - 2, py + 3, 4, 8, c)


def scene_f1(cv, x, y, w, h, seed, pal):
    cv.vgrad(x, y, w, h, (230, 190, 130), (200, 150, 90))
    _sun(cv, x + w - 18, y + 14, 9, (250, 220, 120))
    # grandstand
    cv.poly([(x + 6, y + h // 2), (x + w // 2, y + h // 4),
             (x + w - 6, y + h // 2)], (90, 90, 100))
    rnd = random.Random(seed)
    for _ in range(26):
        cv.set(x + rnd.randrange(10, w - 10),
               y + rnd.randrange(h // 4 + 4, h // 2), (240, 240, 240))
    # track
    cv.poly([(x, y + h - 8), (x + w * 0.3, y + h * 0.62),
             (x + w * 0.7, y + h * 0.62), (x + w, y + h - 8)],
            (52, 52, 56))
    cv.rect(x + w // 2 - 30, y + h - 12, 60, 4, (240, 240, 240))
    # race car
    cx, cy = x + w // 2 - 6, y + h - 30
    cv.rect(cx, cy, 34, 8, (200, 30, 30))
    cv.rect(cx + 8, cy - 6, 16, 7, (160, 20, 20))
    cv.circle(cx + 8, cy + 9, 4, (16, 16, 16))
    cv.circle(cx + 26, cy + 9, 4, (16, 16, 16))
    cv.line(cx + 34, cy + 2, cx + 44, cy - 4, (200, 30, 30))
    # checkered flag
    cv.vline(x + w - 14, y + h // 2, 26, (40, 40, 40))
    for r in range(3):
        for c in range(3):
            if (r + c) % 2 == 0:
                cv.rect(x + w - 14, y + h // 2 + r * 4, 4, 4, (20, 20, 20))


SCENES = {"city": scene_city, "desert": scene_desert, "court": scene_court,
          "tents": scene_tents, "drone": scene_drone, "missile": scene_missile,
          "sea": scene_sea, "vote": scene_vote, "convoy": scene_convoy,
          "space": scene_space, "road": scene_road,
          "football": scene_football, "f1": scene_f1}

# ---------------------------------------------------------------- stories
# All facts verified from web reports of 5 Dec 2026 (AP, Reuters, BBC, Al
# Jazeera, Xinhua, Premier League, F1) on 6 Dec 2026. Statuses: CONFIRMED
# = 2+ outlets, OFFICIAL = govt/army, REPORTED = one outlet, CLAIM = unverified.
LEADS = [
    {"n": 1, "region": "Ukraine", "topic": "War",
     "head": "Russian strikes kill 12 in Ukraine",
     "deck": "Missiles hit Kyiv; the Kaniv dam is shut to traffic.",
     "why": "Why it matters: Kyiv lacks Patriot missiles.",
     "src": "Reuters · Al Jazeera", "status": "CONFIRMED", "scene": "city",
     "lon": 30.5, "lat": 50.4, "banner": "12 KILLED"},
    {"n": 2, "region": "Pakistan", "topic": "Attack",
     "head": "Reko Diq siege ends: 8 hostages dead",
     "deck": "Troops killed all 7 gunmen; 3 of the dead are foreigners.",
     "why": "Why it matters: A big foreign mine is shut.",
     "src": "BBC · Reuters", "status": "CONFIRMED", "scene": "desert",
     "lon": 62.0, "lat": 29.0, "banner": "8 HOSTAGES DEAD"},
    {"n": 3, "region": "United States", "topic": "Justice",
     "head": "Fort Hood gunman executed",
     "deck": "Nidal Hasan killed 13 people at the Texas base in 2009.",
     "why": "Why it matters: Army's first since 1961.",
     "src": "Military Times · AP", "status": "CONFIRMED", "scene": "court",
     "lon": -97.8, "lat": 31.1, "banner": "FIRST SINCE 1961"},
]

SECONDARY = [
    {"n": 4, "region": "Gaza", "topic": "Aid",
     "head": "Storms flood Gaza tent camps",
     "deck": "WHO: 570 meningitis cases since October.",
     "src": "WHO · Al Jazeera", "status": "REPORTED", "scene": "tents",
     "lon": 34.5, "lat": 31.4, "banner": "CAMPS FLOODED"},
    {"n": 5, "region": "Sudan", "topic": "War",
     "head": "Drone strikes kill 35 civilians",
     "deck": "Wedding guests among the dead in Kordofan.",
     "src": "Reuters · AFP", "status": "CONFIRMED", "scene": "drone",
     "lon": 30.0, "lat": 13.0, "banner": "35 KILLED"},
    {"n": 6, "region": "Saudi Arabia", "topic": "Yemen",
     "head": "Saudis down Houthi missile",
     "deck": "It aimed at Riyadh; a drone was also downed.",
     "src": "Arab News · Al Jazeera", "status": "OFFICIAL", "scene": "missile",
     "lon": 46.7, "lat": 24.7, "banner": "INTERCEPTED"},
    {"n": 7, "region": "Iran", "topic": "Gulf",
     "head": "Iran says 5 tankers exploded",
     "deck": "No ship named; unconfirmed.",
     "src": "AP · Times of Israel", "status": "CLAIM", "scene": "sea",
     "lon": 56.0, "lat": 26.5, "banner": "IRAN'S CLAIM"},
    {"n": 8, "region": "The Gambia", "topic": "Vote",
     "head": "Gambia votes with marbles",
     "deck": "Barrow seeks a third term vs six rivals.",
     "src": "Reuters · AP", "status": "CONFIRMED", "scene": "vote",
     "lon": -16.5, "lat": 13.4, "banner": "MARBLE VOTE"},
    {"n": 9, "region": "Venezuela", "topic": "Politics",
     "head": "Stones thrown at Machado convoy",
     "deck": "Venezuela's opposition leader was unhurt.",
     "src": "Reuters · AFP", "status": "CONFIRMED", "scene": "convoy",
     "lon": -66.9, "lat": 10.5, "banner": "CONVOY HIT"},
    {"n": 10, "region": "China", "topic": "Space",
     "head": "Tianwen-2 samples asteroid",
     "deck": "Probe touched Kamo'oalewa, 03:59 UTC.",
     "src": "CNSA · Xinhua", "status": "OFFICIAL", "scene": "space",
     "lon": 116.4, "lat": 39.9, "banner": "FIRST SAMPLES"},
    {"n": 11, "region": "Uganda", "topic": "Roads",
     "head": "Bus, taxi collide; 10 killed",
     "deck": "Six more badly hurt in Kassanda district.",
     "src": "Nile Post · Xinhua", "status": "CONFIRMED", "scene": "road",
     "lon": 32.0, "lat": 0.5, "banner": "10 KILLED"},
    {"n": 12, "region": "England", "topic": "Football",
     "head": "Chelsea beat Liverpool 3-0",
     "deck": "Liverpool had a man sent off at Stamford Bridge.",
     "src": "Premier League · BBC", "status": "CONFIRMED", "scene": "football",
     "lon": -0.1, "lat": 51.5, "banner": "CHE 3-0 LIV"},
    {"n": 13, "region": "Abu Dhabi", "topic": "F1",
     "head": "Hadjar takes first F1 pole",
     "deck": "Red Bull's Hadjar starts the Abu Dhabi finale first.",
     "src": "F1 · Reuters", "status": "CONFIRMED", "scene": "f1",
     "lon": 54.4, "lat": 24.5, "banner": "P1 · POLE"},
]

BRIEFS = [
    (14, "Bolivia", "Diesel strike, day 6", "AP"),
    (15, "Ukraine", "Zaporizhzhia strike kills 4", "Reuters"),
    (16, "Saudi", "Missile hits Farsan pier", "Coalition"),
    (17, "Hormuz", "Tanker hit, 3 hurt", "Times of Israel"),
    (18, "Iran", "Says US jet downed by own side", "Reuters"),
    (19, "Russia", "Claims 92 drones downed", "MoD"),
    (20, "Lebanon", "Hezbollah vows protests", "Reuters"),
    (21, "Qatar", "Guterres: Gaza 'punishment'", "AP"),
    (22, "Israel", "Ties Gaza exit to disarming", "AP"),
    (23, "Belgium", "De Wever calls crypto weak spots", "AFP"),
    (24, "Tech", "AI labs find crypto weak spots", "AP"),
    (25, "India", "SpiceJet grounds flights", "PTI"),
    (26, "Vatican", "Pope's concert for the poor", "CWR"),
    (27, "Crypto", "Bitcoin slides toward $42,000", "FX Leaders"),
    (28, "US", "Court denies Hasan's last stay", "ABC"),
    (29, "US", "Mangione: 'certainly not a hero'", "NPR"),
    (30, "US", "Thousands march for slain chef", "AP"),
    (31, "Myanmar", "Monks rally against ICJ", "AP"),
    (32, "Russia", "Blast kills 5 at Sarov site", "AP"),
    (33, "Ireland", "Qualify for Women's World Cup", "FAI"),
    (34, "Qatar", "Doha Forum opens", "Qatar MFA"),
]

NUMBERS = [
    ("12", "killed by Russian strikes in Ukraine", RED),
    ("8", "hostages killed at a Pakistan mine", (28, 110, 58)),
    ("35", "civilians killed by drones in Sudan", (200, 110, 30)),
    ("570", "meningitis cases in Gaza since Oct", BLUE),
    ("1961", "last US military execution", NAVY),
]

TIMELINE = [
    ("03:59", "Tianwen-2 touches asteroid"),
    ("08:00", "Gambia polls open"),
    ("12:30", "Chelsea 3-0 Liverpool"),
    ("14:00", "Hadjar takes F1 pole"),
    ("17:00", "Gambia polls close"),
    ("19:17", "Hasan executed"),
]

DATE_CHECK = ("Fujian fire 4 Dec · US F-16 crash 4 Dec · Nigeria Plateau 3-4 Dec · "
              "Sydney heat 4 Dec · Greek cyberattack 4 Dec · Mauritania boat 1 Dec")

# Rough continent outlines (lon, lat), hand-drawn approximations.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-125, 71), (-110, 73), (-95, 80), (-80, 73),
     (-65, 60), (-55, 52), (-60, 46), (-70, 42), (-75, 35), (-80, 26),
     (-85, 20), (-90, 15), (-95, 17), (-105, 20), (-115, 28), (-125, 40),
     (-125, 49), (-150, 60)],
    [(-80, 10), (-75, 5), (-70, 0), (-60, -5), (-50, -5), (-40, -10),
     (-40, -20), (-50, -30), (-60, -35), (-65, -40), (-70, -50),
     (-70, -55), (-75, -40), (-80, -20), (-80, -10), (-80, 0)],
    [(-18, 15), (-10, 30), (0, 35), (10, 37), (20, 32), (30, 31), (35, 28),
     (40, 15), (45, 10), (50, 0), (40, -10), (35, -20), (30, -30),
     (20, -35), (15, -25), (10, -15), (5, -5), (0, 5), (-10, 5)],
    [(-10, 36), (-5, 44), (0, 48), (5, 53), (8, 57), (10, 59), (20, 70),
     (30, 70), (40, 68), (45, 60), (40, 50), (30, 45), (25, 40),
     (20, 40), (15, 38), (10, 38), (5, 38), (0, 36), (-5, 36)],
    [(40, 68), (60, 70), (80, 73), (100, 76), (120, 73), (140, 72),
     (160, 70), (170, 66), (180, 65), (170, 60), (160, 55), (150, 60),
     (140, 50), (135, 43), (130, 40), (127, 35), (122, 30), (120, 25),
     (110, 20), (105, 10), (100, 8), (95, 15), (90, 22), (85, 20),
     (80, 15), (75, 8), (70, 20), (65, 25), (60, 25), (55, 25),
     (50, 30), (45, 30), (40, 35)],
    [(113, -22), (114, -30), (115, -35), (120, -34), (130, -32),
     (135, -35), (140, -38), (145, -38), (150, -37), (153, -27),
     (150, -22), (145, -15), (142, -11), (137, -12), (135, -15),
     (130, -13), (125, -14), (120, -20)],
]


# ---------------------------------------------------------------- png
def write_png(cv, path):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)  # filter None
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

# ---------------------------------------------------------------- layout
def draw_masthead(cv, P, mast):
    cv.vgrad(12, 12, 1000, 92, P["mast"], P["mast2"])
    cv.hline(12, 104, 1000, P["accent"])
    cv.hline(12, 106, 1000, P["accent"])
    draw_text(cv, "sansbold11", 20, 34,
              "THE WORLD IN ONE DAY  ·  EVERY STORY HAPPENED OR WAS FIRST "
              "REPORTED ON SAT 5 DEC 2026  ·  TIMES UTC",
              P["accent_l"])
    # Title, two-tone: "Saturday " white, "5 December" gold, " 2026" white
    x = 20
    yb = 82
    x = draw_text(cv, "serif40", x, yb, "Saturday ", WHITE)
    x = draw_text(cv, "serif40", x, yb, "5 December", P["accent_l"])
    draw_text(cv, "serif40", x, yb, " 2026", WHITE)
    if mast:
        tw = text_w("serif40", "Saturday 5 December 2026")
        cv.hline(20, 88, tw, P["accent"])
        cv.hline(20, 90, tw, P["accent"])
    draw_text(cv, "sans13", 20, 99,
              "Russian strikes kill 12 in Ukraine  ·  Reko Diq siege ends  ·  "
              "Fort Hood gunman executed",
              (214, 220, 232))
    # Right stat box
    cv.frame(812, 20, 192, 76, P["accent"], 2)
    lines = [("34 STORIES", P["accent_l"], "sansbold13"),
             ("6 CONTINENTS + SPACE", WHITE, "sansbold13"),
             ("12 FIELDS", WHITE, "sansbold13"),
             ("ALL DATED 5 DEC", P["accent_l"], "sansbold13")]
    yy = 34
    for txt, col, fnt in lines:
        tw = text_w(fnt, txt)
        draw_text(cv, fnt, 812 + (192 - tw) // 2, yy, txt, col)
        yy += 16


def draw_numbers(cv, P):
    draw_text(cv, "sansbold13", 12, 130, "SATURDAY IN NUMBERS", NAVY)
    x = 232
    labels = ["killed in Ukraine", "hostages at Reko Diq", "civilians in Sudan",
              "meningitis in Gaza", "last US execution"]
    for (num, _lab, col), lab in zip(NUMBERS, labels):
        draw_text(cv, "serif27", x, 130, num, col)
        draw_text(cv, "sans11", x, 144, lab, INK)
        x += 156
    cv.hline(12, 146, 1000, LGREY)


def draw_timeline(cv, P):
    draw_text(cv, "sansbold13", 12, 168, "THE DAY IN UTC", NAVY)
    x0, x1, y = 168, 1004, 172
    cv.hline(x0, y, x1 - x0, NAVY)
    n = len(TIMELINE)
    for i, (t, ev) in enumerate(TIMELINE):
        cx = x0 + int((i + 0.5) * (x1 - x0) / n)
        cv.circle(cx, y, 4, RED if i in (0, 5) else NAVY)
        tw = text_w("sansbold11", t)
        draw_text(cv, "sansbold11", cx - tw // 2, y - 6, t, RED)
        ew = text_w("sans11", ev)
        draw_text(cv, "sans11", cx - ew // 2, y + 15, ev, INK)


def _num_badge(cv, x, y, n, c=NAVY):
    cv.circle(x, y, 10, WHITE)
    cv.ring(x, y, 10, c, 2)
    s = str(n)
    tw = text_w("sansbold13", s)
    draw_text(cv, "sansbold13", x - tw // 2, y + 5, s, c)


def draw_lead(cv, P, st, x, y, w, tex):
    scene_h = 140 if P["lead"] else 112
    SCENES[st["scene"]](cv, x, y, w, scene_h, 100 + st["n"], P)
    if tex:
        cv.speckle(x, y, w, scene_h, 900 + st["n"], 260, (255, 255, 255), 10)
    _num_badge(cv, x + 14, y + 14, st["n"])
    bw = text_w("sansbold11", st["banner"]) + 12
    cv.rect(x + w - bw, y + scene_h - 16, bw, 16, RED)
    draw_text(cv, "sansbold11", x + w - bw + 6, y + scene_h - 4,
              st["banner"], WHITE)
    ky = y + scene_h + 14
    draw_text(cv, "sansbold13", x, ky,
              st["region"].upper() + " · " + st["topic"].upper(), RED)
    badge(cv, x + w - 78, ky - 12, st["status"], STATUS_COLOR[st["status"]])
    hy = ky + 8
    ycur = draw_para(cv, "serif27", x, hy, st["head"], w, INK, 31)
    ycur = draw_para(cv, "sans15", x, ycur + 2, st["deck"], w, (48, 48, 46),
                     18)
    if not P["lead"]:
        draw_text(cv, "sansbold13", x, ycur + 14, "Why it matters: ",
                  RED)
        w0 = text_w("sansbold13", "Why it matters: ")
        draw_text(cv, "sans13", x + w0, ycur + 14,
                  st["why"][len("Why it matters: "):], INK)
    draw_text(cv, "sans11", x, y + 272, st["src"], GREY)


def draw_secondary(cv, P, st, x, y, w, tex):
    SCENES[st["scene"]](cv, x, y, w, 36, 200 + st["n"], P)
    if tex:
        cv.speckle(x, y, w, 36, 950 + st["n"], 120, (255, 255, 255), 10)
    _num_badge(cv, x + 11, y + 11, st["n"])
    bw = text_w("sansbold11", st["banner"]) + 10
    cv.rect(x + w - bw, y + 36 - 14, bw, 14, RED)
    draw_text(cv, "sansbold11", x + w - bw + 5, y + 36 - 3,
              st["banner"], WHITE)
    ky = y + 48
    draw_text(cv, "sansbold11", x, ky, st["region"].upper(), RED)
    sw = text_w("sansbold11", st["status"])
    draw_text(cv, "sansbold11", x + w - sw, ky, st["status"],
              STATUS_COLOR[st["status"]])
    hy = ky + 4
    ycur = draw_para(cv, "serif20", x, hy, st["head"], w, INK, 22)
    ycur = draw_para(cv, "sans13", x, ycur + 1, st["deck"], w, (48, 48, 46),
                     15)
    draw_text(cv, "sans11", x, y + 136, st["src"], GREY)


def draw_map(cv, P, x, y, w, h):
    draw_text(cv, "serif20", x, y + 22, "Where it happened", NAVY)
    draw_text(cv, "sans11", x, y + 38,
              "Numbered pins match the illustrated stories. Red = lead.",
              GREY)
    mx, my, mw, mh = x, y + 44, w, h - 44
    cv.rect(mx, my, mw, mh, (198, 220, 232))
    cv.frame(mx, my, mw, mh, LGREY)

    def proj(lon, lat):
        px = mx + int((lon + 180) / 360 * mw)
        py = my + int((75 - lat) / 135 * mh)
        return px, py

    for cont in CONTINENTS:
        cv.poly([proj(lon, lat) for lon, lat in cont], (214, 206, 178))
    for st in LEADS + SECONDARY:
        px, py = proj(st["lon"], st["lat"])
        c = RED if st["n"] <= 3 else NAVY
        cv.circle(px, py, 8, c)
        cv.ring(px, py, 8, WHITE, 1)
        s = str(st["n"])
        tw = text_w("sansbold11", s)
        draw_text(cv, "sansbold11", px - tw // 2, py + 4, s, WHITE)
    draw_text(cv, "sansbold11", mx + mw - 148, my + mh - 8,
              "OFF EARTH · 2016 HO3", NAVY)


def draw_briefs(cv, P, x, y, w, h):
    cv.rect(x, y, w, h, P["mast"])
    draw_text(cv, "serif20", x + 10, y + 24, "Also on Saturday 5 December",
              GOLD_L)
    draw_text(cv, "sans11", x + 10, y + 40, "21 more dispatches",
              (200, 206, 216))
    colw = (w - 30) // 2
    for i, (n, country, head, src) in enumerate(BRIEFS):
        col = i % 2
        row = i // 2
        bx = x + 10 + col * (colw + 10)
        by = y + 52 + row * 13
        draw_text(cv, "sansbold11", bx, by, str(n), GOLD_L)
        tx = bx + 22
        line = country + " — " + head
        while text_w("sans11", line) > colw - 22 and len(line) > 12:
            line = line[:-1]
        draw_text(cv, "sans11", tx, by, line, WHITE)


def draw_footer(cv, P):
    cv.rect(12, 944, 1000, 68, P["mast2"])
    draw_text(cv, "sansbold13", 20, 960, "DATE CHECK · NOT 5 DEC: ", GOLD_L)
    w0 = text_w("sansbold13", "DATE CHECK · NOT 5 DEC: ")
    draw_text(cv, "sans13", 20 + w0, 960,
              "Fujian fire 4 Dec · US F-16 crash 4 Dec · Nigeria Plateau 3-4 Dec",
              WHITE)
    draw_text(cv, "sans13", 20, 976,
              "Sydney heat 4 Dec · Greek cyberattack 4 Dec · Mauritania boat 1 Dec",
              WHITE)
    lx = 20
    ly = 994
    for txt, col in (("CONFIRMED", GREEN), ("2+ outlets", WHITE),
                     ("OFFICIAL", BLUE), ("gov't / army", WHITE),
                     ("REPORTED", BROWN), ("one outlet", WHITE),
                     ("CLAIM", PURPLE), ("unverified", WHITE)):
        lx = draw_text(cv, "sansbold11", lx, ly, txt, col) + 6
    draw_text(cv, "sans11", 20, 1008,
              "A record, not a forecast — compiled 6 Dec from 5 Dec reports.",
              (170, 176, 186))


def build(variant=0):
    vp = variant_params(variant)
    P = dict(PALETTES[vp["pal"]])
    P["lead"] = vp["lead"]
    cv = Canvas(W, H, P["paper"])
    # Newsprint grain on the paper, before any panel is drawn.
    cv.speckle(0, 0, W, H, 4242, 9000, P["paper"], 6)
    draw_masthead(cv, P, vp["mast"])
    draw_numbers(cv, P)
    draw_timeline(cv, P)
    for i, st in enumerate(LEADS):
        draw_lead(cv, P, st, 12 + i * 336, 190, 328, vp["tex"])
    for i, st in enumerate(SECONDARY):
        row, col = divmod(i, 5)
        draw_secondary(cv, P, st, 12 + col * 201, 472 + row * 137, 196,
                       vp["tex"])
    draw_map(cv, P, 12, 750, 380, 190)
    draw_briefs(cv, P, 400, 750, 612, 190)
    draw_footer(cv, P)
    return cv


def main():
    variant = int(os.environ.get("VARIANT", "3"))  # default = Strict Judge winner
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    os.makedirs(outdir, exist_ok=True)
    cv = build(variant)
    path = os.path.join(outdir, "entry.png")
    size = write_png(cv, path)
    import hashlib
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print("variant=%d bytes=%d sha256=%s" % (variant, size, digest))


if __name__ == "__main__":
    main()
