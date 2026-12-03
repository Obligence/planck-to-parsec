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


# ---------- sprites: pre-rendered once, then pasted (alpha) or added (light) ----------
_spr = {}


def _grid(nw, nh, cx, cy, R):
    yy, xx = np.mgrid[0:nh, 0:nw].astype(np.float32) + 0.5
    return (xx - cx) / R, (yy - cy) / R


def _noise(w, h, cw, ch, seed, blur=0.0):
    rng = np.random.default_rng(seed)
    g = Image.fromarray((rng.random((max(2, ch), max(2, cw))) * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    if blur:
        g = g.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(g, dtype=np.float32) / 255.0


def _mk(rgb, alpha):
    return (Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB"),
            Image.fromarray(np.clip(alpha * 255, 0, 255).astype(np.uint8), "L"))


def _mkadd(rgb):
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def _from_rgba(im):
    return im.convert("RGB"), im.getchannel("A")


def _cached(key, fn):
    if key not in _spr:
        _spr[key] = fn()
    return _spr[key]


def blit(sp, x, y, a=1.0, tl=False):
    """Alpha-paste a sprite centred on (x, y) in layout units (top-left with tl=True)."""
    if a <= 0.004:
        return
    rgb, m = sp
    x0 = int(round(x * S - (0 if tl else rgb.width / 2))); y0 = int(round(y * S - (0 if tl else rgb.height / 2)))
    if a < 0.996:
        m = m.point(lambda v: int(v * a))
    CUR.paste(rgb, (x0, y0), m)


def add(sp, x, y, a=1.0):
    """Add a light sprite (black = nothing) centred on (x, y)."""
    if a <= 0.004:
        return
    img = CUR.img; CUR.d.flush()
    w, h = sp.size; x0 = int(round(x * S - w / 2)); y0 = int(round(y * S - h / 2))
    cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(img.width, x0 + w), min(img.height, y0 + h)
    if cx1 > cx0 and cy1 > cy0:
        s = sp.crop((cx0 - x0, cy0 - y0, cx1 - x0, cy1 - y0))
        if a < 0.996:
            s = s.point(lambda v: int(v * a))
        img.paste(ImageChops.add(img.crop((cx0, cy0, cx1, cy1)), s), (cx0, cy0))
    CUR._open()


def soft(R, col, p=2.0, k=1.0):
    """Round soft light, for glows and sparks."""
    def f():
        rp = R * S; n = int(2 * rp) + 4
        dx, dy = _grid(n, n, n / 2, n / 2, rp)
        g = np.clip(1 - np.sqrt(dx * dx + dy * dy), 0, 1) ** p * k
        return _mkadd(g[..., None] * np.array(col, np.float32))
    return _cached(("soft", R, col, p, k), f)


def halo(R, tint, ext=2.7, strength=0.42, p=2.4):
    def f():
        rp = R * S; n = int(2 * rp * ext) + 4
        dx, dy = _grid(n, n, n / 2, n / 2, rp); r = np.sqrt(dx * dx + dy * dy)
        g = np.clip(1 - (r - 0.95) / (ext - 0.95), 0, 1) ** p * strength
        return _mkadd(g[..., None] * np.array(tint, np.float32))
    return _cached(("halo", R, tint, ext, strength, p), f)


def moon_disc(R, tint, seed=3):
    """A full Moon with limb shading, dark seas, craters and fine grain."""
    def f():
        rp = R * S; n = int(2 * rp) + 4
        dx, dy = _grid(n, n, n / 2, n / 2, rp); r = np.sqrt(dx * dx + dy * dy)
        alpha = np.clip((1 - r) * rp + 0.5, 0, 1)
        z = np.sqrt(np.clip(1 - r * r, 0, 1))
        shade = 0.60 + 0.40 * z ** 0.5
        mar = np.clip((_noise(n, n, 5, 5, seed, rp * 0.16) - 0.48) / 0.22, 0, 1) ** 1.4
        mid = _noise(n, n, 14, 14, seed + 1, rp * 0.02)
        fine = _noise(n, n, 70, 70, seed + 2)
        alb = 0.86 - 0.26 * mar - 0.12 * (mid - 0.5) - 0.07 * (fine - 0.5)
        rng = np.random.default_rng(seed + 3)
        for _ in range(16 if R > 40 else 6):
            ang = rng.uniform(0, 6.283); rr = np.sqrt(rng.uniform(0, 0.72))
            px, py, cr = rr * math.cos(ang), rr * math.sin(ang), rng.uniform(0.03, 0.09)
            q = np.sqrt((dx - px) ** 2 + (dy - py) ** 2) / cr
            alb += -0.07 * np.clip(1 - q, 0, 1) ** 0.7 + 0.06 * np.exp(-((q - 1.0) / 0.25) ** 2)
        q = np.sqrt((dx + 0.12) ** 2 + (dy - 0.55) ** 2)               # one bright young crater with faint rays
        th = np.arctan2(dy - 0.55, dx + 0.12)
        alb += 0.25 * np.exp(-(q / 0.035) ** 2) + 0.025 * np.clip(1 - q / 0.7, 0, 1) * (np.cos(th * 9) > 0.6)
        v = np.clip(alb * shade, 0, 1.12)
        return _mk(v[..., None] * np.array(tint, np.float32), alpha)
    return _cached(("moon", R, tint, seed), f)


def sun_disc(R, tint):
    def f():
        rp = R * S; n = int(2 * rp) + 4
        dx, dy = _grid(n, n, n / 2, n / 2, rp); r = np.sqrt(dx * dx + dy * dy)
        alpha = np.clip((1 - r) * rp + 0.5, 0, 1)
        z = np.sqrt(np.clip(1 - r * r, 0, 1))
        hot = 0.45 * z ** 2                                             # white-hot middle, coloured limb
        rgb = (np.array(tint, np.float32) * (1 - hot[..., None]) + 255 * hot[..., None]) * (0.82 + 0.18 * z)[..., None]
        return _mk(rgb, alpha)
    return _cached(("sun", R, tint), f)


MOONW = (226, 222, 210)
MOONB = (128, 184, 255)
SUNY = (255, 214, 140)
SUNB = (120, 175, 255)


def orb(x, y, R, b, a, kind="moon"):
    """Moon or Sun that turns from its normal colour (b = 0) to blue (b = 1)."""
    if a <= 0.004:
        return
    c0, c1 = (MOONW, MOONB) if kind == "moon" else (SUNY, SUNB)
    disc = moon_disc if kind == "moon" else sun_disc
    st = 0.28 if kind == "moon" else 0.5
    if b < 0.996:
        add(halo(R, c0, strength=st), x, y, a * (1 - b))
    if b > 0.004:
        add(halo(R, c1, strength=st), x, y, a * b)
    if b < 0.996:
        blit(disc(R, c0), x, y, a)
    if b > 0.004:
        blit(disc(R, c1), x, y, a * b)


def moon(d, x, y, R, b, a):
    orb(x, y, R, b, a, "moon")


def haze_band(w, h, seed, col=(172, 178, 206), amax=0.34, fade_x=False):
    """Thin layers of high haze. Periodic across the width (so it can scroll) unless fade_x."""
    def f():
        pw, ph = int(w * S), int(h * S)
        rng = np.random.default_rng(seed)
        X = (np.arange(pw, dtype=np.float32)[None, :] + 0.5) / pw
        Y = np.arange(ph, dtype=np.float32)[:, None] + 0.5
        v = np.zeros((ph, pw), np.float32)
        for _ in range(9):
            yc = rng.uniform(0.12, 0.88) * ph; th = rng.uniform(0.03, 0.09) * ph
            mod = 0.45 + sum(rng.uniform(0.1, 0.3) * np.sin(6.2832 * k * X + rng.uniform(0, 6.283)) for k in range(1, 6))
            yy = yc + 0.05 * ph * np.sin(6.2832 * rng.integers(1, 3) * X + rng.uniform(0, 6.283))
            v += np.exp(-((Y - yy) / th) ** 2) * np.clip(mod, 0, 1) * rng.uniform(0.5, 1.0)
        env = np.sin(np.pi * Y / ph) ** 1.2
        alpha = np.clip(v, 0, 1) * env * amax
        if fade_x:
            alpha *= np.sin(np.pi * X) ** 1.5
        return _mk(np.broadcast_to(np.array(col, np.float32), (ph, pw, 3)), alpha)
    return _cached(("haze", w, h, seed, col, amax, fade_x), f)


def haze(d, T, a, y=1010, h=420, speed=14, seed=11, amax=0.34):
    """Scrolling haze band across the whole width."""
    if a <= 0.004:
        return
    sp = haze_band(W, h, seed, amax=amax)
    off = (speed * T) % W
    blit(sp, off - W, y - h / 2, a, tl=True)
    blit(sp, off, y - h / 2, a, tl=True)


GY0 = 1230                          # top of the ground sprites


def _ridge(x):
    return HZY - 26 * math.sin(x / 170) - 14 * math.sin(x / 61 + 1)


def ground_sprite(kind="trees"):
    """Far hills, near ground with a soft rim, and either pine trees or a small town on top."""
    def f():
        k = 2; pw, ph = W * S * k, (H - GY0) * S * k
        X = lambda x: x * S * k
        Y = lambda y: (y - GY0) * S * k
        im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        far = [(X(x), Y(HZY - 48 - 30 * math.sin(x / 120 + 0.7) - 16 * math.sin(x / 43 + 2))) for x in range(0, W + 1, 4)]
        dr.polygon([(0, ph)] + far + [(pw, ph)], fill=(17, 23, 48, 255))
        dr.line(far, fill=(48, 64, 110, 120), width=2 * S * k)
        near = [(X(x), Y(_ridge(x))) for x in range(0, W + 1, 4)]
        dr.polygon([(0, ph)] + near + [(pw, ph)], fill=GROUND + (255,))
        dr.line(near, fill=(70, 92, 145, 170), width=2 * S * k)
        rng = np.random.default_rng(21)
        if kind == "trees":
            for x in list(rng.uniform(20, 1060, 26)):
                base = _ridge(x) + 4; hgt = rng.uniform(26, 58); wd = hgt * 0.42
                for j in range(3):
                    yb = base - hgt * j * 0.28; yt = yb - hgt * 0.55
                    ww = wd * (1 - 0.25 * j)
                    dr.polygon([(X(x - ww), Y(yb)), (X(x), Y(yt)), (X(x + ww), Y(yb))], fill=GROUND + (255,))
        elif kind == "town":
            x = 120.0
            while x < 930:
                wd = rng.uniform(34, 62); hgt = rng.uniform(34, 74); base = _ridge(x + wd / 2) + 8
                dr.rectangle([X(x), Y(base - hgt), X(x + wd), Y(base + 30)], fill=GROUND + (255,))
                dr.polygon([(X(x - 3), Y(base - hgt)), (X(x + wd / 2), Y(base - hgt - wd * 0.45)),
                            (X(x + wd + 3), Y(base - hgt))], fill=GROUND + (255,))
                if rng.random() < 0.5:
                    cx = x + wd * rng.uniform(0.2, 0.7)
                    dr.rectangle([X(cx), Y(base - hgt - wd * 0.4), X(cx + 7), Y(base - hgt)], fill=GROUND + (255,))
                for _ in range(int(rng.integers(0, 4))):
                    wx = x + rng.uniform(6, wd - 14); wy = base - hgt + rng.uniform(10, hgt - 14)
                    dr.rectangle([X(wx), Y(wy), X(wx + 7), Y(wy + 9)], fill=(255, 196, 110, 230))
                x += wd + rng.uniform(2, 16)
        im = im.resize((W * S, (H - GY0) * S), Image.LANCZOS)
        return _from_rgba(im)
    return _cached(("ground", kind), f)


def ground(d, a, kind="trees"):
    blit(ground_sprite(kind), 0, GY0, a, tl=True)


def horizon_glow(col):
    def f():
        pw, ph = W * S, 420 * S
        Y = (np.arange(ph, dtype=np.float32)[:, None] + 0.5) / ph
        g = np.exp(-((Y - 0.78) / 0.22) ** 2) * 0.55
        return _mkadd(np.broadcast_to(g[..., None], (ph, pw, 1)) * np.array(col, np.float32))
    return _cached(("hglow", col), f)


# ---- Krakatoa: sea, island volcano, ash ----
SEAY = 1300


def sea_sprite():
    def f():
        pw, ph = W * S, (H - SEAY) * S
        Y = (np.arange(ph, dtype=np.float32)[:, None] + 0.5) / ph
        rgb = np.array((14, 22, 48), np.float32) * (1 - Y[..., None]) ** 1.4 + np.array((3, 5, 14), np.float32)
        rgb = np.broadcast_to(rgb, (ph, pw, 3)).copy()
        rng = np.random.default_rng(4); im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
        dr = ImageDraw.Draw(im, "RGBA")
        for _ in range(140):                                          # faint wave glints, flatter far away
            yy = rng.uniform(0, 1) ** 1.6; x = rng.uniform(0, W); ln = 10 + 60 * yy
            dr.line([(x * S, yy * ph), ((x + ln) * S, yy * ph)], fill=(80, 100, 160, int(40 + 50 * yy)), width=max(1, S))
        dr.line([(0, 0), (pw, 0)], fill=(70, 92, 145, 180), width=2 * S)
        return im, Image.new("L", (pw, ph), 255)
    return _cached(("sea",), f)


def reflection(tint):
    """Broken column of moonlight on the water."""
    def f():
        pw, ph = 260 * S, 200 * S
        dx, Y = _grid(pw, ph, pw / 2, 0, 130 * S)
        Y = Y * 130 * S / ph
        width = 0.12 + 0.45 * Y
        stripes = (np.sin(Y * 90 + 3 * np.sin(Y * 23)) > -0.1).astype(np.float32)
        g = np.exp(-(dx / width) ** 2) * stripes * (1 - Y) ** 1.2 * 0.55
        return _mkadd(g[..., None] * np.array(tint, np.float32))
    return _cached(("refl", tint), f)


VOLC = [(70, SEAY + 10), (120, 1284), (150, 1270), (178, 1262), (210, 1236), (236, 1222), (256, 1200), (272, 1186),
        (288, 1193), (312, 1191), (328, 1186), (346, 1198), (370, 1212), (392, 1236), (420, 1250), (446, 1272),
        (480, 1284), (530, SEAY + 10)]


def volcano_sprite():
    def f():
        k = 2; x0, y0, x1, y1 = 40, 1160, 560, SEAY + 16
        pw, ph = (x1 - x0) * S * k, (y1 - y0) * S * k
        m = Image.new("L", (pw, ph), 0)
        ImageDraw.Draw(m).polygon([((x - x0) * S * k, (y - y0) * S * k) for x, y in VOLC], fill=255)
        m = m.resize(((x1 - x0) * S, (y1 - y0) * S), Image.LANCZOS)
        w, h = m.size
        X = (np.arange(w, dtype=np.float32)[None, :] + 0.5) / S + x0
        Yy = (np.arange(h, dtype=np.float32)[:, None] + 0.5) / S + y0
        lit = np.clip((X - 300) / 210, -0.4, 1)                       # moonlit right flank
        gul = 0.5 + 0.5 * np.sin((X - 300) / (Yy - 1150 + 20) * 14)   # gullies running down from the crater
        tex = _noise(w, h, 40, 14, 9)
        v = 0.9 + 0.9 * lit + 0.22 * gul + 0.3 * (tex - 0.5)
        rgb = np.array((34, 32, 50), np.float32) * np.clip(v, 0.4, 2)[..., None]
        top = np.exp(-((Yy - 1188) / 26) ** 2) * np.exp(-((X - 300) / 60) ** 2)
        rgb += top[..., None] * np.array((120, 40, 10), np.float32)  # crater rim lit by the fire
        return _mk(rgb, np.asarray(m, dtype=np.float32) / 255)
    return _cached(("volc",), f)


def lava_sprite():
    def f():
        pw, ph = 480 * S, 200 * S
        im = Image.new("RGB", (pw, ph)); dr = ImageDraw.Draw(im)
        for pts in (((238, 28), (230, 52), (216, 74)), ((254, 28), (262, 50), (276, 70)), ((244, 30), (245, 48))):
            dr.line([(x * S, y * S) for x, y in pts], fill=(200, 70, 25), width=2 * S)
        im = ImageChops.add(im.filter(ImageFilter.GaussianBlur(5 * S)), im.filter(ImageFilter.GaussianBlur(1 * S)))
        return im
    return _cached(("lava",), f)


def puff(r, var, col=(150, 146, 156)):
    """A soft, lumpy cloud ball lit from above."""
    r = max(6, int(round(r / 2)) * 2)
    def f():
        rp = r * S; n = int(2.8 * rp) + 4
        dx, dy = _grid(n, n, n / 2, n / 2, rp)
        nz = _noise(n, n, 6, 6, 31 * var + r, rp * 0.12)
        rr = np.sqrt(dx * dx + dy * dy) * (0.8 + 0.4 * nz)
        alpha = np.clip((1 - rr) / 0.7, 0, 1) ** 1.6
        light = np.clip(0.95 - 0.38 * dy - 0.12 * dx + 0.15 * (nz - 0.5), 0.45, 1.25)
        return _mk(light[..., None] * np.array(col, np.float32), alpha)
    return _cached(("puff", r, var, col), f)


def cloud(var, col=(150, 126, 108)):
    """A long, soft smoke cloud."""
    def f():
        pw, ph = 300 * S, 130 * S
        dx, dy = _grid(pw, ph, pw / 2, ph / 2, 1.0)
        dx, dy = dx / (140 * S), dy / (52 * S)
        nz = _noise(pw, ph, 12, 5, 71 + var, 3 * S)
        rr = np.sqrt(dx * dx + dy * dy) * (0.6 + 0.8 * nz)
        alpha = np.clip((1 - rr) / 0.75, 0, 1) ** 1.8
        light = np.clip(1.0 - 0.3 * dy + 0.2 * (nz - 0.5), 0.6, 1.2)
        return _mk(light[..., None] * np.array(col, np.float32), alpha)
    return _cached(("cloud", var, col), f)


def grain_sprite(R, seed, col=(150, 134, 128)):
    """A rocky grain: lumpy outline, lit from the upper left, with a cool rim light."""
    def f():
        rp = R * S; n = int(2.4 * rp) + 4
        dx, dy = _grid(n, n, n / 2, n / 2, rp)
        th = np.arctan2(dy, dx); rng = np.random.default_rng(seed)
        rad = 1 + sum(rng.uniform(0.02, 0.07) / (1 + 0.3 * k) * np.cos(k * th + rng.uniform(0, 6.283)) for k in range(2, 8))
        q = np.sqrt(dx * dx + dy * dy) / rad
        alpha = np.clip((1 - q) * rp + 0.5, 0, 1)
        z = np.sqrt(np.clip(1 - q * q, 0, 1))
        nx, ny = dx / rad, dy / rad
        bump = _noise(n, n, 18, 18, seed + 1, rp * 0.02) - 0.5
        fine = _noise(n, n, 60, 60, seed + 2) - 0.5
        L = np.array((-0.55, -0.62, 0.56)); L = L / np.linalg.norm(L)
        lam = np.clip(nx * L[0] + ny * L[1] + z * L[2] + 0.5 * bump, 0, 1)
        shade = 0.16 + 0.95 * lam + 0.12 * fine
        rim = np.clip(1 - z, 0, 1) ** 2.5 * np.clip(0.4 + 0.6 * (nx + ny), 0, 1)
        rgb = shade[..., None] * np.array(col, np.float32) + rim[..., None] * np.array(CYAN, np.float32) * 0.55
        return _mk(rgb, alpha)
    return _cached(("grain", R, seed, col), f)


def card_sprite(x0, y0, x1, y1, cells):
    """Calendar card with rounded corners and one rounded square per day."""
    def f():
        k = 2; pw, ph = (x1 - x0) * S * k, (y1 - y0) * S * k
        im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        P = lambda x, y: ((x - x0) * S * k, (y - y0) * S * k)
        dr.rounded_rectangle([P(x0, y0), P(x1 - 1, y1 - 1)], radius=34 * S * k, fill=(14, 20, 46, 215),
                             outline=(70, 95, 150, 255), width=2 * S * k)
        dr.line([P(x0 + 30, y0 + 82), P(x1 - 30, y0 + 82)], fill=(70, 95, 150, 150), width=2 * S * k)
        for cx, cy in cells:
            dr.rounded_rectangle([P(cx - 44, cy - 36), P(cx + 44, cy + 36)], radius=14 * S * k, fill=(255, 255, 255, 14))
        im = im.resize(((x1 - x0) * S, (y1 - y0) * S), Image.LANCZOS)
        return _from_rgba(im)
    return _cached(("card", x0, y0, x1, y1), f)


def ring_sprite(w, h, col, rad=16, width=4):
    def f():
        k = 2; pw, ph = (w + 8) * S * k, (h + 8) * S * k
        im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([4 * S * k, 4 * S * k, (w + 4) * S * k, (h + 4) * S * k], radius=rad * S * k,
                                             outline=col + (255,), width=width * S * k)
        return _from_rgba(im.resize(((w + 8) * S, (h + 8) * S), Image.LANCZOS))
    return _cached(("ring", w, h, col, rad, width), f)


# ---------- scenes ----------
def scene_hook(img, d, T, texts):
    """0-4: a blue Moon rising through a hazy sky."""
    a = win(T, -1.0, T2 + 0.2, 0.2, 0.4)
    if a <= 0.004:
        return
    add(horizon_glow((40, 70, 130)), W / 2, HZY - 250, a)
    moon(d, CX, 1060 - 30 * T, 125, 1.0, a)
    haze(d, T, a, y=1060, h=460, speed=16)
    ground(d, a)
    lbl(texts, "a real blue Moon, as seen after big eruptions", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


MAY1 = (datetime.date(2026, 5, 1).weekday() + 1) % 7      # column of 1 May 2026, Sunday first


def cal_pos(day):
    r, c = divmod(MAY1 + day - 1, 7)
    return 155 + 105 * c, 875 + 86 * r


def scene_saying(img, d, T, texts):
    """4-9: the calendar kind: two full moons in May 2026, the second one called a blue moon."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    blit(card_sprite(92, 708, 848, 1356, tuple(cal_pos(dd) for dd in range(1, 32))), 92, 708,
         a * ss((t + 0.1) / 0.4), tl=True)
    lbl(texts, "MAY 2026", 752, a, WHITE, 40, POP)
    for c, ch in enumerate("SMTWTFS"):
        lbl(texts, ch, 818, a, GREY, 26, POP, x=155 + 105 * c)
    for day in range(1, 32):
        x, y = cal_pos(day)
        da = a * ss((t - 0.1 - 0.025 * day) / 0.3)
        if day in (1, 31):
            ma = a * ss((t - (0.9 if day == 1 else 2.0)) / 0.4)
            moon(d, x, y, 27, 0.0, ma)
            if day == 31:
                blit(ring_sprite(88, 72, GOLD), x, y, ma)
            lbl(texts, str(day), y, da * (1 - ma), WHITE, 30, x=x)
        else:
            lbl(texts, str(day), y, da * 0.85, WHITE, 30, x=x)
    ya = a * ss((t - 2.4) / 0.4)
    lbl(texts, "31 May: a \"blue moon\"", 1392, ya, GOLD, 32, POP, x=330)
    lbl(texts, "the calendar kind: the Moon looks perfectly normal", 1440, ya)
    lbl(texts, "full moons on 1 and 31 May 2026", 1484, a, GREY, 26)


SPK = _r.uniform(0, 1, (14, 3))


def scene_krakatoa(img, d, T, texts):
    """9-15: a volcano throws up ash, the ash spreads into a high layer, and the Moon turns blue."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    b = ss((t - 2.6) / 2.0)
    moon(d, 700, 810, 82, b, a)
    haze(d, T, a * ss((t - 2.0) / 2.0), y=835, h=300, speed=22, seed=13, amax=0.5)
    blit(sea_sprite(), 0, SEAY, a, tl=True)
    add(reflection(MOONW), 700, SEAY + 100, a * (1 - b))
    add(reflection(MOONB), 700, SEAY + 100, a * b)
    fl = 0.8 + 0.12 * math.sin(23 * T) + 0.08 * math.sin(37 * T + 1)
    add(soft(150, (150, 50, 15), 2.2), 300, 1190, a * fl)                    # fire light on the ash
    for k in range(NP):
        age = t - 0.06 * k
        if age <= 0:
            continue
        y = max(840 + 45 * PJ[k], 1185 - 190 * age)
        x = 300 + PJ[k] * 18 + PSP[k] * 75 * max(0.0, age - 1.4)
        blit(puff(16 + 7 * min(age, 5), k % 4), x, y, 0.6 * a * ss(age / 0.3))
    blit(volcano_sprite(), 40, 1160, a, tl=True)
    add(lava_sprite(), 300, 1260, a * fl * 0.6)
    add(soft(46, (255, 140, 60), 1.6), 300, 1186, a * fl)
    for i in range(14):                                                   # glowing cinders
        u = (t * 0.7 + SPK[i, 0]) % 1.0
        vx = (SPK[i, 1] - 0.5) * 220; vy = 260 + 160 * SPK[i, 2]
        sx, sy = 300 + vx * u, 1186 - vy * u + 330 * u * u
        add(soft(5, (255, 170, 80), 1.2), sx, sy, a * (1 - u))
    lbl(texts, "Krakatoa erupts, 1883", 1262, a, WARM, 32, POP, x=730)
    lbl(texts, "its ash spread around the world", 1440, a * ss((t - 1.6) / 0.5))
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


CL = _r.uniform(0, 1, (16, 3))


def scene_smoke(img, d, T, texts):
    """15-21: smoke from Canada drifts over Scotland and the Sun turns blue."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    b = ss((t - 2.2) / 2.2)
    add(horizon_glow(lerp3((110, 70, 40), (40, 70, 130), b)), W / 2, HZY - 250, a)
    orb(CX, 1010, 100, b, a, "sun")
    sa = a * ss((t - 0.4) / 1.4)
    for k in range(16):
        x = (CL[k, 0] * 1400 + 95 * t) % 1400 - 160
        y = 860 + 300 * CL[k, 1]
        blit(cloud(k % 4), x, y, (0.30 + 0.25 * CL[k, 2]) * sa)
    ground(d, a, "town")
    lbl(texts, "smoke drifting in from forest fires in Canada", 770, sa, WARM, 30, POP)
    lbl(texts, "seen from Edinburgh, 26 September 1950", 1440, a)
    lbl(texts, "illustration", 1484, a, GREY, 26)


def wave(d, x0, x1, y, lam, amp, col, a, ph):
    pts = [(x, y - amp * math.sin(6.2832 * (x - x0) / lam - ph)) for x in range(int(x0), int(x1) + 1, 3)]
    line(d, pts, rgba(col, 0.18 * a), 16)
    line(d, pts, rgba(col, 0.35 * a), 9)
    line(d, pts, rgba(lerp3(col, WHITE, 0.35), a), 4)


def scene_grain(img, d, T, texts):
    """21-27: one grain, about a micron wide, beside waves of red and blue light, all to one scale."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    U = 300                                         # layout units per micron
    ga = a * ss((t - 0.2) / 0.5)
    add(soft(230, (30, 60, 110), 2.0), CX, 950, ga)
    blit(grain_sprite(150, 2), CX, 950 + 6 * math.sin(1.3 * T), ga)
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


def iris_sprite():
    def f():
        rp = 24 * S; n = int(2 * rp) + 4
        dx, dy = _grid(n, n, n / 2, n / 2, rp); r = np.sqrt(dx * dx + dy * dy)
        alpha = np.clip((1 - r) * rp + 0.5, 0, 1)
        th = np.arctan2(dy, dx)
        c = np.array((40, 110, 220), np.float32) * (1 - r[..., None]) + np.array(CYAN, np.float32) * r[..., None]
        c *= (0.85 + 0.15 * np.sin(th * 22))[..., None] * (1 - 0.5 * np.clip((r - 0.85) / 0.15, 0, 1))[..., None]
        pup = np.clip((0.36 - r) * rp + 0.5, 0, 1)[..., None]
        c = c * (1 - pup) + np.array((4, 6, 14), np.float32) * pup
        hl = np.clip((0.12 - np.sqrt((dx + 0.3) ** 2 + (dy + 0.32) ** 2)) * rp + 0.5, 0, 1)[..., None]
        return _mk(c * (1 - hl) + 255 * hl, alpha)
    return _cached(("iris",), f)


def eye(d, x, y, a):
    up = [(x + u, y - 34 * math.sin(math.pi * (u + 62) / 124) ** 0.9) for u in range(-62, 63, 4)]
    lo = [(x + u, y + 26 * math.sin(math.pi * (u + 62) / 124) ** 0.9) for u in range(62, -63, -4)]
    poly(d, up + lo, rgba((222, 228, 240), a))
    blit(iris_sprite(), x, y - 3, a)
    line(d, up, rgba(WHITE, a), 4)
    line(d, lo + [up[0]], rgba((180, 190, 215), a), 3)


def scene_scatter(img, d, T, texts):
    """27-33: moonlight passes the grains: red is thrown aside, blue gets through, the Moon looks blue."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    b = ss((t - 3.0) / 2.0)
    moon(d, MX, MY, 70, b, a)
    mx, my = (MX + EX) / 2, (MY + EY) / 2
    add(soft(190, (40, 40, 60), 1.6), mx, my, a)
    for i in range(NG):
        gx = mx + GR[i] * math.cos(GA[i]) + 5 * math.sin(0.8 * T + i)
        gy = my + 0.8 * GR[i] * math.sin(GA[i]) + 5 * math.cos(0.7 * T + 2 * i)
        blit(grain_sprite(7, 3 + i % 4), gx, gy, 0.95 * a)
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
            vx, vy = ux, uy
            x, y = MX + ux * s * L, MY + uy * s * L
            al = a * min(1.0, 8 * s, 8 * (1 - s))
        line(d, [(x - vx * 46, y - vy * 46), (x, y)], rgba(col, 0.35 * al), 6)
        add(soft(20, col, 2.0, 0.6), x, y, al)
        circ(d, x, y, 6, fill=rgba(lerp3(col, WHITE, 0.5), al))
    eye(d, EX, EY, a)
    lbl(texts, "white moonlight", MY - 100, a, WHITE, 30, POP, x=MX + 30)
    lbl(texts, "red thrown aside", my + 170, a * ss((t - 1.6) / 0.4), (255, 150, 140), 30, POP, x=mx - 190)
    lbl(texts, "blue gets through", EY + 62, a * ss((t - 2.4) / 0.4), (150, 190, 255), 30, POP, x=EX - 40)
    lbl(texts, "so the Moon looks blue", 1440, a * b)
    lbl(texts, "illustration · not to scale", 1484, a, GREY, 26)


def scene_end(img, d, T, texts):
    """33-39: the two kinds side by side: the calendar blue moon (white) and a truly blue Moon."""
    a = ss((T - T7 + 0.1) / 0.4)
    if a <= 0.004 or T < 20:
        return
    add(horizon_glow((40, 70, 130)), W / 2, HZY - 250, a)
    moon(d, 250, 1000, 100, 0.0, a)
    moon(d, 690, 1000, 100, 1.0, a)
    blit(haze_band(380, 320, 17, amax=0.42, fade_x=True), 690 + 10 * math.sin(0.5 * T), 1010, a * 0.9)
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
