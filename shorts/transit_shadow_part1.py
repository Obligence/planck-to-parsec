#!/usr/bin/env python3
"""Reading a Shadow, Part 1/3: aliens could find Earth from a 0.008% dip. Seen edge-on, Earth crosses the Sun once a
year and dims it by 84 parts per million (NASA/JPL). The depth gives the size (Earth is 1/109 of the Sun's width), the
time between dips gives the year (365 days), Kepler's law turns the year into a distance (150 million km), and the orbit
gives the speed (30 km/s, NASA Earth fact sheet). Ends with a teaser for Part 2 (the atmosphere) and a viewer question.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 transit_shadow_part1.py preview 0 6.4 12      -> frame_<t>.png files
  python3 transit_shadow_part1.py render 0 38 out.mp4   -> renders that time range
All text and timings live in CAPTIONS and the scene functions below.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 38.0            # layout units; output is W*S x H*S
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
    (0.0, 4.5, None, "Aliens could find Earth | from a *0.008%* dip"),
    (4.5, 9.5, "SEEN EDGE-ON", "Once a year, Earth | *dims the Sun*"),
    (9.5, 14.5, "THE DEPTH", "Depth gives *size:* | *1/109* of the Sun's width"),
    (14.5, 19.0, "THE GAPS", "Time between dips: | a *365-day* year"),
    (19.0, 24.0, "KEPLER'S LAW", "Year gives distance: | *150 million km*"),
    (24.0, 28.0, "THE SPEED", "*30 km* every *second*"),
    (28.0, 34.0, "PART 1/3", "One shadow, | *a whole world*"),
    (34.0, 38.0, "@question", "*Would you want | aliens to find us?*"),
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


BG = make_bg()
SUN_R, SUN_C = 270, (540, 990)
SUN_SMALL_R = 48
SUN, SUN_HALO = make_sun(SUN_R), make_halo(SUN_R)
SUN_S, SUN_S_HALO = make_sun(SUN_SMALL_R), make_halo(SUN_SMALL_R)
EARTH_R = 120
EARTH = make_earth(EARTH_R)


def paste2x(img, sp, cx, cy, alpha):
    if alpha <= 0.004:
        return
    m = sp.getchannel("A")
    if alpha < 0.996:
        m = m.point(lambda v: int(v * alpha))
    CUR.paste(sp, (int(cx * S - sp.width / 2), int(cy * S - sp.height / 2)), m)


# ---------- light curve ----------
def covered(px, rp, R=SUN_R, cx=SUN_C[0]):
    """Fraction of the full dip for a planet at x = px crossing the Sun's middle (smooth in and out)."""
    dd = abs(px - cx)
    if dd >= R + rp:
        return 0.0
    if dd <= R - rp:
        return 1.0
    return ss((R + rp - dd) / (2 * rp))


def curve(d, x0, x1, y0, depth, fn, prog, col, a, width=5):
    """Draw a brightness curve fn(u) in [0, 1] (1 = full dip) from u = 0 to u = prog."""
    if a <= 0.004 or prog <= 0:
        return None
    n = 240; pts = []
    for i in range(int(n * prog) + 1):
        u = i / n
        pts.append((lerp(x0, x1, u), y0 + depth * fn(u)))
    if len(pts) > 1:
        line(d, pts, rgba(col, a), width)
    return pts[-1]


def axes(d, x0, x1, y0, y1, a, texts):
    line(d, [(x0, y0 - 20), (x0, y1)], rgba(GREY, 0.5 * a), 2)
    line(d, [(x0, y1), (x1, y1)], rgba(GREY, 0.5 * a), 2)
    texts.append((label_sprite("brightness", size=28, fill=GREY), x0 + 80, y0 - 42, a))
    texts.append((label_sprite("time", size=28, fill=GREY), x1 - 40, y1 + 30, a))


# ---------- scenes ----------
T_SIZE, T_YEAR, T_DIST, T_SPEED, T_PAY, T_Q = 9.5, 14.5, 19.0, 24.0, 28.0, 34.0
PX0, PX1, PT0, PT1 = SUN_C[0] - SUN_R - 70, SUN_C[0] + SUN_R + 70, 0.0, 8.6   # transit path and timing
PR = 18   # planet radius in the transit (enlarged)


def planet_x(T):
    return lerp(PX0, PX1, clamp((T - PT0) / (PT1 - PT0)))


def draw_planet(d, x, y, r, a):
    circ(d, x, y, r + 1.5, fill=rgba((4, 6, 16), a))


def scene_transit(img, d, T, texts):
    """0 - 9.5: a planet crosses the Sun and the light curve dips beneath it."""
    a = win(T, -1.0, T_SIZE + 0.1, 0.2, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    px = planet_x(T)
    draw_planet(d, px, cy, PR, a)
    # light curve panel
    x0, x1, y0, y1 = 130, 950, 1340, 1470
    axes(d, x0, x1, y0, y1, a, texts)
    prog = clamp((T - PT0) / (PT1 - PT0))
    fn = lambda u: covered(lerp(PX0, PX1, u), PR)
    head = curve(d, x0 + 10, x1 - 10, y0, 80, fn, prog, CYAN, a)
    if head and prog < 1:
        circ(d, head[0], head[1], 9, fill=rgba(WHITE, a))
    adip = win(T, 3.2, T_SIZE + 0.1, 0.5, 0.4) * a
    texts.append((label_sprite("-84 parts per million", POP, 40, GOLD), 540, y0 + 125, adip))
    texts.append((label_sprite("planet and dip enlarged", size=28, fill=GREY), 540, 690, win(T, 1.0, T_SIZE, 0.6, 0.4)))


def scene_size(img, d, T, texts):
    """9.5 - 14.5: the planet at its true size: 1/109 of the Sun's width."""
    a = win(T, T_SIZE - 0.2, T_YEAR + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    k = ss((T - (T_SIZE + 0.6)) / 1.6)
    r = lerp(PR, SUN_R / 109.2, k)
    draw_planet(d, cx, cy, r, a)
    ar = k * a
    circ(d, cx, cy, 26 + 4 * math.sin(4 * T), outline=rgba((10, 14, 40), 0.85 * ar), width=4)
    line(d, [(cx, cy - 32), (cx, cy - SUN_R - 30)], rgba((10, 14, 40), 0.85 * ar), 4)
    line(d, [(cx, cy - SUN_R - 30), (cx, cy - SUN_R - 70)], rgba(CYAN, ar), 4)
    texts.append((label_sprite("Earth, to scale", POP, 44, CYAN), cx, cy - SUN_R - 105, ar))
    # width bar under the Sun
    by = cy + SUN_R + 60
    ab = ss((T - (T_SIZE + 1.2)) / 0.6) * a
    line(d, [(cx - SUN_R, by), (cx + SUN_R, by)], rgba(WHITE, ab), 3)
    for xx in (cx - SUN_R, cx + SUN_R):
        line(d, [(xx, by - 16), (xx, by + 16)], rgba(WHITE, ab), 3)
    texts.append((label_sprite("Sun: 109 Earths wide", size=34, fill=WHITE), cx, by + 44, ab))


def scene_year(img, d, T, texts):
    """14.5 - 19: two dips a year apart."""
    a = win(T, T_YEAR - 0.1, T_DIST + 0.1, 0.45, 0.4)
    if a <= 0.004:
        return
    x0, x1, y0, y1 = 110, 970, 900, 1180
    axes(d, x0, x1, y0, y1, a, texts)
    u1, u2, w = 0.22, 0.78, 0.035

    def fn(u):
        return max(ss(1 - abs(u - u1) / w), ss(1 - abs(u - u2) / w))
    prog = ss((T - T_YEAR) / 1.8)
    head = curve(d, x0 + 10, x1 - 10, y0, 160, fn, prog, CYAN, a, 6)
    if head and prog < 1:
        circ(d, head[0], head[1], 10, fill=rgba(WHITE, a))
    ab = ss((T - (T_YEAR + 1.8)) / 0.4) * a
    xa, xb, by = lerp(x0 + 10, x1 - 10, u1), lerp(x0 + 10, x1 - 10, u2), y1 + 110
    line(d, [(xa, by), (xb, by)], rgba(GOLD, ab), 4)
    for xx in (xa, xb):
        line(d, [(xx, y0 + 170), (xx, by + 18)], rgba(GOLD, 0.6 * ab), 2)
    texts.append((label_sprite("365 days", POP, 56, GOLD), 540, by + 56, ab))
    texts.append((label_sprite("dips enlarged", size=28, fill=GREY), 540, 690, a))


def scene_orbit(img, d, T, texts):
    """19 - 28: the orbit: 150 million km out, 30 km every second."""
    a = win(T, T_DIST - 0.1, T_PAY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    cx, cy, Ro = 540, 1080, 340
    paste2x(img, SUN_S_HALO, cx, cy, a); paste2x(img, SUN_S, cx, cy, a)
    n = 120
    for i in range(0, n, 2):
        t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        line(d, [(cx + Ro * math.cos(t0), cy + Ro * math.sin(t0)), (cx + Ro * math.cos(t1), cy + Ro * math.sin(t1))],
             rgba(GREY, 0.45 * a), 2)
    ang = -math.pi * 0.5 + 0.42 * (T - T_DIST)
    ex, ey = cx + Ro * math.cos(ang), cy + Ro * math.sin(ang)
    # radius line and label
    ar = win(T, T_DIST + 0.6, T_SPEED + 0.2, 0.5, 0.4) * a
    line(d, [(cx, cy), (ex, ey)], rgba(GOLD, ar), 3)
    texts.append((label_sprite("150 million km", POP, 46, GOLD), cx, cy + 120, ar))
    # trail and velocity arrow
    av = ss((T - (T_SPEED + 0.2)) / 0.5) * a
    for k in range(18):
        ta = ang - 0.02 * (k + 1)
        circ(d, cx + Ro * math.cos(ta), cy + Ro * math.sin(ta), 9 - 0.4 * k, fill=rgba(CYAN, av * (0.55 - 0.03 * k)))
    tx, ty = -math.sin(ang), math.cos(ang)
    hx, hy = ex + 150 * tx, ey + 150 * ty
    line(d, [(ex + 26 * tx, ey + 26 * ty), (hx, hy)], rgba(GOLD, av), 6)
    nx, ny = -ty, tx
    line(d, [(hx - 30 * tx + 18 * nx, hy - 30 * ty + 18 * ny), (hx, hy), (hx - 30 * tx - 18 * nx, hy - 30 * ty - 18 * ny)],
         rgba(GOLD, av), 6)
    texts.append((label_sprite("30 km/s", POP, 52, GOLD), cx, cy + 120, av))
    circ(d, ex, ey, 26, fill=rgba((120, 190, 255), 0.25 * a))
    circ(d, ex, ey, 17, fill=rgba((60, 140, 240), a))
    texts.append((label_sprite("Earth", size=32, fill=GREY), ex + 70 * (1 if ex < 800 else -1), ey - 46, a))
    texts.append((label_sprite("sizes not to scale", size=28, fill=GREY), 540, 690, a))


TAGS = (("SIZE", -1, 0), ("YEAR", 1, 0), ("DISTANCE", -1, 1), ("SPEED", 1, 1))


def scene_payoff(img, d, T, texts):
    """28 - 34: one shadow gave all four answers; teaser for Part 2."""
    a = win(T, T_PAY - 0.1, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    px = lerp(cx - 120, cx + 120, clamp((T - T_PAY) / (T_Q - T_PAY)))
    draw_planet(d, px, cy, PR, a)
    for i, (tag, sx, row) in enumerate(TAGS):
        at = ss((T - (T_PAY + 0.6 + 0.45 * i)) / 0.35) * a
        x = cx + sx * 330; y = cy - 210 + row * 420
        texts.append((label_sprite(tag, POP, 50, GOLD, spacing=3), x if 150 < x < 930 else (190 if sx < 0 else 890), y, at))
    at = ss((T - (T_PAY + 3.0)) / 0.5) * a
    texts.append((label_sprite("TOMORROW · PART 2/3 · ITS AIR", INT, 34, CYAN, spacing=3), 540, cy + SUN_R + 110, at))


def scene_question(img, d, T, texts):
    """34 - end: Earth, seen from outside, and the question."""
    a = win(T, T_Q - 0.1, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    cx, cy = 540, 1090
    z = ss((T - T_Q) / 3.5)
    circ(d, cx, cy, EARTH_R + 9, outline=rgba((120, 190, 255), 0.35 * a), width=8)
    paste2x(img, EARTH, cx, cy, a)
    texts.append((label_sprite("Reading a Shadow · Part 1/3", size=30, fill=GREY), 540, cy + EARTH_R + 90, a * z))


SCENES = (scene_transit, scene_size, scene_year, scene_orbit, scene_payoff, scene_question)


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
        al = win(T, t0 if t0 > 0 else -1.0, t1 if t1 < DUR else DUR + 5, 0.3, 0.25)   # first caption is there from frame one
        if al <= 0:
            continue
        rise = (1 - ss((T - t0) / 0.3)) * 16 if t0 > 0 else 0
        big = kick == "@question"
        if kick and not big:
            put(out, label_sprite(kick, INT, 38, CYAN, spacing=5), 540, 250 + rise, al)
        put(out, caption_sprite(txt, size=84 if big else 68, maxw=960 if big else 900), 540, 290 + rise, al, top=True)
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
