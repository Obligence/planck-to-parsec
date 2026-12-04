#!/usr/bin/env python3
"""Which way does a planet spin, when all we see is its shadow? During a transit, starlight shines through the planet's
ring of air. The edge turning toward us shifts the light blue, the edge turning away shifts it red. Entering the star,
only the front edge is backlit; leaving, only the back edge. For HD 189733b the leading edge was red-shifted and the
trailing edge blue-shifted (Louden & Wheatley, ApJL 2015, HARPS sodium): it spins the same way it orbits, locked to its
star, a day as long as its 2.2-day year (spin about 3.4 km/s, Brogi et al. 2016, consistent with tidal locking).
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 planet_spin_shadow.py preview 0 6.4 12      -> frame_<t>.png files
  python3 planet_spin_shadow.py render 0 40 out.mp4   -> renders that time range
All text and timings live in CAPTIONS and the scene functions below.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 40.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, None, "Which way does | this *shadow* spin?"),
    (5.0, 11.0, "THE AIR", "Starlight shines through | its *ring of air*"),
    (11.0, 17.0, "DOPPLER", "Turning toward us: *blue.* | Turning away: *red.*"),
    (17.0, 23.0, "IN AND OUT", "Entering: *front edge.* | Leaving: *back edge.*"),
    (23.0, 29.0, "HD 189733b", "Front edge *red,* | back edge *blue*"),
    (29.0, 36.0, "THE ANSWER", "It spins the way it orbits: | a *day as long as its year*"),
    (36.0, 40.0, "@question", "*Would you want a day | as long as a year?*"),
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
SUN_R, SUN_C = 270, (540, 1000)
SUN, SUN_HALO = make_sun(SUN_R), make_halo(SUN_R)
SUN_S, SUN_S_HALO = make_sun(44), make_halo(44)
GIANT_Q = make_giant(150)
BLUE, REDS = (110, 160, 255), (255, 95, 80)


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


def spin_arrow(d, cx, cy, rx, ry, a, col=WHITE, phase=0.0, w=5):
    """An arrow around the planet's equator, its near (lower) half moving left to right:
    the left edge comes toward us, the right edge moves away."""
    ths = np.linspace(math.pi * 0.95, math.pi * 0.05, 40)          # lower half of the ellipse: left -> right
    pts = [(cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in ths]
    line(d, pts, rgba(col, a), w)
    arrow(d, pts[-4][0], pts[-4][1], pts[-1][0] + 4, pts[-1][1] - 3, col, a, w, 20)
    # a moving bead shows the motion
    s = (phase % 1.0); t = lerp(math.pi * 0.95, math.pi * 0.05, s)
    circ(d, cx + rx * math.cos(t), cy + ry * math.sin(t), 8, fill=rgba(col, a * win(s, 0, 1, 0.15, 0.15)))


def planet_with_air(d, x, y, r, a, ring_w=10, left=None, right=None, mask=None):
    """Dark planet with a ring of air. left/right colour the two edges; mask(x, y) limits the ring to where the
    star is behind it (only backlit air shows)."""
    n = 140
    for i in range(n):
        th0, th1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        px, py = x + (r + ring_w / 2) * math.cos(th0), y + (r + ring_w / 2) * math.sin(th0)
        if mask is not None and not mask(px, py):
            continue
        c = CYAN
        cs = math.cos(th0)
        if left is not None and cs < -0.25:
            c = left
        if right is not None and cs > 0.25:
            c = right
        seg = [(px, py), (x + (r + ring_w / 2) * math.cos(th1), y + (r + ring_w / 2) * math.sin(th1))]
        if mask is not None:
            line(d, seg, rgba((10, 12, 30), 0.55 * a), ring_w + 8)
        line(d, seg, rgba(c, 0.95 * a), ring_w)
    circ(d, x, y, r + 1, fill=rgba((4, 6, 16), a))


def on_sun(px, py):
    return (px - SUN_C[0]) ** 2 + (py - SUN_C[1]) ** 2 < SUN_R ** 2


# ---------- scenes ----------
T_AIR, T_DOP, T_IN, T_RES, T_ANS, T_Q = 5.0, 11.0, 17.0, 23.0, 29.0, 36.0


def scene_hook(img, d, T, texts):
    """0 - 5: a shadow crosses the star; a spin arrow with a question mark."""
    a = win(T, -1.0, T_AIR + 0.1, 0.2, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    px = lerp(cx - 150, cx + 40, clamp(T / 5.0))
    circ(d, px, cy, 58, fill=rgba((4, 6, 16), a))
    # two possible spins, each with a question mark
    spin_arrow(d, px, cy, 100, 28, 0.9 * a, WHITE, T * 0.7)
    texts.append((label_sprite("?", POP, 96, GOLD), px + 135, cy - 70, a * (0.75 + 0.25 * math.sin(4 * T))))
    texts.append((label_sprite("illustration", size=28, fill=GREY), 540, 690, a))


def scene_air(img, d, T, texts):
    """5 - 11: close-up: the planet's thin ring of air glows with starlight."""
    a = win(T, T_AIR - 0.1, T_DOP + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    k = ss((T - T_AIR) / 1.2)
    r = lerp(58, 160, k)
    rw = 6 + 8 * k * (0.85 + 0.15 * math.sin(3 * T))
    circ(d, cx, cy, r + rw, fill=rgba((25, 80, 210), 0.85 * a * k))
    planet_with_air(d, cx, cy, r, a, rw)
    texts.append((label_sprite("air (thickness exaggerated)", POP, 36, CYAN), cx, cy + SUN_R + 70, k * a))


def scene_doppler(img, d, T, texts):
    """11 - 17: the spinning planet: the edge turning toward us is blue-shifted, the other red-shifted."""
    a = win(T, T_DOP - 0.1, T_IN + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    cx, cy, r = 540, 1000, 170
    kc = ss((T - (T_DOP + 0.8)) / 0.6)
    lcol = tuple(int(lerp(CYAN[i], BLUE[i], kc)) for i in range(3))
    rcol = tuple(int(lerp(CYAN[i], REDS[i], kc)) for i in range(3))
    planet_with_air(d, cx, cy, r, a, 16, lcol, rcol)
    spin_arrow(d, cx, cy + 10, r + 70, 46, a, WHITE, (T - T_DOP) * 0.6)
    texts.append((label_sprite("toward us", POP, 40, BLUE), cx - r - 20, cy - r - 40, kc * a))
    texts.append((label_sprite("away from us", POP, 40, REDS), cx + r + 10, cy - r - 40, kc * a))
    texts.append((label_sprite("bluer light", size=32, fill=BLUE), cx - r - 20, cy + r + 110, kc * a))
    texts.append((label_sprite("redder light", size=32, fill=REDS), cx + r + 10, cy + r + 110, kc * a))
    texts.append((label_sprite("seen from Earth · illustration", size=28, fill=GREY), 540, 690, a))


def crossing(d, T, t0, t1, a, texts, colour):
    """The planet crosses the star from left to right; only the air in front of the star lights up."""
    cx, cy = SUN_C
    r = 70
    u = clamp((T - t0) / (t1 - t0))
    px = lerp(cx - SUN_R - 120, cx + SUN_R + 120, u)
    front = REDS if colour else CYAN
    back = BLUE if colour else CYAN
    planet_with_air(d, px, cy, r, a, 18, back, front, mask=on_sun)
    if not on_sun(px - r - 6, cy):           # off the star's left edge: the shadow behind is dark sky
        pass
    arrow(d, px - 60, cy + r + 40, px + 60, cy + r + 40, WHITE, 0.7 * a, 4, 16)
    ing = win(u, 0.04, 0.24, 0.03, 0.03) * a       # ingress: only the front edge over the star
    egr = win(u, 0.76, 0.96, 0.03, 0.03) * a       # egress: only the back edge over the star
    return px, ing, egr


def scene_inout(img, d, T, texts):
    """17 - 23: entering the star, only the front edge is backlit; leaving, only the back edge."""
    a = win(T, T_IN - 0.1, T_RES + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    px, ing, egr = crossing(d, T, T_IN + 0.2, T_RES - 0.2, a, texts, False)
    texts.append((label_sprite("entering: front edge lit", POP, 44, CYAN), cx, cy + SUN_R + 80, ing))
    texts.append((label_sprite("leaving: back edge lit", POP, 44, CYAN), cx, cy + SUN_R + 80, egr))
    texts.append((label_sprite("planet and air enlarged", size=28, fill=GREY), 540, 690, a))


def scene_result(img, d, T, texts):
    """23 - 29: HD 189733b: front edge red-shifted (turning away), back edge blue-shifted (turning toward us)."""
    a = win(T, T_RES - 0.1, T_ANS + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    cx, cy = SUN_C
    paste2x(img, SUN_HALO, cx, cy, a); paste2x(img, SUN, cx, cy, a)
    px, ing, egr = crossing(d, T, T_RES + 0.2, T_ANS - 0.2, a, texts, True)
    u = clamp((T - (T_RES + 0.2)) / (T_ANS - T_RES - 0.4))
    texts.append((label_sprite("front edge: RED (turning away)", POP, 40, REDS), cx, cy + SUN_R + 70, ss((u - 0.04) / 0.05) * a))
    texts.append((label_sprite("back edge: BLUE (toward us)", POP, 40, BLUE), cx, cy + SUN_R + 130, ss((u - 0.76) / 0.05) * a))
    texts.append((label_sprite("Louden & Wheatley, 2015 · illustration", size=28, fill=GREY), 540, 690, a))


def scene_answer(img, d, T, texts):
    """29 - 36: seen from above: it spins the same way it orbits, the same face always toward its star."""
    a = win(T, T_ANS - 0.1, T_Q + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    cx, cy, Ro = 540, 1050, 300
    paste2x(img, SUN_S_HALO, cx, cy, a); paste2x(img, SUN_S, cx, cy, a)
    n = 120
    for i in range(0, n, 2):
        t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        line(d, [(cx + Ro * math.cos(t0), cy + Ro * math.sin(t0)), (cx + Ro * math.cos(t1), cy + Ro * math.sin(t1))],
             rgba(GREY, 0.45 * a), 2)
    ang = 1.9 - 0.55 * (T - T_ANS)          # counter-clockwise on screen (y points down)
    px, py = cx + Ro * math.cos(ang), cy + Ro * math.sin(ang)
    rp = 46
    # day side faces the star, night side away
    circ(d, px, py, rp, fill=rgba((40, 50, 80), a))
    dx, dy = (cx - px) / Ro, (cy - py) / Ro
    for k in range(8):
        f = (k + 1) / 8
        circ(d, px + dx * rp * 0.45 * f, py + dy * rp * 0.45 * f, rp * (1 - 0.45 * f),
             fill=rgba((255, 200, 120), 0.10 * a))
    circ(d, px + dx * rp * 0.5, py + dy * rp * 0.5, rp * 0.5, fill=rgba((255, 215, 150), 0.55 * a))
    # a marker fixed on the planet's surface: always faces the star
    circ(d, px + dx * rp * 0.82, py + dy * rp * 0.82, 7, fill=rgba(WHITE, a))
    # orbit and spin arrows, same sense
    ao = ss((T - (T_ANS + 0.6)) / 0.5) * a
    ths = np.linspace(-2.6, -1.4, 30)
    pts = [(cx + (Ro + 70) * math.cos(t), cy + (Ro + 70) * math.sin(t)) for t in ths[::-1]]
    line(d, pts, rgba(GOLD, ao), 5); arrow(d, pts[-3][0], pts[-3][1], pts[-1][0] - 4, pts[-1][1] + 2, GOLD, ao, 5, 20)
    texts.append((label_sprite("orbit", POP, 40, GOLD), cx, cy - Ro - 120, ao))
    sp = [(px + (rp + 22) * math.cos(t), py + (rp + 22) * math.sin(t)) for t in np.linspace(0.3, -2.6, 30)]
    line(d, sp, rgba(CYAN, ao), 4); arrow(d, sp[-3][0], sp[-3][1], sp[-1][0], sp[-1][1], CYAN, ao, 4, 16)
    texts.append((label_sprite("spin", POP, 36, CYAN), px + 100, py - 40, ao))
    al = ss((T - (T_ANS + 2.4)) / 0.5) * a
    texts.append((label_sprite("1 day = 1 year = 2.2 Earth days", POP, 42, GOLD), cx, cy + Ro + 80, al))
    texts.append((label_sprite("seen from above · not to scale", size=28, fill=GREY), 540, 1495, a))


def scene_question(img, d, T, texts):
    """36 - end: a planet with a fixed day side and night side, and the question."""
    a = win(T, T_Q - 0.1, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    cx, cy = 540, 1080
    circ(d, cx, cy, 150 + 9, outline=rgba(CYAN, 0.35 * a), width=8)
    paste2x(img, GIANT_Q, cx, cy, a)
    texts.append((label_sprite("day side", size=30, fill=GREY), cx - 230, cy + 190, a))
    texts.append((label_sprite("endless night", size=30, fill=GREY), cx + 220, cy + 190, a))


SCENES = (scene_hook, scene_air, scene_doppler, scene_inout, scene_result, scene_answer, scene_question)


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
