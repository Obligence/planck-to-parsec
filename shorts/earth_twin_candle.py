#!/usr/bin/env python3
"""Finding another Earth is like spotting a candle on the Moon. Three ways and the precision each needs:
the shadow (Earth dims the Sun by 84 parts per million, NASA/JPL; Kepler's precision "like a flea creeping across a
car headlight", NASA), the wobble (Earth moves the Sun at 9 cm/s; ESPRESSO's requirement is 10 cm/s), and a photo
(an Earth twin at 10 parsecs, about 33 light-years, is about magnitude 30, and one candle, about 1 candela, at the Moon's
384,400 km gives about 7e-18 lux, about magnitude 29 with 1 lux = magnitude -14.2; the planet sits beside a star about
10 billion times brighter, so a coronagraph must reach a contrast of 1e-10, the goal of the planned Habitable Worlds
Observatory). Ends with a viewer question.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 earth_twin_candle.py preview 0 6.4 12      -> frame_<t>.png files
  python3 earth_twin_candle.py render 0 42 out.mp4   -> renders that time range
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
    (0.0, 5.0, None, "Finding another Earth: | a *candle on the Moon*"),
    (5.0, 12.0, "1 · THE SHADOW", "It dims its star by | *84 parts per million*"),
    (12.0, 18.0, "2 · THE WOBBLE", "It tugs the Sun | at *9 cm per second*"),
    (18.0, 25.0, "3 · THE PHOTO", "As faint as | a *candle on the Moon*"),
    (25.0, 31.0, "THE REAL PROBLEM", "Its star is | *10 billion times brighter*"),
    (31.0, 38.0, "THE GOAL", "Hide the star to | *1 part in 10 billion*"),
    (38.0, 42.0, "@question", "*What would you hope | to see on another Earth?*"),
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
    rng = np.random.default_rng(7)
    y = np.linspace(0, 1, H * S)[:, None, None]
    col = np.array([9, 13, 32]) * (1 - y) + np.array([2, 3, 10]) * y
    img = Image.fromarray(np.repeat(col, W * S, axis=1).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)
    for _ in range(520):
        x, yy = int(rng.integers(0, W * S)), int(rng.integers(0, H * S))
        b = int(rng.integers(70, 230)); r = int(rng.choice([1, 1, 1, 2, 2, 3]))
        c = [(b, b, b), (int(b * .8), int(b * .9), b), (b, int(b * .9), int(b * .75))][int(rng.integers(0, 3))]
        d.ellipse([x - r, yy - r, x + r, yy + r], fill=c)
    return img


def make_earth(R):
    n = 2 * R * S
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx - n / 2 + .5) / (n / 2); y = (yy - n / 2 + .5) / (n / 2)
    r = np.sqrt(x * x + y * y); z = np.sqrt(np.clip(1 - r * r, 0, 1))
    L = np.array([-0.55, -0.5, 0.67]); L = L / np.linalg.norm(L)
    lam = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
    land = (np.sin(5 * x + 1) + np.sin(7 * y + 2) + np.sin(4 * x - 6 * y)) > 1.15
    base = np.where(land[..., None], np.array([70, 160, 95]), np.array([35, 105, 225]))
    rgb = base * (0.12 + 0.98 * lam)[..., None]
    a = np.clip((1 - r) * n / 4, 0, 1) * 255
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8), "RGBA")


def make_sun(R):
    """Limb-darkened Sun disc as an RGBA sprite (radius R layout units)."""
    n = 2 * R * S
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx - n / 2 + .5) / (n / 2); y = (yy - n / 2 + .5) / (n / 2)
    r = np.sqrt(x * x + y * y); mu = np.sqrt(np.clip(1 - r * r, 0, 1))
    I = 0.42 + 0.58 * mu ** 0.6
    rng = np.random.default_rng(3)
    gran = (np.sin(37 * x + 3 * np.sin(11 * y)) * np.sin(41 * y + 2 * np.sin(13 * x))) * 0.035
    I = I * (1 + gran)
    c_in, c_out = np.array([255, 246, 214]), np.array([255, 150, 50])
    t = (1 - mu)[..., None] ** 0.8
    rgb = (c_in * (1 - t) + c_out * t) * I[..., None]
    a = np.clip((1 - r) * n / 3, 0, 1) * 255
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8), "RGBA")


def make_halo(R):
    n = int(2 * R * 1.9) * S
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.sqrt((xx - n / 2) ** 2 + (yy - n / 2) ** 2) / (R * S)
    g = np.clip(np.exp(-(r - 1.0) / 0.22) * (r > 0.98), 0, 1) * 0.55
    rgb = np.zeros((n, n, 3)) + np.array([255, 170, 70])
    return Image.fromarray(np.dstack([rgb, g * 255]).astype(np.uint8), "RGBA")




def make_tinted_sun(R):
    """The Sun sprite with a Doppler tint: left half approaching (blue), right half receding (red)."""
    base = np.asarray(make_sun(R)).astype(np.float64)
    n = base.shape[0]
    x = (np.arange(n) - n / 2 + .5) / (n / 2)
    blue, red = np.array([120, 170, 255]), np.array([255, 90, 70])
    w = np.clip(np.abs(x) * 1.6, 0, 1)[None, :, None] * 0.9
    tint = np.where((x < 0)[None, :, None], blue, red)
    rgb = base[..., :3] * (1 - w) + tint * w * (base[..., :3].mean(axis=2, keepdims=True) / 255) * 0.95
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), base[..., 3]]).astype(np.uint8), "RGBA")


def make_giant(R):
    """A banded gas giant (illustration), lit from the left."""
    n = 2 * R * S
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx - n / 2 + .5) / (n / 2); y = (yy - n / 2 + .5) / (n / 2)
    r = np.sqrt(x * x + y * y); z = np.sqrt(np.clip(1 - r * r, 0, 1))
    L = np.array([-0.6, -0.35, 0.72]); L = L / np.linalg.norm(L)
    lam = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
    band = 0.5 + 0.5 * np.sin(11 * y + 0.6 * np.sin(5 * x + 2 * y))
    c1, c2 = np.array([215, 150, 95]), np.array([150, 85, 60])
    rgb = (c1 * band[..., None] + c2 * (1 - band[..., None])) * (0.10 + 0.95 * lam)[..., None]
    a = np.clip((1 - r) * n / 4, 0, 1) * 255
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8), "RGBA")






def make_moon(R):
    n = 2 * R * S
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx - n / 2 + .5) / (n / 2); y = (yy - n / 2 + .5) / (n / 2)
    r = np.sqrt(x * x + y * y); z = np.sqrt(np.clip(1 - r * r, 0, 1))
    L = np.array([-0.45, -0.35, 0.82]); L = L / np.linalg.norm(L)
    lam = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
    rng = np.random.default_rng(11)
    alb = 0.78 + 0.08 * np.sin(6 * x + 2) * np.sin(5 * y + 1)
    for _ in range(40):                                   # dark maria and craters
        cx_, cy_ = rng.uniform(-0.8, 0.8, 2); rr = rng.uniform(0.04, 0.22)
        dd = np.sqrt((x - cx_) ** 2 + (y - cy_) ** 2)
        alb = alb - 0.16 * np.exp(-(dd / rr) ** 4) * rng.uniform(0.4, 1.0)
    rgb = np.array([200, 200, 205]) * (alb * (0.08 + 0.95 * lam))[..., None]
    a = np.clip((1 - r) * n / 3, 0, 1) * 255
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8), "RGBA")


def make_glare(R):
    """A star's glare: bright core, wide soft halo and four diffraction spikes."""
    n = int(2 * R) * S
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx - n / 2) / (R * S); y = (yy - n / 2) / (R * S)
    r = np.sqrt(x * x + y * y) + 1e-6
    g = np.exp(-r / 0.05) + 0.55 * np.exp(-r / 0.18) + 0.25 * np.exp(-r / 0.5)
    g += 0.35 * (np.exp(-np.abs(x) / 0.012) + np.exp(-np.abs(y) / 0.012)) * np.exp(-r / 0.6)
    g = np.clip(g, 0, 1) * np.clip((1 - r) / 0.2, 0, 1)
    rgb = np.zeros((n, n, 3)) + np.array([255, 244, 220])
    return Image.fromarray(np.dstack([rgb, g * 255]).astype(np.uint8), "RGBA")


BG = make_bg()
SUN_R, SUN_C = 250, (540, 960)
SUN, SUN_HALO = make_sun(SUN_R), make_halo(SUN_R)
SUN_S, SUN_S_HALO = make_sun(40), make_halo(40)
MOON_R = 260
MOON, MOON_SM = make_moon(MOON_R), make_moon(130)
GLARE = make_glare(520)
EARTH_R = 130
EARTH = make_earth(EARTH_R)


def paste2x(img, sp, cx, cy, alpha):
    if alpha <= 0.004:
        return
    m = sp.getchannel("A")
    if alpha < 0.996:
        m = m.point(lambda v: int(v * alpha))
    CUR.paste(sp, (int(cx * S - sp.width / 2), int(cy * S - sp.height / 2)), m)


def arrow(d, x0, y0, x1, y1, col, a, w=5, head=22):
    line(d, [(x0, y0), (x1, y1)], rgba(col, a), w)
    L = math.hypot(x1 - x0, y1 - y0) or 1
    tx, ty = (x1 - x0) / L, (y1 - y0) / L; nx, ny = -ty, tx
    line(d, [(x1 - head * tx + 0.6 * head * nx, y1 - head * ty + 0.6 * head * ny), (x1, y1),
             (x1 - head * tx - 0.6 * head * nx, y1 - head * ty - 0.6 * head * ny)], rgba(col, a), w)


def candle(d, x, y, T, a, s=1.0):
    """A tiny flickering candle flame with a warm glow."""
    f = 1 + 0.12 * math.sin(17 * T) + 0.08 * math.sin(29 * T + 1)
    for k, al in ((26, .10), (16, .20), (9, .45)):
        circ(d, x, y - 4 * s, k * s * f, fill=rgba((255, 190, 90), al * a))
    circ(d, x, y - 3 * s, 4.5 * s * f, fill=rgba((255, 240, 200), a))
    circ(d, x, y - 7 * s * f, 2.8 * s, fill=rgba((255, 250, 230), a))


def ring_marker(d, x, y, r, a, col=CYAN, T=0.0):
    circ(d, x, y, r + 3 * math.sin(4 * T), outline=rgba(col, a), width=3)


T_SHADOW, T_WOBBLE, T_PHOTO, T_GLARE, T_GOAL, T_Q = 5.0, 12.0, 18.0, 25.0, 31.0, 38.0


def scene_hook(img, d, T, texts):
    """0 - 5: the Moon, and a single candle on it."""
    a = win(T, -1.0, T_SHADOW + 0.1, 0.2, 0.45)
    if a <= 0.004:
        return
    z = 1 + 0.04 * ss(T / 5.0)
    cx, cy = 540, 1000
    paste2x(img, MOON, cx, cy, a)
    kx, ky = cx + 70 * z, cy - 40 * z
    candle(d, kx, ky, T, a, 1.3)
    ring_marker(d, kx, ky - 4, 44, 0.9 * a, CYAN, T)
    line(d, [(kx + 32, ky - 36), (kx + 140, ky - 170)], rgba(CYAN, 0.9 * a), 3)
    texts.append((label_sprite("1 candle", POP, 44, CYAN), kx + 200, ky - 205, a))
    texts.append((label_sprite("candle enlarged · illustration", size=28, fill=GREY), 540, 690, a))


def scene_shadow(img, d, T, texts):
    """5 - 12: method 1: the transit dip, 84 parts per million."""
    a = win(T, T_SHADOW - 0.1, T_WOBBLE + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    u = clamp((T - (T_SHADOW + 0.2)) / 6.2)
    px = lerp(cx - SUN_R - 60, cx + SUN_R + 60, u)
    circ(d, px, cy, 16, fill=rgba((4, 6, 16), a))
    x0, x1, y0, y1 = 130, 950, 1300, 1420
    line(d, [(x0, y0 - 20), (x0, y1)], rgba(GREY, 0.5 * a), 2); line(d, [(x0, y1), (x1, y1)], rgba(GREY, 0.5 * a), 2)
    texts.append((label_sprite("brightness", size=28, fill=GREY), x0 + 80, y0 - 42, a))

    def fn(v):
        dd = abs(lerp(cx - SUN_R - 60, cx + SUN_R + 60, v) - cx)
        return 1.0 if dd < SUN_R - 16 else (0.0 if dd > SUN_R + 16 else ss((SUN_R + 16 - dd) / 32))
    pts = [(lerp(x0 + 10, x1 - 10, i / 200), y0 + 70 * fn(i / 200)) for i in range(int(200 * u) + 1)]
    if len(pts) > 1:
        line(d, pts, rgba(CYAN, a), 5)
    texts.append((label_sprite("-0.0084%", POP, 50, GOLD), 540, y0 + 140, ss((T - (T_SHADOW + 2.5)) / 0.4) * a))
    texts.append((label_sprite("NASA: like a flea crossing a car headlight", size=30, fill=GREY), 540, 690,
                  ss((T - (T_SHADOW + 3.4)) / 0.4) * a))


def scene_wobble(img, d, T, texts):
    """12 - 18: method 2: Earth tugs the Sun back and forth at 9 cm/s; the Sun's light shifts colour."""
    a = win(T, T_WOBBLE - 0.1, T_PHOTO + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    cx, cy, Ro = 540, 960, 300
    ang = 0.9 * (T - T_WOBBLE)
    sx, sy = cx - 34 * math.cos(ang), cy - 34 * math.sin(ang)       # the Sun circles the common centre
    for i in range(0, 120, 2):
        t0, t1 = 2 * math.pi * i / 120, 2 * math.pi * (i + 1) / 120
        line(d, [(cx + Ro * math.cos(t0), cy + Ro * math.sin(t0)), (cx + Ro * math.cos(t1), cy + Ro * math.sin(t1))],
             rgba(GREY, 0.4 * a), 2)
    paste2x(img, SUN_S_HALO, sx, sy, a); paste2x(img, SUN_S, sx, sy, a)
    ex, ey = cx + Ro * math.cos(ang), cy + Ro * math.sin(ang)
    circ(d, ex, ey, 22, fill=rgba((120, 190, 255), 0.25 * a)); circ(d, ex, ey, 14, fill=rgba((60, 140, 240), a))
    texts.append((label_sprite("Earth", size=30, fill=GREY), ex, ey - 46, a))
    # spectrum strip with one dark line sliding back and forth
    by = 1380; bx0, bx1 = 180, 900
    for i in range(60):
        u = i / 60
        c = (int(lerp(255, 120, u)), int(lerp(110, 170, u) + 60 * math.sin(math.pi * u)), int(lerp(80, 255, u)))
        rect(d, lerp(bx0, bx1, u), by - 24, lerp(bx0, bx1, (i + 1) / 60) + 1, by + 24, fill=rgba(c, 0.85 * a))
    lx = 540 + 26 * math.sin(ang)
    rect(d, lx - 5, by - 24, lx + 5, by + 24, fill=rgba((5, 5, 12), a))
    texts.append((label_sprite("Sun: 9 cm/s", POP, 46, GOLD), sx, sy + 90, ss((T - (T_WOBBLE + 0.8)) / 0.4) * a))
    texts.append((label_sprite("ESPRESSO was built to sense about 10 cm/s", size=30, fill=WHITE), 540, by + 66,
                  ss((T - (T_WOBBLE + 2.2)) / 0.4) * a))
    texts.append((label_sprite("motion and shift hugely exaggerated", size=28, fill=GREY), 540, 690, a))


def scene_photo(img, d, T, texts):
    """18 - 25: method 3: a photo. An Earth twin near a nearby star is about as faint as a candle on the Moon."""
    a = win(T, T_PHOTO - 0.1, T_GLARE + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    mx, my = 540, 850
    paste2x(img, MOON_SM, mx, my, a)
    candle(d, mx + 30, my - 20, T, a, 0.9)
    ring_marker(d, mx + 30, my - 22, 30, 0.9 * a, CYAN, T)
    texts.append((label_sprite("candle on the Moon", POP, 38, CYAN), mx, my + 165, a))
    b = ss((T - (T_PHOTO + 1.4)) / 0.5) * a
    texts.append((label_sprite("about as faint as", POP, 40, GOLD), 540, 1140, b))
    c = ss((T - (T_PHOTO + 2.2)) / 0.5) * a
    px, py = 540, 1290
    circ(d, px, py, 6, fill=rgba((150, 200, 255), c))
    ring_marker(d, px, py, 30, 0.9 * c, CYAN, T)
    texts.append((label_sprite("an Earth twin 33 light-years away", POP, 38, CYAN), 540, py + 70, c))
    texts.append((label_sprite("both about magnitude 29 to 30 · illustration", size=28, fill=GREY), 540, 690, a))


def scene_glare(img, d, T, texts):
    """25 - 31: the real problem: the star right beside it is 10 billion times brighter."""
    a = win(T, T_GLARE - 0.1, T_GOAL + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    sx, sy = 540, 1000
    g = ss((T - T_GLARE) / 1.6)
    paste2x(img, GLARE, sx, sy, a * (0.25 + 0.75 * g))
    px, py = sx + 190, sy - 60
    circ(d, px, py, 6, fill=rgba((150, 200, 255), a))
    ring_marker(d, px, py, 30, 0.9 * a * (1 - 0.6 * g), CYAN, T)
    texts.append((label_sprite("10,000,000,000 x brighter", POP, 50, GOLD), 540, 1420, ss((T - (T_GLARE + 1.4)) / 0.4) * a))
    texts.append((label_sprite("the planet is lost in the glare · illustration", size=28, fill=GREY), 540, 690, a))


def scene_goal(img, d, T, texts):
    """31 - 38: a coronagraph hides the star; the planet appears."""
    a = win(T, T_GOAL - 0.1, T_Q + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    sx, sy = 540, 1000
    k = ss((T - (T_GOAL + 0.6)) / 1.6)
    paste2x(img, GLARE, sx, sy, a * (1 - 0.92 * k))
    circ(d, sx, sy, 150, fill=rgba((3, 4, 12), a * k))
    circ(d, sx, sy, 150, outline=rgba(GREY, 0.5 * a * k), width=3)
    px, py = sx + 190, sy - 60
    pa = a * (0.4 + 0.6 * k)
    circ(d, px, py, 16 * k + 6, fill=rgba((120, 190, 255), 0.25 * pa))
    circ(d, px, py, 7, fill=rgba((170, 215, 255), pa))
    texts.append((label_sprite("another Earth", POP, 42, CYAN), px + 70, py - 70, ss((T - (T_GOAL + 2.0)) / 0.5) * a))
    texts.append((label_sprite("star blocked: 1 part in 10 billion", POP, 42, GOLD), 540, 1420, ss((T - (T_GOAL + 1.2)) / 0.4) * a))
    texts.append((label_sprite("coronagraph · goal of NASA's planned Habitable Worlds Observatory", size=26, fill=GREY),
                  540, 690, a))


def scene_question(img, d, T, texts):
    """38 - end: an Earth-like world, and the question."""
    a = win(T, T_Q - 0.1, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    cx, cy = 540, 1080
    circ(d, cx, cy, EARTH_R + 9, outline=rgba((120, 190, 255), 0.35 * a), width=8)
    paste2x(img, EARTH, cx, cy, a)
    texts.append((label_sprite("illustration", size=28, fill=GREY), cx, cy + EARTH_R + 70, a))


SCENES = (scene_hook, scene_shadow, scene_wobble, scene_photo, scene_glare, scene_goal, scene_question)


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
