#!/usr/bin/env python3
"""The fastest-spinning star known, the pulsar PSR J1748-2446ad, turns 716 times a second: what you would see near it
(a smooth, glowing ball, too fast for the eye, with part of its far side in view because its gravity bends light) and
standing on it (gravity about a hundred billion times Earth's, every star in the sky a streak of light, a day of
1.4 thousandths of a second).
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 fastest_spinning_star.py preview 0 6.4 12      -> frame_<t>.png files
  python3 fastest_spinning_star.py render 0 42 out.mp4   -> renders that time range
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
    (0.0, 4.0, None, "This star spins | *716 times* a second"),
    (4.0, 10.0, "A PULSAR", "Heavier than the Sun, | about *30 km* wide"),
    (10.0, 16.0, "AT ITS EQUATOR", "A *quarter* of the | speed of light"),
    (16.0, 22.0, "FROM NEARBY", "Too fast to see: | a *smooth,* glowing ball"),
    (22.0, 28.0, "GRAVITY BENDS LIGHT", "You see part of | its *far side*"),
    (28.0, 36.0, "STANDING ON IT", "Every star becomes | a *streak of light*"),
    (36.0, 42.0, None, "One day lasts | *1.4 milliseconds*"),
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

# ---------- facts used on screen (sources: Hessels et al., "A Radio Pulsar Spinning at 716 Hz", Science 311, 1901
# (2006), arXiv:astro-ph/0601337: PSR J1748-2446ad in the globular cluster Terzan 5 spins at 716.35556 Hz (period
# 1.39595 ms), found with the Green Bank Telescope on 10 November 2004; "if the pulsar has a mass less than 2 solar
# masses, then its radius is constrained by the spin rate to be <16 km", so it is at most about 32 km wide ("about
# 30 km"). Equator speed at that upper-limit radius: 2 pi x 16 km x 716.36 /s = 72,000 km/s = 24% of light speed
# (our arithmetic; the same figure, "approximately 24% of the speed of light, or over 70,000 km per second", is quoted
# widely). Surface gravity from the same limits, G M / R^2 with 2 solar masses and 16 km = 1.0e12 m/s^2 = about a
# hundred billion times Earth's 9.8 m/s^2 (our arithmetic, Newtonian). NASA Goddard, "NICER Lensing" (2017): a neutron
# star's gravity distorts light paths so that an observer "can see more of the otherwise invisible far side of the
# star". One turn = one day = 1.396 thousandths of a second. The views (blur, streaked sky) are our own illustrations
# of what such a spin implies; the spin on screen is slowed hundreds of times.) ----------
CX = 470                           # picture centre (the right-hand edge stays clear for the Shorts buttons)
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 10.0, 16.0, 22.0, 28.0, 36.0
SY = 1085
WARM = (255, 214, 150)
SUNC = (255, 190, 80)
BODY = (72, 112, 196)
HOT = (150, 200, 255)
PALE = (225, 238, 255)
DEEP = (34, 60, 130)
INC = 0.35                         # the spin axis leans toward the viewer by this much
_r = np.random.default_rng(11)
NSP = 16
SP_LON = _r.uniform(0, 6.283, NSP); SP_LAT = _r.uniform(-1.05, 1.05, NSP); SP_SZ = _r.uniform(0.07, 0.17, NSP)
SP_BR = _r.integers(0, 2, NSP)
BANDS = (-1.0, -0.62, -0.25, 0.12, 0.5, 0.88)


def lerp3(c0, c1, t):
    t = clamp(t)
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


def proj(lon, lat):
    """A point on the unit star -> (screen x, screen y, depth toward the viewer)."""
    x = math.cos(lat) * math.sin(lon); z = math.cos(lat) * math.cos(lon); y = math.sin(lat)
    return x, -(y * math.cos(INC) - z * math.sin(INC)), y * math.sin(INC) + z * math.cos(INC)


def lat_line(d, x, y, R, lat, col, w):
    seg = []
    for k in range(91):
        px, py, z = proj(k * 6.283 / 90, lat)
        if z > 0.02:
            seg.append((x + R * px, y + R * py))
        else:
            if len(seg) > 1:
                line(d, seg, col, w)
            seg = []
    if len(seg) > 1:
        line(d, seg, col, w)


def beams(d, x, y, R, a, ph):
    """The two radio beams along the magnetic axis, swept round by the spin."""
    if a <= 0.004:
        return
    dx, dy, dz = proj(ph, 0.92)
    for s in (1, -1):
        vx, vy, zz = s * dx, s * dy, s * dz
        n = math.hypot(vx, vy)
        if n < 0.12:
            continue
        ux, uy = -vy / n, vx / n
        L = R * 2.7
        for k in range(3):
            wd = L * (0.17 - 0.05 * k)
            poly(d, [(x + vx * R * 0.5, y + vy * R * 0.5), (x + vx * L + ux * wd, y + vy * L + uy * wd),
                     (x + vx * L - ux * wd, y + vy * L - uy * wd)], rgba(CYAN, a * (0.10 + 0.05 * zz)))


def star(d, x, y, R, a, ph, blur=0.0, beam=1.0):
    """The pulsar: a glowing ball with surface patches that show its spin; blur=1 smears them into bands."""
    if a <= 0.004:
        return
    beams(d, x, y, R, a * beam, ph)
    for k in range(6):
        circ(d, x, y, R * (1.5 - 0.08 * k), fill=rgba(HOT, 0.045 * a))
    circ(d, x, y, R, fill=rgba(BODY, a))
    if blur < 0.996:
        for i in range(NSP):
            px, py, z = proj(SP_LON[i] + ph, SP_LAT[i])
            if z > 0.06:
                circ(d, x + R * px, y + R * py, R * SP_SZ[i] * (0.45 + 0.55 * z),
                     fill=rgba(PALE if SP_BR[i] else DEEP, a * (1 - blur) * clamp(z * 3) * 0.9))
    for j, lat in enumerate(BANDS):
        lat_line(d, x, y, R, lat, rgba(PALE if j % 2 else DEEP, a * (0.10 + 0.55 * blur)), R * (0.035 + 0.05 * blur))
    circ(d, x, y, R, outline=rgba(PALE, a), width=4)


def lbl(texts, s, y, a, col=WHITE, size=28, path=None, x=CX):
    if CAPTIONS:
        texts.append((label_sprite(s, path or INT, size, col), x, y, a))


def scene_hook(img, d, T, texts):
    """0-4 and 36-42: the spinning pulsar with its sweeping beams (the Short loops here)."""
    a = win(T, -1.0, T2 + 0.3, 0.2, 0.4) if T < 20 else ss((T - T7 + 0.1) / 0.4)
    if a <= 0.004:
        return
    star(d, CX, SY, 150, a, 12.566 * T)
    if T < 20:
        lbl(texts, "the fastest-spinning star known: PSR J1748-2446ad", 1440, a)
        lbl(texts, "shown hundreds of times slower · illustration", 1484, a, GREY, 26)
    else:
        a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
        lbl(texts, "one turn = one day = 1.4 thousandths of a second", 1440, a7)
        lbl(texts, "shown hundreds of times slower · illustration", 1484, a7, GREY, 26)
        aq = ss((T - (DUR - 2.3)) / 0.4)
        lbl(texts, "How fast can a star spin", 1436, aq, GOLD, 40, POP)
        lbl(texts, "before it breaks apart?", 1490, aq, GOLD, 40, POP)


def scene_size(img, d, T, texts):
    """4-10: more mass than the Sun, squeezed into a ball about 30 km wide."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    u = ss((t - 0.4) / 2.6)
    y0, R = 1010, 120
    sa = a * (1 - ss((u - 0.8) / 0.2))
    rs = lerp(330, R, u); c = lerp3(SUNC, HOT, u)
    for k in range(5):
        circ(d, CX, y0, rs * (1.3 - 0.06 * k), fill=rgba(c, 0.05 * sa))
    circ(d, CX, y0, rs, fill=rgba(c, sa))
    na = a * ss((u - 0.75) / 0.25)
    star(d, CX, y0, R, na, 6.283 * T, beam=0.0)
    yb = y0 + R + 70
    line(d, [(CX - R, yb), (CX + R, yb)], rgba(GOLD, na), 3)
    for xx in (CX - R, CX + R):
        line(d, [(xx, yb - 14), (xx, yb + 14)], rgba(GOLD, na), 3)
    lbl(texts, "about 30 km", yb + 48, na, GOLD, 42, POP)
    lbl(texts, "the Sun's mass, and more", y0 - 372, a * (1 - ss((u - 0.3) / 0.3)), WARM, 30, POP)
    lbl(texts, "more mass than the Sun, squeezed to the size of a city", 1440, a)
    lbl(texts, "radius under 16 km, if under 2 Sun masses · not to scale", 1484, a, GREY, 26)


def scene_speed(img, d, T, texts):
    """10-16: the equator moves at up to about a quarter of light speed."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    R, y0 = 185, 1130
    ph = 6.283 * T
    star(d, CX, y0, R, a, ph, beam=0.0)
    for k in range(14):                                   # a marked point on the equator, with a trail
        px, py, z = proj(ph - 0.07 * k, 0.0)
        if z > 0.0:
            circ(d, CX + R * 1.03 * px, y0 + R * 1.03 * py, 11 * (1 - 0.6 * k / 14), fill=rgba(GOLD, a * (1 - k / 14)))
    n = int(clamp((t - 0.3) / 2.2) * 70 + 1e-6) * 1000
    lbl(texts, "up to " + f"{max(n, 1000):,}" + " km/s", 760, a, WHITE, 58, POP)
    lbl(texts, "24% of the speed of light", 838, a * ss((t - 2.7) / 0.5), GOLD, 38, POP)
    lbl(texts, "at the equator, if its radius is 16 km (the upper limit)", 1440, a)
    lbl(texts, "spin shown hundreds of times slower · illustration", 1484, a, GREY, 26)


def scene_blur(img, d, T, texts):
    """16-22: from nearby the spin is far too fast to see: a smooth, glowing ball."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    b = ss((t - 0.4) / 1.8)
    star(d, CX, SY, 190, a, 6.283 * (T + 2.5 * t * t), blur=b, beam=1 - b)
    lbl(texts, "716 turns a second: the surface is a blur", 1440, a * b)
    lbl(texts, "illustration", 1484, a, GREY, 26)


def bez(p0, c, p1, n=40):
    return [((1 - s) ** 2 * p0[0] + 2 * s * (1 - s) * c[0] + s * s * p1[0],
             (1 - s) ** 2 * p0[1] + 2 * s * (1 - s) * c[1] + s * s * p1[1]) for s in (k / n for k in range(n + 1))]


def scene_bend(img, d, T, texts):
    """22-28: gravity bends light, so light from behind the edge curves round to you."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    sx, R, ox = 290, 140, 800
    star(d, sx, SY, R, a, 0.0, blur=1.0, beam=0.0)
    for k in range(3):
        circ(d, ox, SY, 12 + 7 * k, fill=rgba(CYAN, 0.15 * a))
    circ(d, ox, SY, 11, fill=rgba(CYAN, a))
    b0 = math.acos(R / (ox - sx))                         # the edge you would see if light went straight
    ga = a * ss((t - 1.2) / 0.8)
    for sgn in (1, -1):
        line(d, [(ox, SY), (sx + R * math.cos(b0), SY - sgn * R * math.sin(b0))], rgba(GREY, 0.55 * a), 2)
        arc = [(sx + (R + 9) * math.cos(q), SY - sgn * (R + 9) * math.sin(q)) for q in (b0 + (2.0 - b0) * k / 20 for k in range(21))]
        line(d, arc, rgba(GOLD, ga), 9)
        p0 = (sx + R * math.cos(1.85), SY - sgn * R * math.sin(1.85))
        path = bez(p0, (sx + 60, SY - sgn * (R + 170)), (ox, SY))
        line(d, path, rgba(GOLD, 0.75 * ga), 3)
        for k in range(3):
            s = (0.45 * t + k / 3) % 1.0
            x, y = path[int(s * 40)]
            circ(d, x, y, 8, fill=rgba(WHITE, ga * min(1, 5 * s, 5 * (1 - s))))
    lbl(texts, "you", SY - 52, a, CYAN, 30, POP, x=ox)
    lbl(texts, "part of the far side", SY - R - 150, ga, GOLD, 30, POP, x=sx - 20)
    lbl(texts, "straight lines of sight stop at the edge", SY + R + 215, a, GREY, 26)
    lbl(texts, "light from behind the edge curves round to you", 1440, ga)
    lbl(texts, "illustration · bending not to scale", 1484, a, GREY, 26)


NK = 80
SK_R = _r.uniform(50, 710, NK); SK_Q = _r.uniform(3.1416, 6.2832, NK); SK_C = _r.integers(0, 3, NK)
HY = 1390


def scene_surface(img, d, T, texts):
    """28-36: standing on it, looking along the ground toward the pole of the sky: the stars smear into streaks."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    u = ss((t - 2.6) / 3.2)
    e = 0.004 + 3.1416 * u
    for i in range(NK):
        c = (WHITE, (200, 220, 255), WARM)[int(SK_C[i])]
        r = SK_R[i]
        q0, q1 = max(3.1416, SK_Q[i] - e), min(6.2832, SK_Q[i] + e)
        n = max(2, int((q1 - q0) / 0.04) + 1)
        seg = []
        for k in range(n + 1):
            q = q0 + (q1 - q0) * k / n
            x, y = CX + r * math.cos(q), HY + r * math.sin(q)
            if 655 < y and 10 < x < 945:
                seg.append((x, y))
            else:
                if len(seg) > 1:
                    line(d, seg, rgba(c, 0.85 * a), 3)
                seg = []
        if len(seg) > 1:
            line(d, seg, rgba(c, 0.85 * a), 3)
        x, y = CX + r * math.cos(SK_Q[i]), HY + r * math.sin(SK_Q[i])
        if 655 < y and 10 < x < 945:
            circ(d, x, y, 4, fill=rgba(c, a * (1 - u)))
    for k in range(5):
        circ(d, CX, HY + 2600, 2600 + 30 - 6 * k, fill=rgba(HOT, 0.05 * a))
    circ(d, CX, HY + 2600, 2600, fill=rgba((26, 44, 96), a), outline=rgba(HOT, a), width=5)
    lbl(texts, "gravity: about 100 billion times Earth's", 1440, a)
    lbl(texts, "the sky turns 716 times a second · illustration", 1484, a, PALE, 26)


SCENES = (scene_hook, scene_size, scene_speed, scene_blur, scene_bend, scene_surface)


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
