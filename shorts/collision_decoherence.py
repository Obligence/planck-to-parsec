#!/usr/bin/env python3
"""Why a particle stops acting like a wave: left alone it travels as a wave and can go both ways around an obstacle;
one collision that records where it went (a gas molecule bouncing off) removes the wave behaviour (decoherence).
Vienna 2003: C70 fullerenes in thin gases, interference visibility fell exponentially with pressure, "each collision
leads to a complete loss of coherence" (Hornberger et al., PRL 90, 160401). Touch alone is not enough: what matters is
a trace. Big things are hit constantly, so they never show it. Why one outcome is seen is still debated (Joos; Zeh;
Schlosshauer, Rev. Mod. Phys. 76, 1267, 2004). Standard output 2160x3840, 60 fps; PS_SCALE=1 PS_FPS=30 for drafts.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 45.0            # layout units; output is W*S x H*S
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
    (0.0, 4.0, None, "Alone, a particle | moves like a *ghost*"),
    (4.0, 10.0, "IT GOES AROUND", "*Both* sides | at once"),
    (10.0, 17.0, "THEN ONE COLLISION", "The ghost | *is gone*"),
    (17.0, 24.0, "VIENNA, 2003", "More gas, | stripes *fade*"),
    (24.0, 31.0, "THE RULE", "Not the touch: | the *trace*"),
    (31.0, 37.0, "THAT'S WHY", "Big things | *never* look ghostly"),
    (37.0, 45.0, "STILL OPEN", "Why *this* | spot?"),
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


def ell(d, x, y, rx, ry, fill=None, outline=None, width=1.0):
    d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=fill, outline=outline, width=max(1.0, width * S))


def poly(d, pts, fill):
    if fill[3] > 0:
        d.d.polygon([float(v * S) for p in pts for v in p], aggdraw.Brush(tuple(fill[:3]), fill[3]))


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
def _haze(rng, cells, blur):
    n = Image.fromarray((rng.random((H // cells, W // cells)) * 255).astype(np.uint8), "L")
    n = n.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(blur))
    v = np.asarray(n, dtype=np.float32) / 255.0
    return np.clip((v - 0.42) / 0.4, 0, 1)[:, :, None]


def make_bg():
    rng = np.random.default_rng(7)
    y = np.linspace(0, 1, H)[:, None, None]
    col = np.array([9, 13, 32]) * (1 - y) + np.array([2, 3, 10]) * y
    col = np.repeat(col, W, axis=1).astype(np.float32)
    col += _haze(rng, 240, 110) * np.array([11, 6, 21]) + _haze(rng, 200, 100) * np.array([2, 10, 16])   # faint nebula haze
    xx = (np.arange(W)[None, :, None] - W / 2) / (W / 2); yy = (np.arange(H)[:, None, None] - H / 2) / (H / 2)
    col *= np.clip(1.08 - 0.22 * (xx ** 2 + yy ** 2), 0, 1)                                              # vignette
    img = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB").resize((W * S, H * S), Image.BICUBIC)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(900):
        x, yy_ = int(rng.integers(0, W * S)), int(rng.integers(0, H * S))
        b = int(rng.integers(60, 230)); r = float(rng.choice([0.5, 0.5, 0.5, 1, 1, 1.5])) * S
        c = [(b, b, b), (int(b * .8), int(b * .9), b), (b, int(b * .9), int(b * .75))][int(rng.integers(0, 3))]
        if r >= 1.5 * S and b > 170:                       # the few bright ones get a soft halo
            for k in range(4):
                rr = r * (5 - k); d.ellipse([x - rr, yy_ - rr, x + rr, yy_ + rr], fill=c + (14,))
        d.ellipse([x - r, yy_ - r, x + r, yy_ + r], fill=c + (255,))
    return img


BG = make_bg()

# ---------- facts used on screen: see the docstring. The waves are computed wave packets (Gaussian envelope times a
# travelling carrier; where two branches meet, their sum makes the stripes); sizes and speeds are illustrative. In the
# collision scene we draw one of the two possible outcomes. ----------
CX = 470
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 10.0, 17.0, 24.0, 31.0, 37.0
FX0, FX1, FY0, FY1, STEP = 60, 880, 660, 1420, 4
_gx = np.arange(FX0, FX1, STEP) + STEP / 2; _gy = np.arange(FY0, FY1, STEP) + STEP / 2
GX, GY = np.meshgrid(_gx, _gy)
OBY = 1070                          # obstacle centre y
KW = 2 * math.pi / 30.0
GAS = (150, 160, 185)


def lerp3(c0, c1, t):
    t = clamp(t)
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


def lbl(texts, s, y, a, col=WHITE, size=28, path=None, x=CX):
    if CAPTIONS:
        texts.append((label_sprite(s, path or INT, size, col), x, y, a))


def packets(d, comps, T, a, col=CYAN, box=(FX0, FY0, FX1, FY1)):
    """Draw a sum of wave packets. comps: (x, y, sx, sy, dirx, diry, weight). Crests bright, envelope faint."""
    if a <= 0.004 or not comps:
        return
    x0, y0, x1, y1 = box
    m = (GX >= x0) & (GX < x1)
    ys = (_gy >= y0) & (_gy < y1); xs = (_gx >= x0) & (_gx < x1)
    gx, gy = GX[np.ix_(ys, xs)], GY[np.ix_(ys, xs)]
    psi = np.zeros(gx.shape, complex)
    for x, y, sx, sy, dx, dy, w in comps:
        if w <= 0.002:
            continue
        nrm = math.hypot(dx, dy) or 1.0
        psi += w * np.exp(-((gx - x) ** 2 / (2 * sx * sx) + (gy - y) ** 2 / (2 * sy * sy))) \
            * np.exp(1j * (KW * (dx * gx + dy * gy) / nrm - 7.0 * T))
    re = np.clip(psi.real, 0, 1.2) / 1.2; mag = np.clip(np.abs(psi), 0, 1.2) / 1.2
    al = np.clip(0.9 * re ** 1.2 + 0.28 * mag, 0, 1) * a
    arr = np.zeros(al.shape + (4,), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = col
    arr[..., 3] = (al * 255).astype(np.uint8)
    xi, yi = int(_gx[xs][0] - STEP / 2), int(_gy[ys][0] - STEP / 2)
    im = Image.fromarray(arr, "RGBA").resize((arr.shape[1] * STEP * S, arr.shape[0] * STEP * S), Image.BICUBIC)
    d.paste(im, (xi * S, yi * S), im)


def blob(d, x, y, r, a, col=GOLD):
    for g in range(5):
        circ(d, x, y, r * (1.3 + 0.6 * g), fill=rgba(col, a * 0.13 * (1 - g / 5)))
    circ(d, x, y, r, fill=rgba(lerp3(col, WHITE, 0.5), a))


def gasmol(d, x, y, a, r=15):
    circ(d, x, y, r + 6, fill=rgba(GAS, 0.15 * a))
    circ(d, x, y, r, fill=rgba(GAS, a), outline=rgba(WHITE, 0.7 * a), width=2)


def obstacle(d, a, y=OBY):
    rect(d, CX - 34, y - 34, CX + 34, y + 34, fill=rgba((60, 66, 96), a), outline=rgba(GREY, 0.9 * a), width=3)


def path(s, side, y_top=720, y_bot=1390):
    """Position along the trip around the obstacle: s in 0..1, side = -1 (left) or +1 (right). The branches bulge
    apart around the obstacle, then cross again near the top, where they overlap and make stripes."""
    y = lerp(y_bot, y_top, s)
    span = (y_bot - 170) - (y_top + 170)
    u = ((y_bot - 170) - y) / span                     # 0 at the split, 1 where the branches meet again
    if 0 < u < 1.25:
        x = CX + side * 165 * math.sin(math.pi * u)
        dx = side * 165 * math.pi * math.cos(math.pi * u) / span * (y_bot - y_top)
    else:
        x, dx = CX, 0.0
    return x, y, dx, -(y_bot - y_top)


def two_way(s, wl=1.0, wr=1.0, size=1.0):
    out = []
    for side, w in ((-1, wl), (1, wr)):
        x, y, dx, dy = path(s, side)
        out.append((x, y, 46 * size, 58 * size, dx, dy, 0.62 * w))
    return out


def scene_hook(img, d, T, texts):
    """0-4: a lone particle glides upward as a soft wave: it is already moving in the first frame."""
    a = win(T, -1.0, T2 + 0.2, 0.2, 0.4)
    if a <= 0.004:
        return
    y = 1330 - 120 * T
    packets(d, [(CX, y, 52 + 4 * T, 62 + 4 * T, 0, -1, 1.0)], T, a)
    lbl(texts, "a lone particle: a wave of possibilities", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


def scene_around(img, d, T, texts):
    """4-10: the wave meets an obstacle, flows around both sides, and meets itself again: stripes where it overlaps."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    s = clamp(t / 5.6)
    obstacle(d, a)
    packets(d, two_way(s), T, a)
    lbl(texts, "obstacle", OBY, 0.8 * a * (1 - ss((s - 0.15) / 0.1)), GREY, 24, x=CX + 110)
    lbl(texts, "it meets itself again: stripes", 690, a * ss((s - 0.8) / 0.12), GOLD, 30, POP)
    lbl(texts, "one particle, going both ways at once", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


TC = 2.6     # collision moment within scene 3


def scene_hit(img, d, T, texts):
    """10-17: the same trip, but a gas molecule bounces off the right-hand branch: the ghost is gone."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    s = clamp(t / 6.4)
    obstacle(d, a)
    k = ss((t - TC) / 0.35)                 # 0 before the hit, 1 after
    xr, yr, _, _ = path(s, 1)
    if k < 1:
        packets(d, two_way(s, 1 - k, 1 - k), T, a)
    if k > 0:
        blob(d, xr, yr, 16, a * k)
    xh, yh, _, _ = path(TC / 6.4, 1)
    if t < TC:
        u = t / TC
        gasmol(d, lerp(900, xh + 40, u), lerp(yh - 40, yh, u), a)
    else:
        u = t - TC
        gx, gy = xh + 40 + 150 * u, yh + 110 * u
        gasmol(d, gx, gy, a)
        if gx < 930:
            lbl(texts, "“it went right”", gy - 40, a * ss(u / 0.4), GOLD, 28, POP, x=min(gx, 800))
        for g in range(4):
            circ(d, xh + 20, yh, 20 + 60 * clamp(u / 0.8) + 10 * g, outline=rgba(WHITE, a * 0.6 * (1 - clamp(u / 0.8)) * (1 - g / 4)), width=2)
    lbl(texts, "the molecule carries off a clue to where it was", 1440, a * ss((t - TC) / 0.4))
    lbl(texts, "a gas molecule drifts in", 1440, a * (1 - ss((t - TC + 0.4) / 0.4)))
    lbl(texts, "illustration · we draw one of the two outcomes", 1484, a, GREY, 26)


_r = np.random.default_rng(4)
GASPTS = _r.uniform([90, 760], [850, 1240], (60, 2)); GASV = _r.normal(0, 1, (60, 2)) * 18


def scene_vienna(img, d, T, texts):
    """17-24: Vienna 2003: C70 molecules through thin gas; the stripes on the screen fade as the gas gets denser."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    p = clamp((t - 1.0) / 4.6)                    # gas pressure, 0..1
    V = math.exp(-2.6 * p)                        # visibility falls exponentially with pressure
    for j, ((gx, gy), (vx, vy)) in enumerate(zip(GASPTS, GASV)):
        if j / len(GASPTS) < p:
            x = 90 + (gx - 90 + vx * T) % 760; y = 760 + (gy - 760 + vy * T) % 480
            circ(d, x, y, 7, fill=rgba(GAS, 0.7 * a))
    sx0, sx1, sy0, sy1 = 150, 790, 690, 740
    for x in range(sx0, sx1, 4):
        u = x + 2 - CX
        I = math.exp(-(u / 230.0) ** 2) * (0.5 * (1 + V * math.cos(2 * math.pi * u / 52.0)))
        rect(d, x, sy0, x + 4, sy1, fill=rgba(CYAN, a * min(1.0, 1.25 * I)))
    rect(d, sx0, sy0, sx1, sy1, outline=rgba(GREY, 0.5 * a), width=2)
    for k in range(6):
        ph = (0.35 * T + k / 6) % 1.0
        dot_y = 1380 - ph * 620
        circ(d, CX + (k - 2.5) * 18 * ph, dot_y, 7, fill=rgba(WHITE, a * min(1.0, 8 * (1 - ph), 8 * ph)))
    rect(d, 820, 800, 860, 1240, outline=rgba(GREY, 0.6 * a), width=2)
    rect(d, 824, 1236 - 432 * p, 856, 1236, fill=rgba(GAS, 0.9 * a))
    lbl(texts, "gas", 1272, 0.9 * a, GREY, 24, x=840)
    lbl(texts, "stripes", 664, a, CYAN, 26, POP, x=230)
    lbl(texts, "C70 molecules through a thin gas: more gas, fewer stripes", 1440, a)
    lbl(texts, "Hornberger et al., PRL 2003 · one collision was enough · illustration", 1484, a, GREY, 24)


def scene_rule(img, d, T, texts):
    """24-31: touch alone is not enough: brushing the obstacle leaves no record (still a wave); a hit that records
    the side does."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    s = 0.12 + 0.55 * clamp(t / 6.5)
    for row, (yt, yb, hit) in enumerate(((680, 1010, False), (1060, 1390, True))):
        ra = a * ss((t - 0.3 - 1.4 * row) / 0.5)
        if ra <= 0.004:
            continue
        sc = 0.5
        def pth(side):
            x, y, dx, dy = path(s, side)
            return CX + (x - CX) * 0.75, yb - (1390 - y) * sc, dx, dy
        rect(d, CX - 18, (yt + yb) / 2 - 18 + 20, CX + 18, (yt + yb) / 2 + 18 + 20, fill=rgba((60, 66, 96), ra), outline=rgba(GREY, 0.9 * ra), width=2)
        if not hit:
            comps = []
            for side in (-1, 1):
                x, y, dx, dy = pth(side)
                comps.append((x, y, 34, 40, dx, dy, 0.75))
            packets(d, comps, T, ra, box=(FX0, yt, FX1, yb))
            lbl(texts, "brushes past: no record", yt + 30, ra, CYAN, 28, POP, x=CX)
            lbl(texts, "still a wave", yt + 68, ra, WHITE, 26, x=CX)
        else:
            x, y, _, _ = pth(1)
            blob(d, x, y, 14, ra)
            gasmol(d, x + 60, y + 30, ra, 11)
            lbl(texts, "a hit that records the side", yt + 30, ra, GOLD, 28, POP, x=CX)
            lbl(texts, "acts like a particle", yt + 68, ra, WHITE, 26, x=CX)
    lbl(texts, "what matters is a trace of where it went", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


_r2 = np.random.default_rng(9)
HITANG = _r2.uniform(0, 2 * math.pi, 40); HITPH = _r2.random(40); HITPH2 = _r2.random(40)


def scene_big(img, d, T, texts):
    """31-37: a dust grain is struck by air and light all the time, so it never shows wave behaviour."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    gx, gy = CX, 1050
    for k in range(40):
        ph = (1.4 * T + HITPH[k]) % 1.0
        ang = HITANG[k]
        light = k % 3 == 0
        r = lerp(330, 92, ph) if ph < 0.6 else lerp(92, 330, (ph - 0.6) / 0.4)
        x, y = gx + r * math.cos(ang + (0.25 if ph >= 0.6 else 0)), gy + r * math.sin(ang + (0.25 if ph >= 0.6 else 0))
        if light:
            line(d, [(x, y), (x - 18 * math.cos(ang), y - 18 * math.sin(ang))], rgba(GOLD, a * 0.8), 3)
        else:
            circ(d, x, y, 6, fill=rgba(GAS, 0.8 * a))
    r_ = np.random.default_rng(2)
    for j in range(26):
        ang, rr = r_.uniform(0, 6.28), 80 + r_.normal(0, 4)
        circ(d, gx + 0.5 * rr * math.cos(ang), gy + 0.5 * rr * math.sin(ang), 22, fill=rgba((150, 130, 110), a))
    circ(d, gx, gy, 72, fill=rgba((165, 145, 120), a), outline=rgba(WHITE, 0.4 * a), width=2)
    lbl(texts, "a speck of dust", 1270, a, WHITE, 32, POP)
    lbl(texts, "air molecules and light strike it constantly", 1440, a)
    lbl(texts, "illustration · dust and molecules not to scale", 1484, a, GREY, 26)


SPOTS = (CX - 160, CX, CX + 160)


def scene_open(img, d, T, texts):
    """37-45: decoherence explains why the wave behaviour vanishes, not which spot is seen. Closing question."""
    a = ss((T - T7 + 0.1) / 0.4)
    if a <= 0.004:
        return
    t = T - T7
    k = ss((t - 2.2) / 0.5)
    comps = [(x, 1000, 52, 60, 0, -1, 0.5 * (1 - k)) for x in SPOTS]
    packets(d, comps, T, a)
    if k > 0:
        blob(d, SPOTS[2], 1000, 18, a * k)
        for x in SPOTS[:2]:
            lbl(texts, "?", 1000, a * k * 0.8, GREY, 60, POP, x=x)
    a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
    lbl(texts, "why here, and not there?", 1180, a7 * k, GOLD, 34, POP)
    lbl(texts, "collisions explain the lost wave, not the single spot", 1440, a7)
    lbl(texts, "still debated by physicists · illustration", 1484, a7, GREY, 26)
    lbl(texts, "Does the wave really collapse?", 1462, ss((T - (DUR - 2.3)) / 0.4), GOLD, 44, POP)


SCENES = (scene_hook, scene_around, scene_hit, scene_vienna, scene_rule, scene_big, scene_open)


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
    for sp, x, y, al in texts:
        put(out, sp, x, y, al)
    for t0, t1, kick, txt in CAPTIONS:
        al = win(T, t0 if t0 > 0 else -1.0, t1 if t1 < DUR else DUR + 1, 0.3, 0.25)   # the first caption is there from the first frame
        if al <= 0:
            continue
        rise = (1 - ss((T - t0) / 0.3)) * 16 if t0 > 0 else 0
        if kick:
            put(out, label_sprite(kick, INT, 38, CYAN, spacing=5), 540, 250 + rise, al)
        put(out, caption_sprite(txt), 540, 290 + rise, al, top=True)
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
