#!/usr/bin/env python3
"""Is the universe shaped like a donut? (cosmic topology)
Space measures flat (Planck 2018: curvature consistent with zero, Omega_K = 0.001 +/- 0.002), but a flat space need not
be endless: like a game screen whose edges wrap around, it could close on itself into a 3-torus, the 3D version of a
donut (Quanta Magazine, 27 January 2025). In such a universe light could reach us by more than one route, so we would
see repeated copies of the same galaxies, and the Big Bang's afterglow would show pairs of matching circles (the
"circles in the sky" test). Planck searched and found none: for the cubic 3-torus the box must be at least 0.97 times
as wide as the distance across to the last-scattering surface (Planck 2015 results XVIII, R_i > 0.97 chi_rec), i.e.
nearly as big as everything we can see, or bigger. Some twisted versions could still be smaller (COMPACT
collaboration, Phys. Rev. Lett. 132, 171501, 2024), so the payoff says "the simplest donut".
All pictures are schematic and labelled as illustrations; the ship, planet and galaxies are original drawings.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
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
    (0.0, 5.0, None, "Is space shaped | *like a donut?*"),
    (5.0, 10.0, "SPACE MEASURES FLAT", "But flat does not | have to mean *endless*"),
    (10.0, 16.0, "THINK OF A GAME SCREEN", "Fly off one edge, | *come back on the other*"),
    (16.0, 23.0, "GLUE THE EDGES TOGETHER", "The flat screen | becomes *a donut*"),
    (23.0, 29.0, "IN A DONUT UNIVERSE", "*Copies* of the same | galaxies, again and again"),
    (29.0, 35.0, "THE TEST", "Planck looked for | *matching circles.* None."),
    (35.0, 40.0, "FOR THE SIMPLEST DONUT", "*Nearly as big* as | everything we can see"),
    (40.0, 44.0, "@question", "*Would you rather live in an endless universe, or a donut?*"),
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



def poly(d, pts, fill=None, outline=None, width=1.0):
    """Filled polygon in layout units with optional outline."""
    args = []
    if outline is not None and outline[3] > 0:
        args.append(aggdraw.Pen(tuple(outline[:3]), float(max(1.0, width * S)), outline[3]))
    if fill is not None and fill[3] > 0:
        args.append(aggdraw.Brush(tuple(fill[:3]), fill[3]))
    if args:
        d.d.polygon([float(v) * S for p in pts for v in p], *args)


def paste_rgba(d, im, x, y, alpha=1.0):
    if alpha <= 0.004:
        return
    m = im.getchannel("A")
    if alpha < 0.996:
        m = m.point(lambda v: int(v * alpha))
    d.paste(im, (int(round(x * S)), int(round(y * S))), m)


# ---------- background ----------
def make_bg():
    y = np.linspace(0, 1, H * S)[:, None, None]
    col = np.array([7, 10, 26]) * (1 - y) + np.array([2, 3, 10]) * y
    return Image.fromarray(np.repeat(col, W * S, axis=1).astype(np.uint8), "RGB")


BG = make_bg()
_rng = np.random.default_rng(26)
STARS = [(_rng.uniform(0, 1080), _rng.uniform(0, 1920), _rng.uniform(0.6, 1.6), _rng.uniform(0.10, 0.34), _rng.uniform(0, 6.3))
         for _ in range(150)]

# ---------- the donut: a flat sheet rolled into a tube, then bent into a torus ----------
R0, r0 = 1.0, 0.45                         # torus radii (world units)
SW, SH = 2 * math.pi * R0, 2 * math.pi * r0  # the flat sheet that becomes it (aspect 2.22 : 1)
NU, NV = 56, 24
UG, VG = np.meshgrid(np.linspace(0, 1, NU + 1), np.linspace(0, 1, NV + 1), indexing="ij")
RECT_W = 820.0; RECT_H = RECT_W * SH / SW   # the 2D game screen, the same sheet seen face-on
RCX, RCY = 540.0, 1080.0
SC_FLAT = RECT_W / SW                       # layout px per world unit when face-on


def embed(u, v, s1, s2, lift=0.0):
    """Sheet point (u, v in 0..1) -> 3D, for roll s1 (glue top to bottom) and bend s2 (glue left to right)."""
    x0 = (np.asarray(u) - 0.5) * SW
    v0 = (np.asarray(v) - 0.5) * SH
    k1 = 2 * math.pi * max(s1, 1e-4) / SH
    Y = np.sin(k1 * v0) / k1
    Z = -(1 - np.cos(k1 * v0)) / k1
    # outward normal of the rolled sheet (for lifting lines off the surface)
    nY, nZ = np.sin(k1 * v0), np.cos(k1 * v0)       # outward normal, away from the tube's axis
    Y, Z = Y + lift * nY, Z + lift * nZ
    k2 = 2 * math.pi * max(s2, 1e-4) / SW
    cz = -r0 - 1 / k2
    rho = Z - cz; th = k2 * x0
    return rho * np.sin(th), Y, cz + rho * np.cos(th)


def center_of(s1, s2):
    """Centre of the shape (for keeping it in the middle of the frame)."""
    k2 = 2 * math.pi * max(s2, 1e-4) / SW
    if s2 < 1e-3:
        return np.array([0.0, 0.0, -r0 * s1 * 0.6])
    X, Y, Z = embed(UG, VG, s1, s2)
    return np.array([float(X.mean()), float(Y.mean()), float(Z.mean())])


class View:
    def __init__(self, yaw, pitch, scale, cx=RCX, cy=RCY, D=9.0, ctr=(0, 0, 0), roll=0.0):
        cy_, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
        cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
        Ry = np.array([[cy_, 0, sy_], [0, 1, 0], [-sy_, 0, cy_]])
        Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
        self.M = Rz @ Rx @ Ry
        self.ctr = np.asarray(ctr, float); self.f = scale * D; self.D = D; self.cx, self.cy = cx, cy

    def tf(self, X, Y, Z):
        P = np.stack([np.asarray(X) - self.ctr[0], np.asarray(Y) - self.ctr[1], np.asarray(Z) - self.ctr[2]], -1)
        Q = P @ self.M.T
        return Q[..., 0], Q[..., 1], Q[..., 2]

    def proj(self, X, Y, Z):
        x, y, z = self.tf(X, Y, Z)
        w = self.f / (self.D - z)
        return self.cx + x * w, self.cy - y * w, z


LDIR = np.array([-0.35, 0.55, 0.76]); LDIR /= np.linalg.norm(LDIR)


def draw_donut(d, view, s1, s2, a, paths=(), ship=None, home=None, edges=1.0, T=0.0):
    """Shaded mesh, depth-sorted with lines, planet and ship that sit on the surface."""
    if a <= 0.004:
        return
    X, Y, Z = embed(UG, VG, s1, s2)
    x, y, z = view.tf(X, Y, Z)
    w = view.f / (view.D - z)
    sx, sy = view.cx + x * w, view.cy - y * w
    # quads, back to front
    p00 = np.stack([x[:-1, :-1], y[:-1, :-1], z[:-1, :-1]], -1); p11 = np.stack([x[1:, 1:], y[1:, 1:], z[1:, 1:]], -1)
    p10 = np.stack([x[1:, :-1], y[1:, :-1], z[1:, :-1]], -1); p01 = np.stack([x[:-1, 1:], y[:-1, 1:], z[:-1, 1:]], -1)
    n = np.cross(p11 - p00, p01 - p10); n /= (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9)
    sh = 0.22 + 0.78 * np.abs(n @ LDIR)
    zc = (z[:-1, :-1] + z[1:, 1:] + z[1:, :-1] + z[:-1, 1:]) / 4
    order = np.argsort(zc, axis=None)
    base0, base1 = np.array([6, 12, 34]), np.array([40, 82, 155])
    for idx in order:
        i, j = divmod(int(idx), NV)
        c = base0 + (base1 - base0) * sh[i, j]
        pts = [(sx[i, j], sy[i, j]), (sx[i + 1, j], sy[i + 1, j]), (sx[i + 1, j + 1], sy[i + 1, j + 1]), (sx[i, j + 1], sy[i, j + 1])]
        poly(d, pts, fill=rgba(c, 0.96 * a), outline=rgba(CYAN, 0.42 * a), width=1.1)
    closed = s1 > 0.97

    def seen(pu, pv):
        """Points on the surface whose outward side faces the camera (always true while the sheet is still open)."""
        A = view.tf(*embed(pu, pv, s1, s2, lift=0.0)); B = view.tf(*embed(pu, pv, s1, s2, lift=0.08))
        vis = (np.asarray(B[2]) - np.asarray(A[2])) > -0.004
        return vis | (not closed)
    for (pu, pv, col, al, wd) in paths:
        qx, qy, qz = view.proj(*embed(pu, pv, s1, s2, lift=0.035))
        vis = seen(pu, pv)
        for m in range(len(qx) - 1):
            if abs(pu[m + 1] - pu[m]) > 0.5 or abs(pv[m + 1] - pv[m]) > 0.5 or not (vis[m] and vis[m + 1]):
                continue
            line(d, [(qx[m], qy[m]), (qx[m + 1], qy[m + 1])], rgba(col, al * a * 0.35), wd * 2.6)
            line(d, [(qx[m], qy[m]), (qx[m + 1], qy[m + 1])], rgba(col, al * a), wd)
    if home is not None and bool(np.all(seen(np.array([home[0]]), np.array([home[1]])))):
        px, py, pz = view.proj(*embed(home[0], home[1], s1, s2, lift=0.10))
        planet(d, float(px), float(py), 15, a, T)
    if ship is not None:
        (su, sv, du, dv) = ship
        if bool(np.all(seen(np.array([su]), np.array([sv])))):
            p1 = view.proj(*embed(su, sv, s1, s2, lift=0.12)); p2 = view.proj(*embed(su + du * 0.01, sv + dv * 0.01, s1, s2, lift=0.12))
            ang = math.atan2(float(p2[1] - p1[1]), float(p2[0] - p1[0]))
            draw_ship(d, float(p1[0]), float(p1[1]), ang, a, T, 1.0)


def planet(d, x, y, r, a, T=0.0):
    circ(d, x, y, r * 2.4, fill=rgba((90, 170, 255), 0.12 * a))
    circ(d, x, y, r, fill=rgba((60, 140, 230), a))
    circ(d, x - r * 0.25, y - r * 0.2, r * 0.45, fill=rgba((90, 200, 140), 0.9 * a))
    circ(d, x + r * 0.35, y + r * 0.3, r * 0.3, fill=rgba((90, 200, 140), 0.9 * a))
    circ(d, x, y, r, outline=rgba(WHITE, 0.6 * a), width=1.5)


def draw_ship(d, x, y, ang, a, T, sc=1.0):
    """An original little dart-shaped ship with a cyan engine glow."""
    ca, sa = math.cos(ang), math.sin(ang)

    def P(px, py):
        return (x + (px * ca - py * sa) * sc, y + (px * sa + py * ca) * sc)
    fl = 1 + 0.25 * math.sin(40 * T)
    circ(d, *P(-22, 0), 14 * fl * sc, fill=rgba(CYAN, 0.18 * a))
    poly(d, [P(-14, -5), P(-30 * fl, 0), P(-14, 5)], fill=rgba(CYAN, 0.9 * a))
    poly(d, [P(24, 0), P(-6, -9), P(-16, -18), P(-12, 0), P(-16, 18), P(-6, 9)], fill=rgba((235, 240, 255), a),
         outline=rgba((40, 60, 90), 0.8 * a), width=1.2)
    poly(d, [P(14, 0), P(4, -4), P(4, 4)], fill=rgba(GOLD, a))


# ---------- the 2D game screen ----------
def to_rect(u, v):
    return RCX + (u - 0.5) * RECT_W, RCY - (v - 0.5) * RECT_H


def arrow_head(d, x, y, ang, col, a, s=13):
    ca, sa = math.cos(ang), math.sin(ang)
    poly(d, [(x + s * ca, y + s * sa), (x - s * 0.7 * ca - s * 0.6 * sa, y - s * 0.7 * sa + s * 0.6 * ca),
             (x - s * 0.7 * ca + s * 0.6 * sa, y - s * 0.7 * sa - s * 0.6 * ca)], fill=rgba(col, a))


def rect_screen(d, a, grid=1.0):
    x0, y0 = RCX - RECT_W / 2, RCY - RECT_H / 2; x1, y1 = RCX + RECT_W / 2, RCY + RECT_H / 2
    poly(d, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill=rgba((10, 20, 52), 0.85 * a))
    for i in range(1, NU):
        if i % 4 == 0:
            X = x0 + RECT_W * i / NU; line(d, [(X, y0), (X, y1)], rgba(CYAN, 0.12 * a * grid), 1)
    for j in range(1, NV):
        if j % 4 == 0:
            Y = y0 + RECT_H * j / NV; line(d, [(x0, Y), (x1, Y)], rgba(CYAN, 0.12 * a * grid), 1)
    line(d, [(x0, y0), (x0, y1)], rgba(GOLD, a), 4); line(d, [(x1, y0), (x1, y1)], rgba(GOLD, a), 4)
    line(d, [(x0, y0), (x1, y0)], rgba(CYAN, a), 4); line(d, [(x0, y1), (x1, y1)], rgba(CYAN, a), 4)
    arrow_head(d, x0, RCY, -math.pi / 2, GOLD, a); arrow_head(d, x1, RCY, -math.pi / 2, GOLD, a)
    for dx in (-12, 12):
        arrow_head(d, RCX + dx, y0, 0, CYAN, a); arrow_head(d, RCX + dx, y1, 0, CYAN, a)


# ---------- galaxies (for the copies) ----------
_gcache = {}
BLUEW, WARM = (170, 200, 255), (255, 236, 200)


def galaxy_base():
    n = 360 * S
    u = (np.arange(n) + 0.5) / n * 2 - 1
    U, V = np.meshgrid(u, u)
    ang, incl = 0.5, 0.55
    ca, sa = math.cos(ang), math.sin(ang)
    x, y = U * ca + V * sa, (-U * sa + V * ca) / incl
    rr, th = np.hypot(x, y), np.arctan2(y, x)
    arms = 0.5 + 0.5 * np.cos(2 * (th - 3.0 * np.log(rr + 0.04)))
    I = 1.7 * np.exp(-(rr / 0.12) ** 2) + 1.1 * np.exp(-rr / 0.4) * (0.25 + 0.75 * arms ** 2)
    I = I * np.clip((1 - rr) / 0.3, 0, 1)
    t = np.clip(rr * 1.6, 0, 1)[..., None]
    rgb = np.array([255, 232, 195]) * (1 - t) + np.array(BLUEW) * t + 255 * np.clip(I - 1.0, 0, 1)[..., None]
    arr = np.dstack([np.clip(rgb, 0, 255), np.clip(I, 0, 1)[..., None] * 255]).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


GAL = None


def galaxy_at(img, x, y, size, a):
    """Paste a galaxy straight onto the image (the caller flushes the vector canvas once around a batch)."""
    global GAL
    if GAL is None:
        GAL = galaxy_base()
    if size < 3 or a <= 0.01:
        return
    q = int(round(math.log(min(size, 900.0)) / math.log(1.035)))      # sizes on a fixed ladder, so frames share them
    al = int(round(clamp(a) * 20))
    k = (q, al)
    if k not in _gcache:
        if len(_gcache) > 1500:
            _gcache.clear()
        px = max(4, int(round(1.035 ** q * S / 2)) * 2)
        sp = GAL.resize((px, px), Image.BILINEAR)
        m = sp.getchannel("A").point(lambda v: int(v * al / 20))
        _gcache[k] = (sp, m)
    sp, m = _gcache[k]
    img.paste(sp, (int(round(x * S - sp.width / 2)), int(round(y * S - sp.height / 2))), m)


# ---------- the afterglow map (for the circles test) ----------
def _noise(shape, seed, slope=1.5):
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.normal(0, 1, shape))
    ky, kx = np.meshgrid(np.fft.fftfreq(shape[0]), np.fft.fftfreq(shape[1]), indexing="ij")
    k = np.hypot(kx, ky); k[0, 0] = 1
    n = np.real(np.fft.ifft2(f * k ** -slope * (k > 0.01)))
    return (n - n.mean()) / (2.5 * n.std())


EA, EB, ECX, ECY = 400, 205, 540, 1060
CMB_IMG = None


def cmb_image():
    global CMB_IMG
    if CMB_IMG is None:
        h, w = 2 * EB, 2 * EA
        v = np.clip(_noise((h, w), 11), -1, 1)
        stops = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
        scol = np.array([[25, 45, 150], [50, 130, 235], [240, 238, 225], [250, 165, 70], [205, 50, 35]], float)
        rgb = np.stack([np.interp(v, stops, scol[:, i]) for i in range(3)], -1)
        yy, xx = np.mgrid[0:h, 0:w]
        e = ((xx - EA + 0.5) / EA) ** 2 + ((yy - EB + 0.5) / EB) ** 2
        al = np.clip((1 - e) / 0.02, 0, 1)
        arr = np.dstack([rgb, al * 255]).astype(np.uint8)
        CMB_IMG = Image.fromarray(arr, "RGBA").resize((w * S, h * S), Image.BICUBIC)
    return CMB_IMG


# ---------- scenes ----------
C11 = None
T_FLAT, T_GAME, T_GLUE, T_COPY, T_TEST, T_PAY, T_Q = 5.0, 10.0, 16.0, 23.0, 29.0, 35.0, 40.0
VP = 0.7                     # the ship's straight path runs along the top of the donut


def ctr11():
    global C11
    if C11 is None:
        C11 = center_of(1, 1)
    return C11


def frame_bg(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def label_at(texts, text, x, y, a, col=WHITE, size=30, path=POP):
    texts.append((label_sprite(text, path, size, col), clamp(x, 170, 880), clamp(y, 690, 1480), a))


def scene_hook(img, d, T, texts):
    """0 - 5: a ship flies straight around a donut-shaped space and comes back home."""
    a = win(T, -1.0, T_FLAT + 0.25, 0.2, 0.5)
    if a <= 0.004:
        return
    v = View(yaw=-8 + 4.0 * T, pitch=58, scale=262, ctr=ctr11())
    fr = clamp((T + 0.15) / 4.35)
    su = 0.5 + fr
    pu = np.linspace(0.5, su, max(2, int(fr * 90) + 2)); pv = np.full_like(pu, VP)
    draw_donut(d, v, 1, 1, a, paths=[(pu, pv, GOLD, 0.95, 3.0)], ship=(su, VP, 1, 0), home=(0.5, VP), T=T)
    hx, hy, hz = embed(0.5, VP, 1, 1, lift=0.1)
    px, py, _ = v.proj(hx, hy, hz)
    label_at(texts, "home", float(px) - 70, float(py) + 6, a, GOLD, 32)
    if fr >= 1:
        label_at(texts, "back home, flying straight", 540, 1440, a * ss((T - 4.3) / 0.3), WHITE, 32)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def grid_plane(d, a, T, x0=60, x1=1020, horizon=860, h=430, fx=420, cx=540, gold=True, speed=0.9):
    ph = (T * speed) % 1.0
    for k in range(0, 44):
        Dz = 0.55 + k - ph
        if Dz <= 0.5:
            continue
        y = horizon + h / Dz
        if y > 1500:
            continue
        al = clamp(1.4 / Dz) * 0.45
        line(d, [(x0, y), (x1, y)], rgba(CYAN, al * a), 1.6)
    for X in range(-24, 25):
        pts = []
        for Dz in (0.86, 60.0):
            pts.append((cx + fx * X * 0.5 / Dz, horizon + h / Dz))
        (ax, ay), (bx, by) = pts
        if ay > 1500:
            t = (1500 - by) / (ay - by); ax, ay = bx + (ax - bx) * t, 1500
        line(d, [(ax, ay), (bx, by)], rgba(CYAN, 0.28 * a), 1.4)
    # haze at the horizon: the plane goes on forever
    for k in range(8):
        line(d, [(x0, horizon + k * 3), (x1, horizon + k * 3)], rgba((40, 60, 110), 0.10 * a), 6)


def scene_flat(img, d, T, texts):
    """5 - 10: space measures flat: a grid that runs on to the horizon."""
    a = win(T, T_FLAT, T_GAME - 0.3, 0.5, 0.6)
    if a <= 0.004:
        return
    t = T - T_FLAT
    grid_plane(d, a, T)
    label_at(texts, "flat, as far as we can measure (Planck)", 540, 1430, a * ss((t - 0.6) / 0.5), WHITE, 32)
    label_at(texts, "endless?", 540, 800, a * ss((t - 2.4) / 0.5), GOLD, 40)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_game(img, d, T, texts):
    """10 - 16: the game screen: fly off the right edge, come back on the left."""
    a = win(T, T_GAME - 0.5, T_GLUE + 0.3, 0.5, 0.3)
    if a <= 0.004:
        return
    t = T - T_GAME
    rect_screen(d, a)
    hx, hy = to_rect(0.3, VP)
    planet(d, hx, hy, 15, a, T)
    label_at(texts, "home", hx, hy + 44, a, GOLD, 30)
    du = 0.2; t0 = 0.2
    if t > t0:
        su = 0.3 + du * (t - t0)
        prev = None
        for k in range(46):
            tt = t - k * 0.05
            if tt < t0:
                break
            u = (0.3 + du * (tt - t0)) % 1.0
            p = to_rect(u, VP)
            if prev is not None and abs(p[0] - prev[0]) < 100:
                line(d, [prev, p], rgba(GOLD, 0.8 * a * (1 - k / 46)), 3)
            prev = p
        x, y = to_rect(su % 1.0, VP)
        draw_ship(d, x, y, 0.0, a, T, 1.3)
        wrap = 0.3 + du * (t - t0)
        label_at(texts, "out the right edge...", 760, 960, a * win(wrap, 0.90, 1.10, 0.04, 0.04), WHITE, 28)
        label_at(texts, "...back in on the left", 330, 960, a * win(wrap, 1.02, 1.22, 0.04, 0.04), WHITE, 28)
        label_at(texts, "home again!", hx, 1080, a * ss((wrap - 1.29) / 0.04), GOLD, 34)
    label_at(texts, "the same goes for top and bottom", 540, 1330, a * ss((t - 1.0) / 0.5), CYAN, 28)


def scene_glue(img, d, T, texts):
    """16 - 23: glue top to bottom (a tube), then left to right (a donut)."""
    a = win(T, T_GLUE, T_COPY + 0.2, 0.25, 0.5)
    if a <= 0.004:
        return
    t = T - T_GLUE
    s1 = ss((t - 0.9) / 2.3); s2 = ss((t - 3.4) / 2.6)
    pitch = lerp(0, 58, ss((t - 0.2) / 1.6)); yaw = lerp(0, 16, ss((t - 3.0) / 4.0))
    scale = lerp(SC_FLAT, 262, ss((t - 3.2) / 3.0))
    v = View(yaw=yaw, pitch=pitch, scale=scale, ctr=center_of(s1, s2))
    L = np.linspace(0, 1, 60)
    paths = [(np.full_like(L, 0.0005), L, GOLD, 1.0, 3.0), (np.full_like(L, 0.9995), L, GOLD, 1.0, 3.0),
             (L, np.full_like(L, 0.001), CYAN, 1.0, 3.0), (L, np.full_like(L, 0.999), CYAN, 1.0, 3.0),
             (np.linspace(0.3, 1.3, 90) % 1.0, np.full(90, VP), GOLD, 0.55, 2.0)]
    draw_donut(d, v, s1, s2, a, paths=paths, home=(0.3, VP), T=T)
    label_at(texts, "glue top to bottom: a tube", 540, 1440, a * win(t, 1.0, 3.6, 0.4, 0.3), CYAN, 32)
    label_at(texts, "glue left to right: a donut", 540, 1440, a * win(t, 3.7, 8.0, 0.4, 0.3), GOLD, 32)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a * ss((t - 0.5) / 0.5)))


LAT = [(i, j, k) for i in range(-2, 3) for j in range(-2, 3) for k in range(-3, 2)]


def scene_copies(img, d, T, texts):
    """23 - 29: in a donut universe, light can come round more than once: copies of the same galaxy everywhere."""
    a = win(T, T_COPY, T_TEST + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_COPY
    Dc = lerp(3.4, 2.3, ss(t / 6.0))
    v = View(yaw=24 + 3.0 * t, pitch=-16, scale=250, D=Dc, ctr=(0, 0, 0))
    # the one box of space
    cs = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    P = np.array(cs); sx, sy, sz = v.proj(P[:, 0], P[:, 1], P[:, 2])
    pts = []
    for (i, j, k) in LAT:
        x, y, z = v.proj(np.array(float(i)), np.array(float(j)), np.array(float(k)))
        x, y, z = float(x), float(y), float(z)
        if Dc - z < 0.35:
            continue
        pts.append((z, x, y, (i, j, k)))
    pts.sort()
    d.flush()
    for z, x, y, ijk in pts:
        size = 0.5 * v.f / (Dc - z)
        if -size / 2 < x < 1080 + size / 2 and 680 < y < 1560 + size / 2:
            fog = clamp(2.6 / (Dc - z)) ** 1.2
            galaxy_at(img, x, y, size, a * fog * (1.0 if ijk == (0, 0, 0) else 0.92))
    d._open()
    for m in range(8):
        for n in range(m + 1, 8):
            if sum(abs(cs[m][q] - cs[n][q]) > 0 for q in range(3)) == 1:
                line(d, [(sx[m], sy[m]), (sx[n], sy[n])], rgba(CYAN, 0.55 * a), 2.2)
    for (ijk, txt, col, dy) in (((0, 0, 0), "our galaxy", GOLD, -62), ((1, 0, 0), "the same galaxy", WHITE, 62),
                                ((-1, 0, -1), "the same galaxy", WHITE, 52)):
        x, y, z = v.proj(np.array(float(ijk[0])), np.array(float(ijk[1])), np.array(float(ijk[2])))
        if Dc - float(z) > 0.35:
            label_at(texts, txt, float(x), float(y) + dy, a * ss((t - 0.8 - 0.5 * abs(ijk[0])) / 0.5), col, 28)
    label_at(texts, "one box of space, seen again and again", 540, 1440, a * ss((t - 1.5) / 0.5), CYAN, 28)
    texts.append((label_sprite("illustration · not to scale", size=26, fill=GREY), 240, 700, a))


RC = 175.0


def dashed_circle(d, x, y, r, col, a, w=2.5, n=48):
    for k in range(n):
        if k % 2:
            continue
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        pts = [(x + r * math.cos(a0 + (a1 - a0) * q / 4), y + r * math.sin(a0 + (a1 - a0) * q / 4)) for q in range(5)]
        line(d, pts, rgba(col, a), w)


def diagram(d, texts, Lb, a, T, big_labels=True):
    cx, cy = 540.0, 1080.0
    x0, x1, y0, y1 = 70, 1010, 720, 1450
    for k in range(-4, 5):
        X = cx + (k + 0.5) * Lb
        if x0 < X < x1:
            line(d, [(X, y0), (X, y1)], rgba(CYAN, 0.22 * a), 2)
        Y = cy + (k + 0.5) * Lb
        if y0 < Y < y1:
            line(d, [(x0, Y), (x1, Y)], rgba(CYAN, 0.22 * a), 2)
    poly(d, [(cx - Lb / 2, cy - Lb / 2), (cx + Lb / 2, cy - Lb / 2), (cx + Lb / 2, cy + Lb / 2), (cx - Lb / 2, cy + Lb / 2)],
         fill=rgba((20, 40, 90), 0.35 * a), outline=rgba(CYAN, 0.9 * a), width=3)
    for ox, oy in ((Lb, 0), (-Lb, 0), (0, Lb), (0, -Lb)):
        if y0 < cy + oy < y1:
            dashed_circle(d, cx + ox, cy + oy, RC, (255, 190, 150), 0.45 * a, 2.2)
            circ(d, cx + ox, cy + oy, 5, fill=rgba(GOLD, 0.6 * a))
    circ(d, cx, cy, RC, outline=rgba((255, 210, 170), 0.95 * a), width=4)
    circ(d, cx, cy, RC + 6, outline=rgba((255, 150, 90), 0.25 * a), width=8)
    circ(d, cx, cy, 7, fill=rgba(GOLD, a))
    if Lb < 2 * RC:
        hy = math.sqrt(RC * RC - (Lb / 2) ** 2)
        for sgn in (1, -1):
            xi = cx + sgn * Lb / 2
            line(d, [(xi, cy - hy), (xi, cy + hy)], rgba(GOLD, 0.35 * a), 6)
            for yy in (cy - hy, cy + hy):
                circ(d, xi, yy, 9, fill=rgba(GOLD, a)); circ(d, xi, yy, 18, fill=rgba(GOLD, 0.2 * a))
    label_at(texts, "us", cx, cy + 30, a, GOLD, 28)


def scene_test(img, d, T, texts):
    """29 - 35: if the box were smaller than what we can see, the afterglow would hold matching circles. Planck: none."""
    a = win(T, T_TEST, T_PAY + 0.2, 0.5, 0.4)
    if a <= 0.004:
        return
    t = T - T_TEST
    aA = a * (1 - ss((t - 3.0) / 0.5))
    if aA > 0.004:
        diagram(d, texts, 280, aA, T)
        label_at(texts, "everything we can see (the afterglow)", 540, 1080 - RC - 34, aA * ss((t - 0.3) / 0.5), (255, 210, 170), 28)
        label_at(texts, "matching circles", 540, 1440, aA * ss((t - 1.2) / 0.5), GOLD, 32)
        texts.append((label_sprite("illustration · a slice through space", size=26, fill=GREY), 300, 700, aA))
    aB = a * ss((t - 3.1) / 0.5)
    if aB > 0.004:
        d.flush()
        im = cmb_image(); paste_rgba(d, im, ECX - EA, ECY - EB, aB)
        circ(d, ECX, ECY, 0, outline=None)
        d.d.ellipse([(ECX - EA - 3) * S, (ECY - EB - 3) * S, (ECX + EA + 3) * S, (ECY + EB + 3) * S], aggdraw.Pen((255, 255, 255), 2 * S, int(200 * aB)))
        for k, (x, y) in enumerate(((ECX - 170, ECY - 30), (ECX + 175, ECY + 40))):
            dashed_circle(d, x, y, 78, GOLD, aB * ss((t - 3.6 - 0.3 * k) / 0.4), 3.5)
        label_at(texts, "the Big Bang's afterglow (illustration)", 540, ECY - EB - 34, aB, WHITE, 28)
        label_at(texts, "Planck, 2015: no matching circles found", 540, 1360, aB * ss((t - 4.4) / 0.5), CYAN, 32)


def scene_pay(img, d, T, texts):
    """35 - 40: so the box, if there is one, is nearly as wide as everything we can see, or wider."""
    a = win(T, T_PAY, T_Q + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_PAY
    Lb = lerp(280, 0.97 * 2 * RC + 2, ss((t - 0.4) / 2.6))
    diagram(d, texts, Lb, a, T)
    label_at(texts, "everything we can see", 540, 1080 - RC - 34, a, (255, 210, 170), 28)
    label_at(texts, "the box: at least 97% as wide", 540, 1400, a * ss((t - 2.6) / 0.5), GOLD, 32)
    label_at(texts, "as everything we can see (Planck)", 540, 1446, a * ss((t - 2.6) / 0.5), GOLD, 32)
    texts.append((label_sprite("illustration · a slice through space", size=26, fill=GREY), 300, 700, a))


def scene_q(img, d, T, texts):
    """40 - end: the choice: endless, or a donut."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    grid_plane(d, a, T, x0=40, x1=500, horizon=1060, h=260, fx=260, cx=270, speed=0.6)
    v = View(yaw=10 + 12 * t, pitch=58, scale=132, cx=760, cy=1150, ctr=ctr11())
    draw_donut(d, v, 1, 1, a, home=(0.5, VP), T=T)
    label_at(texts, "endless", 270, 1440, a * ss((t - 0.3) / 0.4), WHITE, 40)
    label_at(texts, "donut", 760, 1440, a * ss((t - 0.6) / 0.4), GOLD, 40)


SCENES = (scene_hook, scene_flat, scene_game, scene_glue, scene_copies, scene_test, scene_pay, scene_q)


# ---------- frame ----------
def frame(T):
    img = BG.copy()
    d = Canvas(img)
    texts = []
    frame_bg(d, T)
    for sc in SCENES:
        sc(img, d, T, texts)
    d.flush()
    glow = img.reduce(4 * S).filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.5))
    out = ImageChops.add(img, glow.resize((W * S, H * S), Image.BILINEAR))
    if not os.environ.get("PS_COVER"):
        for sp, x, y, al in texts:
            put(out, sp, x, y, al)
    for t0, t1, kick, txt in CAPTIONS:
        al = win(T, t0 if t0 > 0 else -1.0, t1 if t1 < DUR else DUR + 5, 0.3, 0.25)
        if al <= 0:
            continue
        rise = (1 - ss((T - t0) / 0.3)) * 16 if t0 > 0 else 0
        big = kick == "@question"
        if kick and not big:
            put(out, label_sprite(kick, INT, 38, CYAN, spacing=5), 540, 250 + rise, al)
        put(out, caption_sprite(txt, size=76 if big else 68, maxw=1000 if big else 900), 540, 290 + rise, al, top=True)
    return out


def main():
    if sys.argv[1] == "preview":
        for t in sys.argv[2:]:
            frame(float(t)).save(f"frame_{float(t):05.1f}.png")


if __name__ == "__main__":
    main()
