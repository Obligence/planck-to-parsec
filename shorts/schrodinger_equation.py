#!/usr/bin/env python3
"""The Schroedinger equation in one Short: i hbar dpsi/dt = H psi. A ball has a path, an electron has a wave (psi);
the wave's strength (|psi|^2, Born 1926) gives the odds of finding it; the left side is how fast the wave changes in
time, the right side is the energy (H); trapped in an atom only certain wave shapes fit, which sets the colours atoms
give off (hydrogen's Balmer lines) and the bonds of chemistry. Written down in 1926, 100 years ago.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 schrodinger_equation.py preview 0 6.4 12      -> frame_<t>.png files
  python3 schrodinger_equation.py render 0 44 out.mp4   -> renders that time range
All text and timings live in CAPTIONS and the scene functions below.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 44.0            # layout units; output is W*S x H*S
S = int(os.environ.get("PS_SCALE", "2"))   # 2 = 4K, 1 = 1080p
FPS = int(os.environ.get("PS_FPS", "60"))
POP = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
POPS = "/usr/share/fonts/truetype/google-fonts/Poppins-SemiBold.ttf"
INT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf"
for p in (POPS, INT):
    if not os.path.exists(p):
        POPS = INT = POP

WHITE, CYAN, GOLD, RED = (255, 255, 255), (110, 225, 255), (255, 196, 92), (255, 80, 100)
GREY = (170, 180, 205)


CAPTIONS = [  # start, end, kicker, text (*...* = highlighted, | = line break)
    (0.0, 4.0, None, "One line runs | *every atom*"),
    (4.0, 10.0, "A BALL HAS A PATH", "An electron | *does not*"),
    (10.0, 17.0, "IT HAS A WAVE: PSI", "Strong wave = | *likely here*"),
    (17.0, 23.0, "LEFT SIDE", "How fast the | wave *changes*"),
    (23.0, 29.0, "RIGHT SIDE", "The electron's | *energy*"),
    (29.0, 36.0, "TRAPPED IN AN ATOM", "Only certain | shapes *fit*"),
    (36.0, 44.0, "SCHRÖDINGER, 1926", "Written | *100 years ago*"),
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

# ---------- facts used on screen (sources: E. Schroedinger, "Quantisierung als Eigenwertproblem (Erste Mitteilung)",
# Annalen der Physik 79, 361 (1926); Nobel Prize in Physics 1933 (nobelprize.org); M. Born's probability rule, 1926
# (Nobel Prize in Physics 1954); hydrogen's visible Balmer lines at 656.3, 486.1, 434.0 and 410.2 nm (NIST Atomic
# Spectra Database). The equation shown is the time-dependent Schroedinger equation, i hbar dpsi/dt = H psi. All waves
# are our own schematic drawings (free and trapped Gaussian wave packets, standing waves in a box); the hydrogen
# level spacings in the last scene follow 1/n^2.) ----------
CX = 470
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 10.0, 17.0, 23.0, 29.0, 36.0
X0, X1 = 150, 790
XS = np.linspace(X0, X1, 161)
DIM = (120, 130, 160)
_r = np.random.default_rng(11)
CLOUD = _r.normal(0, 1, (90, 2)); CLPH = _r.random(90) * 6.28
HITS = _r.normal(0, 1, 60); HITY = _r.random(60)


def lbl(texts, s, y, a, col=WHITE, size=28, path=None, x=CX):
    if CAPTIONS:
        texts.append((label_sprite(s, path or INT, size, col), x, y, a))


def eq_sprite(size, hl=None):
    """i hbar dpsi/dt = H psi, with the left or right side highlighted in gold (hl = 'L' or 'R')."""
    k = ("eq", size, hl)
    if k in _sprites:
        return _sprites[k]
    cl = GOLD if hl == "L" else DIM if hl == "R" else WHITE
    cr = GOLD if hl == "R" else DIM if hl == "L" else WHITE
    sz = int(size * S); f = font(SERIF, sz); fs = font(SERIF, int(sz * 0.82)); st = max(2, int(4 * S))
    gap = sz * 0.22
    w1 = f.getlength("iħ"); wn = max(fs.getlength("∂ψ"), fs.getlength("∂t")); we = f.getlength("="); w2 = f.getlength("Ĥψ")
    tot = w1 + gap + wn + 2 * gap + we + 2 * gap + w2
    hh = int(sz * 2.7); im = Image.new("RGBA", (int(tot) + 2 * st + 16, hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x = st + 8; cy = hh / 2
    d.text((x, cy), "iħ", font=f, fill=cl, anchor="lm", stroke_width=st, stroke_fill=(0, 0, 0)); x += w1 + gap
    d.text((x + wn / 2, cy - sz * 0.58), "∂ψ", font=fs, fill=cl, anchor="mm", stroke_width=st, stroke_fill=(0, 0, 0))
    d.text((x + wn / 2, cy + sz * 0.58), "∂t", font=fs, fill=cl, anchor="mm", stroke_width=st, stroke_fill=(0, 0, 0))
    d.rectangle([x - 4, cy - sz * 0.035, x + wn + 4, cy + sz * 0.035], fill=cl); x += wn + 2 * gap
    d.text((x, cy), "=", font=f, fill=WHITE if hl is None else GREY, anchor="lm", stroke_width=st, stroke_fill=(0, 0, 0)); x += we + 2 * gap
    d.text((x, cy), "Ĥψ", font=f, fill=cr, anchor="lm", stroke_width=st, stroke_fill=(0, 0, 0))
    _sprites[k] = im
    return im


def eq(texts, y, a, size, hl=None):   # also drawn on the cover
    texts.append((eq_sprite(size, hl), CX, y, a))


def curve(d, ys, col, a, width=4, base=0.0):
    if a <= 0.004:
        return
    line(d, [(float(x), float(base + y)) for x, y in zip(XS, ys)], rgba(col, a), width)


def packet(u, t, k=7.0, sig=0.55):
    """Exact free Gaussian wave packet (hbar = m = 1), u in units along the picture."""
    z = 1 + 1j * t / (2 * sig * sig)
    return z ** -0.5 * np.exp(-(u - k * t) ** 2 / (4 * sig * sig * z) + 1j * k * u - 1j * k * k * t / 2)


def hump(d, dens, base, height, a, col=GOLD):
    if a <= 0.004:
        return
    pts = [(float(XS[0]), base)] + [(float(x), float(base - height * v)) for x, v in zip(XS, dens)] + [(float(XS[-1]), base)]
    poly(d, pts, rgba(col, 0.28 * a))
    line(d, pts[1:-1], rgba(col, a), 4)


def scene_hook(img, d, T, texts):
    """0-4: the equation, and a wave already moving under it."""
    a = win(T, -1.0, T2 + 0.2, 0.2, 0.4)
    if a <= 0.004:
        return
    eq(texts, 850, a, 104)
    u = (XS - CX) / 105.0
    psi = np.exp(-u * u / 3.2) * np.exp(1j * (5.0 * u - 6.0 * T))
    line(d, [(X0, 1170), (X1, 1170)], rgba(GREY, 0.35 * a), 2)
    curve(d, np.abs(psi) * -125, CYAN, 0.3 * a, 2, 1170); curve(d, np.abs(psi) * 125, CYAN, 0.3 * a, 2, 1170)
    curve(d, psi.real * -125, CYAN, a, 5, 1170)
    lbl(texts, "the Schrödinger equation", 1440, a)
    lbl(texts, "the wave in it is called psi · illustration", 1484, a, GREY, 26)


def scene_path(img, d, T, texts):
    """4-10: a ball follows a path; an electron is a cloud of chances with no path."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    bx = lambda s: 170 + 600 * s
    by = lambda s: 960 - 4 * 250 * s * (1 - s)
    s = (0.3 * t) % 1.0
    for j in range(40):
        sj = j / 39
        if sj <= s:
            circ(d, bx(sj), by(sj), 3, fill=rgba(WHITE, 0.55 * a))
    circ(d, bx(s), by(s), 20, fill=rgba((235, 150, 90), a), outline=rgba(WHITE, a), width=2)
    line(d, [(150, 965), (790, 965)], rgba(GREY, 0.5 * a), 2)
    lbl(texts, "ball: one definite path", 1010, a, WHITE, 30, POP)
    ea = a * ss((t - 1.6) / 0.6)
    for (gx, gy), ph in zip(CLOUD, CLPH):
        f = 0.5 + 0.5 * math.sin(3.1 * T + ph)
        circ(d, CX + 95 * gx, 1230 + 62 * gy, 9, fill=rgba(CYAN, ea * 0.45 * f))
    for k_ in range(5):
        ell(d, CX, 1230, 230 - 36 * k_, 150 - 24 * k_, fill=rgba(CYAN, ea * 0.035))
    lbl(texts, "electron: no path, only chances", 1420, ea, CYAN, 30, POP)
    lbl(texts, "illustration", 1470, a, GREY, 26)


def scene_psi(img, d, T, texts):
    """10-17: the wave psi, and under it |psi|^2: the odds of finding the electron there."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    u = (XS - CX) / 105.0
    env = np.exp(-u * u / 3.2)
    psi = env * np.exp(1j * (5.0 * u - 6.0 * T))
    line(d, [(X0, 850), (X1, 850)], rgba(GREY, 0.35 * a), 2)
    curve(d, psi.real * -105, CYAN, a, 5, 850)
    lbl(texts, "ψ", 745, a, CYAN, 54, SERIF, x=190)
    ha = a * ss((t - 1.6) / 0.7)
    hump(d, env * env, 1300, 210, ha)
    line(d, [(X0, 1300), (X1, 1300)], rgba(GREY, 0.5 * ha), 2)
    lbl(texts, "|ψ|²", 1085, ha, GOLD, 50, SERIF, x=205)
    n = int(clamp((t - 2.6) / 3.8) * len(HITS))
    for j in range(n):
        x = CX + 105 * HITS[j] * 0.894
        if X0 < x < X1:
            circ(d, x, 1322 + 46 * HITY[j], 5, fill=rgba(WHITE, 0.9 * ha))
    lbl(texts, "where the electron turns up, try after try", 1400, ha * ss((t - 2.6) / 0.5), WHITE, 28)
    lbl(texts, "the wave's strength, squared, gives the odds (Max Born, 1926)", 1444, ha)
    lbl(texts, "illustration", 1488, a, GREY, 26)


def scene_left(img, d, T, texts):
    """17-23: the left side: how fast the wave changes in time. A free wave packet moves and spreads."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    eq(texts, 800, a, 84, "L")
    u = (XS - 300) / 105.0
    psi = packet(u, 0.085 * t)
    line(d, [(X0, 1170), (X1, 1170)], rgba(GREY, 0.35 * a), 2)
    curve(d, np.abs(psi) * -140, CYAN, 0.3 * a, 2, 1170); curve(d, np.abs(psi) * 140, CYAN, 0.3 * a, 2, 1170)
    curve(d, psi.real * -140, CYAN, a, 5, 1170)
    lbl(texts, "the wave, moment by moment", 1400, a, WHITE, 30, POP)
    lbl(texts, "the rate at which the wave changes in time", 1444, a)
    lbl(texts, "illustration: a free wave packet moves and spreads", 1488, a, GREY, 26)


def scene_right(img, d, T, texts):
    """23-29: the right side: the energy (H = motion + position). A packet rocks in a bowl-shaped trap."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    eq(texts, 800, a, 84, "R")
    u = (XS - CX) / 105.0
    line(d, [(float(x), float(1330 - 330 * (uu / 3.05) ** 2)) for x, uu in zip(XS, u)], rgba(GREY, 0.8 * a), 3)
    w = 1.5; c = 1.4 * math.cos(w * t); p = -1.4 * math.sin(w * t)
    env = np.exp(-(u - c) ** 2 / 0.9)
    psi = env * np.exp(1j * (4.0 * p * u - 3.0 * t))
    curve(d, psi.real * -120, CYAN, a, 5, 1150)
    curve(d, env * -120, CYAN, 0.3 * a, 2, 1150); curve(d, env * 120, CYAN, 0.3 * a, 2, 1150)
    lbl(texts, "energy of motion + energy of position", 1400, a, WHITE, 30, POP)
    lbl(texts, "H stands for the total energy: it drives the change", 1444, a)
    lbl(texts, "illustration: a wave packet rocking in a trap", 1488, a, GREY, 26)


def scene_fit(img, d, T, texts):
    """29-36: trapped waves: only whole standing waves fit, like notes on a string."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    xa, xb = 190, 690
    for xw in (xa, xb):
        line(d, [(xw, 720), (xw, 1350)], rgba(GREY, 0.85 * a), 6)
    xs = np.linspace(xa, xb, 121)
    for n, yb in ((1, 1250), (2, 1040), (3, 830)):
        an = a * ss((t - 0.5 - 1.3 * (n - 1)) / 0.6)
        if an <= 0.004:
            continue
        shape = np.sin(n * np.pi * (xs - xa) / (xb - xa))
        osc = math.cos(1.3 * n * n * t)
        line(d, [(xa, yb), (xb, yb)], rgba(GREY, 0.3 * an), 2)
        line(d, [(float(x), float(yb + 72 * s_)) for x, s_ in zip(xs, shape)], rgba(CYAN, 0.25 * an), 2)
        line(d, [(float(x), float(yb - 72 * s_)) for x, s_ in zip(xs, shape)], rgba(CYAN, 0.25 * an), 2)
        line(d, [(float(x), float(yb - 72 * s_ * osc)) for x, s_ in zip(xs, shape)], rgba(GOLD if n == 3 else CYAN, an), 5)
        lbl(texts, ("lowest energy", "higher", "higher still")[n - 1], yb, an, WHITE, 28, POP, x=820)
    lbl(texts, "only whole waves fit, so only certain energies are allowed", 1420, a)
    lbl(texts, "illustration: standing waves between two walls", 1464, a, GREY, 26)


LEVY = {2: 1180, 3: 918, 4: 826, 5: 783, 6: 760}                 # hydrogen levels n = 2..6, spacing follows 1/n^2
LINES = ((3, 656, (255, 70, 60)), (4, 486, (70, 215, 255)), (5, 434, (90, 110, 255)), (6, 410, (165, 95, 255)))


def scene_colours(img, d, T, texts):
    """36-44: the allowed energies set the colours an atom gives off: hydrogen's four visible lines. Closing question."""
    a = ss((T - T7 + 0.1) / 0.4)
    if a <= 0.004:
        return
    t = T - T7
    for n, y in LEVY.items():
        line(d, [(170, y), (520, y)], rgba(WHITE, 0.8 * a), 3)
        if n in (2, 3, 4):
            lbl(texts, f"n = {n}", y - 26, a, GREY, 24, x=130 + 60)
    sx0, sx1, sy0, sy1 = 170, 770, 1270, 1340
    rect(d, sx0, sy0, sx1, sy1, fill=rgba((6, 8, 18), a), outline=rgba(GREY, 0.5 * a), width=2)
    for k_, (n, wl, col) in enumerate(LINES):
        t0 = 0.5 + 1.1 * k_
        s = clamp((t - t0) / 0.7)
        if t < t0:
            continue
        xe = 235 + 75 * k_
        ye = lerp(LEVY[n], LEVY[2], ss(s))
        line(d, [(xe, LEVY[n]), (xe, ye)], rgba(col, 0.8 * a), 4)
        circ(d, xe, ye, 9, fill=rgba(WHITE, a * (1 - ss((t - t0 - 2.2) / 0.6))))
        pa = a * ss((s - 0.5) / 0.3)
        ym = (LEVY[n] + LEVY[2]) / 2
        l = min((t - t0 - 0.35) * 260, 240) if t > t0 + 0.35 else 0
        if l > 2:
            pts = [(xe + 14 + l * j / 30, ym + 7 * math.sin(l * j / 30 * 0.16 - 8 * t)) for j in range(31)]
            line(d, pts, rgba(col, pa), 4)
        xl = sx0 + (wl - 380) / (700 - 380) * (sx1 - sx0)
        la = a * ss((t - t0 - 0.9) / 0.4)
        for g in range(3):
            rect(d, xl - 4 - 5 * g, sy0 + 3, xl + 4 + 5 * g, sy1 - 3, fill=rgba(col, la * (0.9 if g == 0 else 0.15)))
        lbl(texts, str(wl), sy1 + 28, la, col, 24, x=xl + {410: -20, 434: 20}.get(wl, 0))
    lbl(texts, "an electron drops, and light comes out", 700, a * win(T, T7 + 0.3, DUR - 2.4, 0.4, 0.3), WHITE, 28, POP)
    a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
    lbl(texts, "hydrogen's visible colours, in nanometres", 1440, a7)
    lbl(texts, "illustration · level spacing to scale", 1484, a7, GREY, 26)
    lbl(texts, "Is the wave itself real?", 1462, ss((T - (DUR - 2.3)) / 0.4), GOLD, 44, POP)


SCENES = (scene_hook, scene_path, scene_psi, scene_left, scene_right, scene_fit, scene_colours)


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
