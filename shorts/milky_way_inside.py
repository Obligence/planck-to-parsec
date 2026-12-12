#!/usr/bin/env python3
"""That faint cloud in the night sky is our galaxy, seen from inside (the Milky Way band).
The Milky Way is about 100,000 light-years across with 100 to 400 billion stars (NASA, "How big is our galaxy?";
LCO Spacebook: at least 100 billion stars, a disk about 1,000 light-years thick, the Sun about 26,000 +/- 3,000
light-years from the centre; NASA Imagine the Universe: Sun about 8 kpc from the centre). Seen from inside, edge-on,
the disk shows as a band across the sky (Universe Today, "What part of the Milky Way can we see?"). On summer
nights (northern hemisphere; June to August, when the core is also best seen from the southern hemisphere) we look
inward to the bright centre in Sagittarius, partly hidden by dark dust clouds; on winter nights (December to February)
we look outward to the thinner, fainter outer galaxy toward Perseus and Auriga (BBC Sky at Night Magazine, "Why the
summer Milky Way is brighter than the winter Milky Way"; Space.com).
The galaxy is a 3D point model (bar and bulge, four spiral arms, old disk stars, star-forming knots, dust lanes) seen
through one moving camera, so the band in the ground views is the same model seen from the Sun's position.
All galaxy views are illustrations and are labelled so; the Earth-orbit inset is not to scale.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter
import aggdraw

W, H, DUR = 1080, 1920, 44.0            # layout units; output is W*S x H*S
S = int(os.environ.get("PS_SCALE", "2"))   # 2 = 4K, 1 = 1080p
FPS = int(os.environ.get("PS_FPS", "60"))
POP = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
POPS = "/usr/share/fonts/truetype/google-fonts/Poppins-SemiBold.ttf"
INT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
for p in (POPS, INT):
    if not os.path.exists(p):
        POPS = INT = POP

WHITE, CYAN, GOLD = (255, 255, 255), (110, 225, 255), (255, 196, 92)
GREY = (170, 180, 205)

CAPTIONS = [  # start, end, kicker, text (*...* = highlighted, | = line break)
    (0.0, 4.0, None, "This faint cloud is | *our own galaxy*"),
    (4.0, 10.0, "FROM OUTSIDE", "A spiral of | *100 billion stars* or more"),
    (10.0, 16.0, "SEEN EDGE-ON", "A thin disk, | and *we live inside it*"),
    (16.0, 24.0, "LOOK ALONG THE DISK", "Distant stars blur | into *one faint band*"),
    (24.0, 30.5, "JUNE TO AUGUST NIGHTS", "We face the | *bright center*"),
    (30.5, 36.0, "DECEMBER TO FEBRUARY NIGHTS", "We face | *the outer edge*"),
    (36.0, 40.5, "SO WHAT IS IT?", "Our galaxy, | *seen from inside*"),
    (40.5, 44.0, "@question", "*Have you ever seen the Milky Way with your own eyes?*"),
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
    return (int(c[0]), int(c[1]), int(c[2]), int(255 * clamp(a)))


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

    def polygon(self, pts, fill=None):
        args = self._args(fill, None, 1)
        if args:
            self.d.polygon([float(v) for p in pts for v in p], *args)

    def line(self, pts, fill=None, width=1):
        if self._a(fill) > 0:
            self.d.line([float(v) for p in pts for v in p], aggdraw.Pen(tuple(fill[:3]), float(width), self._a(fill)))

    def flush(self):
        self.d.flush()

    def paste(self, sp, xy, mask):
        self.d.flush(); self.img.paste(sp, xy, mask); self._open()


def circ(d, x, y, r, fill=None, outline=None, width=1.0):
    d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=fill, outline=outline, width=max(1.0, width * S))


def line(d, pts, fill, width):
    d.line([(x * S, y * S) for x, y in pts], fill=fill, width=max(1.0, width * S))


# ---------- text sprites ----------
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


# ---------- the galaxy: a 3D point model (units: thousands of light-years, kly) ----------
_rng = np.random.default_rng(25)
SUN = np.array([-26.0, 0.0, 0.0])
PITCH_B = 1 / math.tan(math.radians(13.0))       # logarithmic spiral arms, pitch about 13 degrees
R_ARM0 = 9.0
# rotate the arm pattern so the Sun sits between two arms (as in the Orion spur)
ARM_BASE = math.pi - PITCH_B * math.log(26.0 / R_ARM0) - math.pi / 4


def arm_theta(R, k):
    return ARM_BASE + k * math.pi / 2 + PITCH_B * np.log(R / R_ARM0)


def arm_points(n, zs, wid, shift=0.0, rmax=50.0):
    R = R_ARM0 * 0.9 + _rng.gamma(1.6, 8.0, n)
    R = R[R < rmax]
    n = len(R); k = _rng.integers(0, 4, n)
    th = arm_theta(R, k) + shift + _rng.normal(0, 1, n) * (wid * (0.6 + 0.02 * R)) / R
    x, y = R * np.cos(th), R * np.sin(th)
    x, y = x + _rng.normal(0, 0.35, n), y + _rng.normal(0, 0.35, n)
    z = _rng.laplace(0, zs, n)
    return np.stack([x, y, z], 1)


def bulge_points(n):
    nb = n // 2
    a = math.radians(27.0)                        # the bar, about 27 degrees from the Sun-centre line
    u, v, z = _rng.normal(0, 5.0, nb), _rng.normal(0, 1.8, nb), _rng.normal(0, 1.2, nb)
    bar = np.stack([u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a), z], 1)
    sph = _rng.normal(0, 1, (n - nb, 3)) * np.array([2.3, 2.3, 1.7])
    return np.concatenate([bar, sph])


def disk_points(n):
    R = _rng.gamma(2.0, 5.2, n)
    R = R[R < 52]
    th = _rng.uniform(0, 2 * math.pi, len(R))
    z = _rng.laplace(0, 0.50, len(R)) * (1 + R / 60)
    return np.stack([R * np.cos(th), R * np.sin(th), z], 1)


def knots(nc, per):
    c = arm_points(nc, 0.15, 0.9)
    return (c[:, None, :] + _rng.normal(0, 1, (len(c), per, 3)) * np.array([0.25, 0.25, 0.06])).reshape(-1, 3)


# (points, light per point, colour)
GROUPS = []
for pts, L, col in ((disk_points(170000), 1.0, (255, 222, 180)),
                    (arm_points(150000, 0.28, 1.3), 1.25, (150, 190, 255)),
                    (bulge_points(110000), 1.0, (255, 205, 145)),
                    (knots(700, 14), 2.2, (255, 120, 175))):
    GROUPS.append((pts.astype(np.float32), float(L), np.array(col, np.float32) / 255.0))
DUST = np.concatenate([arm_points(120000, 0.17, 0.9, shift=-0.10),
                       (lambda R, th: np.stack([R * np.cos(th), R * np.sin(th), _rng.laplace(0, 0.12, len(R))], 1))(
                           _rng.uniform(4.0, 11.0, 30000), _rng.uniform(0, 2 * math.pi, 30000))]).astype(np.float32)
# individually visible stars (sharp points on top of the glow; they stream past as the camera flies through)
_ri = _rng.choice(len(GROUPS[0][0]), 16000, replace=False)
_ra = _rng.choice(len(GROUPS[1][0]), 16000, replace=False)
RES = np.concatenate([GROUPS[0][0][_ri], GROUPS[1][0][_ra]])
RES_COL = np.concatenate([np.tile(GROUPS[0][2], (16000, 1)), np.tile(np.array([0.85, 0.92, 1.0], np.float32), (16000, 1))])
RES_L = _rng.pareto(2.2, len(RES)).astype(np.float32) * 0.6 + 0.2

# stars of our own neighbourhood, all over the sky (seen only from near the Sun)
_dirs = _rng.normal(0, 1, (1700, 3)); _dirs /= np.linalg.norm(_dirs, axis=1, keepdims=True)
SKY_DIR = _dirs.astype(np.float32)
SKY_B = np.clip(_rng.pareto(1.6, 1700) * 0.18 + 0.12, 0, 1.4)
SKY_PH = _rng.uniform(0, 6.3, 1700)
SKY_COL = [((255, 235, 210) if u < 0.5 else (205, 225, 255)) for u in _rng.uniform(0, 1, 1700)]
BGSTARS = [(_rng.uniform(0, 1080), _rng.uniform(0, 1920), _rng.uniform(0.6, 1.4), _rng.uniform(0.10, 0.28), _rng.uniform(0, 6.3))
           for _ in range(120)]


# ---------- the sky seen from the Sun: a ray-traced panorama of the same galaxy model ----------
# Each direction integrates the starlight of the model along the line of sight, dimmed by the dust in front of it,
# so the band, the bright centre and the dark dust rift all come from the same 3D galaxy the camera flies through.
from scipy.special import gamma as _Gf
K_DUST = 4.5e-4                 # dust opacity: optical depth about 5 toward the centre (first 20,000 ly), about 0.4 outward


def _arm_pdf(R, th, z, zs, wid, shift):
    Rm = R - R_ARM0 * 0.9
    pR = np.where((Rm > 0) & (R < 50), np.abs(Rm) ** 0.6 * np.exp(-Rm / 8.0) / (_Gf(1.6) * 8.0 ** 1.6), 0.0)
    sig = np.sqrt((wid * (0.6 + 0.02 * R) / R) ** 2 + (0.35 / R) ** 2)
    base = ARM_BASE + shift + PITCH_B * np.log(np.maximum(R, 0.1) / R_ARM0)
    acc = 0
    for k in range(4):
        dt = np.mod(th - base - k * math.pi / 2 + math.pi, 2 * math.pi) - math.pi
        acc = acc + np.exp(-0.5 * (dt / sig) ** 2)
    return pR * acc / (4 * sig * math.sqrt(2 * math.pi)) / np.maximum(R, 0.1) * np.exp(-np.abs(z) / zs) / (2 * zs)


def _noise(shape, seed, sx=1.0, slope=1.7):
    """Fractal noise on the panorama grid (stretched along longitude for filaments), scaled to 0..1."""
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.normal(0, 1, shape))
    ky, kx = np.meshgrid(np.fft.fftfreq(shape[0]), np.fft.fftfreq(shape[1]) * sx, indexing="ij")
    k = np.hypot(kx, ky); k[0, 0] = 1
    n = np.real(np.fft.ifft2(f * k ** -slope * (k > 2.0 / shape[1])))
    lo, hi = np.percentile(n, (2, 98))
    return np.clip((n - lo) / (hi - lo), 0, 1).astype(np.float32)


def _make_pano(PW=1600, PH=800, NS=150):
    ls = (np.arange(PW) + 0.5) / PW * 2 * math.pi - math.pi
    bs = math.pi / 2 - (np.arange(PH) + 0.5) / PH * math.pi
    out = np.zeros((2, PH, PW, 3), np.float32)
    cd, ca, cb = np.array(GROUPS[0][2]), np.array(GROUPS[1][2]), np.array(GROUPS[2][2])
    a = math.radians(27.0); c27, s27 = math.cos(a), math.sin(a)
    cl, sl = np.cos(ls)[:, None], np.sin(ls)[:, None]
    for j, b in enumerate(bs):
        smax = min(120.0, 8.0 / max(abs(math.sin(b)), 1e-3))
        s = np.geomspace(0.01, smax, NS); ds = np.gradient(s)
        x = -26 + s * math.cos(b) * cl; y = s * math.cos(b) * sl; z = np.broadcast_to(s * math.sin(b), x.shape)
        R = np.hypot(x, y); th = np.arctan2(y, x)
        h = 0.50 * (1 + R / 60)
        jd = 170000 * 1.0 * np.exp(-R / 5.2) / (5.2 ** 2 * 2 * math.pi) * np.exp(-np.abs(z) / h) / (2 * h)
        ja = 150000 * 1.25 * 1.12 * _arm_pdf(R, th, z, 0.28, 1.3, 0.0)
        u = x * c27 + y * s27; v = -x * s27 + y * c27
        jb = 110000 * GROUPS[2][1] * 0.5 * (np.exp(-0.5 * ((u / 5.0) ** 2 + (v / 1.8) ** 2 + (z / 1.2) ** 2)) / ((2 * math.pi) ** 1.5 * 5 * 1.8 * 1.2)
                                           + np.exp(-0.5 * ((x / 2.3) ** 2 + (y / 2.3) ** 2 + (z / 1.7) ** 2)) / ((2 * math.pi) ** 1.5 * 2.3 * 2.3 * 1.7))
        rd = (120000 * _arm_pdf(R, th, z, 0.17, 0.9, -0.10)
              + 30000 * np.where((R > 4) & (R < 11), 1 / (7 * 2 * math.pi * np.maximum(R, 0.1)), 0) * np.exp(-np.abs(z) / 0.12) / 0.24)
        tau = np.cumsum(rd * ds, 1) - 0.5 * rd * ds
        for m, kap in enumerate((K_DUST, 3.2 * K_DUST)):
            att = np.exp(-kap * tau) * ds
            out[m, j] = (jd * att).sum(1)[:, None] * cd + (ja * att).sum(1)[:, None] * ca + (jb * att).sum(1)[:, None] * cb
    n1 = _noise((PH, PW), 7, sx=0.45)                  # where the dust is thicker (filaments)
    n2 = _noise((PH, PW), 8, sx=0.7, slope=1.4)        # clumpy star clouds
    m = np.clip(n1 * 1.6 - 0.45, 0, 1)[..., None]
    pano = (out[0] * (1 - m) + out[1] * m) * (0.72 + 0.56 * n2[..., None])
    return pano.astype(np.float32)


_PANO_FILE = os.path.expanduser("~/.cache/planck_to_parsec/milky_way_pano_v4.npy")
if os.path.exists(_PANO_FILE):
    PANO = np.load(_PANO_FILE)
else:
    PANO = _make_pano()
    os.makedirs(os.path.dirname(_PANO_FILE), exist_ok=True)
    np.save(_PANO_FILE + ".tmp.npy", PANO); os.replace(_PANO_FILE + ".tmp.npy", _PANO_FILE)
PH_, PW_ = PANO.shape[:2]
PANO_E = 1.0 / float(np.percentile(PANO.sum(2), 99.3))     # one fixed exposure, so December really looks fainter
PANO = np.concatenate([PANO, PANO[:, :1]], 1)              # wrap column for interpolation

# faint stars that crowd along the band (drawn from the panorama's brightness)
_pl = PANO[:, :-1].sum(2) ** 0.85
_pl = _pl * np.cos(math.pi / 2 - (np.arange(PH_)[:, None] + 0.5) / PH_ * math.pi)   # area weight of each row
_pick = _rng.choice(_pl.size, 26000, p=(_pl / _pl.sum()).ravel())
_pj, _pi = np.unravel_index(_pick, _pl.shape)
_bl = (_pi + _rng.uniform(0, 1, len(_pi))) / PW_ * 2 * math.pi - math.pi
_bb = math.pi / 2 - (_pj + _rng.uniform(0, 1, len(_pj))) / PH_ * math.pi
BAND_DIR = np.stack([np.cos(_bb) * np.cos(_bl), np.cos(_bb) * np.sin(_bl), np.sin(_bb)], 1).astype(np.float32)
BAND_B = (_rng.pareto(2.4, len(_pick)) * 0.5 + 0.25).astype(np.float32)
_bc = PANO[_pj, _pi]; BAND_COL = (0.55 * _bc / (_bc.max(1, keepdims=True) + 1e-9) + 0.45).astype(np.float32)


# ---------- the camera: one continuous flight, keyframed in picture time ----------
EDGE_TG = np.array([-10.0, 0.0, 0.0])   # edge-on view centred between the galaxy's centre and the Sun
LOGR_G = math.log(0.12)          # "standing on Earth": camera at the Sun's position (120 ly is nothing at this scale)
#      T      target   az     el    log r            roll   vertical fov
KF = [(0.0,   SUN,    40.0,   7.0, LOGR_G,          -30.0, 100.0),
      (3.0,   SUN,    32.0,   8.0, LOGR_G,          -30.0, 100.0),
      (5.6,   None,    0.0, -60.0, math.log(150.0),    0.0,  78.0),
      (9.6,   None,  -16.0, -54.0, math.log(142.0),    0.0,  78.0),
      (12.8,  EDGE_TG, 88.0,  -6.0, math.log(80.0),    0.0,  62.0),
      (15.6,  EDGE_TG, 93.0,  -4.5, math.log(74.0),    0.0,  62.0),
      (21.2,  SUN,    95.0,   6.0, LOGR_G,          -30.0, 100.0),
      (24.2,  SUN,    82.0,   8.0, LOGR_G,          -30.0, 100.0),
      (26.4,  SUN,     2.0,   8.0, LOGR_G,          -30.0, 100.0),
      (29.8,  SUN,    -4.0,   8.0, LOGR_G,          -30.0, 100.0),
      (32.2,  SUN,  -176.0,   8.0, LOGR_G,          -30.0, 100.0),
      (35.6,  SUN,  -182.0,   8.0, LOGR_G,          -30.0, 100.0),
      (39.2,  None, -150.0, -30.0, math.log(104.0),   0.0,  72.0),
      (44.5,  None, -128.0, -33.0, math.log(100.0),   0.0,  72.0)]
_kt = np.array([k[0] for k in KF])
_kv = np.array([[*(k[1] if k[1] is not None else np.zeros(3)), k[2], k[3], k[4], k[5], k[6]] for k in KF])
_CAM = PchipInterpolator(_kt, _kv, axis=0, extrapolate=True)


def camera(T):
    v = _CAM(clamp(T, 0.0, 44.5))
    tg, az, el, lr, roll, fov = v[:3], math.radians(v[3]), math.radians(v[4]), v[5], math.radians(v[6]), math.radians(v[7])
    F = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    pos = tg - math.exp(lr) * F
    Z = np.array([0.0, 0.0, 1.0])
    U0 = Z - (Z @ F) * F; U0 /= np.linalg.norm(U0)
    R0 = np.cross(F, U0)
    U = math.cos(roll) * U0 + math.sin(roll) * R0
    Rt = np.cross(F, U)
    fpx = 960.0 / math.tan(fov / 2)
    return pos, F, Rt, U, fpx, lr


def project(P, cam):
    """Points (N,3) -> layout x, y, distance and a visibility mask."""
    pos, F, Rt, U, fpx, _ = cam
    M = np.stack([Rt, U, F], 1).astype(np.float32)
    v = (P - pos.astype(np.float32)) @ M
    z = v[:, 2]
    ok = z > 0.03
    zs = np.where(ok, z, 1.0)
    px = 540.0 + fpx * v[:, 0] / zs
    py = 960.0 - fpx * v[:, 1] / zs
    d = np.sqrt((v * v).sum(1))
    return px, py, d, ok


def project_one(p, cam):
    px, py, d, ok = project(np.asarray(p, np.float32)[None, :], cam)
    return (float(px[0]), float(py[0])) if ok[0] else None


GW, GH = 720, 1280                # glow layer resolution (layout scale 2/3)
RW, RH = 1080, 1920               # sharp star layer resolution


def splat(px, py, w, gw, gh):
    """Bilinear splat of weights at layout points onto a gw x gh grid."""
    sc = gw / 1080.0
    gx, gy = px * sc - 0.5, py * sc - 0.5
    i0, j0 = np.floor(gx).astype(np.int64), np.floor(gy).astype(np.int64)
    ok = (i0 >= 0) & (i0 < gw - 1) & (j0 >= 0) & (j0 < gh - 1) & (w > 0)
    i0, j0, fx, fy, w = i0[ok], j0[ok], (gx - i0)[ok], (gy - j0)[ok], w[ok]
    idx = j0 * gw + i0
    I = np.concatenate([idx, idx + 1, idx + gw, idx + gw + 1])
    Wt = np.concatenate([w * (1 - fx) * (1 - fy), w * fx * (1 - fy), w * (1 - fx) * fy, w * fx * fy])
    return np.bincount(I, Wt, minlength=gw * gh).reshape(gh, gw)


def near_fade(d, inside):
    """From inside the disk, the glow of the nearest stars is left to the sharp star layer."""
    return (np.clip((d - 0.5) / 1.6, 0, 1) ** 2) * inside + (1 - inside)


_ys = np.linspace(0, 1920, RH)[:, None, None]
TOPDIM = (0.42 + 0.58 * np.clip((_ys - 180) / 600, 0, 1)).astype(np.float32)   # darker sky behind the captions


def tone(x, k=1.5, g=0.8):
    return 1 - np.exp(-k * np.maximum(x, 0) ** g)


_PX, _PY = np.meshgrid((np.arange(540) + 0.5) * 2, (np.arange(960) + 0.5) * 2)
_PX, _PY = (_PX - 540).astype(np.float32), (960 - _PY).astype(np.float32)
from scipy.ndimage import map_coordinates


def pano_view(cam):
    """The ray-traced sky from the Sun's position, seen through the camera (rotation only)."""
    _, F, Rt, U, fpx, _ = cam
    a, c = _PX / fpx, _PY / fpx
    dx, dy, dz = (F[i] + a * Rt[i] + c * U[i] for i in range(3))
    n = np.sqrt(dx * dx + dy * dy + dz * dz)
    l = np.arctan2(dy, dx); b = np.arcsin(np.clip(dz / n, -1, 1))
    u = np.mod((l + math.pi) / (2 * math.pi) * PW_ - 0.5, PW_); v = np.clip((math.pi / 2 - b) / math.pi * PH_ - 0.5, 0, PH_ - 1)
    img = np.stack([map_coordinates(PANO[..., k], [v, u], order=1, mode="nearest") for k in range(3)], -1)
    g = 1 - np.exp(-1.45 * np.maximum(img * PANO_E, 0) ** 0.6)
    gi = Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8), "RGB").resize((RW, RH), Image.BICUBIC)
    out = np.asarray(gi, np.float32) / 255.0
    # the crowd of faint stars along the band
    z = BAND_DIR @ F.astype(np.float32); ok = z > 0.15
    zs = np.where(ok, z, 1.0)
    px = 540 + fpx * (BAND_DIR @ Rt.astype(np.float32)) / zs; py = 960 - fpx * (BAND_DIR @ U.astype(np.float32)) / zs
    Rb = np.zeros((RH, RW, 3), np.float32)
    for k in range(3):
        Rb[..., k] = splat(px, py, np.where(ok, BAND_B * BAND_COL[:, k], 0.0), RW, RH)
    st = 1 - np.exp(-Rb * 0.9)
    return 1 - (1 - out) * (1 - st)


def points_view(cam):
    """The point model rendered in perspective: glow + dust + sharp stars, tone mapped."""
    lr = cam[5]
    inside = ss((1.6 - lr) / 1.8)                  # 1 when the camera is deep in the disk
    G = np.zeros((GH, GW, 3), np.float32)
    for P, L, col in GROUPS:
        px, py, d, ok = project(P, cam)
        w = np.where(ok, L * near_fade(d, inside) / np.maximum(d, 1.0) ** 2, 0.0)
        G += splat(px, py, w, GW, GH)[..., None] * col
    G = gaussian_filter(G, (1.0 + 1.5 * inside, 1.0 + 1.5 * inside, 0)) + 0.3 * gaussian_filter(G, (10, 10, 0))
    px, py, d, ok = project(DUST, cam)
    w = np.where(ok, near_fade(d, inside) / np.maximum(d, 1.0) ** 2, 0.0)
    D = gaussian_filter(splat(px, py, w, GW, GH), 1.6 + 1.5 * inside)
    lum = G.sum(2)
    E = 1.0 / (float(np.percentile(lum[::3, ::3], 99.95)) + 1e-12)
    dref = float(np.percentile(D[::3, ::3], 99.0)) + 1e-12
    A = np.exp(-1.9 * D / dref)
    Gt = tone(G * A[..., None] * E, 2.3, 0.62)
    Gi = Image.fromarray((np.clip(Gt, 0, 1) * 255).astype(np.uint8), "RGB").resize((RW, RH), Image.BILINEAR)
    out = np.asarray(Gi, np.float32) / 255.0
    px, py, d, ok = project(RES, cam)
    fl = np.where(ok, RES_L / np.maximum(d, 0.12) ** 2, 0.0)
    gi = np.clip((px * GW / 1080).astype(np.int64), 0, GW - 1); gj = np.clip((py * GH / 1920).astype(np.int64), 0, GH - 1)
    fl = fl * A[gj, gi]
    Rb = np.zeros((RH, RW, 3), np.float32)
    for c in range(3):
        Rb[..., c] = splat(px, py, fl * RES_COL[:, c], RW, RH)
    Rt = 1 - np.exp(-Rb * E * lerp(5.0, 2.5, inside))
    return 1 - (1 - out) * (1 - np.clip(Rt, 0, 1))


def sky_image(T, cam):
    """Float RGB (RH, RW, 3) in 0..1: the point model far away, the ray-traced sky near the Sun, blended in between."""
    lr = cam[5]
    wp = ss((0.5 - lr) / 1.7)
    if wp >= 0.999:
        out = pano_view(cam)
    elif wp <= 0.001:
        out = points_view(cam)
    else:
        out = points_view(cam) * (1 - wp) + pano_view(cam) * wp
    return out * TOPDIM


# ---------- landscape (the ground we stand on) ----------
def ridge(x):
    return (1488 - 70 * np.sin(x / 210 + 0.6) - 42 * np.sin(x / 83 + 2.0) - 18 * np.sin(x / 31 + 0.3)
            - 120 * np.exp(-((x - 820) / 150) ** 2))


_lx = np.linspace(-20, 1100, 160)
RIDGE = list(zip(_lx, ridge(_lx)))
AIRGLOW = None
TREES = [(x, ridge(x), h) for x, h in zip(_rng.uniform(20, 560, 26), _rng.uniform(26, 70, 26))]


def landscape(d, ga, T):
    if ga <= 0.004:
        return
    dy = (1 - ga) * 520
    global AIRGLOW
    if AIRGLOW is None:                                  # faint airglow above the horizon
        al = (np.linspace(0, 1, 380 * S) ** 2.2 * 0.26 * 255)[:, None]
        arr = np.zeros((380 * S, W * S, 4), np.uint8); arr[..., 0], arr[..., 1], arr[..., 2] = 70, 105, 128
        arr[..., 3] = np.repeat(al, W * S, 1).astype(np.uint8); AIRGLOW = Image.fromarray(arr, "RGBA")
    m = AIRGLOW.getchannel("A").point(lambda q: int(q * ga))
    d.paste(AIRGLOW, (0, int((1520 - 380 + dy) * S)), m)
    pts = [(x, y + dy) for x, y in RIDGE] + [(1100, 1960), (-20, 1960)]
    d.polygon([(x * S, y * S) for x, y in pts], fill=rgba((4, 6, 13), ga))
    for x, y, h in TREES:
        y = y + dy + 6
        d.polygon([(x * S, (y - h) * S), ((x - h * 0.26) * S, y * S), ((x + h * 0.26) * S, y * S)], fill=rgba((4, 6, 13), ga))
    # far ridge, slightly lighter, for depth
    pts = [(x, y + dy + 70 + 25 * math.sin(x / 140)) for x, y in RIDGE] + [(1100, 1960), (-20, 1960)]
    d.polygon([(x * S, y * S) for x, y in pts], fill=rgba((2, 3, 8), ga))


def sky_stars(d, cam, a, T):
    if a <= 0.004:
        return
    _, F, Rt, U, fpx, _ = cam
    z = SKY_DIR @ F; x = SKY_DIR @ Rt; y = SKY_DIR @ U
    for i in np.nonzero(z > 0.2)[0]:
        sx, sy = 540 + fpx * x[i] / z[i], 960 - fpx * y[i] / z[i]
        if -10 < sx < 1090 and -10 < sy < 1930:
            b = SKY_B[i] * (0.8 + 0.2 * math.sin(2.3 * T + SKY_PH[i]))
            r = 0.7 + 1.5 * min(b, 1.0)
            if b > 0.55:
                circ(d, sx, sy, r * 3.2, fill=rgba(SKY_COL[i], 0.10 * a * b))
            circ(d, sx, sy, r, fill=rgba(SKY_COL[i], min(1.0, 0.55 + 0.45 * b) * a * min(1.0, b * 1.6)))


def meteor(d, T):
    t = (T - 0.25) / 0.7
    if not 0 <= t <= 1:
        return
    x0, y0, x1, y1 = 880, 760, 520, 1010
    hx, hy = lerp(x0, x1, ss(t)), lerp(y0, y1, ss(t))
    for q in range(12):
        f = q / 12
        line(d, [(hx - (x1 - x0) * 0.03 * q, hy - (y1 - y0) * 0.03 * q), (hx - (x1 - x0) * 0.03 * (q + 1), hy - (y1 - y0) * 0.03 * (q + 1))],
             rgba(WHITE, 0.75 * (1 - f) * math.sin(math.pi * t)), 2.5 * (1 - f) + 0.6)


# ---------- markers and the Earth-orbit inset ----------
def marker(d, texts, cam, p, a, text, dy=-62, col=GOLD, ring=True, T=0.0):
    if a <= 0.004:
        return
    q = project_one(p, cam)
    if q is None:
        return
    x, y = q
    if not (40 < x < 1040 and 660 < y < 1480):
        return
    if ring:
        pr = 1 + 0.25 * math.sin(5 * T)
        circ(d, x, y, 15 * pr, outline=rgba(col, 0.9 * a), width=3)
        circ(d, x, y, 32 * pr, outline=rgba(col, 0.25 * a), width=2)
        circ(d, x, y, 4, fill=rgba(col, a))
    lx = clamp(x, 200, 860)
    texts.append((label_sprite(text, POP, 32, col), lx, y + dy, a))


def inset(d, texts, T):
    """Earth's orbit around the Sun, and which way the night side faces (not to scale)."""
    a = win(T, 24.9, 35.6, 0.5, 0.5)
    if a <= 0.004 or os.environ.get("PS_COVER"):
        return
    cx, cy, R, ro = 772, 860, 160, 82
    circ(d, cx, cy, R, fill=rgba((5, 8, 22), 0.80 * a), outline=rgba(CYAN, 0.55 * a), width=2.5)
    texts.append((label_sprite("to galactic center", INT, 23, GOLD), cx - 8, cy - 118, a))
    line(d, [(cx + 92, cy - 118), (cx + 118, cy - 118)], rgba(GOLD, a), 4)
    d.polygon([((cx + 134) * S, (cy - 118) * S), ((cx + 114) * S, (cy - 128) * S), ((cx + 114) * S, (cy - 108) * S)], fill=rgba(GOLD, a))
    circ(d, cx, cy, ro, outline=rgba(WHITE, 0.30 * a), width=2)
    circ(d, cx, cy, 30, fill=rgba(GOLD, 0.15 * a)); circ(d, cx, cy, 15, fill=rgba((255, 220, 120), a))
    ang = math.pi * ss((T - 29.9) / 2.3)                     # June: Earth between Sun and centre; December: far side
    ex, ey = cx + ro * math.cos(ang), cy + ro * math.sin(ang)
    circ(d, ex, ey, 18, fill=rgba((80, 150, 230), a))
    th0 = ang                                                 # the night half faces away from the Sun
    pts = [(ex + 18 * math.cos(th0 + u), ey + 18 * math.sin(th0 + u)) for u in np.linspace(-math.pi / 2, math.pi / 2, 24)]
    d.polygon([(x * S, y * S) for x, y in pts], fill=rgba((6, 10, 30), 0.94 * a))
    circ(d, ex, ey, 18, outline=rgba(WHITE, 0.7 * a), width=1.5)
    texts.append((label_sprite("Sun", INT, 23, GOLD), cx, cy - 34, a))
    texts.append((label_sprite("Earth", INT, 23, WHITE), ex, ey - 36, a))
    texts.append((label_sprite("night side", INT, 23, CYAN), ex, ey + 38, a))
    texts.append((label_sprite("not to scale", INT, 21, GREY), cx, cy + R + 22, a))


def overlays(d, texts, T, cam):
    a = win(T, 4.9, 10.6, 0.5, 0.5)                      # face-on: size and "you are here"
    if a > 0.004:
        rh = cam[2].copy(); rh[2] = 0; rh /= np.linalg.norm(rh)          # galaxy diameter along the screen's horizontal
        p1, p2 = project_one(-50 * rh, cam), project_one(50 * rh, cam)
        if p1 and p2:
            a2 = a * ss((T - 6.0) / 0.6)
            x1, x2, yb = p1[0], p2[0], 1440
            line(d, [(x1, yb), (x2, yb)], rgba(CYAN, 0.85 * a2), 3)
            for x in (x1, x2):
                line(d, [(x, yb - 16), (x, yb + 16)], rgba(CYAN, 0.85 * a2), 3)
                line(d, [(x, yb - 16), (x, p1[1] if x == x1 else p2[1])], rgba(CYAN, 0.18 * a2), 2)
            texts.append((label_sprite("100,000 light-years", POP, 34, CYAN), 520, yb - 36, a2))
        marker(d, texts, cam, SUN, a * ss((T - 6.6) / 0.5), "you are here", dy=-58, T=T)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, win(T, 4.6, 21.0, 0.5, 0.5)))
    a = win(T, 11.6, 16.2, 0.5, 0.5)                     # edge-on: thickness and the Sun
    if a > 0.004:
        marker(d, texts, cam, SUN, a, "Sun", dy=-60, T=T)
        texts.append((label_sprite("about 26,000 light-years from the center", POP, 30, GOLD), 520, 1300, a * ss((T - 12.6) / 0.5)))
        texts.append((label_sprite("the disk is only about 1,000 light-years thick", POP, 30, WHITE), 520, 1360, a * ss((T - 13.4) / 0.5)))
    a = win(T, 20.8, 24.6, 0.5, 0.5)
    texts.append((label_sprite("illustration · the galaxy's disk, seen from inside", size=26, fill=GREY), 350, 700, win(T, 20.6, 36.0, 0.5, 0.5)))
    a = win(T, 25.9, 30.1, 0.5, 0.4)                     # June: the centre and the dust
    if a > 0.004:
        marker(d, texts, cam, [0, 0, 0], a, "galactic center · Sagittarius", dy=95, ring=False)
        c = project_one([0, 0, 0], cam)
        if c:
            line(d, [(c[0], c[1] + 22), (c[0], c[1] + 70)], rgba(GOLD, 0.8 * a), 2.5)
        p = SUN + 22 * np.array([math.cos(math.radians(22)), math.sin(math.radians(22)), 0])
        marker(d, texts, cam, p, a * ss((T - 26.9) / 0.5), "dark dust", dy=-70, col=WHITE, ring=False)
        q = project_one(p, cam)
        if q:
            line(d, [(q[0], q[1] - 46), (q[0], q[1] - 12)], rgba(WHITE, 0.8 * a * ss((T - 26.9) / 0.5)), 2.5)
    a = win(T, 32.3, 35.8, 0.5, 0.4)                     # December: the outer galaxy
    if a > 0.004:
        p = SUN + 30 * np.array([-1.0, 0, 0])
        marker(d, texts, cam, p, a, "outer galaxy · toward Auriga", dy=95, col=CYAN, ring=False)
        q = project_one(p, cam)
        if q:
            line(d, [(q[0], q[1] + 22), (q[0], q[1] + 70)], rgba(CYAN, 0.8 * a), 2.5)
    a = win(T, 38.2, DUR + 5, 0.6, 0.1)                  # payoff: where we are
    if a > 0.004:
        marker(d, texts, cam, SUN, a, "we are here, inside the disk", dy=60, T=T)
        texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


# ---------- frame ----------
def frame(T):
    cam = camera(T)
    sky = sky_image(T, cam)
    img = Image.fromarray((np.clip(sky, 0, 1) * 255).astype(np.uint8), "RGB")
    if S != 1:
        img = img.resize((W * S, H * S), Image.BILINEAR)
    d = Canvas(img)
    lr = cam[5]
    loc = ss((1.0 - lr) / 2.2)
    for x, y, r, b, ph in BGSTARS:
        circ(d, x, y, r, fill=rgba(WHITE, (1 - loc) * b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))
    sky_stars(d, cam, loc, T)
    meteor(d, T)
    ga = ss((-0.9 - lr) / 0.9)
    landscape(d, ga, T)
    texts = []
    overlays(d, texts, T, cam)
    inset(d, texts, T)
    d.flush()
    glow = img.reduce(4 * S).filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.35))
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


if __name__ == "__main__":
    main()
