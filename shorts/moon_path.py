#!/usr/bin/env python3
"""The Moon's path around Earth, and why. Planck to Parsec #35.
Sun's pull on the Moon is about 2.2 times Earth's ((Msun/Mearth) x (384,400 km / 149.6 million km)^2).
Mean perigee 363,300 km, apogee 405,500 km; the line of apsides turns once in about 8.85 years (NASA Moon fact sheet).
Seen from the Sun the Moon's path is always concave toward the Sun (no loops).
The orbit is tilted about 5.1 degrees to the ecliptic. Rendered in 3D with procedural textures (illustration).
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 43.0            # layout units; output is W*S x H*S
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
    (0.0, 4.5, "THE MOON", "The Sun pulls the Moon | *harder than Earth does*"),
    (4.5, 10.0, "AROUND EARTH", "An *oval:* closer | on one side"),
    (10.0, 15.5, "TILTED AND TURNING", "The path *never* | *quite repeats*"),
    (15.5, 21.5, "WHY A CIRCLE?", "Always *falling,* | always *missing*"),
    (21.5, 28.0, "WHY NOT STOLEN?", "Earth and Moon fall | around the Sun *together*"),
    (28.0, 35.0, "SEEN FROM THE SUN", "*No loops.* | It always curves inward"),
    (35.0, 39.0, None, "It circles Earth while | *both circle the Sun*"),
    (39.0, 43.0, "@question", "*Did you think* | *the Moon's path* | *had loops?*"),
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



T_OVAL, T_TURN, T_FALL, T_TOG, T_SUNV, T_PAY, T_Q = 4.5, 10.0, 15.5, 21.5, 28.0, 35.0, 39.0
TAU = 2 * math.pi


# ---------- procedural textures (equirectangular) ----------
_tr = np.random.default_rng(35)
TW, TH = 1536, 768


def vnoise(x, y, z, grid):
    n = grid.shape[0]
    xi, yi, zi = np.floor(x).astype(int), np.floor(y).astype(int), np.floor(z).astype(int)
    fx, fy, fz = x - xi, y - yi, z - zi
    fx, fy, fz = (f * f * (3 - 2 * f) for f in (fx, fy, fz))
    r = 0
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                w = (fx if i else 1 - fx) * (fy if j else 1 - fy) * (fz if k else 1 - fz)
                r = r + w * grid[(xi + i) % n, (yi + j) % n, (zi + k) % n]
    return r


def fbm(P, base, octaves, seed):
    g = np.random.default_rng(seed).random((64, 64, 64))
    v, a, f, tot = 0, 1.0, base, 0
    for o in range(octaves):
        v = v + a * vnoise(P[0] * f + 7.3 * o, P[1] * f + 3.1 * o, P[2] * f + 5.7 * o, g)
        tot += a; a *= 0.55; f *= 2.03
    return v / tot


_lat = np.linspace(math.pi / 2, -math.pi / 2, TH)[:, None]
_lon = np.linspace(-math.pi, math.pi, TW, endpoint=False)[None, :]
SP = [np.cos(_lat) * np.sin(_lon), np.sin(_lat) * np.ones_like(_lon), np.cos(_lat) * np.cos(_lon)]


def mix(a, b, t):
    return a + (np.array(b, float) - a) * np.clip(t, 0, 1)[..., None]


def make_earth_tex():
    h = fbm(SP, 1.7, 6, 1); m = fbm(SP, 4.0, 5, 2); c = fbm([SP[0], SP[1] * 2.4, SP[2]], 2.6, 6, 3)
    col = np.zeros((TH, TW, 3)) + (8, 38, 96)
    col = mix(col, (20, 90, 160), (h - 0.44) / 0.09)
    land = np.clip((h - 0.535) / 0.008, 0, 1)
    lc = mix(np.zeros((TH, TW, 3)) + (38, 105, 55), (165, 140, 90), (m - 0.47) / 0.14)
    lc = mix(lc, (110, 92, 70), (h - 0.62) / 0.06)
    col = col + (lc - col) * land[..., None]
    col = mix(col, (235, 242, 250), (np.abs(SP[1]) - 0.86 + 0.15 * (m - 0.5)) / 0.04)
    col = mix(col, (250, 250, 255), (c - 0.52) / 0.16 * 0.9)
    return col


def make_moon_tex():
    a = fbm(SP, 2.0, 6, 4); b = fbm(SP, 9.0, 5, 5); sea = fbm(SP, 1.5, 4, 6)
    g = 150 + 95 * (a - 0.5) + 85 * (b - 0.5)
    g = g - 55 * np.clip((sea - 0.52) / 0.06, 0, 1)
    for _ in range(420):
        v = _tr.normal(size=3); v /= np.linalg.norm(v)
        r = 0.018 + 0.14 * _tr.random() ** 4
        dist = np.sqrt(np.clip((SP[0] - v[0]) ** 2 + (SP[1] - v[1]) ** 2 + (SP[2] - v[2]) ** 2, 0, 4)) / r
        near = dist < 1.6
        q = dist[near]
        g[near] += -13 * np.clip(1 - q, 0, 1) ** 0.5 + 22 * np.exp(-((q - 1.05) / 0.16) ** 2)
    return np.clip(np.dstack([g * 1.02, g, g * 0.97]), 0, 255)


EARTH_TEX, MOON_TEX = make_earth_tex(), make_moon_tex()


def sphere_sprite(tex, R, light, spin, tilt, atm):
    """R in output pixels; light = unit vector in camera space (x right, y up, z toward viewer)."""
    n = int(R * (2.3 if atm else 2.0)) + 4
    c = (n - 1) / 2
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx - c) / R; y = (c - yy) / R
    r2 = x * x + y * y
    r = np.sqrt(r2)
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    ct, st = math.cos(tilt), math.sin(tilt)
    y2 = y * ct + z * st; z2 = -y * st + z * ct
    lat = np.arcsin(np.clip(y2, -1, 1)); lon = np.arctan2(x, z2) + spin
    u = ((lon + math.pi) / TAU * TW).astype(int) % TW
    v = np.clip(((math.pi / 2 - lat) / math.pi * TH).astype(int), 0, TH - 1)
    base = tex[v, u]
    lam = x * light[0] + y * light[1] + z * light[2]
    day = np.clip(lam * 1.25 + 0.06, 0, 1) ** 0.85
    amb = 0.15 if atm else 0.2
    rgb = base * (amb + (1.12 - amb) * day)[..., None]
    alpha = np.clip((1 - r) * R + 0.5, 0, 1)
    if atm:
        rim = (1 - z) ** 2.2 * (0.25 + 0.75 * day)
        rgb = rgb + np.array([70, 140, 255]) * rim[..., None] * 1.1
        lit = np.clip((x * light[0] + y * light[1]) / np.maximum(r, 1e-6) * 0.6 + 0.6, 0.05, 1)
        halo = np.clip(1 - (r - 1) / 0.14, 0, 1) ** 2 * lit * (r > 1)
        rgb = np.where((r > 1)[..., None], np.array([80, 160, 255]), rgb)
        alpha = np.maximum(alpha, halo * 0.8)
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8), "RGBA")


_sunc = {}


def sun_sprite(R):
    R = int(R)
    if R not in _sunc:
        n = R * 7
        yy, xx = np.mgrid[0:n, 0:n]
        r = np.hypot(xx - n / 2, yy - n / 2) / R
        core = np.clip((1 - r) * R / 2 + 0.5, 0, 1)
        limb = np.sqrt(np.clip(1 - r * r, 0, 1))
        rgb = np.where((r < 1)[..., None], np.dstack([255 + 0 * r, 185 + 65 * limb, 70 + 140 * limb]), np.array([255, 160, 50]))
        glow = 0.75 * np.exp(-(np.clip(r - 1, 0, None)) / 0.35) + 0.22 * np.exp(-(np.clip(r - 1, 0, None)) / 1.1)
        glow *= np.clip((3.5 - r) / 1.2, 0, 1)
        _sunc[R] = Image.fromarray(np.dstack([rgb, np.maximum(core, glow) * 255]).astype(np.uint8), "RGBA")
    return _sunc[R]


# ---------- 3D camera ----------
class Cam:
    def __init__(self, yaw, pitch, dist, cy=1070, f=1500, target=(0, 0, 0)):
        a, b = math.cos(yaw), math.sin(yaw); c, s = math.cos(pitch), math.sin(pitch)
        self.M = np.array([[1, 0, 0], [0, c, s], [0, -s, c]]) @ np.array([[a, 0, -b], [0, 1, 0], [b, 0, a]])
        # rows: camera x (right), y (up), z (toward the viewer)
        self.M = np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) @ np.array([[a, 0, b], [0, 1, 0], [-b, 0, a]])
        self.dist, self.cy, self.f, self.t = dist, cy, f, np.array(target, float)

    def cam(self, p):
        return self.M @ (np.array(p, float) - self.t)

    def proj(self, p):
        q = self.cam(p); Z = max(self.dist - q[2], 1.0)
        return 540 + self.f * q[0] / Z, self.cy - self.f * q[1] / Z, Z


class Scene3D:
    def __init__(self, cam, a):
        self.cam, self.a, self.items = cam, a, []

    def path(self, pts, col, alpha=1.0, w=4, glow=True, fade=False):
        pr = [self.cam.proj(p) for p in pts]
        n = len(pr)
        for i in range(n - 1):
            (x0, y0, z0), (x1, y1, z1) = pr[i], pr[i + 1]
            z = (z0 + z1) / 2
            k = clamp(self.cam.dist / z, 0.5, 1.7)
            al = alpha * self.a * clamp(0.25 + 0.75 * k ** 2) * ((0.15 + 0.85 * i / n) if fade else 1)
            def draw(d, x0=x0, y0=y0, x1=x1, y1=y1, al=al, ww=w * k):
                if glow:
                    line(d, [(x0, y0), (x1, y1)], rgba(col, al * 0.16), ww * 3.2)
                line(d, [(x0, y0), (x1, y1)], rgba(col, al), ww)
            self.items.append((z, draw))

    def body(self, p, radius, tex, sunpos, spin=0.0, tilt=0.0, atm=False):
        x, y, z = self.cam.proj(p)
        R = self.cam.f * radius / z
        l = self.cam.M @ (np.array(sunpos, float) - np.array(p, float)); l = l / np.linalg.norm(l)
        def draw(d):
            sp = sphere_sprite(tex, R * S, l, spin, tilt, atm)
            m = sp.getchannel("A")
            if self.a < 0.996:
                m = m.point(lambda v: int(v * self.a))
            CUR.paste(sp, (int(x * S - sp.width / 2), int(y * S - sp.height / 2)), m)
        self.items.append((z, draw))

    def earth(self, p, radius, sunpos, T):
        self.body(p, radius, EARTH_TEX, sunpos, spin=0.35 * T + 1.0, tilt=0.4, atm=True)

    def moon(self, p, radius, sunpos, T):
        self.body(p, radius, MOON_TEX, sunpos, spin=0.12 * T)

    def sun(self, p, radius):
        x, y, z = self.cam.proj(p)
        R = self.cam.f * radius / z
        def draw(d):
            sp = sun_sprite(R * S)
            m = sp.getchannel("A")
            if self.a < 0.996:
                m = m.point(lambda v: int(v * self.a))
            CUR.paste(sp, (int(x * S - sp.width / 2), int(y * S - sp.height / 2)), m)
        self.items.append((z, draw))

    def arrow(self, p0, p1, col, w=10, alpha=1.0):
        x0, y0, z0 = self.cam.proj(p0); x1, y1, z1 = self.cam.proj(p1)
        al = alpha * self.a
        def draw(d):
            an = math.atan2(y1 - y0, x1 - x0)
            line(d, [(x0, y0), (x1 - 16 * math.cos(an), y1 - 16 * math.sin(an))], rgba(col, al * 0.2), w * 2.6)
            line(d, [(x0, y0), (x1 - 16 * math.cos(an), y1 - 16 * math.sin(an))], rgba(col, al), w)
            for s in (-1, 1):
                line(d, [(x1, y1), (x1 - 34 * math.cos(an + s * .48), y1 - 34 * math.sin(an + s * .48))], rgba(col, al), w)
        self.items.append((min(z0, z1) - 1, draw))

    def label(self, texts, p, text, col=WHITE, size=30, dx=0, dy=0, alpha=1.0, path=None):
        x, y, z = self.cam.proj(p)
        texts.append((label_sprite(text, path or POP, size, col), min(max(x + dx, 190), 890), y + dy, self.a * alpha))

    def render(self, d):
        for z, draw in sorted(self.items, key=lambda it: -it[0]):
            draw(CUR)


_st = np.random.default_rng(5).normal(size=(900, 3)); _st /= np.linalg.norm(_st, axis=1)[:, None]
_sb = np.random.default_rng(6).random(900)


def starfield(d, T):
    cm = Cam(0.035 * T, 0.25, 0)
    q = _st @ cm.M.T
    for (x, y, z), b in zip(q, _sb):
        if z > -0.35:
            continue
        sx, sy = 540 + 1200 * x / -z, 960 - 1200 * y / -z
        if 0 < sx < 1080 and 0 < sy < 1920:
            circ(d, sx, sy, 0.8 + 1.9 * b ** 6, fill=rgba((200 + int(55 * b), 220, 255), 0.25 + 0.7 * b ** 3))


def V(x, y, z):
    return np.array([x, y, z], float)


INC = math.radians(16)     # orbit tilt, exaggerated from 5.1 degrees


def moon_pos(E, R, e=0.0, peri=0.0, node=0.0, inc=INC):
    x = R * (math.cos(E) - e); z = R * math.sqrt(1 - e * e) * math.sin(E)
    c, s = math.cos(peri), math.sin(peri); x, z = c * x - s * z, s * x + c * z
    y = z * math.sin(inc); z = z * math.cos(inc)
    c, s = math.cos(node), math.sin(node)
    return V(c * x - s * z, y, s * x + c * z)


def ring(R, inc=0.0, center=(0, 0, 0), n=120, e=0.0, peri=0.0, node=0.0):
    return [np.array(center, float) + moon_pos(i / n * TAU, R, e, peri, node, inc) for i in range(n + 1)]


def grid(sc, R, col=(90, 130, 200), alpha=0.22):
    for k in range(-4, 5):
        u = k / 4 * R; h = math.sqrt(max(R * R - u * u, 0))
        sc.path([V(u, 0, -h + 2 * h * i / 10) for i in range(11)], col, alpha, 2, glow=False)
        sc.path([V(-h + 2 * h * i / 10, 0, u) for i in range(11)], col, alpha, 2, glow=False)


def unit(v):
    return v / np.linalg.norm(v)


FARSUN = V(-2600, 300, -600)


def scene_hook(img, d, T, texts):
    a = win(T, -1.0, T_OVAL + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    cam = Cam(-0.25 + 0.07 * T, 0.42, 1500, target=(-60, 0, 0))
    sc = Scene3D(cam, a)
    sunp = V(-600, 60, 40); E = V(170, 0, -20)
    mp = E + moon_pos(1.95 + 0.25 * T, 285)
    sc.sun(sunp, 110)
    sc.path(ring(285, INC, E), GREY, 0.45, 3)
    sc.earth(E, 95, sunp, T)
    sc.moon(mp, 56, sunp, T)
    sc.arrow(mp, mp + unit(sunp - mp) * 300, GOLD, 12)
    sc.arrow(mp, mp + unit(E - mp) * 135, CYAN, 12)
    sc.render(d)
    texts.append((label_sprite("Sun's pull: about 2×", POP, 40, GOLD), 450, 1390, a))
    texts.append((label_sprite("Earth's pull: 1×", POP, 40, CYAN), 450, 1450, a))
    texts.append((label_sprite("not to scale", size=26, fill=GREY), 800, 1500, a))


def scene_oval(img, d, T, texts):
    a = win(T, T_OVAL, T_TURN + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_OVAL
    cam = Cam(0.25 - 0.09 * t, 0.85 - 0.04 * t, 1500)
    sc = Scene3D(cam, a)
    R, e = 380, 0.28
    sc.path(ring(R, 0.0, e=e), CYAN, 0.9, 5)
    sc.earth(V(0, 0, 0), 105, FARSUN, T)
    mp = moon_pos(kepler(1.35 * t, e), R, e, inc=0)
    sc.path([V(0, 0, 0) + unit(mp) * (115 + (np.linalg.norm(mp) - 160) * i / 8) for i in range(9)], GREY, 0.45, 2, glow=False)
    sc.moon(mp, 48, FARSUN, T)
    sc.render(d)
    sc.label(texts, moon_pos(0, R, e, inc=0), "closest", GOLD, 34, 10, 66)
    sc.label(texts, moon_pos(0, R, e, inc=0), "about 363,000 km", WHITE, 28, 10, 106)
    sc.label(texts, moon_pos(math.pi, R, e, inc=0), "farthest", CYAN, 34, -10, 66)
    sc.label(texts, moon_pos(math.pi, R, e, inc=0), "about 405,000 km", WHITE, 28, -10, 106)
    texts.append((label_sprite("oval exaggerated", size=26, fill=GREY), 540, 690, a))


def scene_turn(img, d, T, texts):
    a = win(T, T_TURN, T_FALL + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_TURN
    cam = Cam(0.5 + 0.22 * t, 0.26 + 0.03 * t, 1500)
    sc = Scene3D(cam, a)
    R, e = 360, 0.25
    grid(sc, 450)
    def pos(u):
        return moon_pos(kepler(3.6 * u, e), R, e, peri=0.42 * u, node=-0.3 * u)
    n = int(t * 55) + 2
    sc.path([pos(t * i / (n - 1)) for i in range(n)], CYAN, 0.85, 4, fade=True)
    sc.earth(V(0, 0, 0), 100, FARSUN, T)
    sc.moon(pos(t), 46, FARSUN, T)
    sc.render(d)
    texts.append((label_sprite("tilted about 5° (shown bigger)", size=30, fill=WHITE), 540, 690, a))
    texts.append((label_sprite("the oval turns once in about 8.85 years", size=30, fill=GOLD), 540, 1480, a * clamp((t - 0.8) / 0.4)))


def scene_fall(img, d, T, texts):
    a = win(T, T_FALL, T_TOG + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_FALL
    cam = Cam(-0.3 + 0.05 * t, 0.95, 1500, cy=1110)
    sc = Scene3D(cam, a)
    R = 310
    ang = -1.9 + 0.62 * t
    mp = moon_pos(ang, R, inc=0); tg = V(-math.sin(ang), 0, math.cos(ang))
    sc.path(ring(R), CYAN, 0.55, 4)
    sc.earth(V(0, 0, 0), 120, FARSUN, T)
    for i in range(9):
        sc.path([mp + tg * (170 + 30 * i), mp + tg * (186 + 30 * i)], GREY, 0.8, 4, glow=False)
    sc.arrow(mp, mp + tg * 170, WHITE, 9)
    sc.arrow(mp, mp - unit(mp) * 165, CYAN, 11)
    sc.moon(mp, 52, FARSUN, T)
    sc.render(d)
    texts.append((label_sprite("sideways speed: about 1 km every second", size=30, fill=WHITE), 540, 690, a))
    texts.append((label_sprite("gravity bends the path", POP, 34, CYAN), 540, 745, a * clamp((t - 1.0) / 0.4)))


def scene_together(img, d, T, texts):
    a = win(T, T_TOG, T_SUNV + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_TOG
    cam = Cam(-0.22 + 0.06 * t, 0.36, 1600, cy=1110)
    sc = Scene3D(cam, a)
    sunp = V(-330, 90, -640); E = V(30 * math.sin(0.4 * t), 0, 230)
    mp = E + moon_pos(0.9 * t, 270)
    sc.sun(sunp, 140)
    sc.path(ring(270, INC, E), GREY, 0.45, 3)
    sc.earth(E, 100, sunp, T)
    sc.moon(mp, 48, sunp, T)
    k = clamp((t - 0.5) / 0.4)
    for p, r in ((E, 115), (mp, 58)):
        u = unit(sunp - p)
        sc.arrow(p + u * r, p + u * (r + 270), GOLD, 10, k)
    sc.render(d)
    texts.append((label_sprite("the Sun pulls both, almost equally", POP, 32, GOLD), 540, 1450, a * clamp((t - 1.0) / 0.4)))
    texts.append((label_sprite("not to scale", size=26, fill=GREY), 850, 690, a))


def scene_sunview(img, d, T, texts):
    a = win(T, T_SUNV, T_PAY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_SUNV
    if t < 2.8:   # what many people picture: loops
        b = a * (1 - clamp((t - 2.4) / 0.4))
        sc = Scene3D(Cam(-0.18 + 0.1 * t, 0.5, 1500), b)
        n = int(clamp(t / 1.6) * 260) + 2
        sc.path([V(-420 + 840 * i / 259 - 100 * math.sin(i / 259 * 3 * TAU), 0, -150 * math.cos(i / 259 * 3 * TAU))
                 for i in range(n)], GREY, 1.0, 6)
        x = clamp((t - 1.6) / 0.3)
        sc.render(d)
        line(d, [(380, 920), (700, 1240)], rgba(RED, b * x), 16)
        line(d, [(700, 920), (380, 1240)], rgba(RED, b * x), 16)
        texts.append((label_sprite("loops like this? no", POP, 36, RED), 540, 1390, b * x))
    else:         # true shape: wobble of 1 part in 390, 12.4 months per year
        u = t - 2.8
        a2 = a * clamp(u / 0.4)
        sc = Scene3D(Cam(0.12 * u, 1.12 - 0.07 * u, 1500), a2)
        R = 390
        n = int(clamp(u / 2.8) * 300) + 2
        pts = []
        for i in range(n):
            th = math.pi / 2 + TAU * i / 299
            r = R * (1 + 0.00257 * math.cos(12.37 * th))
            pts.append(V(r * math.cos(th), 0, r * math.sin(th)))
        sc.sun(V(0, 0, 0), 78)
        sc.path(pts, WHITE, 1.0, 6)
        sc.moon(pts[-1], 24, V(0, 0, 0), T)
        sc.render(d)
        texts.append((label_sprite("the Moon's real path over one year", POP, 32, WHITE), 540, 1470, a2))
        texts.append((label_sprite("orbit shape to scale, bodies enlarged", size=26, fill=GREY), 540, 690, a2))


def scene_pay(img, d, T, texts):
    a = win(T, T_PAY, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_PAY
    sc = Scene3D(Cam(-0.2 + 0.08 * t, 0.55, 1500), a)
    R = 370
    O = V(0, 0, 0)
    sc.sun(O, 90)
    sc.path(ring(R), GREY, 0.45, 3)
    E = moon_pos(1.0 + 0.36 * t, R, inc=0)
    sc.path(ring(125, INC, E), CYAN, 0.7, 3)
    sc.earth(E, 58, O, T)
    sc.moon(E + moon_pos(3.2 * t, 125), 26, O, T)
    sc.render(d)
    texts.append((label_sprite("not to scale", size=26, fill=GREY), 540, 1470, a))


def scene_q(img, d, T, texts):
    a = win(T, T_Q, DUR + 5, 0.5, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    sc = Scene3D(Cam(0.04 * t, 0.12, 1500, cy=1130), a)
    sunp = V(-1800, 500, 900)
    sc.earth(V(470, 560, -900), 130, sunp, T)
    sc.body(V(-30, -20, 80), 300, MOON_TEX, sunp, spin=0.18 * t + 0.4)
    sc.render(d)


def kepler(M, e):
    E = M
    for _ in range(6):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    return E


SCENES = (scene_hook, scene_oval, scene_turn, scene_fall, scene_together, scene_sunview, scene_pay, scene_q)


# ---------- frame ----------
def frame(T):
    global CUR
    img = BG.copy()
    d = CUR = Canvas(img)
    texts = []
    starfield(d, T)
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

