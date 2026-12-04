#!/usr/bin/env python3
"""One dip in starlight reveals a whole world: the transit method. An Earth-size planet dims a Sun-like star by 84 parts
per million (NASA/JPL). The depth gives the planet's size, the gap between dips its year, Kepler's law its distance
and speed. Starlight filtered through the planet's air shows its gases (JWST, carbon dioxide on WASP-39b, 2022, NASA);
Doppler shifts clock its winds (HD 209458b, 5,000-10,000 km/h, ESO/Nature 2010); and the spinning star's two halves
show a planet orbiting backwards (WASP-17b, Bayliss et al. 2010). Ends with a viewer question.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 transit_dip_world.py preview 0 6.4 12      -> frame_<t>.png files
  python3 transit_dip_world.py render 0 44 out.mp4   -> renders that time range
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
for p in (POPS, INT):
    if not os.path.exists(p):
        POPS = INT = POP

WHITE, CYAN, GOLD, RED = (255, 255, 255), (110, 225, 255), (255, 196, 92), (255, 80, 100)
GREY = (170, 180, 205)

CAPTIONS = [  # start, end, kicker, text (*...* = highlighted, | = line break)
    (0.0, 5.0, None, "A *0.008%* dip | reveals *a whole world*"),
    (5.0, 13.0, "THE LIGHT CURVE", "Depth: *size.* Gap: *year.* | Then *distance* and *speed*"),
    (13.0, 18.0, "THE AIR", "Starlight shines | through its *air*"),
    (18.0, 24.0, "JWST · WASP-39b · 2022", "Each gas leaves a mark: | *carbon dioxide*"),
    (24.0, 29.0, "THE WINDS", "Colour shifts clock | *10,000 km/h* winds"),
    (29.0, 35.0, "THE ORBIT", "Some planets orbit | *backwards*"),
    (35.0, 40.0, None, "All from a planet | *we have never seen*"),
    (40.0, 44.0, "@question", "*What would you want | to know about | a new world?*"),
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


BG = make_bg()
SUN_R, SUN_C = 270, (540, 990)
SUN_SMALL_R = 48
SUN, SUN_HALO = make_sun(SUN_R), make_halo(SUN_R)
SUN_S, SUN_S_HALO = make_sun(SUN_SMALL_R), make_halo(SUN_SMALL_R)
SPIN_R = 240
SUN_SPIN, SUN_SPIN_HALO = make_tinted_sun(SPIN_R), make_halo(SPIN_R)
GIANT_R = 160
GIANT = make_giant(GIANT_R)
GIANT_Q = make_giant(130)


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
    """Draw a curve y0 + depth * fn(u) from u = 0 to u = prog."""
    if a <= 0.004 or prog <= 0:
        return None
    n = 240; pts = []
    for i in range(int(n * prog) + 1):
        u = i / n
        pts.append((lerp(x0, x1, u), y0 + depth * fn(u)))
    if len(pts) > 1:
        line(d, pts, rgba(col, a), width)
    return pts[-1]


def axes(d, x0, x1, y0, y1, a, texts, ylab="brightness", xlab="time"):
    line(d, [(x0, y0 - 20), (x0, y1)], rgba(GREY, 0.5 * a), 2)
    line(d, [(x0, y1), (x1, y1)], rgba(GREY, 0.5 * a), 2)
    sp = label_sprite(ylab, size=28, fill=GREY)
    texts.append((sp, x0 + sp.width / (2 * S) - 6, y0 - 42, a))
    sp = label_sprite(xlab, size=28, fill=GREY)
    texts.append((sp, x1 - sp.width / (2 * S) + 6, y1 + 30, a))


def arrow(d, x0, y0, x1, y1, col, a, w=5, head=22):
    line(d, [(x0, y0), (x1, y1)], rgba(col, a), w)
    L = math.hypot(x1 - x0, y1 - y0) or 1
    tx, ty = (x1 - x0) / L, (y1 - y0) / L; nx, ny = -ty, tx
    line(d, [(x1 - head * tx + 0.6 * head * nx, y1 - head * ty + 0.6 * head * ny), (x1, y1),
             (x1 - head * tx - 0.6 * head * nx, y1 - head * ty - 0.6 * head * ny)], rgba(col, a), w)


def draw_planet(d, x, y, r, a):
    circ(d, x, y, r + 1.5, fill=rgba((4, 6, 16), a))


# ---------- scenes ----------
T_CURVE, T_AIR, T_GAS, T_WIND, T_BACK, T_PAY, T_Q = 5.0, 13.0, 18.0, 24.0, 29.0, 35.0, 40.0
T_ORB = 9.0
PX0, PX1, PT0, PT1 = SUN_C[0] - SUN_R - 70, SUN_C[0] + SUN_R + 70, 0.0, 4.9
PR = 18   # planet radius in the transit (enlarged)


def scene_transit(img, d, T, texts):
    """0 - 5: a planet crosses the Sun and the light curve dips beneath it."""
    a = win(T, -1.0, T_CURVE + 0.1, 0.2, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    draw_planet(d, lerp(PX0, PX1, clamp((T - PT0) / (PT1 - PT0))), cy, PR, a)
    x0, x1, y0, y1 = 130, 950, 1340, 1470
    axes(d, x0, x1, y0, y1, a, texts)
    prog = clamp((T - PT0) / (PT1 - PT0))
    head = curve(d, x0 + 10, x1 - 10, y0, 80, lambda u: covered(lerp(PX0, PX1, u), PR), prog, CYAN, a)
    if head and prog < 1:
        circ(d, head[0], head[1], 9, fill=rgba(WHITE, a))
    texts.append((label_sprite("Earth-size planet: -84 parts per million", POP, 34, GOLD), 540, y0 + 125,
                  win(T, 1.6, T_CURVE + 0.1, 0.5, 0.4) * a))
    texts.append((label_sprite("planet and dip enlarged", size=28, fill=GREY), 540, 690, win(T, 0.8, T_CURVE, 0.6, 0.4)))


def scene_curve(img, d, T, texts):
    """5 - 9: depth gives size, gap gives year."""
    a = win(T, T_CURVE - 0.1, T_ORB + 0.1, 0.45, 0.4)
    if a <= 0.004:
        return
    x0, x1, y0, y1 = 110, 970, 900, 1180
    axes(d, x0, x1, y0, y1, a, texts)
    u1, u2, w = 0.22, 0.78, 0.035
    fn = lambda u: max(ss(1 - abs(u - u1) / w), ss(1 - abs(u - u2) / w))
    prog = ss((T - T_CURVE) / 1.4)
    head = curve(d, x0 + 10, x1 - 10, y0, 160, fn, prog, CYAN, a, 6)
    if head and prog < 1:
        circ(d, head[0], head[1], 10, fill=rgba(WHITE, a))
    xa, xb = lerp(x0 + 10, x1 - 10, u1), lerp(x0 + 10, x1 - 10, u2)
    asz = ss((T - (T_CURVE + 1.0)) / 0.4) * a
    arrow(d, xa - 70, y0 + 2, xa - 70, y0 + 156, GOLD, asz, 4, 16)
    arrow(d, xa - 70, y0 + 156, xa - 70, y0 + 2, GOLD, asz, 4, 16)
    texts.append((label_sprite("depth = SIZE", POP, 40, GOLD), xa + 190, y0 + 110, asz))
    ay = ss((T - (T_CURVE + 1.9)) / 0.4) * a; by = y1 + 90
    line(d, [(xa, by), (xb, by)], rgba(GOLD, ay), 4)
    for xx in (xa, xb):
        line(d, [(xx, y0 + 170), (xx, by + 18)], rgba(GOLD, 0.6 * ay), 2)
    texts.append((label_sprite("gap = YEAR", POP, 44, GOLD), 540, by + 50, ay))
    texts.append((label_sprite("dips enlarged", size=28, fill=GREY), 540, 690, a))


def scene_orbit(img, d, T, texts):
    """9 - 13: Kepler's law: distance and speed."""
    a = win(T, T_ORB - 0.1, T_AIR + 0.1, 0.45, 0.4)
    if a <= 0.004:
        return
    cx, cy, Ro = 540, 1080, 330
    paste2x(img, SUN_S_HALO, cx, cy, a); paste2x(img, SUN_S, cx, cy, a)
    n = 120
    for i in range(0, n, 2):
        t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        line(d, [(cx + Ro * math.cos(t0), cy + Ro * math.sin(t0)), (cx + Ro * math.cos(t1), cy + Ro * math.sin(t1))],
             rgba(GREY, 0.45 * a), 2)
    ang = -math.pi * 0.08 + 0.5 * (T - T_ORB)
    ex, ey = cx + Ro * math.cos(ang), cy + Ro * math.sin(ang)
    ar = ss((T - (T_ORB + 0.4)) / 0.4) * a
    line(d, [(cx, cy), (ex, ey)], rgba(GOLD, ar), 3)
    texts.append((label_sprite("DISTANCE", POP, 44, GOLD), cx, cy + 110, ar))
    av = ss((T - (T_ORB + 1.6)) / 0.4) * a
    for k in range(18):
        ta = ang - 0.02 * (k + 1)
        circ(d, cx + Ro * math.cos(ta), cy + Ro * math.sin(ta), 9 - 0.4 * k, fill=rgba(CYAN, av * (0.55 - 0.03 * k)))
    tx, ty = -math.sin(ang), math.cos(ang)
    arrow(d, ex + 26 * tx, ey + 26 * ty, ex + 150 * tx, ey + 150 * ty, GOLD, av, 6, 28)
    texts.append((label_sprite("SPEED", POP, 44, GOLD), ex + 120 * tx + 60, ey + 120 * ty - 50, av))
    circ(d, ex, ey, 26, fill=rgba((120, 190, 255), 0.25 * a))
    circ(d, ex, ey, 17, fill=rgba((60, 140, 240), a))
    texts.append((label_sprite("Kepler's law: year + star's mass", size=30, fill=GREY), 540, 690, a))


def scene_air(img, d, T, texts):
    """13 - 18: close-up: starlight filters through the planet's thin ring of air."""
    a = win(T, T_AIR - 0.1, T_GAS + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    k = ss((T - T_AIR) / 1.2)
    r = lerp(PR, 150, k)
    pulse = 0.5 + 0.5 * math.sin(3.2 * T)
    circ(d, cx, cy, r + 14, fill=rgba((30, 90, 220), 0.9 * a * k))
    circ(d, cx, cy, r + 14, outline=rgba(CYAN, (0.7 + 0.3 * pulse) * a * k), width=4)
    draw_planet(d, cx, cy, r, a)
    # little packets of starlight crossing the ring
    for j in range(10):
        th = 2 * math.pi * j / 10 + 0.3
        s = ((T - T_AIR) * 0.9 + j * 0.37) % 1.0
        rr = r - 30 + 90 * s
        col = (255, 120, 90) if j % 3 == 0 else (120, 200, 255) if j % 3 == 1 else (255, 230, 140)
        al = a * k * win(s, 0.0, 1.0, 0.2, 0.3) * (0.25 if (j % 3 == 0 and s > 0.45) else 1.0)
        circ(d, cx + rr * math.cos(th), cy + rr * math.sin(th), 10, fill=rgba((5, 8, 20), 0.6 * al)); circ(d, cx + rr * math.cos(th), cy + rr * math.sin(th), 7, fill=rgba(col, al))
    texts.append((label_sprite("air (thickness exaggerated)", POP, 36, CYAN), cx, cy + SUN_R + 70, k * a))


def scene_gas(img, d, T, texts):
    """18 - 24: the spectrum: the planet looks bigger at the colours its gases absorb (carbon dioxide hill)."""
    a = win(T, T_GAS - 0.1, T_WIND + 0.1, 0.45, 0.4)
    if a <= 0.004:
        return
    x0, x1, y0, y1 = 110, 970, 880, 1260
    axes(d, x0, x1, y0, y1, a, texts, "planet looks bigger", "infrared colours")
    rng = np.random.default_rng(5)
    fn = lambda u: -(0.55 * math.exp(-((u - 0.66) / 0.05) ** 2) + 0.18 * math.exp(-((u - 0.28) / 0.07) ** 2))
    prog = ss((T - T_GAS) / 1.8)
    curve(d, x0 + 10, x1 - 10, 1160, 300, fn, prog, CYAN, a, 5)
    for i in range(34):
        u = (i + 0.5) / 34
        if u > prog:
            break
        yy = 1160 + 300 * fn(u) + rng.normal(0, 9)
        xx = lerp(x0 + 10, x1 - 10, u)
        line(d, [(xx, yy - 16), (xx, yy + 16)], rgba(WHITE, 0.45 * a), 2)
        circ(d, xx, yy, 5, fill=rgba(WHITE, 0.9 * a))
    ah = ss((T - (T_GAS + 1.9)) / 0.4) * a
    hx = lerp(x0 + 10, x1 - 10, 0.66)
    texts.append((label_sprite("CARBON DIOXIDE", POP, 46, GOLD), hx - 60, 1160 - 165 - 70, ah))
    texts.append((label_sprite("sketch of the measured spectrum", size=28, fill=GREY), 540, 700, a))


def scene_wind(img, d, T, texts):
    """24 - 29: Doppler shift of the planet's gas clocks the winds (HD 209458b)."""
    a = win(T, T_WIND - 0.1, T_BACK + 0.1, 0.45, 0.4)
    if a <= 0.004:
        return
    cx, cy = 540, 960
    for j in range(4):
        circ(d, cx, cy, GIANT_R + 6 + 5 * j, outline=rgba(CYAN, (0.4 - 0.08 * j) * a), width=5)
    paste2x(img, GIANT, cx, cy, a)
    # flowing wind dashes from the day side (left) to the night side (right), over both poles
    for side in (-1, 1):
        for j in range(7):
            s = ((T - T_WIND) * 0.55 + j / 7) % 1.0
            th0 = math.pi + side * math.pi * s
            pts = [(cx + (GIANT_R + 30) * math.cos(th0 + side * 0.012 * m),
                    cy + (GIANT_R + 30) * math.sin(th0 + side * 0.012 * m)) for m in range(-12, 1)]
            line(d, pts, rgba(WHITE, 0.85 * a * win(s, 0, 1, 0.12, 0.12)), 5)
    texts.append((label_sprite("day side", size=30, fill=GREY), cx - GIANT_R - 40, cy + GIANT_R + 60, a))
    texts.append((label_sprite("night side", size=30, fill=GREY), cx + GIANT_R + 40, cy + GIANT_R + 60, a))
    # a spectral line, shifting
    by = 1290; bx0, bx1 = 180, 900
    for i in range(60):
        u = i / 60
        c = (int(lerp(255, 120, u)), int(lerp(110, 170, u) + 60 * math.sin(math.pi * u)), int(lerp(80, 255, u)))
        rect(d, lerp(bx0, bx1, u), by - 26, lerp(bx0, bx1, (i + 1) / 60) + 1, by + 26, fill=rgba(c, 0.85 * a))
    rest = 560; sh = 34 * ss((T - (T_WIND + 1.0)) / 0.8)
    for yy in range(by - 40, by + 40, 12):
        line(d, [(rest, yy), (rest, yy + 6)], rgba(WHITE, 0.8 * a), 2)
    rect(d, rest - sh - 6, by - 26, rest - sh + 6, by + 26, fill=rgba((5, 5, 12), a))
    texts.append((label_sprite("line shifted: 5,000-10,000 km/h winds", POP, 36, GOLD), 540, by + 80,
                  ss((T - (T_WIND + 1.4)) / 0.4) * a))
    texts.append((label_sprite("HD 209458b (illustration)", size=28, fill=GREY), 540, 690, a))


def scene_back(img, d, T, texts):
    """29 - 35: the spinning star's two halves and a planet crossing the wrong way: a backwards orbit."""
    a = win(T, T_BACK - 0.1, T_PAY + 0.1, 0.45, 0.4)
    if a <= 0.004:
        return
    cx, cy = 540, 1010
    paste2x(img, SUN_SPIN_HALO, cx, cy, a); paste2x(img, SUN_SPIN, cx, cy, a)
    # star's spin: arc over the top, left to right (left side comes toward us)
    pts = [(cx + (SPIN_R + 50) * math.cos(th), cy - 0.35 * (SPIN_R + 50) * math.sin(th) - SPIN_R + 40)
           for th in np.linspace(math.pi * 0.85, math.pi * 0.15, 40)]
    line(d, pts, rgba(WHITE, 0.9 * a), 5)
    arrow(d, pts[-3][0], pts[-3][1], pts[-1][0] + 6, pts[-1][1] + 4, WHITE, 0.9 * a, 5, 20)
    texts.append((label_sprite("star spins this way", size=30, fill=WHITE), cx, cy - SPIN_R - 120, a))
    texts.append((label_sprite("toward us", size=28, fill=(150, 190, 255)), cx - SPIN_R - 10, cy + SPIN_R + 30, a))
    texts.append((label_sprite("away from us", size=28, fill=(255, 140, 120)), cx + SPIN_R + 10, cy + SPIN_R + 30, a))
    # planet crossing right to left: the opposite way
    s = clamp((T - (T_BACK + 0.5)) / 4.6)
    px = lerp(cx + SPIN_R + 60, cx - SPIN_R - 60, s)
    draw_planet(d, px, cy + 40, 22, a)
    ap = ss((T - (T_BACK + 1.2)) / 0.4) * a
    arrow(d, cx + 160, cy + SPIN_R + 100, cx - 160, cy + SPIN_R + 100, GOLD, ap, 6, 26)
    texts.append((label_sprite("planet orbits the other way", POP, 38, GOLD), cx, cy + SPIN_R + 150, ap))
    texts.append((label_sprite("WASP-17b (2010) · illustration", size=28, fill=GREY), 540, 1462, a))


TAGS = ("SIZE", "YEAR", "SPEED", "AIR", "WINDS", "ORBIT")


def scene_payoff(img, d, T, texts):
    """35 - 40: one dip, six answers."""
    a = win(T, T_PAY - 0.1, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    draw_planet(d, lerp(cx - 120, cx + 120, clamp((T - T_PAY) / (T_Q - T_PAY))), cy, PR, a)
    for i, tag in enumerate(TAGS):
        at = ss((T - (T_PAY + 0.4 + 0.35 * i)) / 0.3) * a
        sx = -1 if i % 2 == 0 else 1; row = i // 2
        texts.append((label_sprite(tag, POP, 48, GOLD, spacing=3), cx + sx * 340, cy - 230 + row * 230, at))


def scene_question(img, d, T, texts):
    """40 - end: a new world, and the question."""
    a = win(T, T_Q - 0.1, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    cx, cy = 540, 1080
    circ(d, cx, cy, 130 + 9, outline=rgba(CYAN, 0.35 * a), width=8)
    paste2x(img, GIANT_Q, cx, cy, a)


SCENES = (scene_transit, scene_curve, scene_orbit, scene_air, scene_gas, scene_wind, scene_back, scene_payoff,
          scene_question)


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
