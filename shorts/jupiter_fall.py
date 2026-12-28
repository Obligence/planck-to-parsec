#!/usr/bin/env python3
"""What you'd see if you fell into Jupiter. Planck to Parsec #42. A computed fall (pictures from jupiter_render.py).
Numbers (NASA / JPL, Galileo probe, 7 December 1995): entry 47 km/s (106,000 mph); gas around it twice as hot as the Sun's surface;
about an hour of data (57.6 min), 156 km of descent, last reading 23 bar and 152 C, then silence. 156 / 71,492 km = 0.22% of the way.
Temperature and pressure on the dial: 166 K at 1 bar (measured), T = 166 K x P^0.30, which gives 152 C at 23 bar as measured.
20 C is reached at 6.7 bar, the pressure about 57 m under the sea.
Clouds: ammonia ice near 0.7 bar; lightning mostly from deeper water clouds (Juno). Below that no sunlight.
Inside: no surface, hydrogen gas thickens smoothly into a liquid, then an electrically conducting one (NASA Jupiter facts).
Cloud shapes and colours below the cloud tops are a simulation: nobody has photographed them. Falling is sped up.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw
import cv2
cv2.setNumThreads(1)
import jupiter_render as jr


W, H, DUR = 1080, 1920, 53.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, "FALLING INTO JUPITER", "You would | *never land*"),
    (5.0, 11.0, "47 KM PER SECOND", "Twice as hot as | *the Sun's surface*"),
    (11.0, 17.0, "THEN IT GOES QUIET", "Towers of | *frozen ammonia*"),
    (17.0, 23.0, "DEEPER", "Warm as spring, | *but crushing*"),
    (23.0, 28.0, "DEEPER STILL", "The light | *is gone*"),
    (28.0, 35.0, "NASA'S PROBE WENT SILENT HERE", "One hour in: | *0.2% of the way*"),
    (35.0, 41.5, "STILL NO GROUND", "Gas becomes | *a glowing ocean*"),
    (41.5, 48.0, "YOU NEVER HIT JUPITER", "You *become* | *part of it*"),
    (48.0, 53.0, "@question", "*Next: between two* | *giant black holes*"),
]


# ---------- small helpers ----------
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



# ---------- set-up ----------
T_FIRE, T_CLOUD, T_WARM, T_DARK, T_CUT, T_DEEP, T_MELT, T_GLOBE, T_END = 5.0, 11.0, 17.0, 23.0, 28.0, 35.0, 41.5, 44.9, 48.0
TAU = 2 * math.pi
Q = 1.5 if S > 1 else 1.0                                # picture size: Q x layout size, then enlarged
QW, QH = int(W * Q), int(H * Q)
CW, CH, CQ = (648, 1152, .6) if S > 1 else (540, 960, .5)                                # clouds are soft, so they are computed at this size
CX, CY = 540, 1060                                       # where the camera points, layout units
jr.warm_up()
VO, WE = np.ascontiguousarray(jr.vol()), np.ascontiguousarray(jr.weather()); NEAR, GLOBE = np.ascontiguousarray(jr.near()), np.ascontiguousarray(jr.globe())
JIT = np.random.default_rng(0).random((64, 64)).astype(np.float32)
for _i in range(3):                                      # spread neighbouring values apart: smoother picture
    JIT = JIT - cv2.GaussianBlur(np.tile(JIT, (3, 3)), (0, 0), 1.5)[64:128, 64:128]
JIT = (np.argsort(np.argsort(JIT.ravel())).reshape(64, 64) / 4096).astype(np.float32)
_X0, _Y0 = np.meshgrid((np.arange(QW, dtype=np.float32) + .5) / Q, (np.arange(QH, dtype=np.float32) + .5) / Q)
_vg = 1 - .34 * np.clip((np.hypot((_X0 - 540) / 760, (_Y0 - 1000) / 1180) - .55) / .75, 0, 1) ** 1.6
_vg = (_vg * (1 - .40 * (lambda v: v * v * (3 - 2 * v))(np.clip((760 - _Y0) / 460, 0, 1))))[..., None].astype(np.float32)          # darker behind the caption
NOBOLT = np.zeros((1, 4))


def nrm(v):
    v = np.array(v, float); return v / np.linalg.norm(v)


def basis(pitch, yaw=0.0, roll=0.0):
    f = np.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch)]); r = nrm(np.cross([0, 1, 0], f)); u = np.cross(f, r)
    c, s = math.cos(roll), math.sin(roll); return np.stack([c * r + s * u, -s * r + c * u, f])


def up(a):
    return np.clip(cv2.resize(a, (QW, QH), interpolation=cv2.INTER_CUBIC), 0, None)


def tone(a, e=1.0):
    return 1 - np.exp(-e * a)


def add_fig(img, f, x, y, a=1.0):
    """Lay the figure (display colours, opacity last) over the picture, centred on (x, y) in layout units."""
    h, w = f.shape[:2]; X, Y = int(x * Q - w / 2), int(y * Q - h / 2); x0, y0, x1, y1 = max(X, 0), max(Y, 0), min(X + w, QW), min(Y + h, QH)
    if x1 > x0 and y1 > y0:
        c = f[y0 - Y:y1 - Y, x0 - X:x1 - X]; al = c[..., 3:] * a; img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - al) + c[..., :3] * al
    return img


def fig(size, T, sun, sc, sky, gnd, e=1.1, **k):
    f = jr.figure(size * Q, T, sun, sc, sky, gnd, **k); f[..., :3] = tone(f[..., :3], e); return f


def bob(T, a=1.0):
    return a * (14 * math.sin(T * 1.3) + 7 * math.sin(T * 2.9 + 1)), a * (12 * math.sin(T * 1.7 + 2) + 5 * math.sin(T * 3.7))


# ---------- above the clouds ----------
_r = np.random.default_rng(12); ST = np.stack([_r.uniform(0, 1080, 900), _r.uniform(0, 1000, 900), _r.pareto(1.3, 900) * .16 + .08], 1)


def stars(img, a=1.0, dx=0.0):
    for x, y, b in ST:
        x = (x + dx) % 1080; X, Y = x * Q, y * Q; i, j = int(X), int(Y); b = min(b, 1.3) * a; R = 2
        if R <= i < QW - R - 1 and R <= j < QH - R - 1:
            gy, gx = np.mgrid[j - R:j + R + 1, i - R:i + R + 1]; g = np.exp(-((gx + .5 - X) ** 2 + (gy + .5 - Y) ** 2) / (2 * (.55 * Q * (1 + .3 * b)) ** 2)); img[j - R:j + R + 1, i - R:i + R + 1] += (g * b)[..., None] * np.array([.95, .97, 1.0])
    return img


SUN0 = nrm((-.62, .30, .72))


def above(T, alt, horizon, lat0, lon0, fov=900.0, tex=None, haze=1.0, det=.22, roll=0.0):
    """Jupiter from `alt` (in Jupiter radii) above the clouds, looking north; the edge of the planet sits at layout height `horizon`."""
    img = np.zeros((QH, QW, 3), np.float32); stars(img, .9)
    p = np.array([math.sin(lon0) * math.cos(lat0), math.sin(lat0), math.cos(lon0) * math.cos(lat0)]); north = nrm(np.array([0, 1, 0]) - p * p[1])
    th = math.asin(1 / (1 + alt)) - math.atan((CY - horizon) / fov); f = -p * math.cos(th) + north * math.sin(th); r = np.cross(f, p); r = nrm(r); u = np.cross(r, f)
    c, s = math.cos(roll), math.sin(roll); B = np.stack([c * r + s * u, -s * r + c * u, f])
    (a0, a1), (b0, b1) = jr.NEAR; jr.planet(img, NEAR, a0, b0, a1, b1, WE, p * (1 + alt), B, fov * Q, CX * Q, CY * Q, SUN0, 0.0, haze, det)
    return img


def hook(T):
    t = T; alt = .62 * math.exp(-.34 * t - .02 * t * t); img = above(T, alt, 735 - 9 * t, -.60 + .012 * t, .06, det=.12)
    x, y = bob(T, .6); img = tone(img, 1.55)
    return add_fig(img, fig(410 + 16 * t, T, (-.70, .62, .35), (1.9, 1.82, 1.7), (.10, .11, .14), (.42, .34, .27), roll=.10 * math.sin(T * .9), turn=.10 * math.sin(T * .7)), 540 + x, 1130 + y)


def sm(a, x, y):
    return cv2.remap(a, (x % 512).astype(np.float32), (y % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


_fx, _fy = np.meshgrid((np.arange(CW) + .5) / CQ, (np.arange(CH) + .5) / CQ); _fx = _fx.astype(np.float32); _fy = _fy.astype(np.float32)


def flame(T, x, y, sz, g):
    """The glowing gas around the figure: a bright cap in front (below) and a streaming tail (above)."""
    X, Y = (_fx - x) / sz, (_fy - y) / sz; n = sm(WE, X * 70 + 11 * np.sin(T), Y * 26 + T * 620); n2 = sm(WE, X * 190 + 90, Y * 55 + T * 1100)
    nose = 1.02 - .62 * X * X; v = nose - Y; w = .74 + .52 * np.sqrt(np.clip(v, 0, 9)) + .5 * (n - .5); w = np.maximum(w, .1)
    body = np.exp(-np.abs(X / w) ** 3.2) * (1 - np.exp(-np.clip(v, 0, 9) * 9)) * np.exp(-np.clip(v, 0, 20) / 3.4) * np.clip(.35 + 1.5 * (n * .65 + n2 * .35 - .28), .05, 2)
    shell = np.exp(-((np.abs(X) - w * .80) / .22) ** 2) * (v > 0) * np.exp(-np.clip(v, 0, 20) / 2.2) * (.4 + 1.2 * n2)
    cap = np.exp(-(v / np.where(v > 0, .26, .06)) ** 2) * np.exp(-(X / 1.05) ** 4) * (.85 + .5 * n2)
    q = (body * 1.0 + .55 * shell + 1.9 * cap) * g; soft = cv2.GaussianBlur(q, (0, 0), 26)
    col = lambda z: np.stack([1.25 * z, .62 * z ** 1.35 + .10 * z, .36 * z ** 1.9 + .16 * z], -1)
    return up(col(q) + .55 * col(soft)), up(col(1.35 * cap * g))


def fire(T):
    t = T - T_FIRE; g = ss(t / .5) * (1 - ss((t - 5.2) / .9) * .75); sh = g * 7
    x, y = 540 + sh * math.sin(T * 47) + bob(T)[0], 1120 + sh * math.sin(T * 61 + 1); al = .085 * math.exp(-.20 * t)
    img = above(T, al, 690 + 5 * t + sh * math.sin(T * 53), -.44 + .030 * t, .10, det=.55, haze=1.3, roll=.02 * math.sin(T * 1.1)) * (1 - .35 * g)
    back, front = flame(T, x, y, 205, g); img = tone(img + back, 1.35)
    f = fig(430, T, (.05, -.75, .55), (3.0 * g + .5, 1.9 * g + .4, 1.2 * g + .35), (.35 + .5 * g, .25 + .2 * g, .25 + .1 * g), (1.6 * g, .8 * g, .45 * g), tilt=-.62, flap=1.5)
    img = add_fig(img, f, x, y); img = 1 - (1 - img) * np.exp(-.42 * front)
    r = np.random.default_rng(3); k = np.arange(46); ph = (T * (1.7 + r.random(46)) + r.random(46)) % 1; lay = Image.fromarray(np.zeros((QH, QW), np.uint8)); d = ImageDraw.Draw(lay)
    for i in k:                                          # sparks torn away
        sx = x + (r.normal() * 150) * (1 + ph[i]); sy = y + 150 - ph[i] * 1500; b = int(230 * g * (1 - ph[i]) * min(ph[i] * 8, 1)); d.line([(sx * Q, sy * Q), ((sx + (sx - x) * .05) * Q, (sy - 46) * Q)], fill=max(b, 0), width=max(1, int(2.2 * Q)))
    e = cv2.GaussianBlur(np.asarray(lay, np.float32) / 255, (0, 0), .9 * Q)[..., None]; return 1 - (1 - img) * (1 - e * np.array([1, .72, .45], np.float32))


# ---------- inside the clouds ----------
def cloud(cam, pitch, yaw, P, sun, C, bolt=NOBOLT, far=170.0, foc=880.0, roll=0.0, e=1.3, q=None):
    q = q or CQ; return up(cv2.GaussianBlur(tone(jr.clouds(int(W * q), int(H * q), np.array(cam, float), basis(pitch, yaw, roll), foc * q, CX * q, (CY - 110) * q, VO, WE, np.array(P, float), nrm(sun), np.array(C, float), bolt, far, JIT), e), (0, 0), .65))


C_DAY = [[1.42, 1.30, 1.12], [.31, .35, .41], [.27, .21, .15], [.56, .50, .42], [.24, .35, .50], [.30, .20, .125], [85, .75, 3]]
C_WARM = [[.62, .44, .24], [.60, .42, .23], [.16, .085, .04], [.50, .31, .14], [.62, .45, .25], [.15, .075, .03], [60, .25, 3]]
C_DIM = [[.03, .018, .008], [.050, .030, .016], [.006, .003, .002], [.030, .017, .009], [.040, .025, .014], [.004, .002, .001], [60, 0, 0]]


def day(T):
    t = T - T_CLOUD; cam = (0, 37 - 2.7 * t, .55 * t); x, y = bob(T, .9)
    img = cloud(cam, -.17 - .012 * t, -.10 + .035 * t, (0, 36, 5, .55, .55, 9, 34, 999, 0, 26, 300, 0, 16), (.42, .55, .72), C_DAY, roll=.025 * math.sin(T * .8))
    f = fig(350, T, (.42, .70, .22), (1.7, 1.55, 1.3), (.30, .36, .45), (.32, .25, .18), roll=.12 * math.sin(T * .8), turn=.12 * math.sin(T * 1.1)); return add_fig(img, f, 540 + x, 1130 + y)


P_LOW = (-34, 30, 5, .60, .42, 10, 26, 22, 7, 30, 330, 0, 16)


def warm(T):
    t = T - T_WARM; cam = (140, 13 - 2.2 * t, 60 + .5 * t); x, y = bob(T, .8); P = list(P_LOW); P[11], P[12] = 140, 76
    img = cloud(cam, -.06 - .012 * t, .5 + .03 * t, P, (.2, .95, .25), C_WARM, q=.45, roll=.02 * math.sin(T * .8))
    f = fig(340, T, (.10, .9, .35), (.95, .68, .38), (.42, .29, .16), (.16, .09, .04), roll=.10 * math.sin(T * .8 + 1), turn=.12 * math.sin(T * 1.1)); return add_fig(img, f, 540 + x, 1130 + y)


FLASH = ((.7, -9, 19, 62, 1.0), (2.35, 24, 17, 58, 1.3), (3.9, 2, 20, 46, 1.25))   # time in the scene, place, strength


def flash(t):
    return [a * ss((t - s) / .06) * (.62 * math.exp(-(t - s) / .16) + .55 * math.exp(-max(t - s - .22, 0) / .42) * ss((t - s - .14) / .08)) if t > s else 0.0 for s, _, _, _, a in FLASH]


def dark(T):
    t = T - T_DARK; cam = (-60, 2 - 1.0 * t, 210 + .4 * t); P = list(P_LOW); P[11], P[12] = -60, 226; x, y = bob(T, .8); fl = flash(t)
    k = 1 - .80 * ss((t - .1) / 1.2); C = np.array(C_DIM, float); C[:6] *= 1 + 5 * k * (1 - ss(t / 1.4))
    B = np.array([[cam[0] + p[1], p[2], cam[2] + p[3], 560 * v] for p, v in zip(FLASH, fl)]); v = sum(fl); w = sum((p[1] / 60) * q for p, q in zip(FLASH, fl)) / (v + 1e-6)
    img = cloud(cam, .10, 0, P, (.2, .95, .25), C, B, q=.45, roll=.02 * math.sin(T * .8), e=1.35)
    f = fig(340, T, (w, .75, -.25), (.62 * v + .012, .72 * v + .008, .95 * v + .005), (.16 * v + .035, .18 * v + .024, .24 * v + .016), (.006, .004, .003), roll=.10 * math.sin(T * .8 + 1), turn=.12 * math.sin(T * 1.1)); return add_fig(img, f, 540 + x, 1130 + y)


# ---------- the cut-open planet, true to scale ----------
R_END, CUT_C = 410.0, (540, 1090)
_ramp_r = np.array([0, .20, .45, .70, .86, .95, .985, 1.0]); _ramp_c = np.array([[1.0, .93, .74], [1.0, .86, .58], [1.0, .68, .30], [.92, .42, .11], [.60, .19, .045], [.26, .085, .03], [.13, .055, .028], [.30, .20, .13]])


def cut_zoom(T):
    """Radius of the planet in layout units and the height of its top edge."""
    t = T - T_CUT; k = ss((t - 1.7) / 3.3); R = R_END * (260 / 156 * jr.RJ / R_END) ** (1 - k); top = lerp(900, CUT_C[1] - R_END, k); return R, top


_sheet = {}


def cut(T):
    R, top = cut_zoom(T); cy = top + R; X, Y = (_X0 - 540) / R, (cy - _Y0) / R; r = np.hypot(X, Y); img = np.zeros((QH, QW, 3), np.float32); stars(img, .8)
    km = (1 - r) * jr.RJ; inside = np.clip((1 - r) * R * Q + .5, 0, 1)[..., None]; c = np.stack([np.interp(r, _ramp_r, _ramp_c[:, q]) for q in range(3)], -1)
    z = clamp(math.log(R / 3000) / 2.5)                                    # close to the edge: sunlit air on top, dark below
    if z > 0:
        near = np.stack([np.interp(km, [0, 25, 60, 130, 260, 900], v) for v in ([.86, .72, .42, .12, .055, .04], [.78, .58, .28, .06, .025, .018], [.68, .42, .15, .025, .012, .01])], -1); c = c * (1 - z) + near * z
    tex = sm(WE, _X0 * .5 + 40, _Y0 * .30 + 15 * np.sin(_X0 / 170) - T * 5); c = c * (1 + .16 * (tex - .5))[..., None]
    img = img * (1 - inside) + c.astype(np.float32) * inside
    air = np.exp(-np.clip((r - 1) * jr.RJ, 0, None) / 28) * (r > 1); img += (air * .5 * clamp(math.log(R / 6000) / 2))[..., None] * np.array([.62, .70, .82])
    if R < 6000:                                                          # left half: the whole planet's cloud tops
        g = np.zeros((QH, QW, 3), np.float32); jr.planet(g, GLOBE, -math.pi, -math.pi / 2, math.pi, math.pi / 2, WE, np.array([0, 0, 60.]), np.array([[1., 0, 0], [0, 1, 0], [0, 0, -1]]), R * Q * 60, 540 * Q, cy * Q, nrm((-.55, .35, .75)), .55 + .02 * T, .3, 0.0)
        m = np.clip((540 - _X0) * Q + .5, 0, 1)[..., None] * inside; img = img * (1 - m) + tone(g, 1.6) * m
    return img


# ---------- the hot deep ----------
def hot(T, base, size=340, a=1.0, sink=0.0):
    t = T - T_DEEP; img = up(tone(cv2.resize(cv2.GaussianBlur(jr.deep(270, 480, np.array([0, -11.0 * t, 3 * t]), basis(-.30, .1 * math.sin(t * .3)), 880 * .25, CX * .25, CY * .25, VO, base, .34, JIT), (0, 0), 1.1), (CW, CH), interpolation=cv2.INTER_CUBIC), 1.25)); return img


def hot_fig(T, base):
    h = np.array(jr.heat(base + .22)); return fig(340, T, (.05, -.92, .25), 1.5 * h, .10 * h + .01, 1.0 * h, roll=.10 * math.sin(T * .8 + 1), turn=.12 * math.sin(T * 1.1), flap=.7)


def ocean(T):
    t = T - T_DEEP; b = lerp(.06, .46, ss((t - .3) / 5.6)); x, y = bob(T, .7); return add_fig(hot(T, b), hot_fig(T, b), 540 + x, 1130 + y)


_pr = np.random.default_rng(5); NPT = 5200; PT = _pr.random((NPT, 4))


def melt(T):
    t = T - T_MELT
    if T >= T_GLOBE:
        g = np.zeros((QH, QW, 3), np.float32); u = T - T_GLOBE; stars(g, .9); R = 430 - 14 * u
        jr.planet(g, GLOBE, -math.pi, -math.pi / 2, math.pi, math.pi / 2, WE, np.array([0, 0, 60.]), np.array([[1., 0, 0], [0, 1, 0], [0, 0, -1]]), R * Q * 60, 540 * Q, 1080 * Q, nrm((-.50, .24, .83)), -.12 + .06 * u, .3, 0.0); return tone(g, 1.6)
    b = lerp(.46, .60, ss(t / 3)); img = hot(T, b); x, y = bob(T, .7); f = hot_fig(T, b); n = f.shape[0]; k = np.linspace(0, 60, n); X, Y = np.meshgrid(k, k)
    no = sm(WE, X * 1.6 + 30, Y * 1.6 + 60) * .6 + sm(WE, X * 5, Y * 5 + 99) * .4; no = (no - .2) / .6 + .25 * (Y / 60 - .5) * -1; q = lerp(-.25, 1.35, ss((t - .15) / 2.6)); ed = np.clip(1 - np.abs(no - q) / .16, 0, 1)
    a = f[..., 3] * np.clip((no - q) / .03, 0, 1); f[..., :3] = f[..., :3] * (1 - ed[..., None]) + ed[..., None] * np.array([1.0, .92, .66]); f[..., 3] = a; img = add_fig(img, f, 540 + x, 1130 + y)
    m = hot_fig(T_MELT, .5)[..., 3] > .5; ys, xs = np.nonzero(m); i = (PT[:, 0] * len(ys)).astype(int); px, py = xs[i], ys[i]; born = .15 + 2.6 * np.clip((no[py, px] + .25) / 1.6, 0, 1); ag = t - born; o = (ag > 0) & (ag < 2.2); lay = np.zeros((QH, QW), np.float32)
    xx = (540 + x) * Q - n / 2 + px + Q * (55 * np.sin(ag * 1.9 + PT[:, 1] * 6) * ag * (.3 + PT[:, 2]) + 60 * (PT[:, 3] - .5) * ag); yy = (1130 + y) * Q - n / 2 + py - Q * (60 * ag + 95 * ag * ag * (.3 + PT[:, 2])); br = np.clip(ag * 9, 0, 1) * np.clip(1 - ag / 2.2, 0, 1) ** 1.3
    xi, yi = xx[o].astype(int), yy[o].astype(int); ok = (xi > 1) & (xi < QW - 2) & (yi > 1) & (yi < QH - 2); np.add.at(lay, (yi[ok], xi[ok]), br[o][ok] * (.5 + PT[o, 3][ok])); lay = cv2.GaussianBlur(lay, (0, 0), 1.0 * Q) * 2.6 * Q * Q + cv2.GaussianBlur(lay, (0, 0), 6 * Q) * 7 * Q
    return 1 - (1 - np.clip(img, 0, 1)) * np.exp(-lay[..., None] * np.array([1.0, .82, .50], np.float32))


# ---------- next video ----------
def twins(T):
    t = T - T_END; img = np.zeros((QH, QW, 3), np.float32); stars(img, 1.0)
    for x, y, R, inc, sp, ro in ((355, 1180 + 6 * t, 300, .20, 1, -.30), (775 - 4 * t, 840, 205, .34, -1, .42)):
        n = int(300 * (R / 300) * (1.5 if S > 1 else 1.0)); h = jr.hole(n, 9.6, inc, t + 1.5, WE, sp); M = cv2.getRotationMatrix2D((n / 2, n / 2), math.degrees(ro), 1); h = cv2.warpAffine(h, M, (n, n), flags=cv2.INTER_CUBIC)
        k = int(2 * R * Q); h = np.clip(cv2.resize(h, (k, k), interpolation=cv2.INTER_CUBIC), 0, None); h[..., :3] = tone(h[..., :3], 1.5); a = np.clip(h[..., 3:], 0, 1); X, Y = int(x * Q - k / 2), int(y * Q - k / 2)
        x0, y0, x1, y1 = max(X, 0), max(Y, 0), min(X + k, QW), min(Y + k, QH); s_ = np.s_[y0 - Y:y1 - Y, x0 - X:x1 - X]; img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a[s_]) + h[s_][..., :3]
    return img


PIC = ((T_FIRE, hook), (T_CLOUD, fire), (T_WARM, day), (T_DARK, warm), (T_CUT, dark), (T_DEEP, cut), (T_MELT, ocean), (T_END, melt), (999, twins))


def picture(T):
    for e, f in PIC:
        if T < e:
            return f(T)


def backdrop(T):
    a = 1.0
    for x in (T_FIRE, T_WARM, T_CUT, T_DEEP, T_GLOBE, T_END):
        a = min(a, ss(abs(T - x) / .28))
    w = max(0.0, 1 - abs(T - T_CLOUD) / .45) ** 1.5                        # through a white cloud
    img = np.clip(np.nan_to_num(picture(T)), 0, 1) * a; img = img * (1 - w) + w * np.array([.93, .91, .87], np.float32)
    img = np.clip(img * _vg, 0, 1); img = np.clip(img + .10 * (img - .5) * img * (1 - img) * 4, 0, 1)
    g = np.random.default_rng(int(T * 997)).normal(0, .55, (QH, QW, 1)).astype(np.float32)               # hides banding
    out = Image.fromarray(np.clip(255 * img + g + .5, 0, 255).astype(np.uint8)); return out.resize((W * S, H * S), Image.BICUBIC) if Q != S else out


# ---------- labels ----------
def note(texts, s, a):
    texts.append((label_sprite(s, size=25, fill=(190, 196, 212)), 540, 1600, a * .9))


def dial(texts, a, K):
    """Temperature and pressure at this depth."""
    p = (K / 166.0) ** (1 / .30); c = int(round(K - 273.15)); ps = f"{p:.1f}" if p < 10 else f"{p:.0f}"
    for x, k, v, col in ((330, "TEMPERATURE", f"{c} °C".replace("-", "−"), WHITE), (750, "PRESSURE", f"{ps} × Earth", WHITE)):
        texts.append((label_sprite(k, INT, 26, CYAN, spacing=3), x, 1432, a)); texts.append((label_sprite(v, POP, 54, col), x, 1488, a))


def lab_all(d, T, texts):
    note(texts, "computed view", win(T, -1, T_FIRE, .2, .3))
    note(texts, "simulated entry", win(T, T_FIRE, T_CLOUD, .35, .3))
    note(texts, "simulated clouds · falling sped up", win(T, T_CLOUD + .3, T_CUT, .35, .3))
    note(texts, "simulated · no one has seen this deep", win(T, T_DEEP, T_GLOBE, .35, .3))
    note(texts, "computed view", win(T, T_GLOBE, T_END, .35, .3))
    a = win(T, T_CLOUD + .5, T_CUT, .4, .3)
    if a > .004:
        dial(texts, a, float(np.interp(T, [T_CLOUD, T_WARM, T_WARM + 2.4, T_WARM + 5.2, T_DARK, T_CUT - .6], [150, 205, 287, 294, 305, 425])))
    a = win(T, T_CUT, T_DEEP, .35, .3)
    if a > .004:
        R, top = cut_zoom(T); L = R * 156 / jr.RJ; x = 566 if L > 8 else 540 + max(26 * L / 8, 1); g = ss((T - T_CUT - .2) / 1.0)
        line(d, [(x, top), (x, top + max(L * g, 1.2))], rgba(GOLD, a), max(1.6, min(7, L / 14)))
        b = a * (1 - ss((T - T_CUT - 1.9) / .5)); texts.append((label_sprite("1 hour of falling", POP, 40, GOLD), x + 205, top + 130, b * g)); texts.append((label_sprite("cloud tops", POP, 32, WHITE), 235, top - 34, b))
        c = a * ss((T - T_CUT - 4.7) / .5); y = CUT_C[1] - R_END
        texts.append((label_sprite("1 hour of falling", POP, 38, GOLD), 785, y - 74, c)); line(d, [(690, y - 48), (553, y - 6)], rgba(GOLD, c), 4); line(d, [(553, y - 6), (578, y - 28)], rgba(GOLD, c), 4); line(d, [(553, y - 6), (584, y + 1)], rgba(GOLD, c), 4)
        q = ss((T - T_CUT - 5.1) / .9)
        for i in range(int(22 * q)):
            circ(d, 541, y + 14 + i * (R_END - 20) / 22, 3.0, rgba((40, 20, 10), c * .85))
        circ(d, 541, CUT_C[1], 9, rgba((40, 20, 10), c * q)); texts.append((label_sprite("the center", POP, 34, WHITE), 660, CUT_C[1] + 2, c * q))
        note(texts, "to scale · layers blend into each other", a)


def lab_end(d, T, texts):
    note(texts, "illustration", win(T, T_END, DUR + 9, .35, .1)); texts.append((label_sprite("Subscribe to come along", POP, 48, WHITE), 540, 1510, win(T, T_END + .5, DUR + 9, .4, .1)))


SCENES = tuple((lambda f: (lambda img, d, T, texts: f(d, T, texts)))(f) for f in (lab_all, lab_end))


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


