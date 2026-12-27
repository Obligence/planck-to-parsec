#!/usr/bin/env python3
"""What you'd see if a black hole drifted past Earth. Planck to Parsec #41. A computed simulation.
Black hole of 10 solar masses, horizon radius Rs = 2GM/c^2 = 29.5 km (59 km across), no disc.
Sky: point-mass lens equation, source = image - thetaE^2 / image, thetaE = sqrt(2 Rs / D) for distant stars.
  at 50 Moon distances: ring 0.20 deg wide, tides 2,170 times the Moon's; at 1 Moon distance: ring 1.42 deg wide (Moon 0.52)
  dark spot (shadow) 5.2 Rs / D across = 0.023 deg.
Bright stars around Orion's belt are real (light_speed_stars.npz); fainter stars and the glow are simulated.
Planets: N-body simulation, black hole arriving at 30 km/s, Sun-centred view.
Break-up: Earth passes its Roche limit (about 1.2 million km for a rigid body, 3 Moon distances) before the last scene.
Nearest known black hole: Gaia BH21, about 650 light-years (ESA, December 2026).
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw
import cv2
from soft3d import View, poly as _poly, warp as _warp, rigid, at, LIGHT

W, H, DUR = 1080, 1920, 50.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, "WHAT YOU'D SEE", "A black hole | *drifts past Earth*"),
    (5.0, 11.0, "YOU SEE NOTHING. BUT", "The *planets* | leave their paths"),
    (11.0, 17.0, "THEN, ONE NIGHT", "The stars look | *wrong*"),
    (17.0, 23.0, "TIDES 2,000 TIMES STRONGER", "The sea | *starts to climb*"),
    (23.0, 29.0, "AS CLOSE AS THE MOON", "A ring | *three Moons wide*"),
    (29.0, 35.0, "TEN SUNS, 60 KM WIDE", "And *that dot?* | That's the black hole"),
    (35.0, 40.5, "THE LAST THING YOU'D SEE", "Earth is | *torn apart*"),
    (40.5, 45.5, "RELAX", "The nearest we know: | *650 light-years*"),
    (45.5, 50.0, "@question", "*Next: we fall* | *into Jupiter*"),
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
    y = np.linspace(0, 1, H * S)[:, None, None]
    col = np.array([7, 10, 26]) * (1 - y) + np.array([2, 3, 10]) * y
    return Image.fromarray(np.repeat(col, W * S, axis=1).astype(np.uint8), "RGB")


BG = make_bg()



VIOL = (190, 140, 255)


def poly(d, pts, col, a):
    _poly(d, S, pts, col, a)


T_PLAN, T_PATCH, T_SEA, T_RING, T_DOT, T_TEAR, T_SAFE, T_END = 5.0, 11.0, 17.0, 23.0, 29.0, 35.0, 40.5, 45.5
TAU = 2 * math.pi
import moon_path as mp
from soft3d import View

RS = 29.53                                              # km
LDIST = 384400.0


def theta_e(n):
    """Einstein angle in degrees at n Moon distances."""
    return math.degrees(math.sqrt(2 * RS / (n * LDIST)))


SHADOW = math.degrees(5.196 * RS / LDIST)               # radius of the dark spot at one Moon distance, degrees

# ---------- the sky around Orion's belt as one big picture ----------
FIELD, PPD = 11.0, 540                                  # degrees, pixels per degree
CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "bh_flyby", "sky.npy")


def make_sky():
    n = int(FIELD * PPD); r = np.random.default_rng(9)
    small = 256
    def noise(cells, seed):
        g = np.random.default_rng(seed).random((cells, cells)).astype(np.float32)
        return cv2.resize(g, (small * 4, small * 4), interpolation=cv2.INTER_CUBIC)
    f = sum(noise(c, 40 + i) * w for i, (c, w) in enumerate(((5, 1), (10, .55), (20, .32), (42, .18), (90, .1)))) / 2.15
    g = sum(noise(c, 60 + i) * w for i, (c, w) in enumerate(((4, 1), (9, .55), (19, .32), (40, .18), (85, .1)))) / 2.15
    blue = np.clip((f - 0.42) / 0.3, 0, 1) ** 1.5; red = np.clip((g - 0.46) / 0.3, 0, 1) ** 1.6; dust = np.clip((noise(14, 77) * .6 + noise(30, 78) * .4 - .48) / .3, 0, 1)
    glow = (blue[..., None] * np.array([26, 46, 96]) + red[..., None] * np.array([92, 34, 58])) * (1 - 0.65 * dust[..., None]) + np.array([5, 7, 16])
    img = cv2.resize(glow.astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)
    # faint simulated stars, denser where the glow is
    dens = cv2.resize((0.35 + blue + 0.4 * red) * (1 - .6 * dust), (n, n), interpolation=cv2.INTER_LINEAR)
    N = 60000
    x, y = r.integers(4, n - 4, N * 3), r.integers(4, n - 4, N * 3)
    k = r.random(N * 3) < dens[y, x] / dens.max(); x, y = x[k][:N], y[k][:N]
    b = 14 * (r.pareto(1.25, len(x)) + 0.35); b = np.minimum(b, 210)
    tint = np.array([[255, 214, 170], [255, 244, 232], [205, 222, 255]])[r.choice(3, len(x), p=[.3, .35, .35])] / 255
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            w = math.exp(-(dx * dx + dy * dy) / 1.1)
            np.add.at(img, (y + dy, x + dx), (b * w)[:, None] * tint)
    # real stars
    d = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "light_speed_stars.npz"))["s"].astype(float)
    ra, dec = d[:, 0], d[:, 1]; X = -(ra - 84.2) * np.cos(np.radians(dec)); Y = -(dec + 2.2)
    m = (abs(X) < FIELD / 2 - .2) & (abs(Y) < FIELD / 2 - .2)
    for xx, yy, mag, bv in zip(X[m], Y[m], d[m, 2], d[m, 3]):
        px, py = (xx + FIELD / 2) * PPD, (yy + FIELD / 2) * PPD
        F = 10 ** (-0.4 * (mag - 6)); sg = 1.3 + 1.5 * F ** 0.24; R = int(sg * 14)
        c = np.array([200, 220, 255]) if bv < .2 else np.array([255, 240, 220]) if bv < .9 else np.array([255, 196, 140])
        gy, gx = np.mgrid[int(py) - R:int(py) + R + 1, int(px) - R:int(px) + R + 1]
        q = np.hypot(gx - px, gy - py)
        v = 330 * np.exp(-(q / sg) ** 2 / 2) + 46 * min(F, 60) ** .35 * np.exp(-q / (sg * 2.6))
        y0, x0 = gy[0, 0], gx[0, 0]
        if y0 < 0 or x0 < 0 or gy[-1, 0] >= n or gx[0, -1] >= n:
            continue
        img[y0:y0 + 2 * R + 1, x0:x0 + 2 * R + 1] += v[..., None] * c / 255
    os.makedirs(os.path.dirname(CACHE), exist_ok=True); t = CACHE + f".{os.getpid()}.npy"
    np.save(t, np.clip(img, 0, 255).astype(np.uint8)); os.replace(t, CACHE)


if not os.path.exists(CACHE):
    make_sky()
MIP = [np.load(CACHE)]
for _ in range(6):
    MIP.append(cv2.pyrDown(MIP[-1]))
Q = 1.5 if S > 1 else 1.0                               # sky is rendered at Q x layout size, then enlarged


def lensed(ppd, look, lens=None, te=0.0, shadow=0.0):
    """Sky picture. look: field position (deg) at the picture point (540, 1040); lens: (deg, deg) position relative to it."""
    w, h = int(W * Q), int(H * Q)
    x = ((np.arange(w, dtype=np.float32) + .5) / Q - 540) / ppd
    y = ((np.arange(h, dtype=np.float32) + .5) / Q - 1040) / ppd
    X, Y = np.meshgrid(x, y)
    foot = PPD / (ppd * Q)
    if te > 0:
        dx, dy = X - lens[0], Y - lens[1]; r2 = dx * dx + dy * dy + 1e-9; k = te * te / r2
        X, Y = X - k * dx, Y - k * dy
        lod = np.log2(np.maximum(foot * (1 + k), 1.0))
    else:
        lod = np.full_like(X, math.log2(max(foot, 1.0)))
    X, Y = (X + look[0] + FIELD / 2) * PPD, (Y + look[1] + FIELD / 2) * PPD
    lod = np.minimum(lod, len(MIP) - 1.01); out = np.zeros((h, w, 3), np.float32)
    lo, hi = int(lod.min()), min(int(lod.max()) + 1, len(MIP) - 1)
    for L in range(lo, hi + 1):
        wgt = np.clip(1 - np.abs(lod - L), 0, 1)
        if wgt.max() <= 0:
            continue
        s = cv2.remap(MIP[L], X / 2 ** L, Y / 2 ** L, cv2.INTER_LINEAR if foot > .8 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        out += s.astype(np.float32) * wgt[..., None]
    if te > 0 and shadow > 0:
        r = np.sqrt(r2)
        out *= np.clip((r - shadow) * ppd * Q + .5, 0, 1)[..., None]
    return out


_sky = {}


def sky_params(T):
    """(ppd, look, lens, te, shadow) of the night-sky scenes."""
    if T < T_PLAN:                                  # opening shot, black hole at the Moon's distance
        return 250, (0.15 * T / 5, 0.0), (1.05 - 0.36 * T, -0.10 + 0.05 * T), theta_e(1), SHADOW
    if T_PATCH <= T < T_SEA:
        t = T - T_PATCH
        n = lerp(60, 48, clamp(t / 6)); return lerp(300, 1250, ss((t - .7) / 3.4)), (0.95, 0.62), (0.20 - 0.065 * t, 0.10 - .03 * t), theta_e(n), SHADOW / n
    if T_SEA <= T < T_RING:
        t = T - T_SEA
        return 330, (0.6 + 0.03 * t, 1.1), (0.55 - 0.10 * t, -0.52), theta_e(lerp(44, 14, clamp(t / 6))), 0
    if T_RING <= T < T_TEAR:
        t = T - T_RING
        n = 14 ** (1 - ss(t / 4.2)); z = ss((T - T_DOT - .3) / 2.2)
        return 240 * (1700 / 240) ** z, (0.1 + 0.015 * t, 0.15), (0.35 - 0.35 * ss(t / 4), -0.15 + .15 * ss(t / 4)), theta_e(n), SHADOW / n
    return None


def backdrop(T):
    p = sky_params(T)
    base = None
    if p is not None:
        base = lensed(p[0], p[1], p[2], p[3], p[4])
    elif T >= T_SAFE:
        base = lensed(250, (0.6, 0.0))
    if base is None:
        return BG.copy()
    a = 1.0
    for x in (T_PLAN, T_PATCH, T_SEA, T_RING, T_TEAR, T_SAFE):
        a = min(a, ss(abs(T - x) / 0.35))
    if T >= T_END - .4:
        a *= 1 - 0.72 * ss((T - T_END + .3) / .6)
    if T < .3:
        a = 1.0
    top = 1 - 0.45 * np.clip((640 - np.arange(base.shape[0]) / Q) / 260, 0, 1)      # calmer behind the caption
    img = Image.fromarray(np.clip(base * a * 0.92 * top[:, None, None], 0, 255).astype(np.uint8))
    return img.resize((W * S, H * S), Image.BICUBIC) if Q != S else img


def poly(d, pts, col, a):
    _poly(d, S, pts, col, a)


_h = np.random.default_rng(14)
_hx = np.linspace(-20, 1100, 90)
HILL = [1420 + 34 * math.sin(x / 170 + 1) + 20 * math.sin(x / 61) + 7 * math.sin(x / 23 + 2) for x in _hx]
TOWN = [(float(_h.uniform(20, 1060)), float(_h.uniform(8, 60)), float(_h.uniform(1.6, 3.2))) for _ in range(70)]


def hills(d, T, a, lights=True):
    poly(d, [(-20, 1940)] + list(zip(_hx, HILL)) + [(1100, 1940)], (5, 7, 14), a)
    if lights:
        for x, dy, r in TOWN:
            y = float(np.interp(x, _hx, HILL)) + dy
            circ(d, x, y, r, fill=rgba((255, 205, 130), a * (.7 + .3 * math.sin(3 * T + x))))


def ring_label(texts, p, text, a, dy=0, col=WHITE):
    x = 540 + p[2][0] * p[0]; y = 1040 + p[2][1] * p[0] + p[3] * p[0]
    texts.append((label_sprite(text, POP, 34, col), min(max(x, 230), 850), y + 52 + dy, a))


def scene_hook(img, d, T, texts):
    a = win(T, -1.0, T_PLAN + .05, .2, .35)
    if a <= .004:
        return
    hills(d, T, a)
    texts.append((label_sprite("computer simulation · zoomed in, glow brightened", size=26, fill=GREY), 540, 1545, a))


# ---------- the planets: a small N-body simulation in astronomical units, years, solar masses ----------
PL = [("Earth", 1.0, (95, 165, 255), 9, .7), ("Mars", 1.52, (255, 130, 90), 8, 2.4), ("Jupiter", 5.2, (240, 200, 150), 17, 4.1), ("Saturn", 9.58, (235, 215, 160), 15, 1.1)]


def planets():
    G = 4 * math.pi ** 2; dt = 2e-4
    P, Vv = [np.zeros(2)], [np.zeros(2)]
    for _, r, _, _, ph in PL:
        P.append(r * np.array([math.cos(ph), math.sin(ph)])); v = math.sqrt(G / r); Vv.append(v * np.array([-math.sin(ph), math.cos(ph)]))
    vin = 30 / 4.74                                      # 30 km/s in AU per year
    P.append(np.array([22.0, 17.0])); u = -P[-1] / np.linalg.norm(P[-1]); c, s = math.cos(.17), math.sin(.17)
    sp = math.sqrt(vin ** 2 + 2 * G * 11 / np.linalg.norm(P[-1])); Vv.append(sp * np.array([c * u[0] - s * u[1], s * u[0] + c * u[1]]))
    P, Vv = np.array(P), np.array(Vv); M = np.array([1.0, 3e-6, 3e-7, 9.5e-4, 2.9e-4, 10.0])
    def acc(p):
        d = p[None] - p[:, None]; r2 = (d ** 2).sum(-1) + 1e-5; np.fill_diagonal(r2, np.inf)
        return G * (M[None, :, None] * d / r2[..., None] ** 1.5).sum(1)
    out, A = [], acc(P)
    for i in range(int(3.2 / dt)):
        Vv = Vv + .5 * dt * A; P = P + dt * Vv; A = acc(P); Vv = Vv + .5 * dt * A
        if i % 20 == 0:
            out.append(P - P[0])
    return np.array(out)


NB = planets()
_bd = np.linalg.norm(NB[:, 5], axis=1)
I_END = int(np.argmin(np.where(_bd < 2.6, 0, 1))) if (_bd < 2.6).any() else int(np.argmin(_bd))


def scene_planets(img, d, T, texts):
    a = win(T, T_PLAN, T_PATCH, .35, .35)
    if a <= .004:
        return
    t = T - T_PLAN
    for i in range(170):
        circ(d, (i * 397.1) % 1080, (i * 713.7) % 1920, .8 + (i % 5) * .25, fill=rgba(WHITE, .3 * a))
    vw = View(0.25 + .03 * t, 0.95, 1500, 1500, cx=520, cy=1130)
    k = 40.0
    pt = lambda p: vw.p((p[0] * k, 0, -p[1] * k))[:2]
    n = max(int(lerp(0.08, 1, clamp(t / 5.7) ** 0.75) * I_END), 3)
    for j, (nm, r, col, R, ph) in enumerate(PL):
        line(d, [pt((r * math.cos(q / 60 * TAU), r * math.sin(q / 60 * TAU))) for q in range(61)], rgba(GREY, .28 * a), 2)
        i0 = max(0, n - int(.9 * len(NB) / 3.2)); tr = [pt(NB[i, j + 1]) for i in range(i0, n, 6)] + [pt(NB[n - 1, j + 1])]
        line(d, tr, rgba(col, .85 * a), 4)
        x, y = tr[-1]; circ(d, x, y, R, fill=rgba(col, a))
        if nm != "Mars":
            texts.append((label_sprite(nm, POP, 27, col), x - (70 if nm == "Jupiter" else 0), y - R - 22 + (26 if nm == "Jupiter" else 0), a))
    x, y = pt((0, 0))
    for q, al in ((40, .10), (28, .2), (18, 1)):
        circ(d, x, y, q, fill=rgba((255, 210, 110), al * a))
    tr = [pt(NB[i, 5]) for i in range(0, n, 6)] + [pt(NB[n - 1, 5])]
    tr = [q for q in tr if -300 < q[0] < 1400 and 300 < q[1] < 1900]
    if len(tr) > 1:
        line(d, tr, rgba(VIOL, .55 * a), 4)
    if tr:
        x, y = tr[-1]
        for q, al in ((34, .15), (26, .35)):
            circ(d, x, y, q, outline=rgba(VIOL, al * a), width=5)
        circ(d, x, y, 17, fill=rgba((0, 0, 0), a), outline=rgba(VIOL, a), width=4)
        if 60 < x < 1000 and y > 660:
            texts.append((label_sprite("black hole", POP, 32, VIOL), x + 125 if x < 790 else min(x, 890), y + 4 if x < 790 else y + 54, a))
    texts.append((label_sprite("computed orbits · bodies enlarged", size=26, fill=GREY), 540, 1545, a))


def scene_patch(img, d, T, texts):
    a = win(T, T_PATCH, T_SEA, .35, .35)
    if a <= .004:
        return
    p = sky_params(T)
    b = a * ss((T - T_PATCH - 3.4) / .5)
    ring_label(texts, p, "50 times farther than the Moon", b)
    texts.append((label_sprite("zoomed in", size=26, fill=GREY), 540, 1545, a))


from scipy import ndimage
_wn = ndimage.gaussian_filter(np.random.default_rng(6).normal(size=(512, 512)).astype(np.float32), 2.2, mode="wrap"); _wn /= _wn.std()


def sea(T, yh, a):
    """A rough sea seen from above the shore; yh = height of the horizon in the picture."""
    k = Q; w, h = int(W * k), int((H - yh) * k)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dy = yy / k + 1.5; depth = 5200 / dy                 # perspective
    u = (xx / k - 540) * depth / 420; v = depth * 3.0
    m = lambda s, ox, oy: cv2.remap(_wn, np.mod(u * s + ox, 511).astype(np.float32), np.mod(v * s + oy, 511).astype(np.float32), cv2.INTER_LINEAR)
    n = .6 * m(1.0, 26 * T, 34 * T) + .5 * m(2.3, -30 * T, 48 * T)
    near = np.clip(dy / 420, 0, 1); fade = np.clip(dy / 60, 0, 1)
    n = n + .35 * m(5.1, 60 * T, -22 * T) * near
    crest = np.clip(n - 1.05, 0, 1.2) * fade * (1 - .72 * near)
    c = np.stack([7 + 12 * near, 15 + 24 * near, 32 + 34 * near], -1) * (1 + .28 * n * fade)[..., None] + (crest * (45 + 60 * near))[..., None] * np.array([.75, .95, 1.1])
    return Image.fromarray(np.clip(c * a, 0, 255).astype(np.uint8)).resize((W * S, int(round((H - yh) * S))), Image.BICUBIC)


def scene_sea(img, d, T, texts):
    a = win(T, T_SEA, T_RING, .35, .35)
    if a <= .004:
        return
    t = T - T_SEA
    hills(d, T, a)
    yh = lerp(1478, 1150, ss((t - .6) / 5.0)) + 5 * math.sin(1.7 * T)
    yh = round(yh * S) / S
    CUR.paste(sea(T, yh, a), (0, int(yh * S)), None)
    b = a * ss((t - 1.6) / .5)
    texts.append((label_sprite("the town is under water", POP, 32, (255, 205, 130)), 540, 1400, a * ss((t - 4.0) / .5)))


_moon = {}


def scene_ring(img, d, T, texts):
    a = win(T, T_RING, T_TEAR, .35, .35)
    if a <= .004:
        return
    p = sky_params(T)
    b = a * win(T, T_RING + 3.3, T_DOT + .5, .5, .4)
    if b > .004:
        R = .259 * p[0]
        if S not in _moon:
            l = np.array([-.5, .35, .79]); _moon[S] = mp.sphere_sprite(mp.MOON_TEX * .72, .259 * 240 * S, l / np.linalg.norm(l), .3, 0, False)
        sp = _moon[S]; x, y = 205, 1385
        CUR.paste(sp, (int(x * S - sp.width / 2), int(y * S - sp.height / 2)), sp.getchannel("A").point(lambda v: int(v * b)))
        texts.append((label_sprite("the Moon, for size", POP, 30, WHITE), 260, 1475, b))
        x0, y0 = 540 + p[2][0] * p[0], 1040 + p[2][1] * p[0]; r = p[3] * p[0]
        line(d, [(x0 - r, y0 + r + 40), (x0 + r, y0 + r + 40)], rgba(GOLD, b), 5)
        for s in (-1, 1):
            line(d, [(x0 + s * r, y0 + r + 24), (x0 + s * r, y0 + r + 56)], rgba(GOLD, b), 5)
    c = a * ss((T - T_DOT - 2.4) / .4)
    x0, y0 = 540 + p[2][0] * p[0], 1040 + p[2][1] * p[0]; r = p[4] * p[0]
    line(d, [(x0 + 150, y0 - 170), (x0 + r + 16, y0 - r - 18)], rgba(GOLD, c), 6)
    line(d, [(x0 + r + 16, y0 - r - 18), (x0 + r + 48, y0 - r - 20)], rgba(GOLD, c), 6)
    line(d, [(x0 + r + 16, y0 - r - 18), (x0 + r + 18, y0 - r - 50)], rgba(GOLD, c), 6)
    texts.append((label_sprite("the black hole", POP, 38, GOLD), x0 + 190, y0 - 205, c))
    texts.append((label_sprite("zoomed in", size=26, fill=GREY), 540, 1545, a))


# ---------- Earth pulled apart: free particles falling past the black hole (self-gravity ignored inside the Roche limit) ----------
NP = 11000
_g = np.random.default_rng(31)
_v = _g.normal(size=(NP, 3)); _v /= np.linalg.norm(_v, axis=1)[:, None]
_rad = np.where(np.arange(NP) < 5200, 1.0, _g.random(NP) ** (1 / 3) * .97)
E0 = _v * _rad[:, None]
_la, _lo = np.arcsin(E0[:, 1] / _rad), np.arctan2(E0[:, 0], E0[:, 2])
_tu = ((_lo + 1.2 + math.pi) / TAU * mp.TW).astype(int) % mp.TW; _tv = np.clip(((math.pi / 2 - _la) / math.pi * mp.TH).astype(int), 0, mp.TH - 1)
ECOL = np.where((_rad > .995)[:, None], mp.EARTH_TEX[_tv, _tu] * .75, np.stack([225 - 0 * _rad, 60 + 120 * (1 - _rad), 24 + 30 * (1 - _rad)], -1))


def tear():
    """Units: Earth radii; time in units chosen so the fall takes about 1. Starts at 20 Earth radii with an offset."""
    c = np.array([20.0, 5.0, 0]); X = E0 + c; GMb = 5000.0
    v0 = -c / 20.6 * 14.0 + np.array([0, -4.0, 0]); Vx = np.tile(v0, (NP, 1)) * 1.0
    out = []; dt = .002
    for i in range(520):
        if i % 8 == 0:
            out.append(X.astype(np.float32).copy())
        r = np.linalg.norm(X, axis=1); A = -GMb * X / (r ** 3 + .5)[:, None]
        Vx += A * dt; X = X + Vx * dt
    return np.array(out)


TEAR = tear()
_far = np.array([np.linalg.norm(f, axis=1).min() for f in TEAR])
TN = min(int(np.argmax(_far < 2.2)) + 9, len(TEAR) - 1) if (_far < 2.2).any() else len(TEAR) - 1


def scene_tear(img, d, T, texts):
    a = win(T, T_TEAR, T_SAFE, .35, .35)
    if a <= .004:
        return
    t = T - T_TEAR
    for i in range(170):
        circ(d, (i * 397.1) % 1080, (i * 713.7) % 1920, .8 + (i % 5) * .25, fill=rgba(WHITE, .35 * a))
    u = clamp((t - .4) / 5.0) ** .72 * (TN - 1); i = int(u); f = u - i
    P = TEAR[i] * (1 - f) + TEAR[min(i + 1, len(TEAR) - 1)] * f
    c = np.median(P, axis=0); w = ss((t - .5) / 1.5)
    cn = max(float(np.linalg.norm(c)), 1.0); z = lerp(225, min(125, 620 / cn), w)
    foc = c * (1 - min(.5, 295 * w / (z * cn)))          # keeps Earth inside the picture while the view pulls back   # pull back until the black hole is in view
    sx = lambda X, Y: (540 + (X - foc[0]) * z, 1100 - (Y - foc[1]) * z)
    x, y = sx(P[:, 0], P[:, 1]); bx, by = sx(0, 0)
    lam = np.clip(E0 @ np.array([-.45, .5, .74]), 0, 1) * .85 + .25
    heat = ss((t - .8) / 2.5); surf = _rad > .995
    k = np.where(surf, lam, 1.0)[:, None]
    hot = np.array([255, 130, 50])
    col = np.clip(ECOL * k * (1 - .45 * heat) + hot * .45 * heat, 0, 255).astype(int)
    grains = ss((t - .35) / .5)
    size = np.where(surf, .036, .024) * z * (1 + .5 * heat); size = np.maximum(size, 1.5)
    if grains > .004:
        for q in np.argsort(P[:, 2]):
            if -20 < x[q] < 1100 and 560 < y[q] < 1940:
                circ(d, x[q], y[q], size[q], fill=rgba(tuple(col[q]), a * grains))
    if grains < 1:
        l = np.array([-.45, .5, .74]); R = z * S * (1.0 if S == 1 else .6)
        sp = mp.sphere_sprite(mp.EARTH_TEX * .75, R, l / np.linalg.norm(l), 1.2, 0, True)
        if S > 1:
            sp = sp.resize((int(sp.width / .6), int(sp.height / .6)), Image.BICUBIC)
        ex, ey = sx(c[0], c[1])
        CUR.paste(sp, (int(ex * S - sp.width / 2), int(ey * S - sp.height / 2)), sp.getchannel("A").point(lambda v: int(v * a * (1 - grains))))
    if bx > -60 and w > .02:
        for q, al in ((40, .10), (31, .22)):
            circ(d, bx, by, q, outline=rgba((255, 190, 120), al * a * w), width=8)
        circ(d, bx, by, 22, fill=rgba((0, 0, 0), a * w), outline=rgba((255, 200, 140), a * w), width=4)
        texts.append((label_sprite("black hole", POP, 30, WHITE), min(max(bx, 150), 900), by + 66, a * w))
    texts.append((label_sprite("simulation, not to scale", size=26, fill=GREY), 540, 1545, a))


def scene_safe(img, d, T, texts):
    a = win(T, T_SAFE, T_END, .35, .35)
    if a <= .004:
        return
    hills(d, T, a)


def jupiter_tex():
    n = mp.fbm([mp.SP[0] * 1.2, mp.SP[1] * 5, mp.SP[2] * 1.2], 2.2, 5, 11) - .5
    m = mp.fbm([mp.SP[0] * 2, mp.SP[1] * 9, mp.SP[2] * 2], 3.0, 4, 12) - .5
    la = np.arcsin(np.clip(mp.SP[1], -1, 1)) * np.ones_like(n)
    b = np.sin(la * 13 + 2.6 * n) * .6 + np.sin(la * 29 + 4 * m) * .28 + .5 * n
    c = np.array([176, 132, 96]) + b[..., None] * np.array([52, 54, 56])
    lo = np.arctan2(mp.SP[0], mp.SP[2]); e = ((lo - .2) / .30) ** 2 + ((la + .38) / .13) ** 2
    return np.clip(c + (np.exp(-e ** 1.6)[..., None]) * (np.array([190, 84, 52]) - c) * .9, 0, 255)


_jt = None


def scene_end(img, d, T, texts):
    global _jt
    a = win(T, T_END, DUR + 9, .4, .1)
    if a <= .004:
        return
    if _jt is None:
        _jt = jupiter_tex() * .8
    t = T - T_END
    R = lerp(235, 330, ss(t / 6)); l = np.array([-.6, .35, .72])
    k = 1.0 if S == 1 else 1.4
    sp = mp.sphere_sprite(_jt, R * k, l / np.linalg.norm(l), .12 * t - .1, .12, False)
    sp = sp.resize((int(sp.width * S / k), int(sp.height * S / k)), Image.BICUBIC)
    CUR.paste(sp, (int(540 * S - sp.width / 2), int(1080 * S - sp.height / 2)), sp.getchannel("A").point(lambda v: int(v * a)))
    texts.append((label_sprite("Subscribe to come along", POP, 46, WHITE), 540, 1490, a * ss((t - .5) / .4)))


SCENES = (scene_hook, scene_planets, scene_patch, scene_sea, scene_ring, scene_tear, scene_safe, scene_end)


# ---------- frame ----------
def frame(T):
    global CUR
    img = backdrop(T)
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

