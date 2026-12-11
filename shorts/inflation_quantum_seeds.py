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
CX, CY = 500, 1085
WARM, DIM, BLUEW = (255, 236, 200), (120, 130, 160), (170, 200, 255)


def lerp_col(c0, c1, t):
    return tuple(int(lerp(c0[i], c1[i], clamp(t))) for i in range(3))


def paste_rgba(d, im, x, y, alpha=1.0):
    """Paste an RGBA image (made at output scale) with its top-left at layout point x, y."""
    if alpha <= 0.004:
        return
    m = im.getchannel("A")
    if alpha < 0.996:
        m = m.point(lambda v: int(v * alpha))
    d.paste(im, (int(round(x * S)), int(round(y * S))), m)


def to_image(rgb, alpha, w, h):
    """Small float arrays (rgb 0..255, alpha 0..1) -> RGBA image upscaled to w x h layout units."""
    arr = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 1)[..., None] * 255]).astype(np.uint8)
    return Image.fromarray(arr, "RGBA").resize((int(w * S), int(h * S)), Image.BICUBIC)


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


# heat-map grid for the field (a smooth glowing surface instead of dots)
HX0, HX1, HY0, HY1, HST = 90, 910, 720, 1460, 5.0
_hxs, _hys = np.arange(HX0, HX1 + 0.1, HST), np.arange(HY0, HY1 + 0.1, HST)
HGX, HGY = np.meshgrid(_hxs, _hys)
_fx = np.array([ss(min(x - HX0, HX1 - x) / 70) for x in _hxs]); _fy = np.array([ss(min(y - HY0, HY1 - y) / 70) for y in _hys])
FEATHER = np.outer(_fy, _fx)
GOLD_A, CYAN_A = np.array(GOLD, float), np.array(CYAN, float)


def field_image(Z, tau, pos_only=False):
    v = field(HGX.ravel(), HGY.ravel(), Z, tau).reshape(HGX.shape)
    m = np.clip(np.abs(v) * 1.35, 0, 1)
    col = np.where((v > 0)[..., None], GOLD_A, CYAN_A)
    rgb = col * (0.45 + 0.55 * m[..., None]) + 255 * np.clip(m - 0.85, 0, 1)[..., None] * 1.5   # bright crests
    al = m ** 1.3 * FEATHER
    if pos_only:
        al = al * (v > 0)
    return to_image(rgb, al, HX1 - HX0 + HST, HY1 - HY0 + HST)


def space_grid(d, Z, a, cx=CX, cy=CY, base=52, x0=HX0, x1=HX1, y0=HY0, y1=HY1, col=CYAN, al0=0.13):
    """Faint grid lines tied to space: they spread apart as space stretches (new midlines fade in)."""
    lev = math.floor(math.log2(max(Z, 1e-6))); s = base * Z / 2 ** lev; mid = clamp((s - base) / base)
    for off, al in ((0.0, 1.0), (0.5, mid)):
        if al <= 0.01:
            continue
        for k in range(math.floor((x0 - cx) / s) - 1, math.ceil((x1 - cx) / s) + 1):
            x = cx + (k + off) * s
            if x0 <= x <= x1:
                line(d, [(x, y0), (x, y1)], rgba(col, al0 * al * a), 2)
        for k in range(math.floor((y0 - cy) / s) - 1, math.ceil((y1 - cy) / s) + 1):
            y = cy + (k + off) * s
            if y0 <= y <= y1:
                line(d, [(x0, y), (x1, y)], rgba(col, al0 * al * a), 2)


# ---- galaxy sprites ----
_gcache = {}


def galaxy_sprite(R, kind, ang, incl, phase=0.0):
    k = (round(R, 1), kind, round(ang, 2), round(incl, 2), round(phase, 2))
    if k in _gcache:
        return _gcache[k]
    n = max(4, int(2 * R * S) + 2)
    u = (np.arange(n) + 0.5) / S - n / (2 * S)
    U, V = np.meshgrid(u, u)
    ca, sa = math.cos(ang), math.sin(ang)
    x, y = U * ca + V * sa, (-U * sa + V * ca) / incl
    rr, th = np.hypot(x, y) / R, np.arctan2(y, x)
    if kind == "spiral":
        arms = 0.5 + 0.5 * np.cos(2 * (th - 3.2 * np.log(rr + 0.04)) + phase)
        I = 1.6 * np.exp(-(rr / 0.13) ** 2) + 1.15 * np.exp(-rr / 0.42) * (0.3 + 0.7 * arms ** 2)
    else:
        I = 1.9 * np.exp(-rr / 0.3)
    I = I * np.clip((1 - rr) / 0.3, 0, 1)
    t = np.clip(rr * 1.6, 0, 1)[..., None]
    rgb = np.array([255, 238, 205]) * (1 - t) + np.array(BLUEW) * t
    rgb = rgb + 255 * np.clip(I - 1.0, 0, 1)[..., None]
    arr = np.dstack([np.clip(rgb, 0, 255), np.clip(I, 0, 1)[..., None] * 255]).astype(np.uint8)
    im = Image.fromarray(arr, "RGBA")
    if phase == 0.0:
        if len(_gcache) > 3000:
            _gcache.clear()
        _gcache[k] = im
    return im


def draw_galaxy(d, x, y, R, gs, a):
    kind, ang, incl = gs
    R = max(2.0, round(R * 2) / 2)
    circ(d, x, y, R * 1.3, fill=rgba(WARM, 0.06 * a))
    d.flush()
    sp = galaxy_sprite(R, kind, ang, incl)
    paste_rgba(d, sp, x - sp.width / (2 * S), y - sp.height / (2 * S), a)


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


# ---- the afterglow: the frozen pattern on an oval sky map, Planck-style colours ----
EA, EB, ECY = 405, 220, 1085
_cs = 3.0
_cx, _cy = np.arange(CX - EA, CX + EA + 0.1, _cs), np.arange(ECY - EB, ECY + EB + 0.1, _cs)
CGX, CGY = np.meshgrid(_cx, _cy)
_e = ((CGX - CX) / EA) ** 2 + ((CGY - ECY) / EB) ** 2
CMASK = np.clip((1 - _e) / 0.02, 0, 1)
_cv = field((CGX * 0.55 + CX * 0.45).ravel(), (CGY * 0.55 + CY * 0.45).ravel(), 1.6, TAU_F).reshape(CGX.shape) * 1.2
_stops = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
_scol = np.array([[25, 45, 150], [50, 130, 235], [240, 238, 225], [250, 165, 70], [205, 50, 35]], float)
CRGB = np.stack([np.interp(np.clip(_cv, -1, 1), _stops, _scol[:, i]) for i in range(3)], -1)


# ---- gravity: matter drifts into the denser spots (gradient ascent on the frozen pattern) ----
ZG = 2.4
NP_ = 900
PX = _rng.uniform(110, 890, NP_); PY = _rng.uniform(730, 1450, NP_)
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
PCOL = [lerp_col(WARM, BLUEW, _rng.uniform(0, 1)) for _ in range(NP_)]
JIT = _rng.normal(0, 6.0, (NP_, 2))
DENS = None   # the frozen dense spots, as a faint gold map (made on first use)
_cent = []
for (x, y), v in zip(FINAL, VALS):
    if v < 0.15:
        continue
    for c in _cent:
        if math.hypot(c[0] / c[2] - x, c[1] / c[2] - y) < 30:
            c[0] += x; c[1] += y; c[2] += 1; break
    else:
        _cent.append([x, y, 1])
GAL = [(c[0] / c[2], c[1] / c[2], c[2]) for c in _cent if c[2] >= 3 and 110 < c[0] / c[2] < 900 and 730 < c[1] / c[2] < 1455]
EDGES = set()
for i, (x, y, n) in enumerate(GAL):
    near = sorted((math.hypot(x - u, y - v), j) for j, (u, v, m) in enumerate(GAL) if j != i)
    for dd, j in near[:3]:
        if dd < 330:
            EDGES.add((min(i, j), max(i, j)))
EDGES = sorted(EDGES)
EORD = _rng.permutation(max(1, len(EDGES)))
GSTY = [("spiral" if _rng.uniform() < 0.7 else "ell", _rng.uniform(0, math.pi), _rng.uniform(0.38, 0.95)) for _ in GAL]
GR = [15.0 + 3.2 * math.sqrt(n) for (_, _, n) in GAL]

# ---- closing picture: a spiral galaxy (the vast) and an atom (the tiny) ----
GX0, GY0, AX0, AY0 = 310, 1090, 770, 1090
QSTARS = [(_rng.uniform(80, 940), _rng.uniform(720, 1460), _rng.uniform(0.8, 1.8), _rng.uniform(0, 6.3)) for _ in range(70)]


def frame_bg(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def glowdot(d, x, y, r, col, a, g=2.6, ga=0.18):
    if a <= 0.004:
        return
    circ(d, x, y, r * g * 1.6, fill=rgba(col, 0.5 * ga * a))
    circ(d, x, y, r * g, fill=rgba(col, ga * a))
    circ(d, x, y, r, fill=rgba(col, a))


def scene_hook(img, d, T, texts):
    """0 - 4: galaxies rush outward from one tiny bright point, with a flash and a ring wave."""
    a = win(T, -1.0, T_FL + 0.2, 0.2, 0.5)
    if a <= 0.004:
        return
    g = 0.05 + 0.95 * ss((T + 0.35) / 3.7) ** 0.8
    for k in range(3):
        q = ((T + 0.15) / 1.6 + k / 3) % 1.0
        circ(d, CX, CY, 20 + 520 * q, outline=rgba(CYAN, 0.35 * (1 - q) ** 1.5 * a), width=3)
    rot = 0.35 * (1 - g)
    for (x, y, n), gs, R in zip(GAL, GSTY, GR):
        dx, dy = (x - CX) * g, (y - CY) * g
        xr, yr = CX + dx * math.cos(rot) - dy * math.sin(rot), CY + dx * math.sin(rot) + dy * math.cos(rot)
        draw_galaxy(d, xr, yr, R * (0.35 + 0.65 * g), gs, a)
    p = 1 + 0.25 * math.sin(9 * T)
    for rr, al in ((110, 0.06), (55, 0.14), (24, 0.4)):
        circ(d, CX, CY, rr * p * (1.25 - 0.9 * g), fill=rgba(WHITE, al * a))
    circ(d, CX, CY, 5, fill=rgba(WHITE, a))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_field(img, d, T, texts):
    """4 - 14: the quantum field shimmers at random; then inflation stretches it and the shimmer freezes."""
    a = win(T, T_FL, T_FTL + 0.15, 0.5, 0.45)
    if a <= 0.004:
        return
    Z, tau = stretch(T), tau_at(T)
    space_grid(d, Z, a)
    d.flush()
    paste_rgba(d, field_image(Z, tau), HX0 - HST / 2, HY0 - HST / 2, a)
    t = T - T_INF
    if T < T_INF + 0.3:
        texts.append((label_sprite("illustration · quantum fluctuations", size=26, fill=GREY), 270, 700, a))
        texts.append((label_sprite("far smaller than an atom", POP, 34, WHITE), 500, 1505, a * ss((T - T_FL - 1.0) / 0.5)))
    else:
        texts.append((label_sprite("illustration · real stretch far bigger", size=26, fill=GREY), 285, 700, a))
        a1 = a * ss((t - 0.6) / 0.5)
        texts.append((power_sprite([("in less than 10", 0), ("-32", 1), (" s:  size ×10", 0), ("24", 1), (" or more", 0)]), 500, 1505, a1))


def ftl_state(t):
    """Expansion around galaxy A; returns stretch Z, B's distance and the light pulse's distance from A (display px)."""
    tt = clamp((t - 0.4) / 4.4) * 4.4
    r, v, s0 = 0.29, 33.0, 205.0
    Z = math.exp(r * tt)
    return Z, s0 * Z, (v / r) * (Z - 1)


def scene_ftl(img, d, T, texts):
    """14 - 20: space between two galaxies stretches so fast that a light pulse from A never reaches B."""
    a = win(T, T_FTL, T_CMB + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_FTL
    Z, sb, sl = ftl_state(t)
    ax, ay = 185, 1085
    space_grid(d, Z, a, ax, ay, 52, 95, 935, 715, 1450, CYAN, 0.2)
    bx = ax + sb
    ab = a * (1 - ss((bx - 905) / 30))
    pl = a * ss((t - 0.3) / 0.3)
    px = ax + max(18, sl)
    for q in range(14):                                   # the pulse's fading trail
        xx = px - q * 9
        if xx > ax + 14:
            circ(d, xx, ay, 5 - 0.25 * q, fill=rgba(GOLD, 0.6 * (1 - q / 14) * pl))
    glowdot(d, px, ay, 8, GOLD, pl, 3.0, 0.3)
    d.flush()
    draw_galaxy(d, ax, ay, 32, ("spiral", 0.5, 0.55), a)
    draw_galaxy(d, bx, ay, 32, ("spiral", 2.2, 0.7), ab)
    texts.append((label_sprite("A", POP, 40, WHITE), ax, ay - 58, a))
    texts.append((label_sprite("B", POP, 40, WHITE), bx, ay - 58, ab))
    texts.append((label_sprite("light", POP, 32, GOLD), px, ay + 52, pl))
    texts.append((label_sprite("the gap keeps growing", POP, 34, WHITE), 515, 1505, a * ss((t - 2.2) / 0.5)))
    texts.append((label_sprite("illustration · not to scale", size=26, fill=GREY), 240, 700, a))


def scene_cmb(img, d, T, texts):
    """20 - 26: the frozen pattern seen in the Big Bang's afterglow: an oval sky map of warm and cool spots."""
    a = win(T, T_CMB, T_GRAV + 0.15, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_CMB
    rev = CX - EA - 20 + (2 * EA + 40) * ss((t - 0.2) / 1.6)
    ramp = np.clip((rev - CGX) / 24, 0, 1)
    ring_a = a * ss((t - 0.1) / 0.4)
    for w_, al in ((22, 0.05), (10, 0.12)):
        d.ellipse([(CX - EA - 4) * S, (ECY - EB - 4) * S, (CX + EA + 4) * S, (ECY + EB + 4) * S], outline=rgba(BLUEW, al * ring_a), width=w_ * S)
    d.flush()
    paste_rgba(d, to_image(CRGB, CMASK * ramp, 2 * EA + _cs, 2 * EB + _cs), CX - EA - _cs / 2, ECY - EB - _cs / 2, a)
    d.ellipse([(CX - EA - 3) * S, (ECY - EB - 3) * S, (CX + EA + 3) * S, (ECY + EB + 3) * S], outline=rgba(WHITE, 0.7 * ring_a), width=2 * S)
    texts.append((label_sprite("light from 380,000 years after the Big Bang", POP, 30, WHITE), 500, 1375, a * ss((t - 1.4) / 0.5)))
    texts.append((label_sprite("illustration · contrast hugely exaggerated", size=26, fill=GREY), 305, 700, a))
    texts.append((label_sprite("cooler", POP, 30, (120, 165, 255)), 350, 820, a * ss((t - 2.0) / 0.5)))
    texts.append((label_sprite("warmer", POP, 30, (255, 150, 90)), 650, 820, a * ss((t - 2.0) / 0.5)))


def scene_grav(img, d, T, texts):
    """26 - 32: matter drifts into the denser spots and gathers into clumps."""
    global DENS
    a = win(T, T_GRAV, T_WEB + 0.6, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_GRAV
    if DENS is None:
        DENS = field_image(ZG, TAU_F, pos_only=True)
    d.flush()
    paste_rgba(d, DENS, HX0 - HST / 2, HY0 - HST / 2, 0.45 * a * (1 - 0.75 * ss((t - 2.5) / 2.0)))
    g = ss((t - 0.5) / 4.6)
    fi = g * (len(TRAJ) - 1); i0 = int(fi); i1 = min(i0 + 1, len(TRAJ) - 1); w = fi - i0
    P = TRAJ[i0] * (1 - w) + TRAJ[i1] * w + JIT * g
    for (x, y), vv, c in zip(P, VALS, PCOL):
        circ(d, x, y, 2.6, fill=rgba(c, (0.6 + 0.4 * g * clamp(vv + 0.3)) * a))
    texts.append((label_sprite("gravity pulls matter into the denser spots", POP, 30, WHITE), 500, 1505, a * ss((t - 1.0) / 0.5)))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_web(img, d, T, texts):
    """32 - 37: the clumps light up as galaxies, linked by glowing filaments: the cosmic web."""
    a = win(T, T_WEB, T_Q + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_WEB
    for k, (i, j) in enumerate(EDGES):
        p = ss((t - 0.3 - 2.2 * EORD[k] / max(1, len(EDGES))) / 0.6)
        if p <= 0:
            continue
        x0, y0, _ = GAL[i]; x1, y1, _ = GAL[j]
        pts = [(x0, y0), (lerp(x0, x1, p), lerp(y0, y1, p))]
        line(d, pts, rgba(CYAN, 0.05 * a), 18)
        line(d, pts, rgba(CYAN, 0.10 * a), 8)
        line(d, pts, rgba(BLUEW, 0.45 * a), 2.5)
    for (x, y), c in zip(FINAL + JIT, PCOL):
        circ(d, x, y, 2.2, fill=rgba(c, 0.45 * a))
    gl = ss((t - 0.1) / 0.8)
    d.flush()
    for (x, y, n), gs, R in zip(GAL, GSTY, GR):
        draw_galaxy(d, x, y, R, gs, a * gl)
    texts.append((label_sprite("the cosmic web", POP, 36, GOLD), 500, 1505, a * ss((t - 1.6) / 0.5)))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_q(img, d, T, texts):
    """37 - end: the vast (a turning spiral galaxy) beside the tiny (an atom)."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    for x, y, r, ph in QSTARS:
        circ(d, x, y, r, fill=rgba(WHITE, 0.5 * a * (0.7 + 0.3 * math.sin(2 * T + ph))))
    d.flush()
    sp = galaxy_sprite(235, "spiral", 0.35, 0.55, phase=round(-0.5 * t, 2))
    paste_rgba(d, sp, GX0 - sp.width / (2 * S), GY0 - sp.height / (2 * S), a)
    for k in range(3):
        ang = k * math.pi / 3
        pts = []
        for q in range(61):
            u = 2 * math.pi * q / 60
            ex, ey = 115 * math.cos(u), 40 * math.sin(u)
            pts.append((AX0 + ex * math.cos(ang) - ey * math.sin(ang), AY0 + ex * math.sin(ang) + ey * math.cos(ang)))
        line(d, pts, rgba(CYAN, 0.08 * a), 10)
        line(d, pts, rgba(CYAN, 0.6 * a), 2.5)
        u = 2.2 * t + 2.1 * k
        ex, ey = 115 * math.cos(u), 40 * math.sin(u)
        glowdot(d, AX0 + ex * math.cos(ang) - ey * math.sin(ang), AY0 + ex * math.sin(ang) + ey * math.cos(ang), 6.5, CYAN, a)
    circ(d, AX0, AY0, 34, fill=rgba(GOLD, 0.12 * a))
    for k, (ox, oy) in enumerate(((-6, -5), (6, -5), (0, 6), (-9, 4), (9, 4), (0, -10), (-3, 0), (4, 1))):
        circ(d, AX0 + ox, AY0 + oy, 6.5, fill=rgba(GOLD if k % 2 == 0 else (255, 120, 90), a), outline=rgba((40, 20, 10), 0.6 * a), width=1)
    texts.append((label_sprite("the vast", POP, 36, WHITE), GX0, 1345, a * ss((t - 0.5) / 0.5)))
    texts.append((label_sprite("the tiny", POP, 36, WHITE), AX0, 1345, a * ss((t - 0.9) / 0.5)))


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

