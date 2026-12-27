#!/usr/bin/env python3
"""Why you can't flip a book without it twisting. Planck to Parsec #41. A computed simulation.
Free rotation of a rigid body (Euler's equations). Book: uniform 24 x 16 x 3 cm. Its moments of inertia are smallest
about the spine direction, largest about the axis through the covers; end over end is the one in between, and unstable:
growth per turn = exp(2 pi sqrt((I2-I1)(I3-I2)/(I1 I3))) = 43 for this book. The tosses start with a 10 degree wobble.
Wing nut: a simple solid of boxes and a cylinder, also spinning about its middle axis; it flips again and again.
Sources: Poinsot (1834); Wikipedia, "Tennis racket theorem"; P. Lynch, "The Intermediate Axis Theorem", thatsmaths.com
(V. Dzhanibekov, Salyut 7, 1985, wing nut).
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw
from soft3d import View, poly as _poly, warp as _warp, rigid, at, LIGHT

W, H, DUR = 1080, 1920, 47.0            # layout units; output is W*S x H*S
S = int(os.environ.get("PS_SCALE", "2"))   # 2 = 4K, 1 = 1080p
FPS = int(os.environ.get("PS_FPS", "60"))
POP = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
POPS = "/usr/share/fonts/truetype/google-fonts/Poppins-SemiBold.ttf"
INT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
for p in (POPS, INT):
    if not os.path.exists(p):
        POPS = INT = POP

WHITE, CYAN, GOLD, RED = (255, 255, 255), (110, 225, 255), (255, 196, 92), (255, 80, 100)
GREY = (170, 180, 205)

CAPTIONS = [  # start, end, kicker, text (*...* = highlighted, | = line break)
    (0.0, 5.0, "TRY THIS WITH A BOOK", "Almost impossible | *without a twist*"),
    (5.0, 10.0, "SPIN 1: LIKE A FRISBEE", "*Steady*"),
    (10.0, 14.5, "SPIN 2: LIKE A ROLLING PIN", "*Steady* again"),
    (14.5, 21.0, "SPIN 3: END OVER END", "Front goes up. | *Back comes down*"),
    (21.0, 28.0, "THREE WAYS TO SPIN", "The *middle one* | is unstable"),
    (28.0, 34.0, "ONE TINY WOBBLE", "Grows *40 times* | in a single turn"),
    (34.0, 43.0, "IN SPACE, 1985", "It flips *again* | *and again*"),
    (43.0, 47.0, "@question", "*Did your book twist?*"),
]


# ---------- small helpers ----------
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ss(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def win(T, a, b, fi=0.35, fo=0.35):
    return ss((T - a) / fi) * ss((b - T) / fo)


def lerp(a, b, t):
    return a + (b - a) * t


def rgba(c, a):
    return (c[0], c[1], c[2], int(255 * clamp(a)))


class Canvas:
    """Antialiased drawing (aggdraw) with the small part of the ImageDraw API the scenes use."""
    def __init__(self, img):
        self.img = img; self._open()

    def _open(self):
        self.d = aggdraw.Draw(self.img); self.d.setantialias(True)

    @staticmethod
    def _a(c):
        return c[3] if len(c) > 3 else 255

    def _args(self, fill, outline, width):
        args = []
        if outline is not None and self._a(outline) > 0:
            args.append(aggdraw.Pen(tuple(outline[:3]), float(width), self._a(outline)))
        if fill is not None and self._a(fill) > 0:
            args.append(aggdraw.Brush(tuple(fill[:3]), self._a(fill)))
        return args

    def ellipse(self, box, fill=None, outline=None, width=1):
        args = self._args(fill, outline, width)
        if args:
            self.d.ellipse([float(v) for v in box], *args)

    def rectangle(self, box, fill=None, outline=None, width=1):
        args = self._args(fill, outline, width)
        if args:
            self.d.rectangle([float(v) for v in box], *args)

    def line(self, pts, fill=None, width=1, joint=None):
        if self._a(fill) > 0:
            self.d.line([float(v) for p in pts for v in p], aggdraw.Pen(tuple(fill[:3]), float(width), self._a(fill)))

    def flush(self):
        self.d.flush()

    def paste(self, sp, xy, mask):
        self.d.flush(); self.img.paste(sp, xy, mask); self._open()


CUR = None  # canvas of the frame being drawn


def circ(d, x, y, r, fill=None, outline=None, width=1.0):
    d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=fill, outline=outline, width=max(1.0, width * S))


def line(d, pts, fill, width):
    d.line([(x * S, y * S) for x, y in pts], fill=fill, width=max(1.0, width * S))


def rect(d, x0, y0, x1, y1, fill=None, outline=None, width=1.0):
    d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], fill=fill, outline=outline, width=max(1.0, width * S))


# ---------- text sprites (drawn at 1x after the glow pass) ----------
_fonts, _sprites = {}, {}


def font(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]


def label_sprite(text, path=INT, size=34, fill=WHITE, spacing=0, stroke=3):
    k = ("l", text, path, size, fill, spacing, stroke)
    if k in _sprites:
        return _sprites[k]
    size, spacing, stroke = int(size * S), spacing * S, int(stroke * S)
    f = font(path, size)
    widths = [f.getlength(ch) + spacing for ch in text]
    w = int(sum(widths)) + 2 * stroke + 8
    h = int(size * 1.5) + 2 * stroke
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = stroke + 4
    if spacing:
        for ch, cw in zip(text, widths):
            d.text((x, h / 2), ch, font=f, fill=fill, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
            x += cw
    else:
        d.text((x, h / 2), text, font=f, fill=fill, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
    _sprites[k] = im
    return im


def caption_sprite(markup, size=68, maxw=900):
    k = ("c", markup, size, maxw)
    if k in _sprites:
        return _sprites[k]
    size, maxw = int(size * S), maxw * S
    f = font(POP, size)
    space = f.getlength(" ")
    lines, cur, curw, hl = [], [], 0, False
    for tok in markup.split(" "):
        if tok == "|":
            lines.append(cur); cur, curw = [], 0
            continue
        if tok.startswith("*"):
            hl = True; tok = tok[1:]
        end = tok.endswith("*")
        if end:
            tok = tok[:-1]
        tw = f.getlength(tok)
        if cur and curw + space + tw > maxw:
            lines.append(cur); cur, curw = [], 0
        cur.append((tok, hl, tw)); curw += (space if len(cur) > 1 else 0) + tw
        if end:
            hl = False
    if cur:
        lines.append(cur)
    lh = int(size * 1.24)
    im = Image.new("RGBA", (W * S, lh * len(lines) + 30 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        tot = sum(t[2] for t in ln) + space * (len(ln) - 1)
        x = (W * S - tot) / 2
        for tok, h_, tw in ln:
            d.text((x, 15 * S + i * lh + lh / 2), tok, font=f, fill=GOLD if h_ else WHITE, anchor="lm",
                   stroke_width=5 * S, stroke_fill=(0, 0, 0))
            x += tw + space
    _sprites[k] = im
    return im


def put(img, sp, cx, cy, alpha=1.0, top=False):
    if alpha <= 0.004:
        return
    x = int(round(cx * S - sp.width / 2))
    y = int(round(cy * S if top else cy * S - sp.height / 2))
    m = sp.getchannel("A")
    if alpha < 0.996:
        m = m.point(lambda v: int(v * alpha))
    img.paste(sp, (x, y), m)


# ---------- pre-rendered assets ----------

def make_bg():
    y = np.linspace(0, 1, H * S)[:, None, None]
    col = np.array([7, 10, 26]) * (1 - y) + np.array([2, 3, 10]) * y
    return Image.fromarray(np.repeat(col, W * S, axis=1).astype(np.uint8), "RGB")


BG = make_bg()



VIOL = (190, 140, 255)


def poly(d, pts, col, a):
    _poly(d, S, pts, col, a)


T_FRIS, T_ROLL, T_FLIP, T_WHY, T_GROW, T_SPACE, T_Q = 5.0, 10.0, 14.5, 21.0, 28.0, 34.0, 43.0
TAU = 2 * math.pi
GREEN = (100, 225, 150)
import moon_path as mp                                   # only its procedural Earth and stars

# ---------- the book: x = width, y = height (spine direction), z = through the covers ----------
BW, BH, BT = 16.0, 24.0, 3.0
IB = [BH ** 2 + BT ** 2, BW ** 2 + BT ** 2, BW ** 2 + BH ** 2]
GROW = math.exp(TAU * math.sqrt((IB[0] - IB[1]) * (IB[2] - IB[0]) / (IB[1] * IB[2])))


def spin(axis, wob=8.0, turns=12.0):
    """Spin once per time unit about a body axis, with a small wobble (degrees)."""
    o = np.zeros(3); o[axis] = TAU
    o[(axis + 1) % 3] += TAU * math.tan(math.radians(wob))
    return rigid(IB, o, turns)


TOSS = rigid(IB, [TAU, TAU * math.tan(math.radians(10)), 0], 1.3, dt=2e-4)
_up = TOSS[1][:, 1, 1] * (TOSS[0] > 0.7)
LAND = float(TOSS[0][int(np.argmax(_up))])               # one full end-over-end turn: head up again
SP_F, SP_R = spin(2), spin(1)


def cover(text, col, dark):
    w, h = 640, 960
    im = Image.new("RGB", (w, h), col); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 46, h], fill=dark)
    d.rectangle([84, 40, w - 40, h - 40], outline=(200, 160, 74), width=6)
    f = ImageFont.truetype(POP, 128 if len(text) > 4 else 150)
    d.text(((w + 44) / 2, 250), text, font=f, fill=(222, 184, 96), anchor="mm")
    cx, cy = (w + 44) / 2, 590
    if text == "FRONT":
        for k in range(3):
            lay = Image.new("L", (w, h)); e = ImageDraw.Draw(lay)
            e.ellipse([cx - 180, cy - 66, cx + 180, cy + 66], outline=255, width=9)
            lay = lay.rotate(60 * k, center=(cx, cy), resample=Image.BICUBIC); im.paste((200, 160, 74), (0, 0), lay)
        d.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], fill=(222, 184, 96))
    else:
        for k in range(6):
            d.rectangle([150, 440 + 58 * k, w - 100 - (150 if k == 5 else 0), 454 + 58 * k], fill=(200, 160, 74))
    d.rectangle([0, 800, w, 836], fill=(150, 40, 40))    # the rubber band
    return im


FRONT = cover("FRONT", (22, 44, 104), (15, 30, 74))
BACK = cover("BACK", (120, 50, 24), (84, 34, 16))


def pages(n, w=60):
    a = np.zeros((n, w, 3)); r = np.random.default_rng(2)
    a[:] = (150 + 22 * r.random(w))[None, :, None] * np.array([1, .96, .86])
    a[:, :5] = a[:, -5:] = (40, 40, 60)
    return Image.fromarray(a.astype(np.uint8))


EDGE_V = pages(960); EDGE_H = pages(640)
SPINE = Image.new("RGB", (60, 960), (18, 34, 82))
for im_ in (EDGE_V, SPINE):
    ImageDraw.Draw(im_).rectangle([0, 800, 60, 836], fill=(150, 40, 40))


def book(d, vw, R, pos, a, s=10.0):
    """Draw the book with rotation matrix R (columns = body axes in the scene), centre pos, scale s units per cm."""
    x, y, z = BW / 2 * s, BH / 2 * s, BT / 2 * s
    P = lambda i, j, k: np.array(pos, float) + R @ np.array([i * x, j * y, k * z])
    faces = [(R[:, 2], FRONT, (P(-1, 1, 1), P(1, 1, 1), P(1, -1, 1), P(-1, -1, 1))),
             (-R[:, 2], BACK, (P(1, 1, -1), P(-1, 1, -1), P(-1, -1, -1), P(1, -1, -1))),
             (R[:, 0], EDGE_V, (P(1, 1, 1), P(1, 1, -1), P(1, -1, -1), P(1, -1, 1))),
             (-R[:, 0], SPINE, (P(-1, 1, -1), P(-1, 1, 1), P(-1, -1, 1), P(-1, -1, -1))),
             (R[:, 1], EDGE_H, (P(1, 1, 1), P(1, 1, -1), P(-1, 1, -1), P(-1, 1, 1))),
             (-R[:, 1], EDGE_H, (P(-1, -1, 1), P(-1, -1, -1), P(1, -1, -1), P(1, -1, 1)))]
    eye = vw.eye()
    for n, tex, q in faces:
        c = sum(q) / 4
        if n @ (eye - c) <= 0:
            continue
        if tex is EDGE_H:                                # its texture runs along the width
            q = (q[3], q[0], q[1], q[2]); q = (q[1], q[2], q[3], q[0])
        _warp(d, S, tex, [vw.p(p)[:2] for p in q], a, 0.42 + 0.75 * max(float(n @ LIGHT), 0))


def toss(d, T, a, period, hold, s=13.0, y0=-60, height=330, loop=True):
    """Tosses in a loop: up, one end-over-end turn, down, a short hold. Returns (phase 0..1 of the flight, book x, y)."""
    vw = View(0.10, 0.10, 1500, 1500, cy=1130)
    u = T % (period + hold); fl = min(u / period, 1.0)
    y = y0 + height * 4 * fl * (1 - fl)
    R = at(TOSS[0], TOSS[1], fl * LAND)
    fade = 1.0 if not loop else min(ss(u / 0.22), 1 - ss((u - period - hold + 0.22) / 0.22))
    book(d, vw, R, (0, y, 0), a * fade, s)
    return fl, a * fade


def starfield(d, T):
    mp.S = S
    for i in range(0, 260):
        x, y = _SX[i], _SY[i]
        circ(d, x, y, _SR[i], fill=rgba((205, 220, 255), 0.55 * (0.75 + 0.25 * math.sin(2 * T + i))))


_r = np.random.default_rng(21)
_SX, _SY, _SR = _r.uniform(0, 1080, 260), _r.uniform(0, 1920, 260), 0.7 + 1.1 * _r.random(260) ** 4


def scene_hook(img, d, T, texts):
    a = win(T, -1.0, T_FRIS + 0.1, 0.2, 0.45)
    if a <= 0.004:
        return
    toss(d, T + 0.2, a, 1.75, 0.75, s=17.5, y0=-120, height=300)


def scene_steady(img, d, T, texts):
    for t0, t1, sim, base in ((T_FRIS, T_ROLL, SP_F, np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.0]])),
                              (T_ROLL, T_FLIP, SP_R, np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]))):
        a = win(T, t0, t1 + 0.1, 0.45, 0.45)
        if a <= 0.004:
            continue
        t = T - t0
        vw = View(0.15, 0.50 if t0 == T_FRIS else 0.30, 1500, 1500, cy=1080)
        ax = 0.5 * TAU / TAU
        axis = np.array([0, 1.0, 0]) if t0 == T_FRIS else np.array([1.0, 0, 0])
        L = 300 if t0 == T_FRIS else 390
        A, B = vw.p(axis * L)[:2], vw.p(-axis * L)[:2]
        line(d, [vw.p((0, 0, 0))[:2], B], rgba(GREEN, 0.7 * a), 5)
        R = base @ at(sim[0], sim[1], 0.85 * t)
        book(d, vw, R, (0, 30 * math.sin(1.4 * t), 0), a, 17.0)
        line(d, [vw.p(axis * (45 if t0 == T_FRIS else 225))[:2], A], rgba(GREEN, 0.9 * a), 5)
        c = a * ss((t - 1.6) / 0.4)
        line(d, [(478, 1450), (522, 1492), (606, 1396)], rgba(GREEN, c), 16)


def scene_flip(img, d, T, texts):
    a = win(T, T_FLIP, T_WHY + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_FLIP
    fl, b = toss(d, max(t - 0.5, 0) if t < 6.3 else 5.8, a, 3.6, 2.6, s=17.0, y0=-100, height=270, loop=False) if t >= 0.5 else (0, a)
    if t < 0.5:
        book(d, View(0.10, 0.10, 1500, 1500, cy=1130), at(TOSS[0], TOSS[1], 0), (0, -100, 0), a * ss(t / 0.3), 17.0)
    texts.append((label_sprite("thrown: front facing you", POP, 34, WHITE), 540, 1512, a * (1 - ss((t - 1.6) / 0.4))))
    texts.append((label_sprite("caught: back facing you", POP, 34, GOLD), 540, 1512, a * ss((t - 4.1) / 0.4)))
    texts.append((label_sprite("slow motion", size=28, fill=GREY), 540, 690, a))


def scene_why(img, d, T, texts):
    a = win(T, T_WHY, T_GROW + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_WHY
    ident = np.eye(3)
    rows = [(760, SP_R, np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), (1, 0, 0), "rolling", "easiest to spin", GREEN),
            (1080, None, ident, (1, 0, 0), "end over end", "in between", RED),
            (1385, SP_F, np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.0]]), (0, 1, 0), "frisbee", "hardest to spin", GREEN)]
    for k, (cy, sim, base, axis, nm, sub, col) in enumerate(rows):
        b = a * ss((t - 0.25 - 0.45 * k) / 0.4)
        vw = View(0.25, 0.42, 1500, 1500, cx=350, cy=cy)
        ax = np.array(axis, float); L = 215 if axis[0] else 120
        A, B = vw.p(ax * L)[:2], vw.p(-ax * L)[:2]
        line(d, [B, vw.p((0, 0, 0))[:2]], rgba(col, 0.8 * b), 4)
        if sim is not None:
            R = base @ at(sim[0], sim[1], 0.7 * t + 0.1 * k)
        else:
            R = at(MID[0], MID[1], 0.7 * t)
        book(d, vw, R, (0, 0, 0), b, 8.6)
        line(d, [A, vw.p(ax * (22 if axis[1] else 125 if k == 0 else 90))[:2]], rgba(col, 0.9 * b), 4)
        texts.append((label_sprite(nm, POP, 40, WHITE), 745, cy - 30, b))
        texts.append((label_sprite(sub, size=30, fill=GREY), 745, cy + 20, b))
        c = a * ss((t - 2.0 - 0.45 * k) / 0.35)
        if col is GREEN:
            line(d, [(712, cy + 78), (734, cy + 100), (778, cy + 52)], rgba(col, c), 11)
        else:
            line(d, [(716, cy + 54), (764, cy + 102)], rgba(col, c), 11); line(d, [(764, cy + 54), (716, cy + 102)], rgba(col, c), 11)


_e = np.linalg.eig(np.array([[0, (IB[2] - IB[0]) / IB[1]], [(IB[0] - IB[1]) / IB[2], 0]]) * TAU)
_g = np.real(_e[1][:, int(np.argmax(np.real(_e[0])))]); _g = _g / np.linalg.norm(_g)
_w0 = math.tan(math.radians(0.5))
MID = rigid(IB, [TAU, TAU * _w0 * _g[0], TAU * _w0 * _g[1]], 8.0)   # half a degree of the growing wobble
WOB = np.degrees(np.arctan2(np.hypot(MID[2][:, 1], MID[2][:, 2]), MID[2][:, 0]))


def scene_grow(img, d, T, texts):
    a = win(T, T_GROW, T_SPACE + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_GROW
    u = clamp((t - 0.7) / 3.9)
    vw = View(0.2, 0.25, 1500, 1500, cy=880)
    book(d, vw, at(MID[0], MID[1], u), (0, 0, 0), a, 11.0)
    x0, x1, y0, y1 = 190, 890, 1420, 1130
    line(d, [(x0, y1 - 20), (x0, y0), (x1 + 20, y0)], rgba(GREY, 0.8 * a), 4)
    n = max(int(u * 1.0 / (MID[0][1] - MID[0][0])), 2)
    top = WOB[int(1.0 / (MID[0][1] - MID[0][0]))]
    pts = [(lerp(x0, x1, MID[0][i]), lerp(y0, y1, WOB[i] / top)) for i in range(0, n, 4)]
    if len(pts) > 1:
        line(d, pts, rgba(RED, 0.25 * a), 18); line(d, pts, rgba(RED, a), 7)
        circ(d, *pts[-1], 12, fill=rgba(WHITE, a))
    texts.append((label_sprite("wobble", POP, 32, WHITE), 285, 1125, a))
    texts.append((label_sprite("one full turn", size=30, fill=GREY), 540, 1465, a))
    f = WOB[min(n, len(WOB) - 1)] / WOB[0]
    texts.append((label_sprite(f"×{f:.0f}", POP, 64, RED), min(max(pts[-1][0] - 90, 330), 760), max(pts[-1][1] - 60, 1110), a))


# ---------- wing nut ----------
def _box(c, h):
    return np.array(c, float), np.array(h, float)


NUT = [_box((s * 23, 0, 2), (13, 2.6, 11)) for s in (-1, 1)]
_m = [8 * np.prod(h) for _, h in NUT] + [math.pi * 11 ** 2 * 16 * 0.75]
_cz = (_m[0] * 2 + _m[1] * 2 + _m[2] * -5) / sum(_m)
_I = np.zeros(3)
for (c, h), m_ in zip(NUT, _m):
    p = c - [0, 0, _cz]; q = h ** 2 / 3
    _I += m_ * np.array([q[1] + q[2] + p[1] ** 2 + p[2] ** 2, q[0] + q[2] + p[0] ** 2 + p[2] ** 2, q[0] + q[1] + p[0] ** 2 + p[1] ** 2])
_c2 = (11 ** 2 / 4 + 16 ** 2 / 12) + (-5 - _cz) ** 2
_I += _m[2] * np.array([_c2, _c2, 11 ** 2 / 2])
assert _I[0] < _I[2] < _I[1]                             # the thread axis (z) is the middle one
NW = 1.7 * TAU
NSIM = rigid(_I, [NW * math.tan(math.radians(0.6)), 0, NW], 14.0)


def nut(d, vw, R, pos, a, s=7.4):
    F = []
    P = lambda v: np.array(pos, float) + R @ ((np.array(v, float) - [0, 0, _cz]) * s)
    def add(vs, n, col):
        n = R @ np.array(n, float); q = [P(v) for v in vs]; c = sum(q) / len(q)
        if n @ (vw.eye() - c) > 0:
            h = LIGHT + (vw.eye() - c) / np.linalg.norm(vw.eye() - c); h /= np.linalg.norm(h)
            k = 0.26 + 0.62 * max(float(n @ LIGHT), 0); sp = 105 * max(float(n @ h), 0) ** 18
            F.append((vw.p(c)[2], [vw.p(p)[:2] for p in q], tuple(x * k + sp for x in col)))
    met = (168, 150, 108)
    for sx in (-1, 1):                                   # wings: rounded plates leaning outward
        prof = [(9, -9), (24, -7), (34, 2)] + [(30 + 8 * math.cos(t), 8 + 8 * math.sin(t)) for t in np.linspace(-0.6, 2.4, 9)] + [(9, 4)]
        for sy in (-1, 1):
            add([(sx * x, sy * 2.6, z) for x, z in prof], (0, sy, 0), met)
        for (xa, za), (xb, zb) in zip(prof, prof[1:] + prof[:1]):
            nx, nz = zb - za, -(xb - xa); L = math.hypot(nx, nz) or 1
            add([(sx * xa, -2.6, za), (sx * xb, -2.6, zb), (sx * xb, 2.6, zb), (sx * xa, 2.6, za)], (sx * nx / L, 0, nz / L), met)
    n = 28
    for i in range(n):
        t0, t1 = TAU * i / n, TAU * (i + 1) / n; tm = (t0 + t1) / 2
        c0, s0, c1, s1 = math.cos(t0), math.sin(t0), math.cos(t1), math.sin(t1)
        add([(12 * c0, 12 * s0, -13), (12 * c1, 12 * s1, -13), (9.5 * c1, 9.5 * s1, 4), (9.5 * c0, 9.5 * s0, 4)], (math.cos(tm), math.sin(tm), .14), met)
        add([(5 * c0, 5 * s0, 4), (5 * c1, 5 * s1, 4), (9.5 * c1, 9.5 * s1, 4), (9.5 * c0, 9.5 * s0, 4)], (0, 0, 1), met)
        add([(5 * c0, 5 * s0, -13), (5 * c1, 5 * s1, -13), (12 * c1, 12 * s1, -13), (12 * c0, 12 * s0, -13)], (0, 0, -1), met)
        for z in (3.9, -12.9):
            pass
    for _, q, col in sorted(F, key=lambda f: -f[0]):
        poly(d, q, col, a)
    for z, sg in ((4.05, 1), (-13.05, -1)):              # threaded hole
        n_ = R @ np.array([0, 0, sg]); c = P((0, 0, z))
        if n_ @ (vw.eye() - c) > 0:
            poly(d, [vw.p(P((5 * math.cos(k / 24 * TAU), 5 * math.sin(k / 24 * TAU), z)))[:2] for k in range(24)], (14, 14, 22), a)


_earth = {}


def earth(d, a):
    """Earth's limb, rendered once at reduced size (it is soft anyway), cropped to the picture and enlarged."""
    if S not in _earth:
        l = np.array([-0.35, 0.75, 0.56]); R = 700
        sp = mp.sphere_sprite(mp.EARTH_TEX * 0.42, R, l / np.linalg.norm(l), 2.2, -0.85, True)
        k = 1000 / R; w = sp.width * k                   # layout units
        x0, y0 = 330 - w / 2, 2310 - w / 2               # top left corner of the sprite in the picture
        box = ((0 - x0) / k, 0, (W - x0) / k, (H - y0) / k)
        _earth[S] = (sp.resize((W * S, int((H - y0) * S)), Image.BICUBIC, box=box), int(y0 * S))
    sp, y = _earth[S]
    CUR.paste(sp, (0, y), sp.getchannel("A").point(lambda v: int(v * a)))


def scene_space(img, d, T, texts):
    a = win(T, T_SPACE, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_SPACE
    earth(d, a)
    vw = View(0.0, 0.0, 1500, 1500, cy=990)
    base = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0.0]])  # thread axis points along the flight, to the right
    tilt = View(0.55, 0.22).M
    R = tilt @ base @ at(NSIM[0], NSIM[1], 1.0 * t)
    x = lerp(-190, 190, t / 9.0)
    nut(d, vw, R, (x, 30 - 60 * t / 9, 0), a)
    texts.append((label_sprite("a spinning wing nut, floating free", size=30, fill=GREY), 540, 700, a * win(t, 0.4, 20, 0.5, 0.5)))


def scene_q(img, d, T, texts):
    a = win(T, T_Q, DUR + 9, 0.5, 0.1)
    if a <= 0.004:
        return
    toss(d, T - T_Q, a, 1.75, 0.75, s=17.5, y0=-120, height=300)


SCENES = (scene_hook, scene_steady, scene_flip, scene_why, scene_grow, scene_space, scene_q)


# ---------- frame ----------
def frame(T):
    global CUR
    img = BG.copy()
    d = CUR = Canvas(img)
    texts = []
    starfield(d, T)
    for sc in SCENES:
        sc(img, d, T, texts)
    d.flush()
    glow = img.reduce(4 * S).filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.6))
    out = ImageChops.add(img, glow.resize((W * S, H * S), Image.BILINEAR))
    if not os.environ.get("PS_COVER"):          # the cover (PS_COVER=1) shows the picture without small labels
        for sp, x, y, al in texts:
            put(out, sp, x, y, al)
    for t0, t1, kick, txt in CAPTIONS:
        al = win(T, t0 if t0 > 0 else -1.0, t1 if t1 < DUR else DUR + 5, 0.3, 0.25)   # first caption is there from frame one
        if al <= 0:
            continue
        rise = (1 - ss((T - t0) / 0.3)) * 16 if t0 > 0 else 0
        big = kick == "@question"
        if kick and not big:
            put(out, label_sprite(kick, INT, 38, CYAN, spacing=5), 540, 250 + rise, al)
        put(out, caption_sprite(txt, size=76 if big else 68, maxw=1000 if big else 900), 540, 290 + rise, al, top=True)
    return out

def main():
    mode = sys.argv[1]
    if mode == "preview":
        for t in sys.argv[2:]:
            frame(float(t)).save(f"frame_{float(t):05.1f}.png")
    elif mode == "render":
        t0, t1, outp = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        tmp = outp.replace(".mp4", ".part.mp4")
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W * S}x{H * S}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20",
                               "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(FPS), tmp],
                              stdin=subprocess.PIPE)
        for i in range(int(round(t0 * FPS)), int(round(t1 * FPS))):
            ff.stdin.write(frame(i / FPS).tobytes())
        ff.stdin.close()
        if ff.wait() == 0:
            os.replace(tmp, outp)
        else:
            sys.exit(1)

    elif mode == "renderw":   # time-warped render: knots.json = {"new": [...], "orig": [...]}
        import json
        kn = json.load(open(sys.argv[2])); f0, f1, outp = int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
        tmp = outp.replace(".mp4", ".part.mp4")
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{W * S}x{H * S}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20",
                               "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(FPS), tmp],
                              stdin=subprocess.PIPE)
        for i in range(f0, f1):
            ff.stdin.write(frame(float(np.interp(i / FPS, kn["new"], kn["orig"]))).tobytes())
        ff.stdin.close()
        if ff.wait() == 0:
            os.replace(tmp, outp)
        else:
            sys.exit(1)

if __name__ == "__main__":
    main()

