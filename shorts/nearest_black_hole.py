#!/usr/bin/env python3
"""The closest known black hole to Earth, Gaia BH21 (ESA Gaia Data Release 4, 2 December 2026): about 10 Suns of mass,
about 650 light-years away, completely dark, and found only because the white dwarf beside it wobbles on the sky.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 nearest_black_hole.py preview 0 6.4 12      -> frame_<t>.png files
  python3 nearest_black_hole.py render 0 39 out.mp4   -> renders that time range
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
    (0.0, 4.0, None, "The *closest black hole* | was just found"),
    (4.0, 9.0, "IT GIVES OFF NO LIGHT", "So they watched | the *star beside it*"),
    (9.0, 15.0, "A WHITE DWARF", "It loops around | *something unseen*"),
    (15.0, 21.0, "THE HIDDEN PARTNER", "As heavy as | *10 Suns*"),
    (21.0, 26.0, "ALL THAT MASS", "In a ball about | *60 km* wide"),
    (26.0, 33.0, "GAIA BH21", "*650 light-years* | from Earth"),
    (33.0, 39.0, None, "Given away by | a *wobbling star*"),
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

# ---------- facts used on screen (sources: ESA Gaia, "Gaia DR4: Black holes", published 2 December 2026
# (cosmos.esa.int/web/gaia/dr4-black-holes): "At a distance of 650 light-years (~200pc), the new closest known black hole
# to Earth is found", Gaia BH21, which "weighs about 10 solar masses" with "an event horizon of only 60 kilometres"; "Its
# companion is a white dwarf", found from "a tiny wobble in the position of its companion"; 23 new dormant black holes,
# 26 in total; DR4 covers 66 months (5.5 years) of data. Paper: Gaia Collaboration, T. Mazeh et al., "Gaia Data Release 4:
# Dormant black holes discovered in binaries", Astronomy & Astrophysics (2026). Science News, 2 December 2026: nearest new
# black hole about 650 light-years away, roughly 10 solar masses, orbited by a white dwarf; a star with a companion traces
# loops on the sky. Horizon size check (our arithmetic): Schwarzschild radius 2GM/c^2 = 2.95 km per solar mass, so
# 10 solar masses gives a radius of 29.5 km, about 60 km across. Old record: Gaia BH1, about 1,560 light-years (El-Badry
# et al., MNRAS 2023; Max Planck Institute for Astronomy release, 2022); 650 / 1,560 = 0.42, less than half. A dormant
# black hole gives off no light or X-rays of its own. The orbit sizes, the wobble and the black hole's dashed outline are
# illustrations; the distance line in scene 6 is to scale.) ----------
CX = 470                           # picture centre (the right-hand edge stays clear for the Shorts buttons)
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 9.0, 15.0, 21.0, 26.0, 33.0
WARM = (255, 214, 150)
SUNC = (255, 190, 80)
PALE = (225, 238, 255)
WDC = (200, 225, 255)
OY = 1090                          # orbit centre in the close-up scenes
ORX, ORY = 270, 92
OW = 2.2                           # orbit speed in the close-ups (radians per picture second)


def lerp3(c0, c1, t):
    t = clamp(t)
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


def lbl(texts, s, y, a, col=WHITE, size=28, path=None, x=CX):
    if CAPTIONS:
        texts.append((label_sprite(s, path or INT, size, col), x, y, a))


def dashed(d, x, y, r, col, w, n=28, ph=0.0):
    for k in range(n):
        q0 = ph + 6.2832 * k / n; q1 = q0 + 6.2832 / n * 0.55
        line(d, [(x + r * math.cos(q), y + r * math.sin(q)) for q in (q0, (q0 + q1) / 2, q1)], col, w)


def hole(d, x, y, r, a, T, ring=1.0):
    """The black hole: a black disc that hides what is behind it; the dashed outline is only there to show where it is."""
    if a <= 0.004:
        return
    circ(d, x, y, r, fill=(0, 0, 0, int(255 * clamp(a))))
    dashed(d, x, y, r + 5, rgba(CYAN, 0.75 * a * ring), 2.5, n=max(12, int(r / 3)), ph=0.25 * T)


def dwarf(d, x, y, a, r=15):
    if a <= 0.004:
        return
    for k in range(5):
        circ(d, x, y, r * (2.6 - 0.3 * k), fill=rgba(WDC, 0.07 * a))
    circ(d, x, y, r, fill=rgba(WHITE, a))


def orbit_pos(T):
    q = OW * T + 0.5
    return CX + ORX * math.cos(q), OY + ORY * math.sin(q), math.sin(q)


def orbit_path(d, a):
    pts = [(CX + ORX * math.cos(6.2832 * k / 72), OY + ORY * math.sin(6.2832 * k / 72)) for k in range(73)]
    line(d, pts, rgba(GREY, 0.35 * a), 2)


def closeup(d, T, a, ha, R=62):
    """The white dwarf circling the black hole (ha = how visible the hole is)."""
    x, y, s = orbit_pos(T)
    orbit_path(d, a)
    if s < 0:                                   # far side: the star passes behind the hole
        dwarf(d, x, y, a); hole(d, CX, OY, R, ha, T)
    else:
        hole(d, CX, OY, R, ha, T); dwarf(d, x, y, a)
    return x, y


def scene_hook(img, d, T, texts):
    """0-4: the white dwarf circling a black disc: the closest known black hole."""
    a = win(T, -1.0, T2 + 0.2, 0.2, 0.4)
    if a <= 0.004:
        return
    closeup(d, T, a, a)
    lbl(texts, "Gaia BH21 · announced 2 December 2026", 1440, a)
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


def scene_dark(img, d, T, texts):
    """4-9: the hole gives off no light, so only the star can be watched."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    ha = 1 - ss((t - 0.5) / 1.4)
    x, y = closeup(d, T, a, a * ha)
    la = a * ss((t - 1.6) / 0.5)
    line(d, [(x, y - 34), (x, y - 92)], rgba(WDC, 0.8 * la), 2)
    lbl(texts, "white dwarf", y - 118, la, WDC, 30, POP, x=min(max(x, 150), 800))
    lbl(texts, "no light, no X-rays", OY - 250, a * (1 - ha) * (1 - ss((t - 3.4) / 0.6)), GREY, 30, POP)
    lbl(texts, "ESA's Gaia telescope tracked this star for 5.5 years", 1440, la)
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


def sky_xy(t):
    bx = 120 + 118 * t; by = 1230 - 42 * t
    return bx + 62 * math.cos(4.4 * t), by + 62 * math.sin(4.4 * t), bx, by


def scene_loops(img, d, T, texts):
    """9-15: on the sky the star drifts and loops, around something unseen."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = clamp(T - T3, 0, 6.2)
    x0, y0 = 120, 1230; x1, y1 = 120 + 118 * 6.2, 1230 - 42 * 6.2
    for k in range(24):                                   # the straight drift a lone star would follow
        s0, s1 = k / 24, (k + 0.55) / 24
        line(d, [(lerp(x0, x1, s0), lerp(y0, y1, s0)), (lerp(x0, x1, s1), lerp(y0, y1, s1))], rgba(GREY, 0.5 * a), 2)
    n = max(2, int(t / 0.02))
    pts = [sky_xy(t * k / n)[:2] for k in range(n + 1)]
    line(d, pts, rgba(GOLD, 0.9 * a), 3.5)
    x, y, bx, by = sky_xy(t)
    dwarf(d, x, y, a)
    lbl(texts, "a lone star would drift straight", 1335, a, GREY, 26, x=420)
    lbl(texts, "it loops, so something heavy is pulling on it", 1440, a * ss((t - 1.5) / 0.6))
    lbl(texts, "wobble hugely exaggerated · illustration", 1484, a, GREY, 26)


def scene_mass(img, d, T, texts):
    """15-21: the unseen partner weighs about ten Suns: only a black hole fits."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    ha = ss((t - 3.6) / 0.8)
    global OY
    keep = OY; OY = 1200
    closeup(d, T, a, a * ha)
    lbl(texts, "only a black hole fits", OY - 190, a * ha, CYAN, 34, POP)
    OY = keep
    for i in range(10):
        sa = a * ss((t - 0.5 - 0.22 * i) / 0.3)
        sx = CX - 351 + 78 * i
        for k in range(4):
            circ(d, sx, 800, 30 * (1.5 - 0.1 * k), fill=rgba(SUNC, 0.06 * sa))
        circ(d, sx, 800, 30, fill=rgba(SUNC, sa))
    lbl(texts, "about 10 Suns", 890, a * ss((t - 2.6) / 0.4), GOLD, 44, POP)
    lbl(texts, "too heavy for a neutron star, too dark for a star", 1440, a * ha)
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


def scene_size(img, d, T, texts):
    """21-26: ten Suns of mass inside a ball about 60 km wide."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    u = ss((t - 0.3) / 2.2)
    y0, R = 1040, 150
    rs = lerp(360, R, u); sa = a * (1 - ss((u - 0.75) / 0.25))
    for k in range(5):
        circ(d, CX, y0, rs * (1.25 - 0.05 * k), fill=rgba(SUNC, 0.05 * sa))
    circ(d, CX, y0, rs, fill=rgba(lerp3(SUNC, (120, 60, 20), u), sa))
    na = a * ss((u - 0.7) / 0.3)
    hole(d, CX, y0, R, na, T)
    yb = y0 + R + 70
    line(d, [(CX - R, yb), (CX + R, yb)], rgba(GOLD, na), 3)
    for xx in (CX - R, CX + R):
        line(d, [(xx, yb - 14), (xx, yb + 14)], rgba(GOLD, na), 3)
    lbl(texts, "about 60 km", yb + 50, na, GOLD, 44, POP)
    lbl(texts, "the mass of 10 Suns", y0 - 400, a * (1 - ss((u - 0.3) / 0.3)), WARM, 30, POP)
    lbl(texts, "its event horizon is about as wide as a city", 1440, na)
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


LX0, LSC, LY = 110, 0.44, 1130      # distance line: 0.44 layout units per light-year


def scene_distance(img, d, T, texts):
    """26-33: 650 light-years away; the old record, Gaia BH1, is about 1,560."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    ly = 650 * ss((t - 0.3) / 2.0) + (1560 - 650) * ss((t - 3.4) / 1.6)
    xt = LX0 + LSC * ly
    line(d, [(LX0, LY), (LX0 + LSC * 1560, LY)], rgba(GREY, 0.25 * a), 2)
    line(d, [(LX0, LY), (xt, LY)], rgba(CYAN, 0.9 * a), 4)
    for k in range(4):
        circ(d, LX0, LY, 16 * (1.8 - 0.2 * k), fill=rgba(SUNC, 0.08 * a))
    circ(d, LX0, LY, 15, fill=rgba(SUNC, a))
    lbl(texts, "Sun and Earth", LY + 62, a, WARM, 26, x=LX0 + 40)
    xb = LX0 + LSC * 650; ba = a * ss((t - 2.0) / 0.4)
    hole(d, xb, LY, 26, ba, T)
    lbl(texts, "Gaia BH21", LY - 150, ba, WHITE, 34, POP, x=xb)
    lbl(texts, "650 light-years", LY - 94, ba, GOLD, 44, POP, x=xb + 20)
    xo = LX0 + LSC * 1560; oa = a * ss((t - 4.8) / 0.4)
    hole(d, xo, LY, 26, oa, T)
    lbl(texts, "Gaia BH1, the old record", LY + 84, oa, GREY, 28, POP, x=xo - 120)
    lbl(texts, "1,560 light-years", LY + 130, oa, WHITE, 34, POP, x=xo - 100)
    if ba < 0.5:
        lbl(texts, f"{int(round(ly / 10) * 10):,} light-years", LY - 94, a * (1 - ba) * ss(t / 0.3), WHITE, 40, POP, x=max(xt, 260))
    lbl(texts, "less than half as far as the old record", 1440, oa)
    lbl(texts, "far too distant to affect us · distances to scale", 1484, a, GREY, 26)


def pair_xy(t):
    bx = 170 + 92 * t; by = 1300 - 55 * t
    q = 4.0 * t + 1.0
    return bx + 92 * math.cos(q), by + 92 * math.sin(q), bx - 10 * math.cos(q), by - 10 * math.sin(q)


def scene_end(img, d, T, texts):
    """33-39: the pair drifting across the sky: the star loops, and the dark partner is what it loops around."""
    a = ss((T - T7 + 0.1) / 0.4)
    if a <= 0.004 or T < 20:
        return
    t = clamp(T - T7, 0, 6.5)
    n = max(2, int(t / 0.02))
    line(d, [pair_xy(t * k / n)[:2] for k in range(n + 1)], rgba(GOLD, 0.85 * a), 3.5)
    x, y, hx, hy = pair_xy(t)
    hole(d, hx, hy, 34, a, T)
    dwarf(d, x, y, a)
    a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
    lbl(texts, "Gaia BH21: the closest known black hole", 1440, a7)
    lbl(texts, "wobble hugely exaggerated · illustration", 1484, a7, GREY, 26)
    aq = ss((T - (DUR - 2.3)) / 0.4)
    lbl(texts, "How many more", 1436, aq, GOLD, 40, POP)
    lbl(texts, "are hiding nearby?", 1490, aq, GOLD, 40, POP)


SCENES = (scene_hook, scene_dark, scene_loops, scene_mass, scene_size, scene_distance, scene_end)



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
