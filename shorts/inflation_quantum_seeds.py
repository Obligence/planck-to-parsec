#!/usr/bin/env python3
"""The biggest things in the universe began smaller than an atom (cosmic inflation and quantum fluctuations).
Empty space is never still: quantum fields fluctuate on the tiniest scales. During inflation, which ended by about
10^-32 s (ESA Planck, "The cosmic microwave background and inflation"), space grew by more than a trillion trillion
times (NASA WMAP; Cambridge CTC gives about 10^26), faster than light could cross it (space itself expanding).
The fluctuations were stretched to cosmic size and frozen in as slightly denser and thinner regions (ESA; Wikipedia
"Cosmic inflation"). Their imprint shows in the cosmic microwave background as temperature differences of about one
part in 100,000 (NASA COBE; UChicago explainer). Gravity pulled matter into the denser regions, which grew into
galaxies and the cosmic web (ESA). Inflation is well supported but not proven; the payoff says "if inflation is right".
All pictures are schematic and are labelled as illustrations.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 41.0            # layout units; output is W*S x H*S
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
    (0.0, 4.0, None, "Galaxies began | *smaller than an atom*"),
    (4.0, 9.0, "EMPTY SPACE IS NEVER STILL", "Quantum fields | *flicker* at random"),
    (9.0, 14.0, "INFLATION", "Space grew | *a trillion trillion times*"),
    (14.0, 20.0, "SPACE ITSELF STRETCHED", "Faster than | *light could cross it*"),
    (20.0, 26.0, "THE BIG BANG'S AFTERGLOW", "Spots just | *1 part in 100,000* | warmer or cooler"),
    (26.0, 32.0, "GRAVITY DID THE REST", "Dense spots grew | into *galaxies*"),
    (32.0, 37.0, "IF INFLATION IS RIGHT", "The cosmos is a | *stretched quantum pattern*"),
    (37.0, 41.0, "@question", "*What amazes you more: the tiny or the vast?*"),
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
_rng = np.random.default_rng(24)
STARS = [(_rng.uniform(0, 1080), _rng.uniform(0, 1920), _rng.uniform(0.6, 1.5), _rng.uniform(0.10, 0.32), _rng.uniform(0, 6.3))
         for _ in range(130)]
T_FL, T_INF, T_FTL, T_CMB, T_GRAV, T_WEB, T_Q = 4.0, 9.0, 14.0, 20.0, 26.0, 32.0, 37.0
CX, CY = 500, 1075
WARM, DIM = (255, 236, 200), (120, 130, 160)


def lerp_col(c0, c1, t):
    return tuple(int(lerp(c0[i], c1[i], clamp(t))) for i in range(3))


# ---- the quantum field: a sum of random waves (comoving coordinates in px at stretch Z = 1) ----
NM = 36
_th = _rng.uniform(0, 2 * math.pi, NM)
_lam = _rng.uniform(42, 95, NM)
KX, KY = 2 * math.pi / _lam * np.cos(_th), 2 * math.pi / _lam * np.sin(_th)
PH = _rng.uniform(0, 2 * math.pi, NM)
OM = _rng.uniform(3.0, 7.0, NM) * _rng.choice([-1, 1], NM)
AMP = _rng.uniform(0.6, 1.0, NM)
NORM = 1.0 / (1.6 * math.sqrt(0.5 * float(np.sum(AMP ** 2))))


def field(x, y, Z, tau):
    """Field value (about -1..1) at display points x, y for stretch Z and flicker clock tau."""
    cx, cy = (np.asarray(x) - CX) / Z, (np.asarray(y) - CY) / Z
    arg = np.multiply.outer(cx, KX) + np.multiply.outer(cy, KY) + PH + OM * tau
    return np.clip(np.sin(arg) @ AMP * NORM, -1.2, 1.2)


def field_grad(x, y, Z, tau):
    cx, cy = (x - CX) / Z, (y - CY) / Z
    c = np.cos(np.multiply.outer(cx, KX) + np.multiply.outer(cy, KY) + PH + OM * tau) * AMP * NORM / Z
    return c @ KX, c @ KY


# flicker clock: runs during the quantum scenes, slows to a stop as inflation stretches the pattern (it freezes)
_tg = np.linspace(-1, DUR + 6, 6000)
_rate = np.array([1 - ss((t - (T_INF + 0.6)) / 2.2) for t in _tg])
_TAU = np.concatenate([[0], np.cumsum(_rate[1:] * np.diff(_tg))])
TAU_F = float(_TAU[-1])


def tau_at(T):
    return float(np.interp(T, _tg, _TAU))


def stretch(T):
    return 4.0 ** ss((T - (T_INF + 0.6)) / 3.0)


GX, GY = np.meshgrid(np.arange(-12.5, 13) * 32 + CX, np.arange(-11, 12) * 32 + 1100)
GX, GY = GX.ravel(), GY.ravel()

# ---- the afterglow: the frozen pattern sampled inside an oval sky map ----
EA, EB, ECY = 400, 215, 1085
_hx, _hy = [], []
for j, yy in enumerate(np.arange(ECY - EB, ECY + EB + 1, 12.0)):
    for xx in np.arange(CX - EA + (6 if j % 2 else 0), CX + EA + 1, 13.0):
        if ((xx - CX) / EA) ** 2 + ((yy - ECY) / EB) ** 2 <= 1:
            _hx.append(xx); _hy.append(yy)
CMBX, CMBY = np.array(_hx), np.array(_hy)
_v = field(CMBX * 0.55 + CX * 0.45, CMBY * 0.55 + CY * 0.45, 1.6, TAU_F)
COLD, MID, HOT = np.array([40, 90, 215]), np.array([235, 225, 205]), np.array([235, 110, 45])


def cmap(v):
    v = np.clip(v, -1, 1)[:, None]
    return np.where(v < 0, MID + (COLD - MID) * (-v), MID + (HOT - MID) * v).astype(int)


CMBC = [tuple(c) for c in cmap(_v * 1.25)]

# ---- gravity: matter drifts into the denser spots (gradient ascent on the frozen pattern) ----
ZG = 2.4
NP_ = 820
PX = _rng.uniform(110, 890, NP_); PY = _rng.uniform(690, 1460, NP_)
TRAJ = [np.stack([PX, PY], 1)]
for _ in range(90):
    gx, gy = field_grad(PX, PY, ZG, TAU_F)
    gn = np.hypot(gx, gy) + 1e-9
    stp = np.minimum(6.0, 900.0 * gn)
    PX, PY = PX + gx / gn * stp, PY + gy / gn * stp
    TRAJ.append(np.stack([PX, PY], 1))
TRAJ = np.array(TRAJ)
FINAL = TRAJ[-1]
VALS = field(FINAL[:, 0], FINAL[:, 1], ZG, TAU_F)
# galaxies: clumps of particles that ended on a dense spot
_cent = []
for (x, y), v in zip(FINAL, VALS):
    if v < 0.15:
        continue
    for c in _cent:
        if math.hypot(c[0] / c[2] - x, c[1] / c[2] - y) < 30:
            c[0] += x; c[1] += y; c[2] += 1; break
    else:
        _cent.append([x, y, 1])
GAL = [(c[0] / c[2], c[1] / c[2], c[2]) for c in _cent if c[2] >= 3 and 110 < c[0] / c[2] < 900 and 690 < c[1] / c[2] < 1460]
EDGES = set()
for i, (x, y, n) in enumerate(GAL):
    near = sorted((math.hypot(x - u, y - v), j) for j, (u, v, m) in enumerate(GAL) if j != i)
    for dd, j in near[:3]:
        if dd < 330:
            EDGES.add((min(i, j), max(i, j)))
EDGES = sorted(EDGES)
EORD = _rng.permutation(max(1, len(EDGES)))
JIT = _rng.normal(0, 6.0, (NP_, 2))
GALSEED = [(_rng.uniform(0, 6.3), _rng.uniform(0.5, 1.0)) for _ in GAL]

# ---- closing picture: a spiral galaxy (the vast) and an atom (the tiny) ----
SPIRAL = []
for k in range(520):
    arm = k % 2
    u = _rng.uniform(0.05, 1.0) ** 0.8
    th = arm * math.pi + 3.6 * u + _rng.normal(0, 0.22)
    SPIRAL.append((200 * u + _rng.normal(0, 7), th, _rng.uniform(1.2, 2.8), _rng.uniform(0.35, 1.0)))
GX0, GY0, AX0, AY0 = 320, 1085, 765, 1085


def frame_bg(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def glowdot(d, x, y, r, col, a, g=2.6, ga=0.18):
    if a <= 0.004:
        return
    circ(d, x, y, r * g, fill=rgba(col, ga * a))
    circ(d, x, y, r, fill=rgba(col, a))


def galaxy(d, x, y, n, a, seed):
    ph, b = seed
    r = 3.0 + 1.3 * math.sqrt(n)
    circ(d, x, y, r * 3.2, fill=rgba(WARM, 0.07 * a))
    circ(d, x, y, r * 1.8, fill=rgba(WARM, 0.18 * a))
    circ(d, x, y, r * 0.8, fill=rgba(WHITE, (0.7 + 0.3 * b) * a))


def power_sprite(parts, size=36, fill=GOLD):
    """A label with raised exponents: parts = [(text, is_exponent), ...]."""
    k = ("p", tuple(parts), size, fill)
    if k in _sprites:
        return _sprites[k]
    fb, fs = font(POP, int(size * S)), font(POP, int(size * 0.62 * S))
    st = 3 * S
    w = int(sum((fs if e else fb).getlength(t.replace("-", "−")) for t, e in parts)) + 2 * st + 12
    h = int(size * 1.7 * S)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x, base = st + 6, h * 0.62
    for t, e in parts:
        t = t.replace("-", "−")
        f = fs if e else fb
        d.text((x, base - (size * 0.42 * S if e else 0)), t, font=f, fill=fill, anchor="ls", stroke_width=st, stroke_fill=(0, 0, 0))
        x += f.getlength(t)
    _sprites[k] = im
    return im


def scene_hook(img, d, T, texts):
    """0 - 4: galaxies rush outward from one tiny bright point: everything began there."""
    a = win(T, -1.0, T_FL + 0.2, 0.2, 0.5)
    if a <= 0.004:
        return
    g = 0.05 + 0.95 * ss((T + 0.35) / 3.7) ** 0.8
    rot = 0.35 * (1 - g)
    for (x, y, n), sd in zip(GAL, GALSEED):
        dx, dy = (x - CX) * g, (y - CY) * g
        xr, yr = CX + dx * math.cos(rot) - dy * math.sin(rot), CY + dx * math.sin(rot) + dy * math.cos(rot)
        galaxy(d, xr, yr, n * (0.3 + 0.7 * g), a, sd)
    p = 1 + 0.25 * math.sin(9 * T)
    for rr, al in ((70, 0.06), (34, 0.16), (14, 0.5)):
        circ(d, CX, CY, rr * p * (1.2 - 0.9 * g), fill=rgba(WHITE, al * a))
    circ(d, CX, CY, 4.5, fill=rgba(WHITE, a))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_field(img, d, T, texts):
    """4 - 14: the quantum field flickers at random; then inflation stretches it and the flicker freezes."""
    a = win(T, T_FL, T_FTL + 0.15, 0.5, 0.45)
    if a <= 0.004:
        return
    Z, tau = stretch(T), tau_at(T)
    v = field(GX, GY, Z, tau)
    for x, y, vv in zip(GX, GY, v):
        m = clamp(abs(vv))
        col = GOLD if vv > 0 else CYAN
        circ(d, x, y, 2.5 + 9.5 * m, fill=rgba(col, (0.18 + 0.82 * m) * a))
    t = T - T_INF
    if T < T_INF + 0.3:
        texts.append((label_sprite("illustration · quantum fluctuations", size=26, fill=GREY), 270, 700, a))
        texts.append((label_sprite("far smaller than an atom", POP, 34, WHITE), 500, 1505, a * ss((T - T_FL - 1.0) / 0.5)))
    else:
        texts.append((label_sprite("illustration · real stretch far bigger", size=26, fill=GREY), 285, 700, a))
        a1 = a * ss((t - 0.6) / 0.5)
        texts.append((power_sprite([("in less than 10", 0), ("-32", 1), (" s:  size ×10", 0), ("24", 1), (" or more", 0)]), 500, 1505, a1))


def ftl_state(t):
    """Expansion around galaxy A; returns stretch Z and the light pulse's distance from A (display px)."""
    tt = clamp((t - 0.4) / 4.4) * 4.4
    r, v, s0 = 0.29, 33.0, 205.0
    Z = math.exp(r * tt)
    return Z, s0 * Z, (v / r) * (Z - 1)


def scene_ftl(img, d, T, texts):
    """14 - 20: space between two points stretches so fast that a light pulse from A never reaches B."""
    a = win(T, T_FTL, T_CMB + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_FTL
    Z, sb, sl = ftl_state(t)
    ax, ay = 185, 1080
    lev = math.floor(math.log2(Z)); s = 52 * Z / 2 ** lev; mid = clamp((s - 52) / 52)
    x0, x1, y0, y1 = 95, 935, 705, 1450
    for kind, off, al in (("m", 0.0, 1.0), ("h", 0.5, mid)):
        if al <= 0.01:
            continue
        k0, k1 = math.floor((x0 - ax) / s) - 1, math.ceil((x1 - ax) / s) + 1
        for k in range(k0, k1):
            x = ax + (k + off) * s
            if x0 <= x <= x1:
                line(d, [(x, y0), (x, y1)], rgba(CYAN, 0.16 * al * a), 2)
        k0, k1 = math.floor((y0 - ay) / s) - 1, math.ceil((y1 - ay) / s) + 1
        for k in range(k0, k1):
            y = ay + (k + off) * s
            if y0 <= y <= y1:
                line(d, [(x0, y), (x1, y)], rgba(CYAN, 0.16 * al * a), 2)
    bx = ax + sb
    ab = a * (1 - ss((bx - 905) / 30))
    glowdot(d, ax, ay, 13, WHITE, a)
    glowdot(d, bx, ay, 13, WHITE, ab)
    texts.append((label_sprite("A", POP, 40, WHITE), ax, ay - 52, a))
    texts.append((label_sprite("B", POP, 40, WHITE), bx, ay - 52, ab))
    pl = a * ss((t - 0.3) / 0.3)
    if sl > 2:
        line(d, [(ax + 16, ay), (ax + sl, ay)], rgba(GOLD, 0.55 * pl), 4)
    glowdot(d, ax + max(16, sl), ay, 8, GOLD, pl, 3.0, 0.3)
    texts.append((label_sprite("light", POP, 32, GOLD), ax + max(16, sl), ay + 50, pl))
    texts.append((label_sprite("the gap keeps growing", POP, 34, WHITE), 515, 1505, a * ss((t - 2.2) / 0.5)))
    texts.append((label_sprite("illustration · not to scale", size=26, fill=GREY), 240, 700, a))


def scene_cmb(img, d, T, texts):
    """20 - 26: the frozen pattern seen in the Big Bang's afterglow: an oval sky map of warm and cool spots."""
    a = win(T, T_CMB, T_GRAV + 0.15, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_CMB
    rev = CX - EA - 20 + (2 * EA + 40) * ss((t - 0.2) / 1.6)
    for x, y, c in zip(CMBX, CMBY, CMBC):
        if x <= rev:
            circ(d, x, y, 7.6, fill=rgba(c, 0.95 * a))
    ring_a = a * ss((t - 0.1) / 0.4)
    d.ellipse([(CX - EA - 6) * S, (ECY - EB - 6) * S, (CX + EA + 6) * S, (ECY + EB + 6) * S], outline=rgba(WHITE, 0.8 * ring_a), width=3 * S)
    texts.append((label_sprite("light from 380,000 years after the Big Bang", POP, 30, WHITE), 500, 1375, a * ss((t - 1.4) / 0.5)))
    texts.append((label_sprite("illustration · contrast hugely exaggerated", size=26, fill=GREY), 305, 700, a))
    kx = 500
    texts.append((label_sprite("cooler", POP, 30, (120, 160, 255)), kx - 150, 820, a * ss((t - 2.0) / 0.5)))
    texts.append((label_sprite("warmer", POP, 30, (255, 150, 90)), kx + 150, 820, a * ss((t - 2.0) / 0.5)))


def scene_grav(img, d, T, texts):
    """26 - 32: matter drifts into the denser spots and gathers into clumps."""
    a = win(T, T_GRAV, T_WEB + 0.6, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_GRAV
    fb = a * (1 - 0.7 * ss((t - 2.5) / 2.0))
    v = field(GX, GY, ZG, TAU_F)
    for x, y, vv in zip(GX, GY, v):
        if vv > 0.05:
            circ(d, x, y, 4 + 10 * clamp(vv), fill=rgba(GOLD, 0.16 * clamp(vv) * fb))
    g = ss((t - 0.5) / 4.6)
    fi = g * (len(TRAJ) - 1); i0 = int(fi); i1 = min(i0 + 1, len(TRAJ) - 1); w = fi - i0
    P = TRAJ[i0] * (1 - w) + TRAJ[i1] * w + JIT * g
    for (x, y), vv in zip(P, VALS):
        circ(d, x, y, 3.0, fill=rgba(WARM, (0.6 + 0.4 * g * clamp(vv + 0.3)) * a))
    texts.append((label_sprite("gravity pulls matter into the denser spots", POP, 30, WHITE), 500, 1505, a * ss((t - 1.0) / 0.5)))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_web(img, d, T, texts):
    """32 - 37: the clumps light up as galaxies, linked by filaments: the cosmic web."""
    a = win(T, T_WEB, T_Q + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_WEB
    for k, (i, j) in enumerate(EDGES):
        p = ss((t - 0.3 - 2.2 * EORD[k] / max(1, len(EDGES))) / 0.6)
        if p <= 0:
            continue
        x0, y0, _ = GAL[i]; x1, y1, _ = GAL[j]
        line(d, [(x0, y0), (lerp(x0, x1, p), lerp(y0, y1, p))], rgba(CYAN, 0.32 * a), 3)
    for (x, y), vv in zip(FINAL + JIT, VALS):
        circ(d, x, y, 2.6, fill=rgba(WARM, 0.5 * a))
    gl = ss((t - 0.1) / 0.8)
    for (x, y, n), sd in zip(GAL, GALSEED):
        galaxy(d, x, y, n, a * gl, sd)
    texts.append((label_sprite("the cosmic web", POP, 36, GOLD), 500, 1505, a * ss((t - 1.6) / 0.5)))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_q(img, d, T, texts):
    """37 - end: the vast (a spiral galaxy) beside the tiny (an atom)."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    rot = 0.12 * t
    circ(d, GX0, GY0, 60, fill=rgba(WARM, 0.12 * a))
    circ(d, GX0, GY0, 26, fill=rgba(WARM, 0.35 * a))
    for r, th, sz, b in SPIRAL:
        ang = th + rot
        x, y = GX0 + r * math.cos(ang), GY0 + 0.62 * r * math.sin(ang)
        circ(d, x, y, sz, fill=rgba(lerp_col(WARM, (170, 200, 255), r / 210), b * a))
    circ(d, GX0, GY0, 9, fill=rgba(WHITE, a))
    for k in range(3):
        ang = k * math.pi / 3
        pts = []
        for q in range(49):
            u = 2 * math.pi * q / 48
            ex, ey = 110 * math.cos(u), 38 * math.sin(u)
            pts.append((AX0 + ex * math.cos(ang) - ey * math.sin(ang), AY0 + ex * math.sin(ang) + ey * math.cos(ang)))
        line(d, pts, rgba(CYAN, 0.55 * a), 2.5)
        u = 2.2 * t + 2.1 * k
        ex, ey = 110 * math.cos(u), 38 * math.sin(u)
        glowdot(d, AX0 + ex * math.cos(ang) - ey * math.sin(ang), AY0 + ex * math.sin(ang) + ey * math.cos(ang), 7, CYAN, a)
    glowdot(d, AX0, AY0, 14, GOLD, a)
    texts.append((label_sprite("the vast", POP, 36, WHITE), GX0, 1340, a * ss((t - 0.5) / 0.5)))
    texts.append((label_sprite("the tiny", POP, 36, WHITE), AX0, 1340, a * ss((t - 0.9) / 0.5)))


SCENES = (scene_hook, scene_field, scene_ftl, scene_cmb, scene_grav, scene_web, scene_q)


# ---------- frame ----------
def frame(T):
    global CUR
    img = BG.copy()
    d = CUR = Canvas(img)
    texts = []
    frame_bg(d, T)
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

