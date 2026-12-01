#!/usr/bin/env python3
"""Wave and particle at once: electrons sent one at a time through two slits. Each spreads as a wave through both
slits, the two halves interfere, then the wave reaches the screen and only one dot appears (the collapse); thousands
of dots build up stripes where the wave was strongest. Real single-electron build-up: Merli, Missiroli & Pozzi
(Bologna, 1974; Am. J. Phys. 44, 306, 1976) and Tonomura et al. (Hitachi; Am. J. Phys. 57, 117, 1989), both with an
electron biprism (a two-path version of the slits). Standard output: 2160x3840 (4K vertical), 60 fps.
Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 wave_collapse.py preview 0 6.4 12      -> frame_<t>.png files
  python3 wave_collapse.py render 0 45 out.mp4   -> renders that time range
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
    (0.0, 4.0, None, "A wave that | lands as a *dot*"),
    (4.0, 9.0, "ONE ELECTRON AT A TIME", "Two slits, | one *screen*"),
    (9.0, 15.0, "IT SPREADS AS A WAVE", "Through *both* slits | at once"),
    (15.0, 22.0, "THE HALVES OVERLAP", "Crests add up, | troughs *cancel*"),
    (22.0, 29.0, "THEN IT LANDS", "The wave *collapses* | to one dot"),
    (29.0, 36.0, "ONE BY ONE", "Dots build | *stripes*"),
    (36.0, 45.0, None, "Travels as a *wave,* | lands as a *particle*"),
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

# ---------- facts used on screen: see the docstring. The wave field is computed (two circular waves from the slits,
# psi = exp(ikr1)/sqrt(r1) + exp(ikr2)/sqrt(r2)); the dots are drawn at random from |psi|^2 on the screen, so they pile
# up into the true two-slit pattern of this drawing. Wavelength and slit spacing are hugely enlarged (illustration).
# Why each electron lands in one particular spot (the measurement problem) is still debated: said on screen. ----------
CX = 470
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 9.0, 15.0, 22.0, 29.0, 36.0
SRC = 1385                         # source y
BY = 1150                          # barrier (two slits) y
SLX = (CX - 58, CX + 58)           # slit centres
SY0, SY1 = 690, 752                # screen band
FX0, FX1, FY0, FY1, STEP = 150, 790, 760, BY - 6, 3
LAM = 26.0; KW = 2 * math.pi / LAM; OMEGA = 5.0
_gx = np.arange(FX0, FX1, STEP) + STEP / 2; _gy = np.arange(FY0, FY1, STEP) + STEP / 2
GX, GY = np.meshgrid(_gx, _gy)
R1 = np.hypot(GX - SLX[0], GY - BY); R2 = np.hypot(GX - SLX[1], GY - BY)
AMP = np.exp(1j * KW * R1) / np.sqrt(R1 + 25) + np.exp(1j * KW * R2) / np.sqrt(R2 + 25)
AMP /= np.abs(AMP).max() * 0.55
# wave on the screen line -> probability of each landing spot
_sx = np.arange(FX0, FX1, 1.0) + 0.5
_r1 = np.hypot(_sx - SLX[0], SY1 - BY); _r2 = np.hypot(_sx - SLX[1], SY1 - BY)
PROB = np.abs(np.exp(1j * KW * _r1) / np.sqrt(_r1) + np.exp(1j * KW * _r2) / np.sqrt(_r2)) ** 2
PROB *= np.exp(-((_sx - CX) / 260.0) ** 2)
_rng = np.random.default_rng(3)
DOTX = _rng.choice(_sx, size=900, p=PROB / PROB.sum()); DOTY = _rng.uniform(SY0 + 6, SY1 - 6, 900)
CX_HIT = float(_sx[np.argmax(PROB * (np.abs(_sx - (CX + 95)) < 40))])   # the dot of the collapse scene
_field_cache = {}


def lbl(texts, s, y, a, col=WHITE, size=28, path=None, x=CX):
    if CAPTIONS:
        texts.append((label_sprite(s, path or INT, size, col), x, y, a))


def field(d, T, a, glow=1.0):
    """The wave behind the slits: crests drawn in cyan, faint everywhere the wave is."""
    if a <= 0.004:
        return
    v = (AMP * np.exp(-1j * OMEGA * T))
    re = np.clip(v.real, 0, 1.4) / 1.4; mag = np.clip(np.abs(v), 0, 1.4) / 1.4
    al = np.clip(0.85 * re ** 1.3 + 0.18 * mag, 0, 1) * a * glow
    rgba_ = np.zeros(al.shape + (4,), np.uint8)
    rgba_[..., 0], rgba_[..., 1], rgba_[..., 2] = CYAN
    rgba_[..., 3] = (al * 255).astype(np.uint8)
    im = Image.fromarray(rgba_, "RGBA").resize(((FX1 - FX0) * S, (FY1 - FY0) * S), Image.BICUBIC)
    d.paste(im, (FX0 * S, FY0 * S), im)


def incoming(d, T, a):
    """Wavefronts from the source to the slits."""
    if a <= 0.004:
        return
    for k in range(6):
        s = ((OMEGA / KW) * 3.0 * T / (SRC - BY) + k / 6) % 1.0
        r = 8 + s * (SRC - BY + 60)
        pts = []
        for j in range(49):
            q = math.pi + math.pi * j / 48
            px, py = CX + r * 1.35 * math.cos(q), SRC + r * math.sin(q)
            if py >= BY + 6:
                pts.append((px, py))
        if len(pts) > 1:
            line(d, pts, rgba(CYAN, a * 0.5 * min(1.0, 5 * s) * (1 - 0.4 * s)), 3)


def barrier(d, a):
    xs = [FX0, SLX[0] - 12, SLX[0] + 12, SLX[1] - 12, SLX[1] + 12, FX1]
    for x0, x1 in ((xs[0], xs[1]), (xs[2], xs[3]), (xs[4], xs[5])):
        rect(d, x0, BY - 6, x1, BY + 6, fill=rgba((150, 160, 190), 0.9 * a))


def screen(d, a):
    rect(d, FX0, SY0, FX1, SY1, fill=rgba((10, 12, 26), 0.85 * a), outline=rgba(GREY, 0.5 * a), width=2)


def dots(d, n, a, fresh=0.0):
    n = int(n)
    for j in range(min(n, len(DOTX))):
        age = n - j
        r = 2.6 if n > 150 else 4.5
        hot = clamp(1 - age / 12.0) if fresh else 0
        circ(d, DOTX[j], DOTY[j], r + 4 * hot, fill=rgba(lerp3(WHITE, GOLD, hot), a))


def lerp3(c0, c1, t):
    t = clamp(t)
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


def source(d, texts, a):
    rect(d, CX - 55, SRC - 12, CX + 55, SRC + 22, fill=rgba((28, 30, 52), a), outline=rgba(GOLD, 0.8 * a), width=2)
    lbl(texts, "electron source", SRC + 5, 0.8 * a, GREY, 24, x=CX + 175)
    lbl(texts, "two slits", BY, 0.8 * a, GREY, 24, x=850)
    lbl(texts, "screen", (SY0 + SY1) / 2, 0.8 * a, GREY, 24, x=850)


def setup(d, T, texts, a, fa=1.0, ia=1.0, n=0, fresh=0.0):
    if a <= 0.004:
        return
    incoming(d, T, a * ia)
    field(d, T, a * fa)
    barrier(d, a); screen(d, a); dots(d, n, a, fresh); source(d, texts, a)


def scene_hook(img, d, T, texts):
    """0-4: the wave already flowing through the slits, while single dots land one after another."""
    a = win(T, -1.0, T2 + 0.2, 0.2, 0.4)
    setup(d, T, texts, a, 0.8, 0.8, 1 + 4.0 * T, fresh=1.0)
    lbl(texts, "illustration · wavelength hugely enlarged", 1484, a, GREY, 26)


def scene_one(img, d, T, texts):
    """4-9: the setup; one electron leaves the source as a small bright blob."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    setup(d, T, texts, a, 0.0, 0.0)
    for k in range(2):
        s = ((t - 0.6 - 2.2 * k) / 2.0)
        if 0 < s < 1:
            y = lerp(SRC - 14, BY + 30, ss(s))
            for g in range(4):
                circ(d, CX, y, 10 + 8 * g, fill=rgba(GOLD, a * 0.12 * (1 - g / 4)))
            circ(d, CX, y, 9, fill=rgba(WHITE, a))
    lbl(texts, "electrons leave the source one by one", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


def scene_both(img, d, T, texts):
    """9-15: the electron spreads as a wave, and the wave passes through both slits."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    fa = ss((t - 1.2) / 1.6)
    setup(d, T, texts, a, fa, ss(t / 0.8))
    for x in SLX:
        circ(d, x, BY, 22, outline=rgba(GOLD, a * fa * (0.6 + 0.4 * math.sin(4 * T))), width=3)
    lbl(texts, "one wave, going through both slits", 1440, a)
    lbl(texts, "illustration · wavelength hugely enlarged", 1484, a, GREY, 26)


def scene_overlap(img, d, T, texts):
    """15-22: the two halves overlap: bright where crests meet, dark lanes where crest meets trough."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    setup(d, T, texts, a, 1.0, 1.0)
    pa = a * ss((t - 1.8) / 0.8)
    pk = PROB / PROB.max()
    pts = [(float(x), SY0 - 6 - 60 * float(p)) for x, p in zip(_sx[::3], pk[::3])]
    line(d, pts, rgba(GOLD, pa), 4)
    lbl(texts, "strong wave", SY0 - 92, pa, GOLD, 26, POP, x=float(_sx[np.argmax(pk)]) + 150)
    lbl(texts, "bright lanes: crests add · dark lanes: they cancel", 1440, a)
    lbl(texts, "illustration · wavelength hugely enlarged", 1484, a, GREY, 26)


def scene_collapse(img, d, T, texts):
    """22-29: the wave reaches the screen and vanishes; only one dot appears."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    tc = 2.3
    fa = 1.0 if t < tc else 1 - ss((t - tc) / 0.35)
    setup(d, T, texts, a, fa, fa)
    if t > tc - 0.3:
        fl = clamp(1 - (t - tc) / 0.8)
        for g in range(6):
            rect(d, FX0, SY0, FX1, SY1, fill=rgba(CYAN, a * 0.1 * fl * (1 - g / 6)))
    if t > tc:
        s = t - tc
        for g in range(5):
            circ(d, CX_HIT, (SY0 + SY1) / 2, 12 + 10 * g, fill=rgba(GOLD, a * 0.12 * (1 - g / 5)))
        circ(d, CX_HIT, (SY0 + SY1) / 2, 8, fill=rgba(WHITE, a))
        rr = 14 + 120 * clamp(s / 1.2)
        circ(d, CX_HIT, (SY0 + SY1) / 2, rr, outline=rgba(GOLD, a * (1 - clamp(s / 1.2))), width=3)
        lbl(texts, "one dot, here", SY1 + 36, a * ss(s / 0.4), GOLD, 30, POP, x=CX_HIT)
    lbl(texts, "the whole wave is gone; one electron, one spot", 1440, a * ss((t - tc) / 0.4))
    lbl(texts, "illustration", 1484, a, GREY, 26)


def scene_build(img, d, T, texts):
    """29-36: thousands of dots, landing one by one, pile up into stripes."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    n = 900 * clamp(t / 6.0) ** 1.6
    setup(d, T, texts, a, 0.25, 0.4, n, fresh=1.0)
    lbl(texts, "stripes where the wave was strongest", 1440, a)
    lbl(texts, "seen for real: Bologna 1974, Hitachi 1989 (two-path electron biprism)", 1484, a, GREY, 24)


def scene_end(img, d, T, texts):
    """36-45: both at once: the wave in flight, the stripes of dots. Closing question."""
    a = ss((T - T7 + 0.1) / 0.4)
    if a <= 0.004:
        return
    setup(d, T, texts, a, 0.85, 0.85, 900)
    a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
    lbl(texts, "wave", 950, a7, CYAN, 34, POP, x=850)
    lbl(texts, "particles", SY0 - 40, a7, GOLD, 34, POP, x=CX)
    lbl(texts, "why each one lands where it does is still debated", 1440, a7)
    lbl(texts, "illustration · wavelength hugely enlarged", 1484, a7, GREY, 26)
    lbl(texts, "Where does the rest of the wave go?", 1462, ss((T - (DUR - 2.3)) / 0.4), GOLD, 42, POP)


SCENES = (scene_hook, scene_one, scene_both, scene_overlap, scene_collapse, scene_build, scene_end)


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
