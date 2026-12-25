#!/usr/bin/env python3
"""What you'd really see at 99% of light speed. Planck to Parsec #37. A computed simulation, not a drawing.
Sky: 118,216 real stars (position, V magnitude, B-V colour) and constellation lines from the d3-celestial data package
(BSD-3-Clause, (c) 2015 Olaf Frohn; Hipparcos-based), packed in light_speed_stars.npz. Flight direction: Orion.
For every star and frame, with speed b (fraction of c), g = 1/sqrt(1-b^2):
  aberration  cos(t') = (cos t + b) / (1 + b cos t)
  Doppler     D = g (1 + b cos t);  a blackbody at temperature T is seen at D*T
  visible flux ~ Planck(550 nm, D*T) / Planck(550 nm, T) / D^2  (the star's apparent solid angle shrinks by D^2)
At b = 0.99 the forward half of the sky (t <= 90 deg) lands within acos(0.99) = 8.1 deg of straight ahead.
Only speed is simulated: star positions stay fixed (no travel distance). Star colours are boosted for visibility.
See also: J. Baez / Physics FAQ, "What would a relativistic interstellar traveller see?"
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 45.0            # layout units; output is W*S x H*S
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
    (0.0, 4.5, "99% OF LIGHT SPEED", "Movies get this | *completely wrong*"),
    (4.5, 10.0, "118,000 REAL STARS", "Our real sky, | flying toward *Orion*"),
    (10.0, 16.0, "SPEEDING UP", "The stars *slide* | *forward*"),
    (16.0, 21.5, "WHY?", "Like *rain* on | a moving car"),
    (21.5, 28.0, "COLOR SHIFTS TOO", "*Blue* ahead, | *dark* behind"),
    (28.0, 35.0, "99% OF LIGHT SPEED", "Half the sky in | *a tiny circle*"),
    (35.0, 41.0, "LOOKING FORWARD", "You even see | *what's behind you*"),
    (41.0, 45.0, "@question", "*Would you* | *take the trip?*"),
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



T_SKY, T_ACC, T_RAIN, T_COL, T_NN, T_PAY, T_Q = 4.5, 10.0, 16.0, 21.5, 28.0, 35.0, 41.0
TAU = 2 * math.pi
BLUE = (110, 170, 255)

# ---------- star catalogue in ship coordinates: z = flight direction (Orion), y = up (north) ----------
_dat = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "light_speed_stars.npz"))


def vec(ra, dec):
    ra, dec = np.radians(ra), np.radians(dec)
    return np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], -1)


_fz = vec(84.0, 0.0); _fx = np.cross(_fz, [0, 0, 1.0]); _fx /= np.linalg.norm(_fx); _fy = np.cross(_fx, _fz)
FRAME = np.stack([_fx, _fy, _fz])                       # east is to the left, as seen from Earth
_s = _dat["s"].astype(np.float64)
STAR = vec(_s[:, 0], _s[:, 1]) @ FRAME.T
MAG = _s[:, 2]
_bv = np.clip(_s[:, 3], -0.35, 2.2)
TEMP = 4600 * (1 / (0.92 * _bv + 1.7) + 1 / (0.92 * _bv + 0.62))    # Ballesteros (2012)
FLUX0 = 10 ** (-0.4 * MAG)


def _great(p, q, n=10):
    a, b = vec(*p) @ FRAME.T, vec(*q) @ FRAME.T
    pts = np.array([lerp(a, b, i / n) for i in range(n + 1)])
    return pts / np.linalg.norm(pts, axis=1)[:, None]


LINES = [(int(r[0]), _great(r[1:3], r[3:5])) for r in _dat["lines"].astype(float)]


def planck(lam_um, T):
    return 1.0 / np.expm1(np.clip(14388.0 / (lam_um * T), 1e-6, 500))


_tt = np.geomspace(300, 700000, 2000)
_rgb = np.stack([planck(l, _tt) / planck(l, 6400.0) for l in (0.61, 0.55, 0.465)], -1)
_rgb = (_rgb / _rgb.max(1, keepdims=True)) ** 1.35      # colours boosted a little


def star_rgb(T):
    i = np.clip(np.searchsorted(_tt, T), 0, len(_tt) - 1)
    return _rgb[i]


def boost(v, b):
    """Aberrate unit vectors for a ship moving along +z at speed b; returns directions and Doppler factors."""
    c = v[:, 2]; g = 1 / math.sqrt(1 - b * b)
    k = 1 + b * c
    return np.stack([v[:, 0] / (g * k), v[:, 1] / (g * k), (c + b) / k], -1), g * k


def add_stars(buf, b, f, cx, cy, back=False, clip=None, roll=0.0, gain=1.0):
    """Add every visible star to the float image buf (gnomonic projection, focal length f in layout units)."""
    v, D = boost(STAR, b)
    z = -v[:, 2] if back else v[:, 2]
    ok = z > 0.12
    v, D, z, T0, F0 = v[ok], D[ok], z[ok], TEMP[ok], FLUX0[ok]
    X = (-v[:, 0] if back else v[:, 0]) / z * f; Y = v[:, 1] / z * f
    c, s = math.cos(roll), math.sin(roll)
    x, y = cx + c * X - s * Y, cy - (s * X + c * Y)
    ok = (x > 2) & (x < W - 3) & (y > 2) & (y < H - 3)
    if clip:
        ok &= (x - cx) ** 2 + (y - cy) ** 2 < clip * clip
    x, y, D, T0, F0 = x[ok], y[ok], D[ok], T0[ok], F0[ok]
    F = F0 * planck(0.55, D * T0) / planck(0.55, T0) / D ** 2
    amp = gain * 2.6 * F ** 0.42                         # eye-like compression
    keep = amp > 0.004
    x, y, amp, F = x[keep] * S, y[keep] * S, amp[keep], F[keep]
    col = star_rgb(D[keep] * T0[keep])
    sig = np.clip(0.62 + 0.85 * F ** 0.26, 0.62, 3.0) * S
    h, w = buf.shape[:2]
    for lo, hi, r in ((0, 1.0 * S, 2 * S), (1.0 * S, 1.6 * S, 4 * S), (1.6 * S, 99, 9 * S)):
        m = (sig >= lo) & (sig < hi)
        if not m.any():
            continue
        xm, ym = x[m], y[m]
        xi, yi = np.round(xm).astype(int), np.round(ym).astype(int)
        o = np.arange(-r, r + 1)
        gx = np.exp(-((xi[:, None] + o - xm[:, None]) ** 2) / (2 * sig[m][:, None] ** 2))
        gy = np.exp(-((yi[:, None] + o - ym[:, None]) ** 2) / (2 * sig[m][:, None] ** 2))
        ker = (gy[:, :, None] * gx[:, None, :]) * amp[m][:, None, None]
        idx = np.clip(yi[:, None, None] + o[None, :, None], 0, h - 1) * w + np.clip(xi[:, None, None] + o[None, None, :], 0, w - 1)
        for ch in range(3):
            buf[:, :, ch] += np.bincount(idx.ravel(), (ker * col[m][:, ch][:, None, None]).ravel(), minlength=h * w).reshape(h, w).astype(np.float32)


def beta(T):
    """Ship speed as a fraction of light speed; smooth in rapidity."""
    ks = [(0, 0), (T_ACC + 0.6, 0), (T_ACC + 4.6, 0.5), (T_COL + 0.4, 0.5), (T_COL + 4.8, 0.9), (T_NN, 0.9), (T_NN + 3.0, 0.99), (99, 0.99)]
    for (t0, b0), (t1, b1) in zip(ks, ks[1:]):
        if T <= t1:
            return math.tanh(lerp(math.atanh(b0), math.atanh(b1), ss((T - t0) / (t1 - t0))))
    return 0.99


FOC, CX, CY = 540.0, 540.0, 1060.0                      # 90 degree wide view
PR, PF = 212, 212.0                                      # portholes: 45 degrees from centre to edge
PORT = ((540, 885), (540, 1335))


def exposure(b):
    """Camera exposure: long for the dark sky at rest, shorter once light piles up ahead."""
    return lerp(2.6, 0.62, min(b / 0.99, 1) ** 1.6)


def roll(T):
    return 0.10 * math.sin(0.22 * (T - 7.0))


def a_full(T):
    return max(win(T, T_SKY - 0.35, T_RAIN + 0.2, 0.7, 0.5), win(T, T_NN - 0.3, DUR + 9, 0.6, 0.1))


def sky_image(T):
    buf = np.zeros((H * S, W * S, 3), np.float32)
    a = a_full(T)
    if a > 0.004:
        add_stars(buf, beta(T), FOC, CX, CY, roll=roll(T), gain=a * exposure(beta(T)))
    a = win(T, T_COL, T_NN + 0.1, 0.5, 0.45)
    if a > 0.004:
        for (x, y), bk in zip(PORT, (False, True)):
            add_stars(buf, beta(T), PF, x, y, back=bk, clip=PR, gain=0.75 * a * exposure(beta(T)))
    buf = 255 * (1 - np.exp(-1.25 * buf))
    return Image.fromarray(np.clip(buf + np.asarray(BG, np.float32) * 0.55, 0, 255).astype(np.uint8), "RGB")


def poly(d, pts, col, a):
    if a > 0.004:
        d.d.polygon([float(c) * S for x, y in pts for c in (x, y)], aggdraw.Brush(tuple(int(c) for c in col), int(255 * clamp(a))))


def constellation(d, T, which, col, a):
    if a <= 0.004:
        return
    b, r = beta(T), roll(T); c, s = math.cos(r), math.sin(r)
    for k, pts in LINES:
        if k != which:
            continue
        v, _ = boost(pts, b)
        if v[:, 2].min() < 0.25:
            continue
        X, Y = v[:, 0] / v[:, 2] * FOC, v[:, 1] / v[:, 2] * FOC
        line(d, [(CX + c * x - s * y, CY - (s * x + c * y)) for x, y in zip(X, Y)], rgba(col, a), 3)


def where(T, ra, dec):
    v, _ = boost((vec(ra, dec) @ FRAME.T)[None], beta(T)); r = roll(T)
    X, Y = v[0, 0] / v[0, 2] * FOC, v[0, 1] / v[0, 2] * FOC
    return CX + math.cos(r) * X - math.sin(r) * Y, CY - (math.sin(r) * X + math.cos(r) * Y)


def speed_label(T, texts, a, y=695):
    p = 100 * beta(T)
    texts.append((label_sprite(f"{p:.0f}% of light speed", POP, 40, WHITE), 540, y, a))


_hr = np.random.default_rng(12)
HA, HZ, HB = _hr.uniform(0, TAU, 230), _hr.random(230), _hr.uniform(0.4, 1, 230)


def scene_hook(img, d, T, texts):
    """The familiar film cliche: streaks flying past. Then it is struck out."""
    a = win(T, -1.0, T_SKY + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    for an, z0, b in zip(HA, HZ, HB):
        z = (z0 - 0.55 * T) % 1.0
        r0, r1 = 46 / (z + 0.045), 46 / (z + 0.115)
        ca, sa = math.cos(an), math.sin(an)
        line(d, [(CX + r1 * ca, CY + r1 * sa), (CX + r0 * ca, CY + r0 * sa)], rgba((205, 225, 255), a * b * (1 - z) ** 1.5), 1.5 + 3.5 * (1 - z) ** 3)
    x = ss((T - 1.7) / 0.25)
    if x > 0:
        line(d, [(330, 850), (330 + 420 * x, 850 + 420 * x)], rgba(RED, a), 18)
        x2 = ss((T - 1.95) / 0.25)
        if x2 > 0:
            line(d, [(750, 850), (750 - 420 * x2, 850 + 420 * x2)], rgba(RED, a), 18)
    texts.append((label_sprite("the movie version", size=30, fill=GREY), 540, 1470, a))


def ring_a(T):
    return win(T, T_NN + 0.4, T_PAY + 0.6, 0.6, 0.6)


def scene_sky(img, d, T, texts):
    a = win(T, T_SKY, T_RAIN + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    constellation(d, T, 0, CYAN, a * 0.6 * ss((T - T_SKY - 0.6) / 0.8))
    x, y = where(T, 84, -14)
    texts.append((label_sprite("Orion", POP, 36, CYAN), x, y + 26, a * ss((T - T_SKY - 0.8) / 0.6)))
    speed_label(T, texts, a * ss((T - T_ACC) / 0.5))
    texts.append((label_sprite("computed from a real star catalogue · exposure adjusted", size=26, fill=GREY), 540, 1500, a))


_rx, _ry = _hr.uniform(0, 1, 120), _hr.uniform(0, 1, 120)


def scene_rain(img, d, T, texts):
    """Rain falls straight down; in the car's view it leans in from ahead. Same reason as aberration."""
    a = win(T, T_RAIN, T_COL + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_RAIN
    v = 1.7 * ss((t - 1.0) / 2.6)
    dist = 0.0
    for i in range(40):                                  # distance driven = integral of v
        dist += 1.7 * ss((t * (i + .5) / 40 - 1.0) / 2.6) * t / 40
    n = math.hypot(v, 1)
    for x0, y0 in zip(_rx, _ry):
        y = (y0 + 0.95 * t) % 1.0
        x = (x0 - 0.62 * dist - 0.0 * y) % 1.0
        px, py = 60 + 960 * x, 740 + 610 * y
        if 330 < px < 770 and py > 1185:
            continue
        L = 52
        line(d, [(px, py), (min(px + L * v / n, 1040), py - L / n)], rgba((140, 200, 255), a * 0.85), 4)
    gy = 1385
    line(d, [(60, gy), (1020, gy)], rgba(GREY, 0.7 * a), 4)
    for k in range(9):
        x = 60 + (k * 130 - 560 * dist) % 1100
        if x < 980:
            line(d, [(x, gy + 24), (min(x + 60, 1020), gy + 24)], rgba(GREY, 0.45 * a), 4)
    body = [(340, 1345), (340, 1280), (420, 1262), (480, 1195), (625, 1195), (690, 1262), (765, 1285), (768, 1345)]
    poly(d, body, (196, 120, 60), a)
    line(d, body + body[:1], rgba((255, 200, 130), a), 4)
    poly(d, [(440, 1262), (490, 1210), (548, 1210), (548, 1262)], (24, 40, 70), a)
    poly(d, [(562, 1210), (618, 1210), (666, 1262), (562, 1262)], (24, 40, 70), a)
    for wx in (430, 672):
        circ(d, wx, 1348, 38, fill=rgba((18, 22, 34), a), outline=rgba(GREY, a), width=6)
        an = 560 * dist / 38
        line(d, [(wx - 26 * math.cos(an), 1348 - 26 * math.sin(an)), (wx + 26 * math.cos(an), 1348 + 26 * math.sin(an))], rgba(GREY, a), 4)
    texts.append((label_sprite("parked: rain from above", POP, 34, WHITE), 540, 695, a * (1 - ss((t - 1.4) / 0.5))))
    texts.append((label_sprite("moving: rain from ahead", POP, 34, GOLD), 540, 695, a * ss((t - 1.9) / 0.5)))
    texts.append((label_sprite("starlight does the same", size=32, fill=CYAN), 540, 1475, a * ss((t - 3.0) / 0.5)))


def scene_col(img, d, T, texts):
    a = win(T, T_COL, T_NN + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    for (x, y), col, nm in zip(PORT, (BLUE, (255, 130, 90)), ("ahead", "behind")):
        circ(d, x, y, PR + 5, outline=rgba(col, 0.9 * a), width=6)
        texts.append((label_sprite(nm, POP, 38, col), 200, y - 165, a))
    p = 100 * beta(T)
    texts.append((label_sprite(f"{p:.0f}%", POP, 46, WHITE), 855, 1085, a))
    texts.append((label_sprite("of light speed", size=26, fill=GREY), 855, 1130, a))


def scene_nn(img, d, T, texts):
    a = win(T, T_NN, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    ra = ring_a(T)
    R = FOC * math.tan(math.acos(beta(T)))
    if ra > 0.004:
        circ(d, CX, CY, R, outline=rgba(GOLD, ra), width=5)
        line(d, [(CX + R * 0.72, CY + R * 0.72), (CX + 170, CY + 285)], rgba(GOLD, 0.9 * ra), 3)
        texts.append((label_sprite("half the sky is in here", POP, 36, GOLD), CX + 60, CY + 318, ra))
        texts.append((label_sprite("8° from center to edge", size=30, fill=WHITE), CX + 60, CY + 366, ra * ss((T - T_NN - 3.0) / 0.4)))
    speed_label(T, texts, a)
    sa = a * ss((T - T_PAY - 0.8) / 0.6)
    constellation(d, T, 1, GOLD, 0.85 * sa)
    x, y = where(T, 253, -31)
    texts.append((label_sprite("Scorpius", POP, 36, GOLD), min(max(x, 190), 850), y + 92, sa))
    texts.append((label_sprite("really behind you", size=30, fill=WHITE), min(max(x, 190), 850), y + 136, sa))


SCENES = (scene_hook, scene_sky, scene_rain, scene_col, scene_nn)


# ---------- frame ----------
def frame(T):
    global CUR
    img = sky_image(T)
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

