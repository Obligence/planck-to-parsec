#!/usr/bin/env python3
"""The Moon really can turn blue: a "blue moon" usually only means a second full moon in a month, but after the
Krakatoa eruption (1883) people saw blue Moons almost every night, and in 1950 Canadian forest-fire smoke turned the Sun
blue over Scotland. Grains about one micron wide, a little wider than a wave of red light, scatter red away and let blue
through.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 blue_moon.py preview 0 6.4 12      -> frame_<t>.png files
  python3 blue_moon.py render 0 39 out.mp4   -> renders that time range
All text and timings live in CAPTIONS and the scene functions below.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 39.0            # layout units; output is W*S x H*S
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
    (0.0, 4.0, None, "The Moon *really* can | turn *blue*"),
    (4.0, 9.0, "THE SAYING", "Usually it just means | a *second full moon*"),
    (9.0, 15.0, "KRAKATOA, 1883", "*Blue moons* almost | every night"),
    (15.0, 21.0, "CANADA, 1950", "Smoke turned the | *Sun blue* over Scotland"),
    (21.0, 27.0, "THE SECRET", "Grains about | *1 micron* wide"),
    (27.0, 33.0, "WHY BLUE", "They scatter *red* away | and let *blue* through"),
    (33.0, 39.0, None, "Truly *once* | in a *blue moon*"),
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


# ---------- facts used on screen (sources: NASA Science, "Blue Moon" (2015, updated 2023): "A truly-blue Moon usually
# requires a volcanic eruption"; "Some of the plumes were filled with particles 1 micron wide, about the same as the
# wavelength of red light. Particles of this special size strongly scatter red light, while allowing blue light to pass
# through"; "Back in 1883 [Krakatoa], for example, people saw blue moons almost every night"; smoke from forest fires can
# do the same. Natural History Museum, London, "The 1883 Krakatau eruption: a year of blue moons": the particles were
# slightly wider than the wavelength of red light, so they scattered red light and let other colours pass; the effects
# were felt all over the globe. Wilson, "The blue Sun of 1950 September", MNRAS 111, 478 (1951): a blue Sun seen at
# Edinburgh on 26 September 1950, from the smoke of forest fires in Alberta, Canada (also Space.com, J. Rao: 1950 smoke
# from wildfires in northern Alberta turned the Sun blue). Space.com, "What is a Blue Moon": the monthly Blue Moon is "the
# second full moon in a single calendar month"; the last one was on 31 May 2026 (full moons on 1 and 31 May 2026).
# 1 micron = a thousandth of a millimetre; red light about 0.7 micron, blue about 0.45 micron (textbook values). The
# volcano, smoke, grains and light paths are illustrations; the grain and the two waves are drawn to one scale.) ----------
import datetime
CX = 470                           # picture centre (the right-hand edge stays clear for the Shorts buttons)
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 9.0, 15.0, 21.0, 27.0, 33.0
WARM = (255, 214, 150)
MOONW = (236, 233, 222)
MOONB = (125, 182, 255)
SUNY = (255, 228, 160)
SUNB = (115, 168, 255)
REDL, GREENL, BLUEL = (255, 95, 85), (120, 230, 140), (95, 155, 255)
GROUND = (6, 8, 18)
HZY = 1392                         # horizon
_r = np.random.default_rng(5)
NH = 150
HX = _r.uniform(0, W, NH); HY = _r.uniform(690, 1360, NH); HS = _r.uniform(2, 6, NH); HV = _r.uniform(6, 22, NH)
MAR = ((-0.30, -0.25, 0.27), (0.22, -0.30, 0.19), (0.06, 0.22, 0.29), (-0.36, 0.26, 0.14), (0.38, 0.16, 0.12))
NP = 90
PSP = _r.uniform(-1.5, 2.6, NP); PJ = _r.uniform(-1, 1, NP)
NG = 46
GA = _r.uniform(0, 6.283, NG); GR = np.sqrt(_r.uniform(0, 1, NG)) * 125


def lerp3(c0, c1, t):
    t = clamp(t)
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


def lbl(texts, s, y, a, col=WHITE, size=28, path=None, x=CX):
    if CAPTIONS:
        texts.append((label_sprite(s, path or INT, size, col), x, y, a))


def moon(d, x, y, R, b, a):
    """The full Moon; b = 0 white, 1 blue."""
    if a <= 0.004:
        return
    c = lerp3(MOONW, MOONB, b)
    for k in range(6):
        circ(d, x, y, R * (1.6 - 0.1 * k), fill=rgba(c, 0.05 * a))
    circ(d, x, y, R, fill=rgba(c, a))
    dc = lerp3((192, 190, 182), (92, 138, 214), b)
    for mx, my, mr in MAR:
        circ(d, x + mx * R, y + my * R, mr * R, fill=rgba(dc, 0.75 * a))


def haze(d, T, a, col=(175, 178, 200)):
    if a <= 0.004:
        return
    for i in range(NH):
        x = (HX[i] + HV[i] * T) % (W + 40) - 20
        circ(d, x, HY[i], HS[i], fill=rgba(col, 0.22 * a))


def ground(d, a):
    pts = [(0, H)] + [(x, HZY - 26 * math.sin(x / 170) - 14 * math.sin(x / 61 + 1)) for x in range(0, W + 1, 20)] + [(W, H)]
    poly(d, pts, rgba(GROUND, a))
    line(d, pts[1:-1], rgba((60, 80, 130), 0.6 * a), 2)


def scene_hook(img, d, T, texts):
    """0-4: a blue Moon rising through a hazy sky."""
    a = win(T, -1.0, T2 + 0.2, 0.2, 0.4)
    if a <= 0.004:
        return
    haze(d, T, a)
    moon(d, CX, 1060 - 30 * T, 125, 1.0, a)
    ground(d, a)
    lbl(texts, "a real blue Moon, as seen after big eruptions", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


MAY1 = (datetime.date(2026, 5, 1).weekday() + 1) % 7      # column of 1 May 2026, Sunday first


def scene_saying(img, d, T, texts):
    """4-9: the calendar kind: two full moons in May 2026, the second one called a blue moon."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    lbl(texts, "MAY 2026", 760, a, WHITE, 40, POP)
    for c, ch in enumerate("SMTWTFS"):
        lbl(texts, ch, 818, a, GREY, 26, POP, x=155 + 105 * c)
    for day in range(1, 32):
        i = MAY1 + day - 1; r, c = divmod(i, 7)
        x, y = 155 + 105 * c, 875 + 86 * r
        da = a * ss((t - 0.1 - 0.025 * day) / 0.3)
        if day in (1, 31):
            ma = a * ss((t - (0.9 if day == 1 else 2.0)) / 0.4)
            moon(d, x, y, 27, 0.0, ma)
            if day == 31:
                circ(d, x, y, 40, outline=rgba(GOLD, ma), width=3)
            lbl(texts, str(day), y, da * (1 - ma), WHITE, 30, x=x)
        else:
            lbl(texts, str(day), y, da * 0.85, WHITE, 30, x=x)
    ya = a * ss((t - 2.4) / 0.4)
    lbl(texts, "31 May: a \"blue moon\"", 875 + 86 * 5 + 62, ya, GOLD, 32, POP, x=330)
    lbl(texts, "the calendar kind: the Moon looks perfectly normal", 1440, ya)
    lbl(texts, "full moons on 1 and 31 May 2026", 1484, a, GREY, 26)


def scene_krakatoa(img, d, T, texts):
    """9-15: a volcano throws up ash, the ash spreads into a high layer, and the Moon turns blue."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    b = ss((t - 2.6) / 2.0)
    moon(d, 700, 810, 82, b, a)
    for k in range(5):
        rect(d, 0, 760 - 14 * k, W, 910 + 14 * k, fill=rgba((150, 150, 175), 0.035 * a * ss((t - 2.0) / 2.0)))
    for k in range(NP):
        age = t - 0.06 * k
        if age <= 0:
            continue
        y = max(840 + 45 * PJ[k], 1185 - 190 * age)
        x = 300 + PJ[k] * 18 + PSP[k] * 75 * max(0.0, age - 1.4)
        circ(d, x, y, 12 + 5 * min(age, 5), fill=rgba((150, 146, 155), 0.30 * a))
    ground(d, a)
    poly(d, [(110, HZY + 30), (272, 1185), (328, 1185), (490, HZY + 30)], rgba((20, 18, 28), a))
    line(d, [(110, HZY + 30), (272, 1185), (328, 1185), (490, HZY + 30)], rgba((90, 80, 110), a), 2)
    circ(d, 300, 1188, 22, fill=rgba((255, 120, 60), a * 0.8))
    lbl(texts, "Krakatoa erupts, 1883", 1290, a, WARM, 32, POP, x=700)
    lbl(texts, "its ash spread around the world", 1440, a * ss((t - 1.6) / 0.5))
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


def scene_smoke(img, d, T, texts):
    """15-21: smoke from Canada drifts over Scotland and the Sun turns blue."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    b = ss((t - 2.2) / 2.2)
    c = lerp3(SUNY, SUNB, b)
    for k in range(6):
        circ(d, CX, 1010, 100 * (1.7 - 0.12 * k), fill=rgba(c, 0.05 * a))
    circ(d, CX, 1010, 100, fill=rgba(c, a))
    sa = a * ss((t - 0.4) / 1.4)
    for k in range(34):
        x = (k * 67 + 110 * t) % 1300 - 150
        y = 1010 + 120 * math.sin(k * 1.7)
        ell(d, x, y, 120, 42, fill=rgba((150, 132, 120), 0.10 * sa))
    ground(d, a)
    lbl(texts, "smoke drifting in from forest fires in Canada", 770, sa, WARM, 30, POP)
    lbl(texts, "seen from Edinburgh, 26 September 1950", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


def wave(d, x0, x1, y, lam, amp, col, a, ph):
    pts = [(x, y - amp * math.sin(6.2832 * (x - x0) / lam - ph)) for x in range(int(x0), int(x1) + 1, 4)]
    line(d, pts, rgba(col, a), 5)


def scene_grain(img, d, T, texts):
    """21-27: one grain, about a micron wide, beside waves of red and blue light, all to one scale."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    U = 300                                         # layout units per micron
    ga = a * ss((t - 0.2) / 0.5)
    circ(d, CX, 950, 150, fill=rgba((118, 108, 112), ga), outline=rgba((190, 180, 185), ga), width=3)
    circ(d, CX - 45, 905, 38, fill=rgba((150, 140, 145), 0.6 * ga))
    yb = 1128
    line(d, [(CX - 150, yb), (CX + 150, yb)], rgba(GOLD, ga), 3)
    for xx in (CX - 150, CX + 150):
        line(d, [(xx, yb - 14), (xx, yb + 14)], rgba(GOLD, ga), 3)
    lbl(texts, "about 1 micron", yb + 44, ga, GOLD, 40, POP)
    ra = a * ss((t - 1.4) / 0.5); ba = a * ss((t - 2.2) / 0.5)
    wave(d, 90, 850, 1282, 0.7 * U, 26, REDL, ra, 3.0 * T)
    lbl(texts, "red light: one wave ≈ 0.7 micron", 1234, ra, (255, 150, 140), 28)
    wave(d, 90, 850, 1380, 0.45 * U, 26, BLUEL, ba, 3.0 * T)
    lbl(texts, "blue light: one wave ≈ 0.45 micron", 1336, ba, (150, 190, 255), 28)
    lbl(texts, "1 micron = a thousandth of a millimetre", 1440, a)
    lbl(texts, "grain and waves drawn to one scale · illustration", 1484, a, GREY, 26)


MX, MY, EX, EY = 190, 790, 800, 1300


def scene_scatter(img, d, T, texts):
    """27-33: moonlight passes the grains: red is thrown aside, blue gets through, the Moon looks blue."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    b = ss((t - 3.0) / 2.0)
    moon(d, MX, MY, 70, b, a)
    mx, my = (MX + EX) / 2, (MY + EY) / 2
    for i in range(NG):
        circ(d, mx + GR[i] * math.cos(GA[i]), my + 0.8 * GR[i] * math.sin(GA[i]), 5, fill=rgba((170, 160, 165), 0.7 * a))
    line(d, [(MX, MY), (EX, EY)], rgba(GREY, 0.18 * a), 2)
    L = math.hypot(EX - MX, EY - MY); ux, uy = (EX - MX) / L, (EY - MY) / L
    for k in range(18):
        s = (0.32 * t + k / 18) % 1.0
        col = (REDL, GREENL, BLUEL)[k % 3]
        if k % 3 == 0 and s > 0.5:
            q = (1.15 if (k // 3) % 2 else -1.15)
            vx, vy = ux * math.cos(q) - uy * math.sin(q), ux * math.sin(q) + uy * math.cos(q)
            x, y = mx + vx * (s - 0.5) * L, my + vy * (s - 0.5) * L
            al = a * (1 - ss((s - 0.5) / 0.35))
        else:
            x, y = MX + ux * s * L, MY + uy * s * L
            al = a * min(1.0, 8 * s, 8 * (1 - s))
        circ(d, x, y, 9, fill=rgba(col, al))
    ell(d, EX, EY, 44, 24, outline=rgba(WHITE, a), width=3)
    circ(d, EX, EY, 14, fill=rgba(CYAN, a))
    circ(d, EX, EY, 6, fill=(0, 0, 0, int(255 * a)))
    lbl(texts, "white moonlight", MY - 100, a, WHITE, 30, POP, x=MX + 30)
    lbl(texts, "red thrown aside", my + 170, a * ss((t - 1.6) / 0.4), (255, 150, 140), 30, POP, x=mx - 190)
    lbl(texts, "blue gets through", EY + 58, a * ss((t - 2.4) / 0.4), (150, 190, 255), 30, POP, x=EX - 40)
    lbl(texts, "so the Moon looks blue", 1440, a * b)
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


def scene_end(img, d, T, texts):
    """33-39: the two kinds side by side: the calendar blue moon (white) and a truly blue Moon."""
    a = ss((T - T7 + 0.1) / 0.4)
    if a <= 0.004 or T < 20:
        return
    moon(d, 250, 1000, 100, 0.0, a)
    haze(d, T, a * 0.8)
    moon(d, 690, 1000, 100, 1.0, a)
    ground(d, a)
    lbl(texts, "calendar \"blue moon\"", 1165, a, WHITE, 30, POP, x=250)
    lbl(texts, "a truly blue Moon", 1165, a, GOLD, 30, POP, x=690)
    lbl(texts, "needs just the right sky", 1208, a, GREY, 26, x=690)
    a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
    lbl(texts, "illustration", 1440, a7, GREY, 26)
    aq = ss((T - (DUR - 2.3)) / 0.4)
    lbl(texts, "Have you ever seen the Moon", 1436, aq, GOLD, 40, POP)
    lbl(texts, "turn a strange colour?", 1490, aq, GOLD, 40, POP)


SCENES = (scene_hook, scene_saying, scene_krakatoa, scene_smoke, scene_grain, scene_scatter, scene_end)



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
