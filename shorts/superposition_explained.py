#!/usr/bin/env python3
"""What is a superposition? One particle taking two paths at once: the wave whose two halves overlap into stripes.
It ends when anything records the path (a gas molecule, light, a detector), whatever that thing is; the particle was
matter all along and only stops acting like a wave (decoherence: Hornberger et al., PRL 90, 160401, 2003; Schlosshauer,
Rev. Mod. Phys. 76, 1267, 2004). Big things are quantum too, but air and light record them constantly. Record:
University of Vienna, sodium clusters of thousands of atoms, over 170,000 atomic mass units, delocalised over more than
10 times their own size (Nature, 2026; Physics World 5 Feb 2026; Scientific American). Output 2160x3840, 60 fps.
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
    (0.0, 4.0, None, "One particle, | *two paths* at once"),
    (4.0, 10.0, "THAT'S THE WAVE", "Two possibilities | *overlap*"),
    (10.0, 17.0, "IT ENDS WHEN", "Something *records* | the path"),
    (17.0, 23.0, "WHAT HITS IT", "*Doesn't* matter"),
    (23.0, 29.0, "STILL MATTER", "It just stops | *acting like a wave*"),
    (29.0, 36.0, "BIG THINGS", "Recorded | *every instant*"),
    (36.0, 45.0, "VIENNA, 2026", "Thousands of atoms, | *two paths*"),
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


def labels_ab(texts, s, a):
    xl, yl, _, _ = path(s, -1); xr, yr, _, _ = path(s, 1)
    if xr - xl > 160:
        lbl(texts, "path A", yl + 80, a, CYAN, 26, POP, x=xl)
        lbl(texts, "path B", yr + 80, a, CYAN, 26, POP, x=xr)


def scene_hook(img, d, T, texts):
    """0-4: already split: one particle on two paths around the obstacle."""
    a = win(T, -1.0, T2 + 0.2, 0.2, 0.4)
    if a <= 0.004:
        return
    s = 0.34 + 0.04 * T
    obstacle(d, a)
    packets(d, two_way(s), T, a)
    labels_ab(texts, s, a)
    lbl(texts, "one particle · a superposition of two paths", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


def scene_overlap(img, d, T, texts):
    """4-10: the two halves meet again and overlap into stripes."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    s = 0.5 + 0.5 * clamp(t / 4.6)
    obstacle(d, a)
    packets(d, two_way(s), T, a)
    labels_ab(texts, s, a * (1 - ss((s - 0.7) / 0.1)))
    lbl(texts, "the two possibilities overlap: stripes", 690, a * ss((s - 0.85) / 0.1), GOLD, 30, POP)
    lbl(texts, "each half of the wave is one possibility", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


def hit_sequence(d, texts, T, t, a, kind, tc=2.2, dur=5.2, label=True):
    """The particle on two paths; at tc something records the right-hand path."""
    s = 0.12 + 0.6 * clamp(t / dur)
    obstacle(d, a)
    k = ss((t - tc) / 0.35)
    xr, yr, _, _ = path(s, 1)
    if k < 1:
        packets(d, two_way(s, 1 - k, 1 - k), T, a)
    if k > 0:
        blob(d, xr, yr, 15, a * k)
    xh, yh, _, _ = path(0.12 + 0.6 * clamp(tc / dur), 1)
    if kind == "gas":
        if t < tc:
            u = t / tc; gasmol(d, lerp(900, xh + 40, u), lerp(yh - 40, yh, u), a)
        else:
            u = t - tc; gasmol(d, xh + 40 + 150 * u, yh + 110 * u, a)
    elif kind == "light":
        if t < tc:
            u = t / tc; x0, y0 = lerp(920, xh + 10, u), lerp(yh - 60, yh, u)
            line(d, [(x0 + 50 * j / 20, y0 - 8 * math.sin(j * 0.9 - 12 * T)) for j in range(21)], rgba(GOLD, a), 3)
        else:
            u = t - tc; x0, y0 = xh + 10 + 220 * u, yh - 140 * u
            if x0 < 930:
                line(d, [(x0 + 50 * j / 20, y0 - 8 * math.sin(j * 0.9 - 12 * T)) for j in range(21)], rgba(GOLD, a), 3)
    if t > tc:
        u = t - tc
        for g in range(4):
            circ(d, xh + 20, yh, 20 + 60 * clamp(u / 0.8) + 10 * g, outline=rgba(WHITE, a * 0.6 * (1 - clamp(u / 0.8)) * (1 - g / 4)), width=2)


def scene_record(img, d, T, texts):
    """10-17: a gas molecule bounces off one path and carries away a record: the superposition ends."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    hit_sequence(d, texts, T, t, a, "gas")
    lbl(texts, "gas molecule", 860, a * (1 - ss((t - 1.6) / 0.4)), GREY, 26, x=820)
    lbl(texts, "the molecule now carries a record: “path B”", 1440, a * ss((t - 2.4) / 0.4))
    lbl(texts, "a gas molecule drifts in", 1440, a * (1 - ss((t - 2.0) / 0.4)))
    lbl(texts, "illustration · we draw one of the two outcomes", 1484, a, GREY, 26)


def scene_anything(img, d, T, texts):
    """17-23: an ordinary particle of light does the same: the hitter needs no superposition of its own."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    hit_sequence(d, texts, T, t, a, "light", tc=2.0, dur=5.0)
    lbl(texts, "a flash of light", 860, a * (1 - ss((t - 1.4) / 0.4)), GOLD, 26, x=800)
    lbl(texts, "an ordinary molecule, light, a detector: any of them", 1440, a)
    lbl(texts, "the hitter needs no superposition of its own", 1484, a, GREY, 26)


def cage(d, x, y, R, a, t):
    for k in range(14):
        ang = t * 0.6 + k * 2 * math.pi / 14
        circ(d, x + R * math.cos(ang), y + 0.85 * R * math.sin(ang), R * 0.16, fill=rgba((200, 215, 235), a))
    for k in range(7):
        ang = -t * 0.4 + k * 2 * math.pi / 7
        circ(d, x + 0.5 * R * math.cos(ang), y + 0.45 * R * math.sin(ang), R * 0.14, fill=rgba((150, 170, 200), a))


def scene_matter(img, d, T, texts):
    """23-29: the particle is matter before and after; only its wave behaviour stops."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    for side, (x, title, col) in enumerate(((270, "before: on two paths", CYAN), (670, "after: on one path", GOLD))):
        ra = a * ss((t - 0.4 - 1.6 * side) / 0.5)
        if ra <= 0.004:
            continue
        if side == 0:
            packets(d, [(x - 60, 1050, 34, 44, 0, -1, 0.7), (x + 60, 1050, 34, 44, 0, -1, 0.7)], T, ra, box=(60, 860, 470, 1240))
            for dx in (-60, 60):
                cage(d, x + dx, 1050, 30, ra * 0.45, T)
        else:
            blob(d, x, 1050, 10, ra * 0.6)
            cage(d, x, 1050, 40, ra, T)
        lbl(texts, title, 1220, ra, col, 28, POP, x=x)
    lbl(texts, "the same matter, all along", 860, a * ss((t - 2.6) / 0.5), WHITE, 34, POP)
    lbl(texts, "it never “becomes” matter: it stops acting like a wave", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


_r2 = np.random.default_rng(9)
HITANG = _r2.uniform(0, 2 * math.pi, 40); HITPH = _r2.random(40)


def scene_big(img, d, T, texts):
    """29-36: a dust speck is recorded by air and light all the time: its own superpositions end at once."""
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
    lbl(texts, "a speck of dust: quantum too", 1270, a, WHITE, 32, POP)
    lbl(texts, "air and light record where it is, again and again", 1440, a)
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


_r3 = np.random.default_rng(12)
_hex = [(i + 0.5 * (j % 2), j * 0.866) for j in range(-6, 7) for i in range(-6, 7)]
CLUSTER = np.array([p for p in _hex if p[0] ** 2 + p[1] ** 2 <= 30])


def cluster(d, x, y, sc, a):
    for px, py in CLUSTER:
        circ(d, x + sc * px, y + sc * py, sc * 0.5, fill=rgba((235, 205, 120), a))


def scene_record_size(img, d, T, texts):
    """36-45: Vienna 2026: clusters of thousands of sodium atoms on two paths. Closing question."""
    a = ss((T - T7 + 0.1) / 0.4)
    if a <= 0.004:
        return
    t = T - T7
    s = 0.25 + 0.55 * clamp(t / 6.5)
    obstacle(d, a)
    packets(d, two_way(s), T, 0.8 * a)
    for side in (-1, 1):
        x, y, _, _ = path(s, side)
        cluster(d, x, y, 4.2, 0.55 * a)
    a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
    lbl(texts, "sodium clusters of thousands of atoms", 1440, a7)
    lbl(texts, "over 170,000 atomic mass units · Univ. of Vienna, Nature 2026 · illustration", 1484, a7, GREY, 22)
    lbl(texts, "How big can a superposition get?", 1462, ss((T - (DUR - 2.3)) / 0.4), GOLD, 42, POP)


SCENES = (scene_hook, scene_overlap, scene_record, scene_anything, scene_matter, scene_big, scene_record_size)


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
