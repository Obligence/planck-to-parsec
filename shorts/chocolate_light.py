#!/usr/bin/env python3
"""Measure the speed of light with chocolate. Planck to Parsec #40. Computed illustration.
Oven: an ideal metal box 31.1 x 33 cm with one standing-wave pattern at 2.45 GHz (5 half waves across, 1 deep), a true
solution of the wave equation: kx = sqrt(k^2 - (pi/33 cm)^2), so the strong places are pi/kx = 6.23 cm apart.
Estimate: 0.062 m x 2 x 2.45e9 /s = 3.04e8 m/s (true 299,792,458; 1.3% high, because of the walls).
Real ovens have messier 3D patterns: measure the two closest spots (letter in Chem 13 News, U. Waterloo, April 2018).
Method: Royal Society of Chemistry Education, "Measuring the speed of light with chocolate"; U. Arizona Optics.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw
from soft3d import View, poly as _poly, warp as _warp, rigid, at, LIGHT

W, H, DUR = 1080, 1920, 46.0            # layout units; output is W*S x H*S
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
    (0.0, 4.5, "WITH A CHOCOLATE BAR", "Measure the | *speed of light*"),
    (4.5, 10.0, "STEP 1", "Take out the | *turntable*"),
    (10.0, 16.5, "INSIDE THE OVEN", "Waves that | *stand still*"),
    (16.5, 22.5, "STEP 2: HEAT ABOUT 20 SECONDS", "Strongest wave, | *first to melt*"),
    (22.5, 29.0, "STEP 3: MEASURE", "Closest spots: | *half a wave*"),
    (29.0, 36.5, "STEP 4: MULTIPLY", "Double it, times | the *frequency*"),
    (36.5, 42.5, "IN YOUR KITCHEN", "The *speed limit* | of the universe"),
    (42.5, 46.0, "@question", "*What number* | *did you get?*"),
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



T_TURN, T_WAVE, T_HEAT, T_MEAS, T_CALC, T_PAY, T_Q = 4.5, 10.0, 16.5, 22.5, 29.0, 36.5, 42.5
TAU = 2 * math.pi
C0, F0 = 299792458.0, 2.45e9
OD, OH = 33.0, 20.0                                     # oven depth and height, cm
KX = math.sqrt((TAU * F0 / C0 / 100) ** 2 - (math.pi / OD) ** 2)
SPOT = math.pi / KX                                     # 6.23 cm
OW = 5 * SPOT                                           # oven width, cm
U = 21.0                                                # scene units per cm
BW, BD, BH = 27.9, 9.3, 1.1                             # chocolate bar, cm (9 x 3 squares)
SPOTS = [(n + 0.5) * SPOT - OW / 2 for n in range(5)]


def V(x, y, z):
    return np.array([x, y, z], float) * U


def poly(d, pts, col, a):
    _poly(d, S, pts, col, a)


def quad(d, vw, P, col, a):
    poly(d, [vw.p(p)[:2] for p in P], col, a)


def path(d, vw, P, col, a, w=4, glow=True):
    q = [vw.p(p)[:2] for p in P]
    if glow:
        line(d, q, rgba(col, 0.2 * a), w * 3)
    line(d, q, rgba(col, a), w)


# ---------- chocolate: a height field with bevelled squares that melts into smooth puddles ----------
PPC = 46
_nx, _ny = int(BW * PPC), int(BD * PPC)
_X, _Y = np.meshgrid((np.arange(_nx) + .5) / PPC - BW / 2, (np.arange(_ny) + .5) / PPC - BD / 2)
_u, _v = (_X + BW / 2) / 3.1 % 1, (_Y + BD / 2) / 3.1 % 1
_e = np.minimum(np.minimum(_u, 1 - _u), np.minimum(_v, 1 - _v))
HT0 = np.clip(_e / 0.13, 0, 1) ** 0.9
_in = np.minimum(np.minimum(_u, 1 - _u), np.minimum(_v, 1 - _v)) - 0.24
HT0 = HT0 - 0.16 * np.clip(1 - np.abs(_in) / 0.03, 0, 1)     # a thin engraved line in each square
POWER = np.sin(KX * (_X + OW / 2)) ** 2 * np.cos(math.pi * _Y / OD) ** 2 * np.sqrt(np.clip(1 - (_Y / (BD / 2 + 0.35)) ** 2, 0, 1))
_rng = np.random.default_rng(3)
from scipy import ndimage
_nz = ndimage.gaussian_filter(_rng.normal(size=(_ny, _nx)), 26); _nz /= _nz.std()


def choc_tex(heat):
    """heat 0..1: how far the melting has gone."""
    th = 1.02 - 0.50 * heat
    m = np.clip((POWER + 0.018 * _nz - th) / 0.10, 0, 1); m = m * m * (3 - 2 * m)
    h = HT0 * (1 - m) + (0.42 + 0.05 * _nz) * m
    gy, gx = np.gradient(h * 9.0)
    n = np.stack([-gx, -gy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    l = np.array([-0.45, -0.5, 0.74])
    dif = np.clip(n @ l, 0, 1)
    hv = l + np.array([0.1, 0.35, 0.93]); hv /= np.linalg.norm(hv)
    sp = np.clip(n @ hv, 0, 1)
    col = np.array([84, 45, 25]) * (1 - m[..., None]) + np.array([52, 22, 9]) * m[..., None]
    rgb = col * (0.30 + 0.95 * dif)[..., None] + (34 * sp ** 26 * (1 - m) + 170 * sp ** 70 * m)[..., None] * np.array([1, .93, .85])
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def bar(d, vw, a, heat, y0=0.0):
    x, z = BW / 2, BD / 2
    quad(d, vw, [V(-x - .5, y0 + .01, -z - .3), V(x + .7, y0 + .01, -z - .3), V(x + .7, y0 + .01, z + .8), V(-x - .5, y0 + .01, z + .8)], (6, 6, 10), 0.45 * a)
    quad(d, vw, [V(-x, y0, z), V(x, y0, z), V(x, y0 + BH, z), V(-x, y0 + BH, z)], (50, 26, 14), a)
    s = 1 if vw.eye()[0] > 0 else -1
    quad(d, vw, [V(s * x, y0, z), V(s * x, y0, -z), V(s * x, y0 + BH, -z), V(s * x, y0 + BH, z)], (40, 20, 10), a)
    t = y0 + BH
    _warp(d, S, choc_tex(heat), [vw.p(p)[:2] for p in (V(-x, t, -z), V(x, t, -z), V(x, t, z), V(-x, t, z))], a)


def oven(d, vw, a):
    x, z, h = OW / 2, OD / 2, OH
    quad(d, vw, [V(-x, 0, -z), V(x, 0, -z), V(x, h, -z), V(-x, h, -z)], (27, 31, 43), a)
    quad(d, vw, [V(-x, 0, -z), V(-x, 0, z), V(-x, h, z), V(-x, h, -z)], (20, 23, 33), a)
    quad(d, vw, [V(x, 0, -z), V(x, 0, z), V(x, h, z), V(x, h, -z)], (23, 26, 37), a)
    quad(d, vw, [V(-x, 0, -z), V(x, 0, -z), V(x, 0, z), V(-x, 0, z)], (34, 38, 51), a)
    for A, B in (((-x, 0, -z), (x, 0, -z)), ((-x, 0, -z), (-x, h, -z)), ((x, 0, -z), (x, h, -z)), ((-x, h, -z), (x, h, -z)),
                 ((-x, 0, -z), (-x, 0, z)), ((x, 0, -z), (x, 0, z)), ((-x, h, -z), (-x, h, z)), ((x, h, -z), (x, h, z)),
                 ((-x, 0, z), (x, 0, z)), ((-x, 0, z), (-x, h, z)), ((x, 0, z), (x, h, z))):
        line(d, [vw.p(V(*A))[:2], vw.p(V(*B))[:2]], rgba((150, 162, 190), 0.6 * a), 3)


def plate(d, vw, a, dx=0.0, r=14.2, y=0.25):
    for rr, c in ((r, (120, 150, 175)), (r - .7, (84, 108, 132)), (r * .55, (94, 120, 145))):
        quad(d, vw, [V(dx + rr * math.cos(k / 60 * TAU), y, rr * math.sin(k / 60 * TAU)) for k in range(60)], c, 0.55 * a)


def wave(d, vw, T, a, y=7.0, amp=3.0, env=True, speed=1.1):
    xs = np.linspace(-OW / 2, OW / 2, 121)
    s = np.sin(KX * (xs + OW / 2))
    if env:
        for k in (1, -1):
            path(d, vw, [V(x, y + k * amp * v, 0) for x, v in zip(xs, np.abs(s))], CYAN, 0.28 * a, 2.5, False)
    c = math.cos(TAU * speed * T)
    pts = [V(x, y + amp * v * c, 0) for x, v in zip(xs, s)]
    P = [vw.p(p)[:2] for p in pts]; Q = [vw.p(V(x, y, 0))[:2] for x in xs]
    for i in range(0, 120, 2):
        poly(d, [P[i], P[i + 2], Q[i + 2], Q[i]], (70, 170, 230), 0.20 * a)
    path(d, vw, pts, CYAN, a, 6)


def drops(d, vw, a, y=7.0, only=range(5)):
    for i in only:
        for k in range(7):
            p, q = vw.p(V(SPOTS[i], lerp(y - 3.2, BH + .2, k / 7), 0)), vw.p(V(SPOTS[i], lerp(y - 3.2, BH + .2, (k + .5) / 7), 0))
            line(d, [p[:2], q[:2]], rgba(GOLD, 0.8 * a), 4)


def heat_at(T):
    if T < T_TURN:
        return 0.35 + 0.65 * ss(T / 3.5)
    if T < T_HEAT:
        return 0.0
    return ss((T - T_HEAT - 0.6) / 4.4)


def scene_hook(img, d, T, texts):
    a = win(T, -1.0, T_TURN + 0.1, 0.2, 0.45)
    if a <= 0.004:
        return
    vw = View(-0.16 + 0.05 * T, 0.62, 2090, 1500, cy=1130)
    bar(d, vw, a, heat_at(T))
    drops(d, vw, a); wave(d, vw, T, a)


def scene_turn(img, d, T, texts):
    a = win(T, T_TURN, T_WAVE + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_TURN
    vw = View(0.18 - 0.03 * t, 0.44, 1370, 1500, cy=1120, target=V(0, 6, 0))
    oven(d, vw, a)
    out = ss((t - 1.6) / 1.2)
    b = a * (1 - out)
    plate(d, vw, b, y=0.25 + 0 * out, dx=0)
    if b > 0.01:
        for k in range(2):
            an = 1.8 * t + k * math.pi
            P = [vw.p(V(12.4 * math.cos(an + .02 * i), .3, 12.4 * math.sin(an + .02 * i)))[:2] for i in range(40)]
            line(d, P, rgba(WHITE, 0.8 * b), 6)
            (x0, y0), (x1, y1) = P[-3], P[-1]; an2 = math.atan2(y1 - y0, x1 - x0)
            for s in (-1, 1):
                line(d, [(x1, y1), (x1 - 24 * math.cos(an2 + s * .6), y1 - 24 * math.sin(an2 + s * .6))], rgba(WHITE, 0.8 * b), 6)
        x = ss((t - 1.0) / 0.3) * b
        line(d, [(400, 1120), (680, 1330)], rgba(RED, x), 16); line(d, [(680, 1120), (400, 1330)], rgba(RED, x), 16)
    k = ss((t - 2.9) / 0.9)
    bar(d, vw, a * k, 0.0, y0=6 * (1 - k))
    texts.append((label_sprite("so the chocolate stays still", POP, 34, WHITE), 540, 1470, a * ss((t - 3.4) / 0.4)))


def scene_wave(img, d, T, texts):
    a = win(T, T_WAVE, T_MEAS + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    z = ss((T - T_HEAT + 0.3) / 1.4)
    vw = View(0.03 + 0.02 * math.sin(0.5 * T), lerp(0.30, 0.52, z), lerp(1370, 1700, z), 1500, cy=1120, target=V(0, lerp(6, 3, z), 0))
    oven(d, vw, a * (1 - 0.65 * z))
    bar(d, vw, a, heat_at(T))
    t = T - T_WAVE
    u = ss((t - 0.8) / 2.6)
    if u < 1:                                            # two waves running in opposite directions become one standing wave
        xs = np.linspace(-OW / 2, OW / 2, 121)
        for s, c in ((1, (255, 150, 90)), (-1, VIOL)):
            path(d, vw, [V(x, 7 + 1.5 * math.sin(KX * (x + OW / 2) - s * TAU * 1.1 * T), 0) for x in xs], c, 0.9 * a * (1 - u), 4)
    if u > 0:
        wave(d, vw, T, a * u)
    b = a * win(T, T_WAVE + 0.4, T_WAVE + 2.6, 0.3, 0.4)
    texts.append((label_sprite("waves bounce between the walls", POP, 34, WHITE), 540, 1470, b))
    b = a * win(T, T_WAVE + 3.2, T_HEAT + 0.2, 0.4, 0.4)
    texts.append((label_sprite("simplified oven, one clean pattern", size=28, fill=GREY), 540, 1470, b))
    b = a * ss((T - T_HEAT - 0.5) / 0.5)
    drops(d, vw, b)
    texts.append((label_sprite("stop as soon as spots go soft · never run it empty", size=28, fill=GREY), 540, 1480, b))


VIOL = (190, 140, 255)


def ruler(d, vw, texts, a):
    z0, z1, y = BD / 2 + 1.0, BD / 2 + 3.6, 0.2
    x0 = SPOTS[1]
    quad(d, vw, [V(x0 - 1, y, z0), V(x0 + 14.5, y, z0), V(x0 + 14.5, y, z1), V(x0 - 1, y, z1)], (228, 214, 170), a)
    for k in range(0, 141):
        L = 1.1 if k % 10 == 0 else 0.8 if k % 5 == 0 else 0.45
        line(d, [vw.p(V(x0 + k / 10, y, z0))[:2], vw.p(V(x0 + k / 10, y, z0 + L))[:2]], rgba((50, 40, 30), a), 2.4 if k % 10 == 0 else 1.2)
        if k % 10 == 0 and k <= 140:
            x, yy, _ = vw.p(V(x0 + k / 10, y, z0 + 1.75))
            texts.append((label_sprite(str(k // 10), POP, 26, (50, 40, 30), stroke=0), x, yy, a))


def scene_measure(img, d, T, texts):
    a = win(T, T_MEAS, T_CALC + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_MEAS
    vw = View(0.0, 1.05, lerp(1900, 2350, ss(t / 5)), 1500, cy=1060, target=V(2.0, 0, 1.0))
    bar(d, vw, a, 1.0)
    ruler(d, vw, texts, a * ss((t - 0.5) / 0.5))
    b = a * ss((t - 1.3) / 0.5)
    q = []
    for i in (1, 2):
        x, y, _ = vw.p(V(SPOTS[i], BH, 0)); q.append((x, y))
        circ(d, x, y, 13, fill=rgba(GOLD, b), outline=rgba(WHITE, b), width=3)
        line(d, [(x, y + 16), vw.p(V(SPOTS[i], .2, BD / 2 + 1.0))[:2]], rgba(GOLD, 0.8 * b), 3)
    (xa, y), (xb, _) = q
    c = a * ss((t - 1.9) / 0.4)
    line(d, [(xa, y - 170), (xb, y - 170)], rgba(WHITE, c), 5)
    for x in (xa, xb):
        line(d, [(x, y - 186), (x, y - 154)], rgba(WHITE, c), 5)
        line(d, [(x, y - 150), (x, y - 18)], rgba(WHITE, 0.35 * c), 2)
    texts.append((label_sprite("6.2 cm", POP, 62, WHITE), (xa + xb) / 2, y - 232, c))
    texts.append((label_sprite("every oven is different: use the two closest spots", size=28, fill=GREY), 540, 1480, a * ss((t - 2.6) / 0.5)))


def scene_calc(img, d, T, texts):
    a = win(T, T_CALC, T_Q + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_CALC
    rows = [(0.2, "6.2 cm × 2 = 0.124 m", 56, WHITE, "one full wave", 800),
            (2.4, "× 2,450,000,000", 56, WHITE, "waves per second (2,450 MHz on the label)", 960),
            (5.0, "304,000,000 m/s", 78, GOLD, "what this example gives", 1145)]
    for t0, s, z, c, sub, y in rows:
        b = a * ss((t - t0) / 0.45)
        texts.append((label_sprite(s, POP, z, c), 540, y + 14 * (1 - ss((t - t0) / 0.45)), b))
        texts.append((label_sprite(sub, size=30, fill=GREY), 540, y + z * 0.5 + 34, b))
    b = a * ss((t - 4.7) / 0.4)
    line(d, [(200, 1072), (880, 1072)], rgba(GREY, 0.8 * b), 3)
    b = a * ss((T - T_PAY - 0.6) / 0.5)
    texts.append((label_sprite("299,792,458 m/s", POP, 60, CYAN), 540, 1320, b))
    texts.append((label_sprite("the true speed of light", size=30, fill=GREY), 540, 1384, b))
    texts.append((label_sprite("about 1% off", POP, 36, WHITE), 540, 1465, a * ss((T - T_PAY - 2.0) / 0.5)))
    ys = 700
    xs = np.linspace(110, 970, 140)
    line(d, [(x, ys + 34 * math.sin((x - 110) / 860 * 4 * TAU - 5 * T)) for x in xs], rgba(CYAN, 0.75 * a), 5)


def scene_q(img, d, T, texts):
    a = win(T, T_Q, DUR + 9, 0.5, 0.1)
    if a <= 0.004:
        return
    vw = View(0.10 - 0.04 * (T - T_Q), 0.62, 2090, 1500, cy=1130)
    bar(d, vw, a, 1.0); wave(d, vw, T, a * 0.8)


SCENES = (scene_hook, scene_turn, scene_wave, scene_measure, scene_calc, scene_q)


# ---------- frame ----------
def frame(T):
    global CUR
    img = BG.copy()
    d = CUR = Canvas(img)
    texts = []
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

