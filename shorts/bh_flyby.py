#!/usr/bin/env python3
"""What you'd see if a black hole drifted past Earth. Planck to Parsec #41. A computed simulation.
Black hole of 10 solar masses, horizon radius Rs = 2GM/c^2 = 29.5 km (59 km across), no disc.
Sky: point-mass lens equation, source = image - thetaE^2 / image, thetaE = sqrt(2 Rs / D) for distant stars.
  at 50 Moon distances: ring 0.20 deg wide, tides 2,170 times the Moon's; at 1 Moon distance: ring 1.42 deg wide (Moon 0.52)
  dark spot (shadow) 5.2 Rs / D across = 0.023 deg.
Stars: Hipparcos positions, brightness and colours (light_speed_stars.npz), Orion behind the hole; stars fainter than its limit are simulated.
Picture is composed in numpy/OpenCV at 1.5x (Q) and enlarged; caches live in build/bh_flyby.
Planets: N-body simulation, black hole arriving at 30 km/s, Sun-centred view.
Break-up: Earth passes its Roche limit (about 1.2 million km for a rigid body, 3 Moon distances) before the last scene.
Nearest known black hole: Gaia BH21, about 650 light-years (ESA, December 2026).
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw
import cv2
_remap = cv2.remap


def _remap32(src, mx, my, *a, **k):
    return _remap(src, np.asarray(mx, np.float32), np.asarray(my, np.float32), *a, **k)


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

_e = mp.EARTH_TEX.astype(np.float32); _l = _e.mean(-1, keepdims=True)      # Earth in its natural, softer colours
EARTH = np.clip((_l + (_e - _l) * .62) * np.array([.98, 1.0, 1.0]), 0, 255).astype(np.float32)
RS = 29.53                                              # km
LDIST = 384400.0


def theta_e(n):
    """Einstein angle in degrees at n Moon distances."""
    return math.degrees(math.sqrt(2 * RS / (n * LDIST)))


SHADOW = math.degrees(5.196 * RS / LDIST)               # radius of the dark spot at one Moon distance, degrees

# ---------- noise and the sky ----------
BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "bh_flyby")
Q = 1.5 if S > 1 else 1.0                               # the picture is composed at Q x layout size, then enlarged
QW, QH = int(W * Q), int(H * Q)
FIELD, PPD = 11.0, 540                                  # degrees, pixels per degree of the big sky picture


def fbm2(n, cells, octs, seed, gain=.55, ridged=False):
    r = np.random.default_rng(seed); out = np.zeros((n, n), np.float32); a, tot = 1.0, 0
    for o in range(octs):
        c = min(int(cells * 2 ** o) + 3, n)
        g = cv2.resize(r.random((c, c)).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)
        if ridged:
            g = 1 - np.abs(2 * g - 1)
        out += a * g; tot += a; a *= gain
    return out / tot


def warp2(f, dx, dy, amt):
    n = f.shape[0]; y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    return _remap32(f, x + (dx - .5) * amt * n, y + (dy - .5) * amt * n, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def cached(name, fn):
    f = os.path.join(BUILD, name + ".npy")
    if not os.path.exists(f):
        os.makedirs(BUILD, exist_ok=True); t = f + f".{os.getpid()}.npy"; np.save(t, fn()); os.replace(t, f)
    return np.load(f)


# ---------- the stars: a real catalogue, drawn as points ----------
C0 = (84.2, -2.2)                                       # sky centre: Orion's belt (right ascension, declination, degrees)
ENL = 7.0                                               # in the wide night views only the bending is enlarged


def bv_rgb(bv):
    p = np.array([-.35, 0, .35, .7, 1.1, 1.6, 2.2])
    c = np.array([[.70, .81, 1], [.82, .89, 1], [.97, .98, 1], [1, .96, .89], [1, .87, .71], [1, .77, .55], [1, .66, .42]])
    return np.stack([np.interp(bv, p, c[:, q]) for q in range(3)], 1).astype(np.float32)


def load_stars():
    """x (right), y (down) in degrees around C0 (stereographic), magnitude, colour. Hipparcos stars; faint ones below its limit are simulated."""
    d = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "light_speed_stars.npz"))["s"].astype(float)
    ra, de, r0, d0 = np.radians(d[:, 0] - C0[0]), np.radians(d[:, 1]), 0, math.radians(C0[1])
    cc = math.sin(d0) * np.sin(de) + math.cos(d0) * np.cos(de) * np.cos(ra); k = np.degrees(2 / (1 + np.maximum(cc, -.9)))
    x, y = -k * np.cos(de) * np.sin(ra), -k * (math.cos(d0) * np.sin(de) - math.sin(d0) * np.cos(de) * np.cos(ra))
    m = cc > math.cos(math.radians(78)); X, Y, M, B = x[m], y[m], d[m, 2], d[m, 3]
    r = np.random.default_rng(8)
    def faint(cx, cy, h, dens, m0, m1):
        n = int(dens * 4 * h * h); u = r.random(n); g = .36
        return cx + r.uniform(-h, h, n), cy + r.uniform(-h, h, n), np.log10(10 ** (g * m0) + u * (10 ** (g * m1) - 10 ** (g * m0))) / g, r.normal(.75, .4, n)
    F = [faint(0, 0, 40, 12, 8.6, 11.2), faint(.2, -.85, 7, 45, 9.6, 12.5), faint(.2, -.85, 1.3, 600, 12.5, 15), faint(TELE[0], TELE[1], 1.0, 900, 12.0, 15)]
    A = [np.concatenate([a] + [f[q] for f in F]) for q, a in enumerate((X, Y, M, B))]
    A = [np.append(a, v) for a, v in zip(A, (TELE[0] + .042, TELE[1] - .010, 8.6, .6))]     # one brighter star for the telescope scene
    grp = np.concatenate([np.zeros(len(X))] + [np.full(len(f[0]), g) for f, g in zip(F, (0, 1, 1, 2))] + [[2]])   # 1: zoomed views only, 2: telescope only
    return A[0], A[1], A[2], bv_rgb(A[3]), grp, r.uniform(0, TAU, len(A[0])), r.uniform(5, 13, len(A[0]))


TELE = (1.75, .75)                                      # where the telescope points
STX, STY, STM, STC, STG, STP, STW = load_stars()
_X0, _Y0 = np.meshgrid((np.arange(QW, dtype=np.float32) + .5) / Q - 540, (np.arange(QH, dtype=np.float32) + .5) / Q - 1000)


def splat(img, x, y, amp, col):
    """Points of light at picture pixels x, y. Faint ones are tiny dots; bright ones saturate and get a small soft halo."""
    h, w = img.shape[:2]; m = (x > -60) & (x < w + 60) & (y > -60) & (y < h + 60) & (amp > .012); x, y, amp, col = x[m], y[m], amp[m], col[m]
    sg = .62 * Q * (1 + .34 * np.clip(amp - .6, 0, 14) ** .55); R = 3 if Q > 1 else 2
    sm = amp < 1.6; xs, ys, a, c, g = x[sm], y[sm], amp[sm], col[sm], sg[sm]; xi, yi = np.floor(xs).astype(int), np.floor(ys).astype(int)
    for dy in range(-R + 1, R + 1):
        for dx in range(-R + 1, R + 1):
            X, Y = xi + dx, yi + dy; ok = (X >= 0) & (X < w) & (Y >= 0) & (Y < h)
            v = a * np.exp(-((X + .5 - xs) ** 2 + (Y + .5 - ys) ** 2) / (2 * g * g)); np.add.at(img, (Y[ok], X[ok]), (v[ok, None] * c[ok]).astype(np.float32))
    for xx, yy, a, c, g in zip(x[~sm], y[~sm], amp[~sm], col[~sm], sg[~sm]):
        R2 = int(g * 14); x0, x1, y0, y1 = max(int(xx) - R2, 0), min(int(xx) + R2 + 1, w), max(int(yy) - R2, 0), min(int(yy) + R2 + 1, h)
        if x1 <= x0 or y1 <= y0:
            continue
        gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32); q = np.hypot(gx + .5 - xx, gy + .5 - yy)
        v = 2.6 * np.exp(-(q / g) ** 2 / 2); hl = .15 * min(a, 14) ** .8 * np.exp(-q / (g * 1.7)) * np.clip(1 - q / R2, 0, 1)
        img[y0:y1, x0:x1] += v[..., None] * (.45 + .55 * c) + hl[..., None] * c
    return img


def lensed(ppd, look, lens=None, te=0.0, shadow=0.0, y1=None, T=None, deep=0.0, dim=1.0, boost=.5, skyglow=1.0):
    """The night sky (uint8, QH x QW). look = sky position (deg) at the picture point (540, 1000); lens relative to it.
    Each star gives two images, theta = (b +- sqrt(b^2 + 4 te^2)) / 2, each brightened or dimmed by its true magnification
    (boost < 1 lifts the dimmed inner images)."""
    n = QH if y1 is None else min(int(y1 * Q), QH)
    m0 = 6.3 + 3.7 * math.log10(max(ppd, 32) / 32) + deep; X, Y = STX - look[0], STY - look[1]; C = STC
    use = (STM < m0 + 5.2) & (STG <= (2 if deep > 0 else 1 if ppd > 100 else 0)); X, Y, M, C, P, W_ = X[use], Y[use], STM[use], C[use], STP[use], STW[use]
    f = 10 ** (-.4 * (M - m0)); imgs = []
    if te > 0:
        dx, dy = X - lens[0], Y - lens[1]; b = np.hypot(dx, dy) + 1e-6; q = np.sqrt(b * b + 4 * te * te); u = b / te; mu = (u * u + 2) / (u * np.sqrt(u * u + 4))
        for sgn in (1, -1):
            th = (b + sgn * q) / 2; mg = np.clip((mu + sgn) / 2, 1e-9, 400); mg = np.where(mg < 1, mg ** boost, mg); ok = np.abs(th) > shadow
            imgs.append((lens[0] + dx / b * th, lens[1] + dy / b * th, f * mg * ok))
    else:
        imgs.append((X, Y, f))
    out = np.zeros((n, QW, 3), np.float32)
    v = np.clip((_Y0[:n, :1] + 1000) / 1200, 0, 1.2)[..., None]                        # a clear dark night, faintly lighter low down
    out += (np.array([.012, .016, .026]) + np.array([.075, .080, .088]) * v ** 3.2 * (T is not None)) * skyglow
    for x, y, a in imgs:
        a = .85 * a ** .56 * dim
        if T is not None:
            a = a * (1 + .16 * np.sin(W_ * T + P) * np.sin(.61 * W_ * T + 2 * P))       # twinkling
            a = a * np.clip(1 - .62 * np.clip((y * ppd + 1000 - 700) / 520, 0, 1) ** 2, .2, 1)      # air dims low stars
        splat(out, (540 + x * ppd) * Q, (1000 + y * ppd) * Q, a, C)
    if te > 0:                                           # a bright star (nearly) exactly behind the hole is drawn out into arcs, then a full ring
        k = np.where((f > 9) & (b < .16 * te))[0]
        if len(k):
            rx, ry = _X0[:n] / ppd - lens[0], _Y0[:n] / ppd - lens[1]; rr = np.hypot(rx, ry); ph = np.arctan2(ry, rx)
            for i in k:
                e = b[i] / te; wd = .035 / max(e, .004); d1 = np.abs((ph - math.atan2(dy[i], dx[i]) + math.pi) % TAU - math.pi); c0 = np.cos(d1)
                rad = te * (1 + .5 * e * c0); ang = np.exp(-(d1 / wd) ** 2) + np.exp(-((math.pi - d1) / wd) ** 2); q = np.abs(rr - rad) * ppd
                w0 = 1.5 + .004 * te * ppd; st = min(1, (f[i] / 30) ** .3) * min(1, max(0, (.16 - e) / .06))
                out += (st * np.minimum(ang, 1) * (1.15 * np.exp(-(q / w0) ** 2) + .17 * np.exp(-q / (w0 * 5))))[..., None].astype(np.float32) * (.4 + .6 * C[i])
    if te > 0 and shadow * ppd > 2:
        r = np.hypot(_X0[:n] / ppd - lens[0], _Y0[:n] / ppd - lens[1]) * ppd; R = shadow * ppd
        out *= np.clip((r - R) * Q + .5, 0, 1)[..., None]
        out += (.55 * np.exp(-((r - R - .8) / (.7 + .018 * R)) ** 2) * min(1, R / 12))[..., None] * np.array([1, .97, .92])   # light that circled the hole
    return np.clip(255 * (1 - np.exp(-1.7 * out)), 0, 255).astype(np.uint8)


def spot_lens(img, x, y, te, hole):
    """Bend an already composed picture around a point (layout units); used for the small black holes seen from outside."""
    R = te * 5; x0, x1, y0, y1 = [int(v * Q) for v in (x - R, x + R, y - R, y + R)]
    X0, X1, Y0, Y1 = max(x0, 0), min(x1, QW), max(y0, 0), min(y1, QH)
    if X1 - X0 < 4 or Y1 - Y0 < 4:
        return img
    gy, gx = np.mgrid[Y0:Y1, X0:X1].astype(np.float32); dx, dy = gx / Q - x, gy / Q - y; r2 = dx * dx + dy * dy + 1e-4; r = np.sqrt(r2)
    k = te * te / r2 * np.clip((R - r) / (R * .4), 0, 1)
    out = _remap32(img, ((x + dx * (1 - k)) * Q).astype(np.float32), ((y + dy * (1 - k)) * Q).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    a = np.clip((r - hole) * Q + .5, 0, 1)[..., None]
    rim = np.exp(-((r - hole * 1.10) / (hole * .07)) ** 2)[..., None] * np.array([255, 214, 170]) * .75
    img[Y0:Y1, X0:X1] = np.clip(out * a + rim, 0, 255).astype(np.uint8)
    return img


# ---------- the landscape: far mountains, a bay with a town, a ridge with someone watching ----------
def ridge(seed, base, amp, rough, n=None):
    n = n or QW; r = np.random.default_rng(seed); x = np.linspace(0, 1, n); y = np.zeros(n); a = 1.0; c = 3
    for o in range(8):
        k = r.random(c + 2); i = x * c; j = i.astype(int); f = i - j
        f = f * f * (3 - 2 * f) if o < 2 else f
        y += a * (k[j] * (1 - f) + k[j + 1] * f - .5); a *= rough; c *= 2
    return base - amp * y


SHORE = 1262.0
LAYERS = [(21, 1185, 170, .50, (21, 23, 28), (34, 36, 41)), (22, 1222, 120, .50, (14, 16, 20), (25, 27, 32)), (23, 1246, 62, .52, (8, 9, 12), (16, 17, 21))]
FARPROF = [ridge(a, b, c, d) for a, b, c, d, _, _ in LAYERS]
_tr = np.random.default_rng(5)
LIGHTS = [(float(x), float(_tr.uniform(1, 13)), float(_tr.uniform(.5, 1.25)), int(_tr.integers(0, 3)), float(_tr.uniform(0, 6)))
          for x in np.concatenate([_tr.normal(640, 120, 70), _tr.normal(330, 60, 22), _tr.uniform(60, 1020, 26)])]


def far_land(img, glow=1.0, lights=1.0, T=0.0):
    """Mountains and town drawn into the picture above the shore line."""
    n = img.shape[0]; yy = (np.arange(n, dtype=np.float32)[:, None] + .5) / Q
    y0 = int(1000 * Q); sub = img[y0:].astype(np.float32); yy = yy[y0:]
    for (sd, b, am, ro, c0, c1), pr in zip(LAYERS, FARPROF):
        a = np.clip((yy - pr[None]) * Q + .5, 0, 1)[..., None]; h = np.clip((yy - pr[None]) / 150, 0, 1)[..., None]
        sub = sub * (1 - a) + (np.array(c0, np.float32) * (1 - h) + np.array(c1, np.float32) * h) * .62 * glow * a
    img[y0:] = np.clip(sub, 0, 255).astype(np.uint8)
    if lights > 0:
        for x, up, r, c, ph in LIGHTS:
            col = ((255, 196, 118), (255, 224, 176), (255, 160, 86))[c]; k = lights * (.82 + .18 * math.sin(2.3 * T + ph))
            cx, cy = int(x * Q), int((SHORE - up) * Q); R = max(int(5 * r * Q), 2)
            y1, y2, x1, x2 = cy - R, min(cy + R + 1, n), cx - R, cx + R + 1
            if y1 < 0 or y2 <= y1 or x1 < 0 or x2 > QW:
                continue
            gy, gx = np.mgrid[y1:y2, x1:x2]; q = ((gx - cx) ** 2 + (gy - cy) ** 2) / (1.15 * r * Q) ** 2
            img[y1:y2, x1:x2] = np.clip(img[y1:y2, x1:x2] + (np.exp(-q / 2) + .16 * np.exp(-q / 14))[..., None] * np.array(col) * k, 0, 255).astype(np.uint8)
    return img


from scipy import ndimage
_wn = sum(ndimage.gaussian_filter(np.random.default_rng(6 + i).normal(size=(512, 512)).astype(np.float32), g, mode="wrap") * g * w for i, (g, w) in enumerate(((1.3, .5), (3.0, .9), (7.0, 1.2))))
_wn /= _wn.std(); _wn = np.pad(_wn, ((0, 2), (0, 2)), mode="wrap")


def water(up, yl, T, rough, y2=1920):
    """Everything below the water line yl (layout), mirroring the picture `up`. rough 0 = calm bay, 1 = heavy sea."""
    a, b = int(yl * Q), int(y2 * Q); n = b - a
    yy, xx = np.mgrid[0:n, 0:QW].astype(np.float32); d = yy / Q + .8; dep = 3600 / (d + 6)
    u = (xx / Q - 540) * dep / 520; v = dep * 5.0
    m = lambda s, ox, oy: _remap32(_wn, np.mod(u * s + ox, 512), np.mod(v * s + oy, 512), cv2.INTER_LINEAR)
    n1, n2 = m(1.0, 9 * T, 14 * T), m(2.7, -13 * T, 23 * T)
    w = .62 * n1 + .5 * n2
    if rough > .01:
        w = w * (1 - .3 * rough) + rough * 1.25 * m(.30, 7 * T, 26 * T)
    near = np.clip(d / 260, 0, 1); amp = (3 + 26 * near) * (.55 + 2.6 * rough)
    sx = xx + w * amp * Q * .55; sy = a - (yy * .92 + 2) + (w * amp * 1.5 - amp * .6 * rough) * Q * np.clip(d / 24, 0, 1)
    ref = _remap32(up, sx, np.clip(sy, 0, a - 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    fres = np.clip(.80 - .46 * near - .16 * w * (.4 + rough), .10, .95)[..., None]
    deep = np.array([5, 8, 11], np.float32) + np.array([4, 7, 9], np.float32) * near[..., None]
    out = ref * fres + deep * (1.1 + .30 * w[..., None] * (.4 + .8 * rough))
    if rough > .01:
        fine = m(6.5, 31 * T, 40 * T)
        foam = np.clip(w - 1.0, 0, 1.5) * rough * np.clip(d / 30, 0, 1) * np.clip(.10 + .60 * n2 + .65 * fine, 0, 1.3) * (1 - .72 * near)
        out += foam[..., None] * np.array([98, 104, 108])
    return np.clip(out, 0, 255).astype(np.uint8)


def make_front():
    """Foreground ridge with pines and a person, as an alpha mask at picture resolution."""
    k = 2; w, h = QW * k, int(760 * Q) * k; z = Q * k                  # covers y 1160 .. 1920
    im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im); prof = ridge(31, 1462, 95, .46, w) - 1160
    prof = prof + 34 * np.cos(np.linspace(0, 2 * math.pi, w)) * -1
    d.polygon([(0, h)] + [(i, prof[i] * z) for i in range(0, w, 2)] + [(w, h)], fill=255)
    r = np.random.default_rng(12)
    def pine(x, H):
        g = prof[int(np.clip(x * z, 0, w - 1))] + 4; X, G = x * z, g * z; HH = H * z
        d.rectangle([X - .012 * HH, G - .2 * HH, X + .012 * HH, G], fill=255)
        for j in range(26):
            t = j / 26; yy = G - HH * (.08 + .92 * t); ww = HH * .19 * (1 - t) ** .85 * r.uniform(.72, 1.18)
            d.polygon([(X, yy - .055 * HH), (X - ww, yy + .022 * HH), (X - .3 * ww, yy + .004 * HH), (X + .3 * ww, yy + .004 * HH), (X + ww * r.uniform(.8, 1.1), yy + .022 * HH)], fill=255)
    for x in (18, 62, 104, 150, 176, 905, 940, 985, 1022, 1062):
        pine(x + r.uniform(-8, 8), r.uniform(105, 235) * (1.15 if x < 60 or x > 1000 else .8))
    px = 430; g = prof[int(px * z)] + 3; P = lambda X, Y: ((px + X) * z, (g - Y) * z)
    s = 1.42                                             # a person seen from behind, coat and scarf, looking up
    B = lambda pts: d.polygon([P(a * s, b * s) for a, b in pts], fill=255)
    B([(-11, 0), (-4, 0), (-1, 38), (-12, 40)]); B([(3, 0), (11, 0), (12, 40), (0, 38)])
    B([(-15, 32), (15, 32), (13.5, 60), (11, 74), (4, 80), (-4, 80), (-11, 74), (-13.5, 60)])
    B([(-13, 72), (-18, 50), (-17, 34), (-12.5, 34), (-12, 52), (-8, 70)]); B([(13, 72), (18, 50), (17, 34), (12.5, 34), (12, 52), (8, 70)])
    B([(-4.6, 76), (4.6, 76), (4.4, 86), (-4.4, 86)])
    cx, cy = P(-.8 * s, 89.5 * s); R = 7.6 * s * z; d.ellipse([cx - R, cy - R * 1.12, cx + R, cy + R * 1.12], fill=255)
    return np.asarray(im.resize((QW, h // k), Image.LANCZOS))


FRONT_A = cached(f"front4_{QW}", make_front)


def front(img, dy=0.0, rim=(62, 64, 72)):
    y0 = int((1160 + dy) * Q); m = min(FRONT_A.shape[0], QH - y0); a = FRONT_A[:m].astype(np.float32) / 255
    e = np.clip(a - np.roll(a, int(2.2 * Q), axis=0), 0, 1)[..., None]
    img[y0:y0 + m] = np.clip(img[y0:y0 + m] * (1 - a[..., None]) + a[..., None] * np.array([3, 4, 9]) + e * np.array(rim) * .55, 0, 255).astype(np.uint8)
    return img


WPPD = 32.0


def vista(T, lens, te, shadow, look, ppd=WPPD, shore=SHORE, rough=0.0, lights=1.0, dy=0.0):
    up = lensed(ppd, look, lens, te, shadow, y1=shore + 2, T=T, boost=.78)
    haze = np.exp(-((_Y0[:len(up), :1] + 1000 - 1215) / 120) ** 2)[..., None] * np.array([20, 16, 12], np.float32)
    up = far_land(np.clip(up + haze, 0, 255).astype(np.uint8), 1.0, lights, T)
    img = np.empty((QH, QW, 3), np.uint8); a = int(shore * Q); img[:a] = up[:a]
    img[a:] = water(up[:a], shore, T, rough)[:QH - a]
    if rough > .05:                                      # a long wall of water rises along the horizon
        x = np.arange(QW, dtype=np.float32) / Q; big = rough ** 1.7
        hump = 66 * big * (np.exp(-((x - 640 + 9 * (T - T_SEA)) / 330) ** 2) + .35 * np.exp(-((x - 160) / 210) ** 2))
        jag = ndimage.map_coordinates(_wn[:, 40], [np.mod(x * .55 + 7 * T, 512)], order=1) + .6 * ndimage.map_coordinates(_wn[:, 90], [np.mod(x * 1.7 - 11 * T, 512)], order=1)
        pr = shore - hump - rough * (5 + 5 * np.sin(x / 140 + .9 * T) + 3 * np.sin(x / 47 - 1.5 * T) + 2.6 * jag)
        y0 = a - int(120 * Q); yy = (np.arange(y0, a, dtype=np.float32)[:, None] + .5) / Q; al = np.clip((yy - pr[None]) * Q + .5, 0, 1)[..., None]
        dp = yy - pr[None]; rel = np.clip(dp / np.maximum(shore - pr[None], 1), 0, 1)
        tx = _remap32(_wn, np.mod(x[None] * .42 + 5 * T + dp * .05, 512) * np.ones_like(dp), np.mod(dp * 1.6 - 40 * T, 512) * np.ones((1, QW), np.float32), cv2.INTER_LINEAR)
        mir = img[a:a + 1].astype(np.float32)            # blend into the colours of the sea at its foot
        body = np.array([9, 14, 18]) + (1 - rel)[..., None] ** 2 * np.array([18, 30, 35]) + (tx * 7 * (1 - .5 * rel))[..., None]
        body = body * (1 - rel[..., None] ** 2) + cv2.GaussianBlur(mir, (0, 0), 9) * rel[..., None] ** 2
        fo = np.clip(1.25 - dp / (5 + 11 * big * np.clip(1 + .5 * jag[None], .3, 3)), 0, 1) * np.clip(.62 + .5 * tx, 0, 1.2) + .5 * np.clip(tx - 1.15, 0, 1) * (1 - rel)
        body = body + (fo * rough)[..., None] * np.array([158, 166, 172])
        spray = np.exp(-np.clip(-dp, 0, 200) / (9 * big + 1)) * (dp < 0) * big * np.clip(.5 + .4 * jag[None], 0, 1.3) * .30
        out = img[y0:a] * (1 - al) + al * body + spray[..., None] * np.array([126, 133, 140])
        img[y0:a] = np.clip(out, 0, 255).astype(np.uint8)
    return front(img, dy)


def push(img, z, cx=540, cy=1040):
    """Slow camera push-in."""
    if abs(z - 1) < 1e-4:
        return img
    M = np.float32([[z, 0, (1 - z) * cx * Q], [0, z, (1 - z) * cy * Q]])
    return cv2.warpAffine(img, M, (QW, QH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


_vg = 1 - .42 * np.clip((np.hypot(_X0 / 760, (_Y0 + 40) / 1180) - .55) / .75, 0, 1) ** 1.6
_vg = (_vg * (1 - .46 * np.clip((640 - (_Y0 + 1000)) / 300, 0, 1)))[..., None].astype(np.float32)


def add_sprite(img, sp, x, y, a=1.0):
    """Paste an RGBA sprite (made at Q scale) centred on (x, y) in layout units."""
    sp = np.asarray(sp, np.float32); h, w = sp.shape[:2]; X, Y = int(x * Q - w / 2), int(y * Q - h / 2)
    x0, y0, x1, y1 = max(X, 0), max(Y, 0), min(X + w, QW), min(Y + h, QH)
    if x1 <= x0 or y1 <= y0:
        return img
    c = sp[y0 - Y:y1 - Y, x0 - X:x1 - X]; al = c[..., 3:] / 255 * a
    img[y0:y1, x0:x1] = np.clip(img[y0:y1, x0:x1] * (1 - al) + c[..., :3] * al, 0, 255).astype(np.uint8)
    return img


def add_glow(img, x, y, r, col, a):
    x0, x1, y0, y1 = max(int((x - 4 * r) * Q), 0), min(int((x + 4 * r) * Q), QW), max(int((y - 4 * r) * Q), 0), min(int((y + 4 * r) * Q), QH)
    if x1 > x0 and y1 > y0:
        gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32); q = np.hypot(gx / Q - x, gy / Q - y) / r
        g = (np.exp(-q * 1.5) - math.exp(-6)).clip(0)[..., None] * np.array(col) * a
        img[y0:y1, x0:x1] = np.clip(img[y0:y1, x0:x1] + g, 0, 255).astype(np.uint8)
    return img


# ---------- Jupiter and Saturn ----------
def make_jup():
    h, w = 2048, 4096; la = np.linspace(math.pi / 2, -math.pi / 2, h)[:, None]
    def nz(cx, cy, octs, seed):
        r = np.random.default_rng(seed); o = np.zeros((h, w), np.float32); a = 1; t = 0
        for i in range(octs):
            g = r.random((cy * 2 ** i + 2, cx * 2 ** i)).astype(np.float32); g = np.concatenate([g, g[:, :1]], 1)
            o += a * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC); t += a; a *= .56
        return o / t - .5
    t1, t2, t3 = nz(6, 14, 8, 1), nz(14, 34, 7, 2), nz(5, 60, 6, 3)
    lat = la + .085 * t1 + .040 * t2
    b = .55 * np.sin(lat * 14.5 + .4) + .30 * np.sin(lat * 31 + 1.1) + .16 * np.sin(lat * 63) + .55 * t3 + .45 * t2
    pal = np.array([[104, 62, 40], [150, 96, 62], [196, 148, 108], [226, 198, 162], [240, 226, 204]], np.float32); q = np.clip((b + 1.05) / 2.1, 0, .999) * 4
    i = q.astype(int); f = (q - i)[..., None]; c = pal[i] * (1 - f) + pal[np.minimum(i + 1, 4)] * f
    lo = np.linspace(-math.pi, math.pi, w)[None]; dx, dy = (lo - .25) / .30, (la + .38) / .125; rr = np.hypot(dx, dy)
    sw = .5 + .5 * np.sin(rr * 9 + 3 * np.arctan2(dy, dx) * .0 + 6 * t2)
    m = np.clip((1.05 - rr) / .22, 0, 1)[..., None]; c = c * (1 - m) + m * (np.array([176, 74, 44]) + sw[..., None] * np.array([48, 40, 30]))
    halo = np.exp(-((rr - 1.18) / .12) ** 2)[..., None]; c = c * (1 - .6 * halo) + halo * .6 * np.array([236, 220, 196])
    pol = np.clip((np.abs(la) - .95) / .4, 0, 1)[..., None]; c = c * (1 - .55 * pol) + .55 * pol * np.array([104, 96, 96])
    return np.clip(c, 0, 255).astype(np.uint8)


JUP = cached("jup3", make_jup).astype(np.float32)
SATT = np.clip(cv2.GaussianBlur(cv2.resize(JUP, (1024, 512), interpolation=cv2.INTER_AREA), (0, 0), 1, sigmaY=3) * .35 + np.array([214, 184, 132]) * .62, 0, 255)


def ball(tex, R, light, spin, tilt=0.0, amb=.03, atm=None):
    """Lit sphere, R in picture pixels."""
    n = int(R * 2.16) + 4; c = (n - 1) / 2; y, x = np.mgrid[0:n, 0:n].astype(np.float32); x = (x - c) / R; y = (c - y) / R
    r2 = x * x + y * y; z = np.sqrt(np.clip(1 - r2, 0, 1)); ct, st = math.cos(tilt), math.sin(tilt)
    y2, z2 = y * ct + z * st, -y * st + z * ct; H_, W_ = tex.shape[:2]
    u = ((np.arctan2(x, z2) + spin + math.pi) / TAU % 1) * (W_ - 1); v = (math.pi / 2 - np.arcsin(np.clip(y2, -1, 1))) / math.pi * (H_ - 1)
    t = _remap32(np.asarray(tex, np.float32), u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR)
    l = np.array(light, float); l /= np.linalg.norm(l); lam = np.clip(x * l[0] + y * l[1] + z * l[2], 0, 1) ** .8
    c3 = t * (amb + .98 * lam * (.42 + .58 * z ** .55))[..., None]; al = np.clip((1 - np.sqrt(r2)) * R + .5, 0, 1)
    if atm is not None:
        rim = np.clip(1 - z, 0, 1) ** 2.4 * np.clip(lam * 1.4 + .05, 0, 1); c3 += rim[..., None] * np.array(atm) * .9
        out = np.clip(1 - (np.sqrt(r2) - 1) / .075, 0, 1) ** 2 * (r2 > 1) * np.clip(x * l[0] + y * l[1] + .35, 0, 1)
        c3 = np.where((r2 > 1)[..., None], np.array(atm, np.float32), c3); al = np.maximum(al, out * .75)
    return np.dstack([np.clip(c3, 0, 255), al * 255])


def big_ball(img, tex, cx, cy, R, light, spin, tilt, atm):
    """A sphere larger than the picture: only the visible pixels are computed. cx, cy, R in layout units."""
    y0 = int(np.clip((cy - R * 1.05) * Q, 0, QH - 2)); x = (_X0[y0:] + 540 - cx) / R; y = (cy - _Y0[y0:] - 1000) / R
    r2 = x * x + y * y; z = np.sqrt(np.clip(1 - r2, 0, 1)); ct, st = math.cos(tilt), math.sin(tilt); H_, W_ = tex.shape[:2]
    u = ((np.arctan2(x, -y * st + z * ct) + spin + math.pi) / TAU % 1) * (W_ - 1); v = (math.pi / 2 - np.arcsin(np.clip(y * ct + z * st, -1, 1))) / math.pi * (H_ - 1)
    t = _remap32(tex, u, v, cv2.INTER_LINEAR); l = np.array(light, float); l /= np.linalg.norm(l)
    lam = np.clip(x * l[0] + y * l[1] + z * l[2], 0, 1) ** .8; t *= (.02 + .98 * lam * (.42 + .58 * z ** .55))[..., None].astype(np.float32)
    r = np.sqrt(r2); al = np.clip((1 - r) * R * Q + .5, 0, 1)[..., None]; rim = (np.clip(1 - z, 0, 1) ** 2.4 * np.clip(lam * 1.4 + .05, 0, 1) * .9)[..., None]
    out = (np.clip(1 - (r - 1) / .05, 0, 1) ** 2 * (r > 1) * np.clip(x * l[0] + y * l[1] + .35, 0, 1) * .6)[..., None]; at = np.array(atm, np.float32)
    img[y0:] = np.clip((img[y0:] * (1 - out) + out * at) * (1 - al) + al * (t + rim * at), 0, 255).astype(np.uint8)
    return img


def saturn(R, light, tilt=.42, roll=.35):
    """Saturn with its rings, R in picture pixels."""
    n = int(R * 5.2); c = n / 2; y, x = np.mgrid[0:n, 0:n].astype(np.float32); x, y = (x - c) / R, (c - y) / R
    cr, sr = math.cos(roll), math.sin(roll); X, Y = cr * x + sr * y, -sr * x + cr * y; st = math.sin(tilt); rr = np.hypot(X, Y / st)
    dens = smooth(rr, 1.24, 1.30) * (1 - smooth(rr, 2.24, 2.27)) * (1 - .93 * np.exp(-((rr - 1.97) / .035) ** 2)) * np.where(rr < 1.53, .38, .88)
    dens *= .80 + .20 * np.sin(rr * 70) * np.sin(rr * 23 + 1)
    l = np.array(light, float); l /= np.linalg.norm(l); L = cr * l[0] + sr * l[1], -sr * l[0] + cr * l[1]
    sh = np.clip((np.abs(X * L[1] - Y * L[0]) - .93) / .08, 0, 1) + (X * L[0] + Y * L[1] > 0); sh = np.clip(sh, 0, 1)
    rc = np.array([222, 198, 156], np.float32) * (.32 + .62 * sh)[..., None]
    b = ball(SATT, R, light, .4, -.3); pad = np.zeros((n, n, 4), np.float32); o = (n - b.shape[0]) // 2; pad[o:o + b.shape[0], o:o + b.shape[0]] = b
    ba = pad[..., 3:] / 255; back = (Y > 0) & (X * X + Y * Y < 1); ra = (dens * ~back)[..., None]
    col = pad[..., :3] * ba * (1 - ra) + rc * ra; al = 1 - (1 - ba) * (1 - ra)
    return np.dstack([col / np.maximum(al, 1e-3), al * 255])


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



_sp = {}


def sprite(key, fn):
    if key not in _sp:
        if len(_sp) > 60:
            _sp.clear()
        _sp[key] = fn()
    return _sp[key]


KP = 62.0


def solar_view(T):
    t = T - T_PLAN
    return View(.55 - .035 * t, .40 + .035 * t, 1500, 1560, cx=lerp(470, 560, ss(t / 6)), cy=1165)


def ppt(vw, p):
    return vw.p((p[0] * KP, 0, -p[1] * KP))


def nb_index(T):
    return max(int(lerp(.30, 1, clamp((T - T_PLAN) / 5.8) ** .8) * I_END), 3)


def solar(T):
    """The planets being pulled away, as a 3D scene lit by the Sun."""
    t = T - T_PLAN
    img = (lensed(30, (2.9 + .1 * t, 4)).astype(np.float32) * .8).astype(np.uint8)
    vw = solar_view(T); n = nb_index(T); lay = Image.fromarray(img); cv = aggdraw.Draw(lay); cv.setantialias(True)
    def ln(P, col, a, w):
        for (xa, ya, za), (xb, yb, zb), al in zip(P, P[1:], a):
            if al > .01:
                cv.line([xa * Q, ya * Q, xb * Q, yb * Q], aggdraw.Pen(col, max(w * Q * 1500 / za, .8), int(255 * clamp(al))))
    for j, (nm, r, col, R, ph) in enumerate(PL):
        P = [ppt(vw, (r * math.cos(q / 140 * TAU), r * math.sin(q / 140 * TAU))) for q in range(141)]
        ln(P, (150, 165, 205), [.26] * 141, 1.6)
        i0 = max(0, n - int(1.1 * len(NB) / 3.2)); idx = list(range(i0, n, 5)) + [n - 1]
        ln([ppt(vw, NB[i, j + 1]) for i in idx], col, np.linspace(0, .95, len(idx)), 3.6)
    idx = list(range(0, n, 5)) + [n - 1]; ln([ppt(vw, NB[i, 5]) for i in idx], (190, 150, 255), np.linspace(.0, .7, len(idx)), 3.0)
    cv.flush(); img = np.array(lay)
    sx, sy, sz = ppt(vw, (0, 0)); items = []
    for j, (nm, r, col, R, ph) in enumerate(PL):
        x, y, z = ppt(vw, NB[n - 1, j + 1]); items.append((z, nm, x, y))
    items.append((sz, "Sun", sx, sy))
    for z, nm, x, y in sorted(items, key=lambda q: -q[0]):
        k = 1500 / z; l = (sx - x, sy - y); m = math.hypot(*l) + 1e-6; L = (l[0] / m * .8, -l[1] / m * .8, .55)
        if nm == "Sun":
            img = add_glow(img, x, y, 95 * k, (255, 232, 205), .55); img = add_glow(img, x, y, 24 * k, (255, 250, 242), 3.2)
        elif nm == "Jupiter":
            img = add_sprite(img, ball(JUP, 62 * k * Q, L, .5 + .2 * t, .06), x, y)
        elif nm == "Saturn":
            img = add_sprite(img, saturn(44 * k * Q, L), x, y)
        elif nm == "Earth":
            img = add_sprite(img, ball(EARTH, 15 * k * Q, L, t, .3, atm=(120, 165, 225)), x, y)
        else:
            img = add_sprite(img, ball(mp.MOON_TEX * np.array([1.3, .75, .5]), 11 * k * Q, L, t, .3), x, y)
    bx, by, bz = ppt(vw, NB[n - 1, 5]); return spot_lens(img, bx, by, 74 * 1500 / bz, 25 * 1500 / bz)


# ---------- Earth pulled apart: free particles falling past the black hole (self-gravity ignored inside the Roche limit) ----------
NP, NS_ = 90000, 52000
_g = np.random.default_rng(31); _k = np.arange(NS_) + .5
_ph, _z = _k * 2.399963, 1 - 2 * _k / NS_
_sf = np.stack([np.sqrt(1 - _z ** 2) * np.cos(_ph), _z, np.sqrt(1 - _z ** 2) * np.sin(_ph)], 1)
_v = _g.normal(size=(NP - NS_, 3)); _v /= np.linalg.norm(_v, axis=1)[:, None]
_rin = .985 * _g.random(NP - NS_) ** (1 / 3)
E0 = np.concatenate([_sf, _v * _rin[:, None]]).astype(np.float32); _rad = np.concatenate([np.ones(NS_), _rin]).astype(np.float32)
_la, _lo = np.arcsin(np.clip(E0[:, 1] / _rad, -1, 1)), np.arctan2(E0[:, 0], E0[:, 2])
_tu = ((_lo + 1.2 + math.pi) / TAU * mp.TW).astype(int) % mp.TW; _tv = np.clip(((math.pi / 2 - _la) / math.pi * mp.TH).astype(int), 0, mp.TH - 1)
SURF = np.arange(NP) < NS_
_dp = np.clip((1 - _rad) / .75, 0, 1)[:, None]
ECOL = np.where(SURF[:, None], EARTH[_tv, _tu], np.array([196, 52, 12]) * (1 - _dp) + np.array([252, 158, 66]) * _dp).astype(np.float32)
CRUST = mp.fbm([E0[:, 0], E0[:, 1], E0[:, 2]], 3.2, 5, 8).astype(np.float32)
CRUST = np.abs(CRUST - .5)                               # small along winding lines: these crack first


def tear():
    """Units: Earth radii. Starts 20 Earth radii out with an offset; gravity of the black hole only."""
    X = E0 + np.array([20.0, 5.0, 0], np.float32); GMb = 5000.0
    V_ = np.tile(np.array([-20 / 20.6 * 14.0, -5 / 20.6 * 14.0 - 4.0, 0], np.float32), (NP, 1)); out = []; dt = .002
    for i in range(520):
        if i % 8 == 0:
            out.append(X.copy())
        r2 = (X ** 2).sum(1); V_ -= (GMb * dt / (r2 ** 1.5 + .5))[:, None] * X; X = X + V_ * dt
    return np.array(out, np.float32)


TEAR = tear()
_far = np.array([np.linalg.norm(f[::20], axis=1).min() for f in TEAR])
TN = min(int(np.argmax(_far < 2.2)) + 11, len(TEAR) - 1)


def tear_view(T):
    t = T - T_TEAR; u = clamp((t - .4) / 5.0) ** .72 * (TN - 1); i = int(u); f = u - i
    P = TEAR[i] * (1 - f) + TEAR[min(i + 1, len(TEAR) - 1)] * f; c = np.median(P[::7], axis=0)
    w = ss((t - .5) / 1.6); cn = max(float(np.linalg.norm(c)), 1.0); z = lerp(300, min(150, 640 / cn), w)
    return P, c, c * (1 - min(.5, 285 * w / (z * cn))), z, w, t


def breakup(T):
    P, c, foc, z, w, t = tear_view(T)
    img = (lensed(30, (12 - .3 * t, -14)).astype(np.float32) * .85).astype(np.uint8)
    x, y = 540 + (P[:, 0] - foc[0]) * z, 1050 - (P[:, 1] - foc[1]) * z; bx, by = 540 - foc[0] * z, 1050 + foc[1] * z
    l = np.array([-.62, .42, .66]); l /= np.linalg.norm(l)
    lam = .05 + 1.0 * np.clip(E0 @ l, 0, 1) ** .85; heat = ss((t - .7) / 3.2)
    crack = np.clip((.006 + .050 * ss((t - .5) / 3.8) - CRUST) / .020, 0, 1)[:, None]
    lava = np.array([206, 58, 12]) + np.array([44, 62, 20]) * crack ** 3
    base = np.where(SURF[:, None], ECOL * lam[:, None] * (1 - .55 * heat), ECOL * (.75 + .25 * heat))
    col = np.where(SURF[:, None], base * (1 - crack) + lava * crack, base)
    dist = np.hypot(P[:, 0], P[:, 1]); hot = np.clip((3.6 - dist) / 3.0, 0, 1)[:, None] * w
    col = col * (1 - .75 * hot) + np.array([255, 226, 180]) * .75 * hot
    o = np.argsort(P[:, 2]); xi, yi = (x[o] * Q).astype(int), (y[o] * Q).astype(int); col = np.clip(col[o], 0, 255).astype(np.uint8)
    r = max(z * Q * .0165, 1.0); R = int(math.ceil(r)); lay = np.zeros((QH, QW, 3), np.uint8); mk = np.zeros((QH, QW), np.uint8)
    ok = (xi > R) & (xi < QW - R - 1) & (yi > R) & (yi < QH - R - 1); xi, yi, col = xi[ok], yi[ok], col[ok]
    chunk = 6000                                         # far to near, so that near grains cover far ones
    off = [(dx, dy) for dx in range(-R, R + 1) for dy in range(-R, R + 1) if dx * dx + dy * dy <= r * r + .5]
    for q in range(0, len(xi), chunk):
        a, b, cc = xi[q:q + chunk], yi[q:q + chunk], col[q:q + chunk]
        for dx, dy in off:
            lay[b + dy, a + dx] = cc; mk[b + dy, a + dx] = 255
    ys, xs = np.where(mk[::4, ::4]); al = cv2.GaussianBlur(mk, (0, 0), .8).astype(np.float32)[..., None] / 255
    lay = cv2.GaussianBlur(cv2.medianBlur(cv2.morphologyEx(lay, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), 7 if S > 1 else 5), (0, 0), .8)
    img = np.clip(img * (1 - al) + lay * al, 0, 255).astype(np.uint8)
    g0 = 1 - ss((t - .3) / .7)                           # the whole planet first
    if g0 > .004:
        img = add_sprite(img, ball(EARTH, z * Q, l, 1.2, 0, .03, (120, 165, 225)), 540 + (c[0] - foc[0]) * z, 1050 - (c[1] - foc[1]) * z, g0)
    if heat > 0:                                         # glow of the hot debris
        sm = cv2.resize(lay, (QW // 6, QH // 6), interpolation=cv2.INTER_AREA).astype(np.float32); hotm = np.clip(sm[..., :1] - sm[..., 2:] * 1.1, 0, 255) / 255
        gl = cv2.GaussianBlur(sm * hotm, (0, 0), 5) * .45 + cv2.GaussianBlur(sm * hotm, (0, 0), 20) * .75
        img = np.clip(img + cv2.resize(gl, (QW, QH)) * heat, 0, 255).astype(np.uint8)
    if bx > -200 and w > .05:
        img = spot_lens(img, bx, by, 60 * w + 6, 25 * w)
    return img


# ---------- which picture when ----------
ALN = [(float(STX[i]), float(STY[i])) for i in [int(np.argmin(np.hypot(STX - .15, STY + 1.0) + 9 * (STM > 2.2)))]][0]   # Alnilam, the middle star of the belt
HOOKLOOK = (.2, 3.0)                         # wide view: the whole of Orion, 34 degrees across

def ring_params(T):
    t = T - T_RING; n = 14 ** (1 - ss(t / 4.2)); z = ss((T - T_DOT - .3) / 2.2)
    return 240 * (1700 / 240) ** z, (ALN[0] + .004, ALN[1] - .013), (.35 - .35 * ss(t / 4), -.12 + .14 * ss(t / 4)), theta_e(n), SHADOW / n


def picture(T):
    if T < T_PLAN:
        return push(vista(T, (ALN[0] - HOOKLOOK[0] + .80 * (.8 - T), ALN[1] - HOOKLOOK[1] - .22 * (.8 - T)), theta_e(1) * ENL, SHADOW * ENL, HOOKLOOK), 1 + .016 * T, 480, 1200)
    if T < T_PATCH:
        return solar(T)
    if T < T_SEA:
        t = T - T_PATCH; n = lerp(60, 48, clamp(t / 6)); ppd = lerp(620, 1080, ss((t - .3) / 4.5))
        c = (TELE[0] + .02 * t, TELE[1]); img = lensed(ppd, c, (.17 - .052 * t, .07 - .02 * t), theta_e(n), SHADOW / n, deep=2.2, boost=.85)
        r = np.hypot(_X0, _Y0 - 50); m = np.clip((432 - r) / 5, 0, 1); ed = np.exp(-((r - 436) / 5) ** 2)
        return np.clip(img * (m * (1 - .45 * np.clip(r / 432, 0, 1) ** 4))[..., None] + ed[..., None] * np.array([38, 40, 44]) + (1 - m)[..., None] * np.array([2, 2, 3]), 0, 255).astype(np.uint8)
    if T < T_RING:
        t = T - T_SEA; k = ss((t - .5) / 5.0); n = lerp(44, 14, clamp(t / 6))
        sh = lerp(SHORE, 1118, k)
        return push(vista(T, (4.4 - .5 * t, -2.4), theta_e(n) * ENL, SHADOW / n * ENL, HOOKLOOK, WPPD, sh, ss(t / 3.2), 1 - ss((t - 1.4) / 1.4)), 1.03 + .008 * t, 430, 1300)
    if T < T_TEAR:
        return lensed(*ring_params(T))
    if T < T_SAFE:
        return breakup(T)
    if T < T_END:
        t = T - T_SAFE
        return push(vista(T, None, 0, 0, HOOKLOOK), 1.075 - .012 * t, 480, 1200)
    t = T - T_END                                        # falling toward Jupiter
    R = 470 * (1 + .10 * t + .05 * t * t); img = (lensed(30, (-14, 6)).astype(np.float32) * .85).astype(np.uint8)
    return big_ball(img, JUP, 600, 1240 + 60 * t, R, (-.62, .45, .62), .22 + .03 * t, .10, (150, 128, 104))


def backdrop(T):
    a = 1.0
    for x in (T_PLAN, T_PATCH, T_SEA, T_RING, T_TEAR, T_SAFE, T_END):
        a = min(a, ss(abs(T - x) / .30))
    img = picture(T).astype(np.float32) / 255
    img = img * _vg * a
    img = np.clip(img + .10 * (img - .5) * img * (1 - img) * 4, 0, 1)                      # gentle contrast curve
    out = Image.fromarray((255 * img).astype(np.uint8))
    return out.resize((W * S, H * S), Image.BICUBIC) if Q != S else out


# ---------- labels ----------
def note(texts, s, a):
    texts.append((label_sprite(s, size=25, fill=(150, 160, 185)), 540, 1600, a * .9))


def lab_hook(d, T, texts):
    note(texts, "bright stars real · bending enlarged 7 times", win(T, -1, T_PLAN, .2, .3))


def lab_plan(d, T, texts):
    a = win(T, T_PLAN, T_PATCH, .35, .3)
    if a <= .004:
        return
    vw = solar_view(T); n = nb_index(T)
    for j, nm, dy in ((3, "Jupiter", 92), (4, "Saturn", 84), (1, "Earth", 40)):
        x, y, z = ppt(vw, NB[n - 1, j]); k = 1500 / z
        if 90 < x < 960 and 660 < y < 1500:
            texts.append((label_sprite(nm, POP, 28, (225, 230, 245)), x, y + dy * k, a * .9))
    x, y, z = ppt(vw, NB[n - 1, 5])
    if 60 < x < 1010 and y > 640:
        texts.append((label_sprite("black hole", POP, 34, (205, 175, 255)), min(max(x, 160), 900), y - 78 * 1500 / z, a))
    note(texts, "calculated orbits · bodies enlarged", a)


def lab_scope(d, T, texts):
    a = win(T, T_PATCH, T_SEA, .35, .3)
    texts.append((label_sprite("50 times farther than the Moon", POP, 32, WHITE), 540, 1400, a * ss((T - T_PATCH - 3.2) / .5)))
    note(texts, "through a telescope · faint stars simulated", a)


def lab_sea(d, T, texts):
    a = win(T, T_SEA, T_RING, .35, .3)
    note(texts, "bright stars real · bending enlarged 7 times", a)


_moon = {}


def lab_ring(d, T, texts):
    a = win(T, T_RING, T_TEAR, .35, .3)
    if a <= .004:
        return
    p = ring_params(T); b = a * win(T, T_RING + 3.3, T_DOT + .5, .5, .4)
    x0, y0 = 540 + p[2][0] * p[0], 1000 + p[2][1] * p[0]
    if b > .004:
        if S not in _moon:
            sp = ball(mp.MOON_TEX, .259 * 240 * S, (-.55, .35, .76), .3, 0, .02); _moon[S] = Image.fromarray(sp.astype(np.uint8), "RGBA")
        sp = _moon[S]; x, y = 215, 1330
        CUR.paste(sp, (int(x * S - sp.width / 2), int(y * S - sp.height / 2)), sp.getchannel("A").point(lambda v: int(v * b)))
        texts.append((label_sprite("the Moon, for size", POP, 30, WHITE), 262, 1424, b)); r = p[3] * p[0]
        line(d, [(x0 - r, y0 + r + 46), (x0 + r, y0 + r + 46)], rgba(GOLD, b), 4)
        for q in (-1, 1):
            line(d, [(x0 + q * r, y0 + r + 32), (x0 + q * r, y0 + r + 60)], rgba(GOLD, b), 4)
    c = a * ss((T - T_DOT - 2.4) / .4); r = p[4] * p[0]
    ax, ay = x0 + r + 16, y0 - r - 18
    line(d, [(x0 + 150, y0 - 170), (ax, ay)], rgba(GOLD, c), 5); line(d, [(ax, ay), (ax + 32, ay - 3)], rgba(GOLD, c), 5); line(d, [(ax, ay), (ax + 3, ay - 32)], rgba(GOLD, c), 5)
    texts.append((label_sprite("the black hole", POP, 38, GOLD), x0 + 190, y0 - 205, c))
    note(texts, "zoomed in and brightened · faint stars simulated", a)


def lab_tear(d, T, texts):
    a = win(T, T_TEAR, T_SAFE, .35, .3)
    if a <= .004:
        return
    _, _, foc, z, w, t = tear_view(T); bx, by = 540 - foc[0] * z, 1050 + foc[1] * z
    if bx > -60:
        texts.append((label_sprite("black hole", POP, 32, WHITE), min(max(bx, 160), 900), by - 74, a * w))
    note(texts, "calculated break-up · not to scale", a)


def lab_end(d, T, texts):
    texts.append((label_sprite("Subscribe to come along", POP, 48, WHITE), 540, 1470, win(T, T_END + .5, DUR + 9, .4, .1)))


LABELS = (lab_hook, lab_plan, lab_scope, lab_sea, lab_ring, lab_tear, lab_end)
SCENES = tuple((lambda f: (lambda img, d, T, texts: f(d, T, texts)))(f) for f in LABELS)


# ---------- frame ----------
def frame(T):
    global CUR
    img = backdrop(T)
    d = CUR = Canvas(img)
    texts = []
    for sc in SCENES:
        sc(img, d, T, texts)
    d.flush()
    small = img.reduce(4 * S)
    glow = small.filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v * 0.24))
    wide = small.filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.20))
    out = ImageChops.add(img, ImageChops.add(glow, wide).resize((W * S, H * S), Image.BILINEAR))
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

