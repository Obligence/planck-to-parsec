#!/usr/bin/env python3
"""What your Wi-Fi looks like, if you could see it. Planck to Parsec #38. A computed simulation.
Solves Maxwell's equations in 2D (one field component, FDTD) for a 2.45 GHz source (wavelength 12.2 cm) in a small
flat, 5.6 x 5.4 m. Wall materials: ITU-R P.2040-3 (concrete, brick, glass), plus a metal fridge. Grid: wavelength / 12.
Simplifications, labelled on screen: a flat 2D slice, one pure frequency, enormously slowed down.
Real Wi-Fi uses a band of frequencies and several antennas, which softens (but does not remove) dead spots.
The solution is cached in build/wifi_waves/sim.npz (about a minute to recompute).
Sources: U. Illinois CS439 slides (12 cm at 2.4 GHz, half-wavelength moves change the signal); J. Cole via ScienceAlert.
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
    (0.0, 4.0, "IN YOUR HOME RIGHT NOW", "If you could | *see Wi-Fi*"),
    (4.0, 10.0, "YOUR ROUTER", "Invisible ripples, | *12 cm* apart"),
    (10.0, 16.5, "THEN THEY HIT THE WALLS", "They *bounce,* | bend and fade"),
    (16.5, 22.5, "ECHOES COLLIDE", "Some *add up.* | Some *cancel*"),
    (22.5, 28.5, "SIGNAL MAP", "Bright = *strong* | Dark = *dead spot*"),
    (28.5, 35.5, "LOOK CLOSER", "Strong to dead in | *a few centimeters*"),
    (35.5, 41.0, "WEAK SIGNAL?", "Move your phone | *a hand's width*"),
    (41.0, 45.0, "@question", "*Where is the worst* | *Wi-Fi spot* | *in your home?*"),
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



T_ROUT, T_WALL, T_ECHO, T_MAP, T_CLOSE, T_PAY, T_Q = 4.0, 10.0, 16.5, 22.5, 28.5, 35.5, 41.0
TAU = 2 * math.pi
from scipy import ndimage

# ---------- the flat (metres; x to the right, y down) ----------
FW, FH = 5.6, 5.4
F0, C = 2.45e9, 299792458.0
LAM = C / F0
DX = LAM / 12
MATS = {"concrete": (5.24, 0.0462 * 2.45 ** 0.7822), "brick": (3.91, 0.0238 * 2.45 ** 0.16),
        "glass": (6.31, 0.0036 * 2.45 ** 1.3394), "metal": (1.0, 1e4)}
WALLS = [  # x0, y0, x1, y1, material
    (0, 0, FW, 0.2, "concrete"), (0, FH - 0.2, FW, FH, "concrete"), (0, 0, 0.2, FH, "concrete"), (FW - 0.2, 0, FW, FH, "concrete"),
    (3.25, 0.2, 3.37, 1.45, "brick"), (3.25, 2.3, 3.37, 3.2, "brick"),
    (0.2, 3.08, 1.45, 3.2, "brick"), (2.3, 3.08, 4.0, 3.2, "brick"), (4.85, 3.08, 5.4, 3.2, "brick"),
    (2.85, 3.2, 2.97, 5.2, "brick"),
    (1.0, 0.06, 2.2, 0.14, "glass"), (5.46, 1.0, 5.54, 2.1, "glass"), (0.06, 3.9, 0.14, 4.7, "glass"),
    (0.25, 4.55, 0.85, 5.15, "metal")]
WINDOWS = [(1.0, 0, 2.2, 0.2), (5.4, 1.0, 5.6, 2.1), (0, 3.9, 0.2, 4.7)]
ROUTER = (0.75, 0.75)
NPER = 20                                               # time steps per period
TRANS, STEADY = 110, 420                                # periods stored as they evolve / until steady
CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "wifi_waves", "sim.npz")


def simulate():
    pad = 60
    nx, ny = int(round(FW / DX)), int(round(FH / DX))
    NX, NY = nx + 2 * pad, ny + 2 * pad
    eps, sig = np.ones((NY, NX)), np.zeros((NY, NX))
    ix = lambda v: pad + int(round(v / DX))
    for x0, y0, x1, y1 in WINDOWS:                       # openings are cut after the concrete is laid
        pass
    for x0, y0, x1, y1, m in WALLS:
        if m == "glass":
            continue
        eps[ix(y0):ix(y1), ix(x0):ix(x1)], sig[ix(y0):ix(y1), ix(x0):ix(x1)] = MATS[m]
    for x0, y0, x1, y1 in WINDOWS:
        eps[ix(y0):ix(y1), ix(x0):ix(x1)], sig[ix(y0):ix(y1), ix(x0):ix(x1)] = 1.0, 0.0
    for x0, y0, x1, y1, m in WALLS:                      # 1-cell panes standing in for thin glass
        if m == "glass":
            if x1 - x0 > y1 - y0:
                s = np.s_[ix(0.1):ix(0.1) + 1, ix(x0):ix(x1)]
            else:
                s = np.s_[ix(y0):ix(y1), ix((x0 + x1) / 2):ix((x0 + x1) / 2) + 1]
            eps[s], sig[s] = MATS[m]
    e0, mu0 = 8.8541878e-12, 4e-7 * math.pi
    yy, xx = np.mgrid[0:NY, 0:NX]
    edge = np.minimum(np.minimum(xx, NX - 1 - xx), np.minimum(yy, NY - 1 - yy))
    sponge = 0.12 * np.clip((pad - 8 - edge) / (pad - 8), 0, 1) ** 3
    dt = 1 / (F0 * NPER)
    se, sm = sig + sponge, sponge * mu0 / e0             # matched absorbing border
    ca = ((1 - se * dt / (2 * e0 * eps)) / (1 + se * dt / (2 * e0 * eps))).astype(np.float32)
    cb = ((dt / (e0 * eps * DX)) / (1 + se * dt / (2 * e0 * eps))).astype(np.float32)
    da = ((1 - sm * dt / (2 * mu0)) / (1 + sm * dt / (2 * mu0))).astype(np.float32)
    db = ((dt / (mu0 * DX)) / (1 + sm * dt / (2 * mu0))).astype(np.float32)
    E, Hx, Hy = (np.zeros((NY, NX), np.float32) for _ in range(3))
    sx, sy = ix(ROUTER[0]), ix(ROUTER[1])
    crop = np.s_[pad:pad + ny, pad:pad + nx]
    env, acc = [], np.zeros((ny, nx), np.complex64)
    for n in range(STEADY * NPER + 6):
        Hx[:-1] = da[:-1] * Hx[:-1] - db[:-1] * (E[1:] - E[:-1])
        Hy[:, :-1] = da[:, :-1] * Hy[:, :-1] + db[:, :-1] * (E[:, 1:] - E[:, :-1])
        E[1:, 1:] = ca[1:, 1:] * E[1:, 1:] + cb[1:, 1:] * ((Hy[1:, 1:] - Hy[1:, :-1]) - (Hx[1:, 1:] - Hx[:-1, 1:]))
        E[sy, sx] += math.sin(TAU * (n + 1) / NPER) * min((n / (3 * NPER)), 1.0)
        p, q = divmod(n + 1, NPER)                       # E = Re(A e^{iwt}); sample at t and t + T/4
        if p <= TRANS or p >= STEADY - 1:
            if q == 0:
                E1 = E[crop].copy()
            elif q == NPER // 4 and n > NPER:
                A = E1 - 1j * E[crop]
                if p <= TRANS:
                    env.append(np.stack([A.real, A.imag]).astype(np.float16))
                acc = A
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + f".{os.getpid()}.npz"
    np.savez(tmp, env=np.stack(env), A=acc.astype(np.complex64))
    os.replace(tmp, CACHE)


if not os.path.exists(CACHE):
    simulate()
_c = np.load(CACHE)
ENV, AS = _c["env"], _c["A"]
NY_, NX_ = AS.shape
AMP = np.abs(AS)
REF = float(np.median(AMP))                              # typical field strength in the flat
PPM = 153.6                                              # layout pixels per metre, whole-flat view
OX, OY = 540 - FW * PPM / 2, 672.0
RATE = 6.0                                               # wave periods shown per picture second
_pt = np.arange(0, 60, 0.005)
_rate = np.array([RATE + (0.8 - RATE) * ss((t - 16.5) / 1.2) * (1 - ss((t - 22.5) / 1.2)) for t in _pt])   # calmer in close-up
_pc = np.cumsum(_rate) * 0.005


def periods(T):
    """Wave periods elapsed since the router was switched on."""
    return float(np.interp(T, _pt, _pc) - np.interp(T_ROUT + 0.9, _pt, _pc))


def solid():
    m = np.zeros((NY_, NX_), bool)
    for x0, y0, x1, y1, k in WALLS:
        m[int(y0 / DX):int(round(y1 / DX)), int(x0 / DX):int(round(x1 / DX))] = True
    return m


SOLID = ndimage.binary_dilation(solid(), iterations=2)


def find_path():
    """A straight horizontal move, 2.5 to 4 cm long, from a strong spot to a dead one, in the room at the lower right."""
    best = None
    x0, x1, y0, y1 = (int(v / DX) for v in (3.5, 4.9, 3.6, 4.8))
    a = ndimage.zoom(AMP, 1, order=1)
    for y in range(y0, y1):
        for x in range(x0, x1):
            if a[y, x] < a[y0:y1, x0:x1].mean() * 1.5:
                continue
            for s in (3, 4):
                r = a[y, x] / max(a[y, x + s], 1e-9)
                if best is None or r > best[0]:
                    best = (r, x, y, s)
    return best


PATH = find_path()
PX0, PY0, PX1 = (PATH[1] + 0.5) * DX, (PATH[2] + 0.5) * DX, (PATH[1] + PATH[3] + 0.5) * DX


def sample(F, view, order=3):
    """Resample a grid field to the picture box; view = (centre x, centre y, layout px per metre)."""
    cx, cy, ppm = view
    k = max(1, int(S))                                   # pixel step: full resolution at 1080p, half at 4K
    w, h = 860 * S // k, 830 * S // k
    xs = (cx + ((np.arange(w) + 0.5) * k / S - 430) / ppm) / DX - 0.5
    ys = (cy + ((np.arange(h) + 0.5) * k / S - 415) / ppm) / DX - 0.5
    Y, X = np.meshgrid(ys, xs, indexing="ij")
    out = ndimage.map_coordinates(F, [Y, X], order=order, mode="constant", cval=0.0)
    return out


FULL = (FW / 2, FH / 2, PPM)
_filt = {}


def coef(key, F):
    if key not in _filt:
        if len(_filt) > 8:
            _filt.clear()
        _filt[key] = ndimage.spline_filter(F.astype(np.float32), order=3)
    return _filt[key]


def samp_pre(key, F, view):
    c = coef(key, F)
    cx, cy, ppm = view
    k = max(1, int(S))
    w, h = 860 * S // k, 830 * S // k
    xs = (cx + ((np.arange(w) + 0.5) * k / S - 430) / ppm) / DX - 0.5
    ys = (cy + ((np.arange(h) + 0.5) * k / S - 415) / ppm) / DX - 0.5
    Y, X = np.meshgrid(ys, xs, indexing="ij")
    return ndimage.map_coordinates(c, [Y, X], order=3, prefilter=False, mode="constant", cval=0.0)


_static = {}


def steady(view):
    if view not in _static:
        if len(_static) > 2:
            _static.clear()
        _static[view] = (samp_pre("re", AS.real, view), samp_pre("im", AS.imag, view))
    return _static[view]


def wave_rgb(re, im, phase):
    f = (re * math.cos(phase) - im * math.sin(phase)) / REF
    a = np.hypot(re, im) / REF
    v = np.sign(f) * np.abs(f) ** 0.62 * 0.62
    pos, neg = np.clip(v, 0, 2.2), np.clip(-v, 0, 2.2)
    rgb = np.stack([pos * 40 + pos ** 2 * 85 + neg * 95 + neg ** 2 * 30,
                    pos * 165 + pos ** 2 * 60 + neg * 25 + neg ** 2 * 20,
                    pos * 205 + pos ** 2 * 50 + neg * 170 + neg ** 2 * 35], -1)
    return (rgb + (np.clip(a, 0, 1.5) * 12)[..., None]) * 0.58


_st = np.array([0, .18, .36, .54, .72, .88, 1.0])
_co = np.array([[4, 5, 18], [38, 14, 88], [122, 28, 120], [212, 62, 86], [250, 134, 44], [255, 208, 84], [255, 250, 215]], float)


def heat_rgb(re, im):
    db = 20 * np.log10(np.hypot(re, im) / REF + 1e-6)
    u = np.clip((db + 13) / 33, 0, 1)
    return np.stack([np.interp(u, _st, _co[:, i]) for i in range(3)], -1) * 0.66


ZOOM_E = (2.05, 2.05, 640.0)                             # living room, about 1.3 m across
ZOOM_P = ((PX0 + PX1) / 2, PY0, 2500.0)                  # 34 cm across


def ease_view(v0, v1, u):
    p = v0[2] * (v1[2] / v0[2]) ** u                     # constant-speed zoom that keeps the target steady
    w = (1 / p - 1 / v0[2]) / (1 / v1[2] - 1 / v0[2]) if v0[2] != v1[2] else u
    return (round(lerp(v0[0], v1[0], w), 5), round(lerp(v0[1], v1[1], w), 5), round(p, 3))


def view_at(T):
    if T < T_ECHO:
        return FULL
    if T < T_MAP:
        return ease_view(FULL, ZOOM_E, ss((T - T_ECHO) / 1.6))
    if T < T_CLOSE:
        return ease_view(ZOOM_E, FULL, ss((T - T_MAP) / 1.4))
    if T < T_PAY:
        return ease_view(FULL, ZOOM_P, ss((T - T_CLOSE) / 1.8))
    return ease_view(ZOOM_P, FULL, ss((T - T_PAY) / 1.6))


def heat_mix(T):
    return ss((T - T_MAP - 0.5) / 1.2) * (1 - ss((T - T_Q) / 0.8))


def field_image(T):
    v = view_at(T)
    ph = TAU * periods(T)
    if T_ROUT - 0.15 <= T < T_WALL + 5.6:                # switching on: the field as it spreads
        u = max(periods(T), 0)
        i = min(int(u), len(ENV) - 2); f = min(u - i, 1.0)
        def grab(j):
            return ENV[j].astype(np.float32) if j >= 0 else np.zeros_like(ENV[0], np.float32)
        e = grab(i - 1) * (1 - f) + grab(i) * f
        re, im = samp_pre(("r", T), e[0], v), samp_pre(("i", T), e[1], v)
        ph = TAU * u
        g = 1.0 if T > T_ROUT else 0.0
        if T > T_WALL + 5.0:                             # hand over to the steady solution
            r2, i2 = steady(FULL); m = ss((T - T_WALL - 5.0) / 0.6)
            re, im = re * (1 - m) + r2 * m, im * (1 - m) + i2 * m
        rgb = wave_rgb(re, im, ph) * g
    else:
        moving = v not in (FULL, ZOOM_E, ZOOM_P)
        re, im = (samp_pre("re", AS.real, v), samp_pre("im", AS.imag, v)) if moving else steady(v)
        h = heat_mix(T)
        rgb = 0
        if h < 1:
            rgb = wave_rgb(re, im, ph) * (1 - h)
        if h > 0:
            rgb = rgb + heat_rgb(re, im) * h
        if T < T_ROUT:
            rgb = rgb * (1 - ss((T - T_ROUT + 0.5) / 0.35))
    img = BG.copy()
    im8 = Image.fromarray(np.clip(rgb + 6, 0, 255).astype(np.uint8), "RGB").resize((860 * S, 830 * S), Image.BICUBIC)
    img.paste(im8, (110 * S, 672 * S))
    return img


def poly(d, pts, col, a):
    if a > 0.004:
        d.d.polygon([float(c) * S for x, y in pts for c in (x, y)], aggdraw.Brush(tuple(int(c) for c in col), int(255 * clamp(a))))


def to_px(v, x, y):
    return 540 + (x - v[0]) * v[2], 672 + 415 + (y - v[1]) * v[2]


def clip_rect(d, x0, y0, x1, y1, **k):
    x0, x1, y0, y1 = max(x0, 110), min(x1, 970), max(y0, 672), min(y1, 1502)
    if x1 > x0 and y1 > y0:
        rect(d, x0, y0, x1, y1, **k)


def draw_flat(d, T, a=1.0):
    v = view_at(T)
    for x0, y0, x1, y1, m in WALLS:
        if m == "glass":
            continue
        p, q = to_px(v, x0, y0), to_px(v, x1, y1)
        col = {"concrete": (74, 84, 112), "brick": (96, 104, 134), "metal": (150, 160, 180)}[m]
        clip_rect(d, *p, *q, fill=rgba(col, 0.62 * a))
    for x0, y0, x1, y1 in WINDOWS:
        p, q = to_px(v, x0, y0), to_px(v, x1, y1)
        clip_rect(d, *p, *q, fill=rgba((150, 215, 255), 0.45 * a))


def router(d, T, a):
    x, y = to_px(view_at(T), *ROUTER)
    if a <= 0.004 or not (130 < x < 950 and 690 < y < 1480):
        return
    rect(d, x - 26, y - 3, x + 26, y + 17, fill=rgba((235, 240, 250), a))
    for sx in (-17, 17):
        line(d, [(x + sx, y), (x + sx * 1.35, y - 30)], rgba((235, 240, 250), a), 5)
    circ(d, x - 14, y + 7, 3.4, fill=rgba((60, 210, 110), a)); circ(d, x, y + 7, 3.4, fill=rgba((60, 210, 110), a))


def scene_flat(img, d, T, texts):
    draw_flat(d, T)
    router(d, T, 1.0)
    note = "2D simulation of 2.4 GHz Wi-Fi · enormously slowed down"
    texts.append((label_sprite(note, size=25, fill=GREY), 540, 1526, 1 - heat_mix(T)))


def scene_start(img, d, T, texts):
    a = win(T, T_ROUT, T_WALL + 5.0, 0.4, 0.5)
    if a <= 0.004:
        return
    ns = max(T - T_ROUT - 0.9, 0) * RATE / F0 * 1e9
    texts.append((label_sprite(f"{ns:.0f} billionths of a second", POP, 34, WHITE), 690, 1455, a))
    b = win(T, T_ROUT + 0.4, T_ROUT + 3.0, 0.4, 0.5)
    fx, fy = to_px(FULL, 0.55, 4.85)
    texts.append((label_sprite("fridge", size=24, fill=WHITE), fx, fy, a * 0.8))
    x, y = to_px(FULL, *ROUTER)
    texts.append((label_sprite("router", POP, 32, WHITE), x + 8, y + 52, b))


def scene_echo(img, d, T, texts):
    a = win(T, T_ECHO + 1.7, T_MAP + 0.1, 0.5, 0.4)
    if a <= 0.004:
        return
    v = view_at(T)
    k = 122.4 / 1000 * v[2]
    line(d, [(160, 1440), (160 + k, 1440)], rgba(WHITE, a), 5)
    for x in (160, 160 + k):
        line(d, [(x, 1426), (x, 1454)], rgba(WHITE, a), 5)
    texts.append((label_sprite("12 cm", POP, 32, WHITE), 160 + k / 2, 1400, a))
    for (x, y), t, col in ((HOT, "add up", GOLD), (COLD, "cancel", CYAN)):
        px, py = to_px(v, x, y)
        r = 30 + 3 * math.sin(5 * T)
        circ(d, px, py, r, outline=rgba(col, a), width=6)
        texts.append((label_sprite(t, POP, 38, col), px, py - 62, a))


def _spots():
    """Strongest and weakest clear points inside the living-room close-up."""
    a = ndimage.gaussian_filter(AMP, 0.6)
    m = np.full(a.shape, np.nan)
    def box(x0, x1, y0, y1):
        s = np.s_[int(y0 / DX):int(y1 / DX), int(x0 / DX):int(x1 / DX)]
        return s
    s1, s2 = box(1.62, 1.95, 1.75, 2.3), box(2.15, 2.5, 1.75, 2.3)
    i = np.unravel_index(np.argmax(a[s1]), a[s1].shape); j = np.unravel_index(np.argmin(a[s2]), a[s2].shape)
    f = lambda s, k: ((s[1].start + k[1] + .5) * DX, (s[0].start + k[0] + .5) * DX)
    return f(s1, i), f(s2, j)


HOT, COLD = _spots()


def scene_map(img, d, T, texts):
    a = win(T, T_MAP + 1.6, T_CLOSE + 0.3, 0.5, 0.4)
    if a <= 0.004:
        return
    for i in range(60):
        u = i / 59
        rect(d, 330 + 7 * i, 1518, 338 + 7 * i, 1540, fill=rgba(tuple(int(0.8 * np.interp(u, _st, _co[:, c])) for c in range(3)), a))
    texts.append((label_sprite("weak", POP, 28, WHITE), 275, 1528, a))
    texts.append((label_sprite("strong", POP, 28, WHITE), 815, 1528, a))


def strength(x, y):
    return float(ndimage.map_coordinates(AMP, [[y / DX - 0.5], [x / DX - 0.5]], order=1)[0])


DB0 = 20 * math.log10(strength(PX0, PY0))


def phone(d, x, y, s, a):
    r = 0.036 * s
    h = 0.148 * s
    poly(d, [(x - r, y - 0.012 * s), (x + r, y - 0.012 * s), (x + r, y + h), (x - r, y + h)], (16, 20, 34), 0.72 * a)
    line(d, [(x - r, y - 0.012 * s), (x + r, y - 0.012 * s), (x + r, y + h), (x - r, y + h), (x - r, y - 0.012 * s)], rgba(WHITE, a), 5)
    circ(d, x, y, 9, fill=rgba(WHITE, a), outline=rgba((10, 12, 20), a), width=3)


def scene_close(img, d, T, texts):
    a = win(T, T_CLOSE + 1.9, T_PAY + 0.1, 0.5, 0.35)
    if a <= 0.004:
        return
    v = view_at(T); t = T - T_CLOSE - 1.9
    u = ss((t - 0.9) / 1.6) * (1 - ss((t - 3.6) / 1.2))
    x = lerp(PX0, PX1, u)
    px, py = to_px(v, x, PY0)
    phone(d, px, py, v[2], a)
    db = 20 * math.log10(strength(x, PY0)) - DB0
    lv = clamp((db + 22) / 22)
    bx, by = 800, 860
    for i in range(4):
        on = lv > (i + 0.35) / 4
        col = ((90, 225, 130) if lv > 0.55 else GOLD if lv > 0.3 else RED) if on else (70, 78, 100)
        rect(d, bx + i * 32, by - 24 - i * 24, bx + 22 + i * 32, by, fill=rgba(col, a))
    x0, _ = to_px(v, PX0, PY0); x1, _ = to_px(v, PX1, PY0)
    yb = py - 92
    c = a * ss((t - 0.5) / 0.4)
    line(d, [(x0, yb), (x1, yb)], rgba(WHITE, c), 5)
    for xx in (x0, x1):
        line(d, [(xx, yb - 16), (xx, yb + 16)], rgba(WHITE, c), 5)
    texts.append((label_sprite(f"{100 * (PX1 - PX0):.0f} cm", POP, 44, WHITE), (x0 + x1) / 2, yb - 48, c))


def scene_pay(img, d, T, texts):
    a = win(T, T_PAY + 1.5, T_Q + 0.1, 0.5, 0.4)
    if a <= 0.004:
        return
    t = T - T_PAY
    x, y = to_px(FULL, PX0, PY0)
    r = 26 + 40 * ((0.8 * t) % 1.0)
    circ(d, x, y, r, outline=rgba(WHITE, a * (1 - (r - 26) / 40)), width=5)
    poly(d, [(x - 13, y - 24), (x + 13, y - 24), (x + 13, y + 24), (x - 13, y + 24)], (14, 18, 32), 0.9 * a)
    line(d, [(x - 13, y - 24), (x + 13, y - 24), (x + 13, y + 24), (x - 13, y + 24), (x - 13, y - 24)], rgba(WHITE, a), 4)


SCENES = (scene_flat, scene_start, scene_echo, scene_map, scene_close, scene_pay)


# ---------- frame ----------
def frame(T):
    global CUR
    img = field_image(T)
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

