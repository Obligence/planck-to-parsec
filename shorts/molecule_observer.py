#!/usr/bin/env python3
"""Who counts as an observer? Molecules of 70 carbon atoms (C70) pass through gratings as waves and build up
interference stripes; heated by lasers until they glow, each escaping photon carries away a clue to where the molecule
was, and the stripes fade: nobody looked (Hackermueller et al., Nature 427, 711, 2004). An observer is anything that
leaves a trace. Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 molecule_observer.py preview 0 6.4 12      -> frame_<t>.png files
  python3 molecule_observer.py render 0 42 out.mp4   -> renders that time range
All text and timings live in CAPTIONS and the scene functions below.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 42.0            # layout units; output is W*S x H*S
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
    (0.0, 4.0, None, "Who counts as | an *observer?*"),
    (4.0, 10.0, "A MOLECULE OF 70 ATOMS", "Still passes through | as a *wave*"),
    (10.0, 16.0, "THEN, LASERS", "Heated until | it *glows*"),
    (16.0, 22.0, "EACH FLASH OF LIGHT", "*Gives away* | where it was"),
    (22.0, 29.0, "NOBODY LOOKED", "The stripes | *fade away*"),
    (29.0, 36.0, "AN OBSERVER IS", "Anything that | *leaves a trace*"),
    (36.0, 42.0, None, "No eyes. No mind. | Just a *trace.*"),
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

# ---------- facts used on screen (sources: L. Hackermueller, K. Hornberger, B. Brezger, A. Zeilinger, M. Arndt,
# "Decoherence of matter waves by thermal emission of radiation", Nature 427, 711-714 (2004), arXiv:quant-ph/0402146:
# C70 fullerenes in a Talbot-Lau interferometer of three gold gratings with a period of about 990 nm, molecules at
# about 190 m/s; they leave the oven at about 900 K, are heated by laser beams (514.5 nm) and reach about 3000 K, where
# the interference contrast vanishes; "a mean number between one and two visible photons is required to reduce the
# contrast by a factor of two"; the loss comes from "thermal photons that carry 'which-path' information". The first
# molecule interference: Arndt et al., Nature 401, 680 (1999), with C60. The drawings are our own schematics; the
# pattern on the detector is drawn schematically. Why each molecule then lands in one spot (the measurement problem)
# is still debated: said on screen.) ----------
CX = 470
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 10.0, 16.0, 22.0, 29.0, 36.0
WARM = (255, 214, 150)
LASER = (110, 255, 140)
COOL = (150, 205, 240)
HOTC = (255, 150, 70)
WHITEHOT = (255, 240, 210)
SPARK = (255, 228, 120)
GY = (1290, 1180, 1070)            # gratings
SY0, SY1 = 690, 745                # detector band
_r = np.random.default_rng(5)

_i = np.arange(70) + 0.5
_ph = np.arccos(1 - 2 * _i / 70); _th = np.pi * (1 + 5 ** 0.5) * _i
CP = np.stack([np.cos(_th) * np.sin(_ph), 1.15 * np.cos(_ph), np.sin(_th) * np.sin(_ph)], 1)
_dm = np.linalg.norm(CP[:, None, :] - CP[None, :, :], axis=2)
BONDS = sorted({tuple(sorted((i, int(j)))) for i in range(70) for j in np.argsort(_dm[i])[1:4]})


def lerp3(c0, c1, t):
    t = clamp(t)
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


def mol_col(heat):
    return lerp3(lerp3(COOL, HOTC, heat * 1.7), WHITEHOT, (heat - 0.55) * 2.2)


def lbl(texts, s, y, a, col=WHITE, size=28, path=None, x=CX):
    if CAPTIONS:
        texts.append((label_sprite(s, path or INT, size, col), x, y, a))


def c70(d, x, y, R, a, t, heat=0.0):
    """The C70 molecule: 70 carbon atoms on a slightly stretched cage, turning slowly; glows when hot."""
    if a <= 0.004:
        return
    col = mol_col(heat)
    for k in range(7):
        circ(d, x, y, R * (1.25 + 0.22 * k), fill=rgba(col, a * (0.012 + 0.06 * heat) * (1 - k / 8)))
    ca, sa = math.cos(t), math.sin(t); ct, st = math.cos(0.35), math.sin(0.35)
    xr = CP[:, 0] * ca + CP[:, 2] * sa; zr = -CP[:, 0] * sa + CP[:, 2] * ca
    yr = CP[:, 1] * ct - zr * st; zz = CP[:, 1] * st + zr * ct
    X = x + R * xr; Y = y - R * yr
    for i, j in BONDS:
        zm = (zz[i] + zz[j]) / 2
        line(d, [(X[i], Y[i]), (X[j], Y[j])], rgba(col, a * (0.15 + 0.55 * (zm + 1) / 2)), max(1.5, R * 0.03))
    for i in np.argsort(zz):
        f = (zz[i] + 1) / 2
        circ(d, X[i], Y[i], R * 0.075 * (0.8 + 0.3 * f), fill=rgba(lerp3((60, 80, 120), col, 0.35 + 0.65 * f), a))


def dot_mol(d, x, y, a, heat, r=8):
    col = mol_col(heat)
    for k in range(3):
        circ(d, x, y, r * (1.6 + 0.8 * k), fill=rgba(col, a * (0.05 + 0.12 * heat) * (1 - k / 3)))
    circ(d, x, y, r, fill=rgba(col, a))


def screen(d, a, V, build):
    if a <= 0.004:
        return
    for x in range(176, 764, 5):
        u = x + 2.5 - CX
        env = math.exp(-(u / 240.0) ** 2)
        I = env * (0.5 * (1 + V * math.cos(2 * math.pi * u / 56.0))) * (0.55 + 0.45 * (1 - V))
        rect(d, x, SY0, x + 5, SY1, fill=rgba(CYAN, a * build * min(1.0, I * 1.15)))
    rect(d, 170, SY0 - 4, 770, SY1 + 4, outline=rgba(GREY, 0.45 * a), width=2)


def waves(d, a, T):
    if a <= 0.004:
        return
    for k in range(4):
        s = (0.55 * T + k / 4) % 1.0
        r = s * 330
        pts = []
        for j in range(41):
            q = math.pi + math.pi * j / 40
            px, py = CX + r * 1.5 * math.cos(q), GY[2] + r * math.sin(q)
            pts.append((px, max(py, SY1 + 8)))
        line(d, pts, rgba(CYAN, a * 0.35 * (1 - s) * min(1.0, 6 * s)), 3)


def spark(d, x0, y0, ang, s, a, L=90):
    """A photon flying out from (x0, y0): a short wavy trail with a bright head."""
    if a <= 0.004 or s <= 0 or s >= 1:
        return
    ux, uy = math.cos(ang), math.sin(ang); px, py = -uy, ux
    head = s * L; tail = max(0.0, head - 46)
    pts = []
    for k in range(13):
        l = lerp(tail, head, k / 12)
        w = 5 * math.sin(l * 0.45)
        pts.append((x0 + ux * l + px * w, y0 + uy * l + py * w))
    line(d, pts, rgba(SPARK, a * (1 - s)), 2.5)
    circ(d, pts[-1][0], pts[-1][1], 4, fill=rgba(SPARK, a * (1 - s)))


def flyers(d, a, T, heat, sparks=False):
    if a <= 0.004:
        return
    for k in range(7):
        s = (0.3 * T + k / 7) % 1.0
        y = 1380 - s * (1380 - (SY1 + 10))
        spread = clamp((GY[2] - y) / (GY[2] - SY1))
        x = CX + (k - 3) * 52 * spread
        fa = a * min(1.0, s * 12, (1 - s) * 12)
        h = heat * clamp((1330 - y + 30) / 40) if heat > 0 else 0.0
        dot_mol(d, x, y, fa, h)
        if sparks and h > 0.3:
            for j in range(2):
                ph = 2.3 * T + k * 0.37 + j * 0.5
                spark(d, x, y, 1.9 * math.floor(ph) + k * 2.3 + j * 1.7, ph % 1.0, fa * h)


def apparatus(d, a, T, heat, V, build, texts, lasers=0.0, sparks=False):
    if a <= 0.004:
        return
    rect(d, CX - 60, 1372, CX + 60, 1408, fill=rgba((28, 30, 52), a), outline=rgba(WARM, 0.8 * a), width=2)
    for gy in GY:
        x = 200
        while x < 740:
            line(d, [(x, gy), (x + 14, gy)], rgba(GREY, 0.85 * a), 4)
            x += 22
    if lasers > 0.004:
        for k in range(4):
            line(d, [(30, 1330), (910, 1330)], rgba(LASER, 0.07 * a * lasers), 26 - 6 * k)
        line(d, [(30, 1330), (910, 1330)], rgba(LASER, 0.8 * a * lasers), 3)
    waves(d, a * V, T)
    screen(d, a, V, build)
    flyers(d, a, T, heat, sparks)
    lbl(texts, "source", 1390, 0.8 * a, GREY, 24, x=CX + 150)
    lbl(texts, "gratings", GY[1], 0.8 * a, GREY, 24, x=835)
    lbl(texts, "detector", SY1 + 30, 0.8 * a, GREY, 24)
    if lasers > 0.004:
        lbl(texts, "lasers", 1300, 0.8 * a * lasers, LASER, 24, x=830)


def scene_hook(img, d, T, texts):
    """0-4 and 36-42: the interferometer with cool molecules; stripes build up (the Short loops here)."""
    if T < 20:
        a = win(T, -1.0, T2 + 0.3, 0.2, 0.4)
        apparatus(d, a, T, 0.0, 1.0, 0.6 + 0.12 * clamp(T / 4), texts)
        lbl(texts, "molecules of 70 carbon atoms, one at a time", 1440, a)
        lbl(texts, "illustration · pattern shown schematically", 1484, a, GREY, 26)
    else:
        a = ss((T - T7 + 0.1) / 0.4)
        apparatus(d, a, T, 0.0, 1.0, 0.6 * ss(clamp((T - T7) / (DUR - T7))) if T < DUR else 0.6, texts)
        a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
        lbl(texts, "cool molecules again: the stripes come back", 1440, a7)
        lbl(texts, "illustration · pattern shown schematically", 1484, a7, GREY, 26)
        lbl(texts, "Is anything ever unobserved?", 1462, ss((T - (DUR - 2.3)) / 0.4), GOLD, 44, POP)


def scene_molecule(img, d, T, texts):
    """4-10: one C70 molecule up close, then it shrinks into the source and the stripes build up."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    u = ss((t - 2.4) / 1.4)
    c70(d, CX, lerp(1060, 1390, u), lerp(190, 8, u), a * (1 - ss((u - 0.8) / 0.2)), 0.6 * T)
    aa = a * ss((u - 0.55) / 0.45)
    apparatus(d, aa, T, 0.0, 1.0, 0.7 * clamp((t - 3.4) / 2.6), texts)
    lbl(texts, "C70: a molecule of 70 carbon atoms", 1440, a * (1 - ss((u - 0.3) / 0.3)))
    lbl(texts, "illustration", 1484, a * (1 - ss((u - 0.3) / 0.3)), GREY, 26)
    lbl(texts, "gratings with slits about 1 micrometre apart", 1440, aa)
    lbl(texts, "illustration · pattern shown schematically", 1484, aa, GREY, 26)


def scene_heat(img, d, T, texts):
    """10-16: lasers heat the molecule until it glows: about 900 K out of the oven, up to about 3,000 K."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    h = ss((t - 0.8) / 3.6)
    la = a * ss(t / 0.6)
    for yb in (1000, 1120):
        for k in range(4):
            line(d, [(20, yb), (920, yb)], rgba(LASER, 0.06 * la), 30 - 7 * k)
        line(d, [(20, yb), (920, yb)], rgba(LASER, 0.85 * la), 3)
    c70(d, CX, 1060, 165, a, 0.6 * T, h)
    temp = int(round((900 + 2100 * h) / 100.0)) * 100
    lbl(texts, "molecule temperature", 742, a, CYAN, 30, POP)
    lbl(texts, f"{temp:,} K", 810, a, lerp3(WHITE, GOLD, h), 64, POP)
    lbl(texts, "lasers", 970, la, LASER, 26, x=830)
    lbl(texts, "it leaves the oven at about 900 K; lasers heat it further", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


EMIT = ((0.5, -0.5), (1.5, 3.5), (2.5, 0.8), (3.4, 2.4), (4.3, -1.2))


def scene_photons(img, d, T, texts):
    """16-22: the hot molecule flies on, and each photon it gives off carries away a clue to where it was."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    yy = lambda tt: 1250 - 280 * clamp(tt / 6.0)
    for k, (te, ang) in enumerate(EMIT):
        if t < te:
            continue
        ex, ey = CX, yy(te)
        ma = a * ss((t - te) / 0.3)
        circ(d, ex, ey, 14, outline=rgba(GOLD, ma), width=3)
        circ(d, ex, ey, 4, fill=rgba(GOLD, ma))
        l = min((t - te) * 300, 380)
        ux, uy = math.cos(ang), math.sin(ang)
        pts = []
        for j in range(31):
            ll = l * j / 30
            w = 6 * math.sin(ll * 0.12) * min(1, ll / 30)
            pts.append((ex + ux * ll - uy * w, ey + uy * ll + ux * w))
        pts = [p for p in pts if 660 < p[1] < 1500 and 10 < p[0] < 940]
        if len(pts) > 1:
            line(d, pts, rgba(SPARK, 0.8 * ma), 3)
            circ(d, pts[-1][0], pts[-1][1], 7, fill=rgba(SPARK, ma))
        if k == 0:
            lbl(texts, "it was here", ey + 4, ma, GOLD, 28, POP, x=CX + 140)
    c70(d, CX, yy(t), 70, a, 0.6 * T, 1.0)
    lbl(texts, "each escaping photon carries a clue to where the molecule was", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


def scene_fade(img, d, T, texts):
    """22-29: hot, glowing molecules in the interferometer: the stripes fade away, with nobody looking."""
    a = win(T, T5, T6 + 0.1, 0.4, 0.3)
    if a <= 0.004:
        return
    t = T - T5
    V = 1 - ss((t - 0.8) / 4.0)
    apparatus(d, a, T, 1.0, V, 0.8, texts, lasers=1.0, sparks=True)
    lbl(texts, "the stripes are gone", 830, a * ss((t - 4.6) / 0.6), GOLD, 40, POP, x=CX + 230)
    lbl(texts, "nobody looked: the molecules' own glow was enough", 1440, a)
    lbl(texts, "Hackermüller et al., Nature 2004 · illustration", 1484, a, GREY, 26)


def scene_meaning(img, d, T, texts):
    """29-36: an observer is anything that leaves a trace: a photon, an air molecule. Eyes are not needed."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    r1, r2, r3 = a * ss((t - 0.3) / 0.5), a * ss((t - 1.9) / 0.5), a * ss((t - 4.2) / 0.5)
    ph = (0.8 * T) % 1.0
    pts = [(170 + 150 * j / 30, 840 + 9 * math.sin(j * 0.9 - 9 * T)) for j in range(31)]
    line(d, pts, rgba(SPARK, r1), 3)
    circ(d, pts[-1][0], pts[-1][1], 8, fill=rgba(SPARK, r1))
    for k, dx in enumerate((-17, 17)):
        circ(d, 245 + dx + 4 * math.sin(3 * T), 1020 + 3 * math.cos(3 * T + k), 19, fill=rgba(COOL, r2), outline=rgba(WHITE, r2), width=2)
    ell(d, 245, 1200, 64, 30, fill=rgba((20, 26, 50), r3), outline=rgba(WHITE, r3), width=4)
    circ(d, 245, 1200, 17, fill=rgba(CYAN, r3))
    line(d, [(165, 1255), (325, 1145)], rgba(RED, r3), 7)
    lbl(texts, "a particle of light", 840, r1, WHITE, 38, POP, x=600)
    lbl(texts, "an air molecule", 1020, r2, WHITE, 38, POP, x=600)
    lbl(texts, "eyes: not needed", 1200, r3, GREY, 38, POP, x=600)
    lbl(texts, "anything that records where the molecule went", 1440, a)
    lbl(texts, "why each molecule then lands in one spot is still debated", 1484, a, GREY, 26)


SCENES = (scene_hook, scene_molecule, scene_heat, scene_photons, scene_fade, scene_meaning)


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
