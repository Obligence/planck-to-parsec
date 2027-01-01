#!/usr/bin/env python3
"""What you'd see at the most distant quasar ever found (J1504+6252, "Dun Aonghasa"). Planck to Parsec #44. One flight in, and the light's way back.
Sources: Wolf et al., A&A 715, A356 (2026), arXiv:2611.31385; ESA 24 November 2026; MPIA.
  z = 8.129, 630 million years after the Big Bang; black hole 10^8.56 Suns (3.6e8, uncertain by 10^0.43 = 2.7 times);
  all its light 10^46.08 erg/s = 3.1e12 Suns; near 5100 A 10^45.30 erg/s = 7.3e11 times the Sun there.
Worked out from those numbers:
  To the eye it equals our Sun at sqrt(7.3e11) au = 13.5 light-years (all light incl. ultraviolet: 28 light-years).
  Half a light-year away: 3,140 times the sunlight at Earth, so a bare ball settles at 278.6 K x 3140^(1/4) = 2,090 K. Iron melts at 1,811 K.
  Gas eaten: L / (0.1 c^2) = 2.1 Suns a year (10% efficiency assumed). Thin-disc temperature T(r), up to about 70,000 K, 12 times the Sun's surface.
  GM/c^2 = 3.55 au; the dark disc seen is 2 x 5.196 x 3.55 = 37 au wide (14 to 99 au allowed by the mass error). Jupiter's orbit: 10.4 au.
  Light travel time 13.2 billion years (Planck 2018 cosmology); Earth formed about 8.6 billion years into that trip.
Picture units: GM/c^2 = 1. Every pixel near the hole is a light ray in the exact Schwarzschild field; disc colour is a black body at T(r) x Doppler/gravity shift,
brightness compressed (the real thing would blind you). Dust clouds, galaxies and the iron block are illustrations.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw
import cv2
cv2.setNumThreads(1)
from numba import njit
import two_bh_render as br

W, H, DUR = 1080, 1920, 55.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, None, "The power of | *3 trillion Suns*"),
    (5.0, 10.5, "RECORD BROKEN IN 2026", "The most | *distant quasar*"),
    (10.5, 17.0, "14 LIGHT-YEARS OUT", "Already as bright | *as our Sun*"),
    (17.0, 22.5, "HALF A LIGHT-YEAR OUT", "Its light would | *melt iron*"),
    (22.5, 30.0, "FALLING GAS", "It swallows about | *2 Suns a year*"),
    (30.0, 37.0, "THE BLACK HOLE", "Wider than | *Jupiter's orbit*"),
    (37.0, 43.0, "HOW DID IT GROW SO FAST?", "The universe was only | *630 million years old*"),
    (43.0, 50.0, "13 BILLION YEARS LATER", "This light left | *before Earth existed*"),
    (50.0, 55.0, "@question", "*Next: ride the* | *fastest star*"),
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


# ---------- the pictures ----------
T_TRIP, T_FAR, T_IRON, T_DISC, T_HOLE, T_GROW, T_LIGHT, T_END = [c[0] for c in CAPTIONS[1:]]
BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "distant_quasar")
Q = 2.0 if S > 1 else 1.0
QW, QH = int(W * Q), int(H * Q)
HX, HY = 540.0, 1030.0                                   # where you are heading, layout units


def cached(name, fn):
    f = os.path.join(BUILD, name + ".npy")
    if not os.path.exists(f):
        os.makedirs(BUILD, exist_ok=True); t = f + f".{os.getpid()}.npy"; np.save(t, fn()); os.replace(t, f)
    return np.load(f, mmap_mode="r")


SKY = np.asarray(cached("sky", br.make_sky)); NOISE = np.asarray(cached("noise", br.make_noise))
FAR = np.array([1e7, 0, 0.]); NO = np.zeros(4); AXIS = np.array([.10, 1.0, .06]); AXIS /= np.linalg.norm(AXIS)


def look(cam, tg, up=(0, 1, 0), roll=0.0):
    f = np.asarray(tg, float) - np.asarray(cam, float); f /= np.linalg.norm(f); x = np.cross(f, up); x /= np.linalg.norm(x); u = np.cross(x, f)
    c, s = math.cos(roll), math.sin(roll); return np.array([c * x + s * u, c * u - s * x, f])


def interp(T, k, v):
    from scipy.interpolate import PchipInterpolator
    return float(PchipInterpolator(k, v)(clamp(T, k[0], k[-1])))


_yy, _xx = np.mgrid[0:QH, 0:QW].astype(np.float32); _xx = _xx / Q - 540; _yy = _yy / Q
_vg = 1 - .40 * np.clip((np.hypot(_xx / 760, (_yy - 1040) / 1180) - .55) / .75, 0, 1) ** 1.6
_vg = (_vg * (1 - .62 * np.clip((620 - _yy) / 260, 0, 1)))[..., None].astype(np.float32)


def bloom(img, k=1.0):
    s = cv2.resize(np.minimum(img, 6), (QW // 6, QH // 6), interpolation=cv2.INTER_AREA); b = np.maximum(s - .35, 0) * k; q = Q / 2
    g = .26 * cv2.GaussianBlur(b, (0, 0), 3 * q) + .15 * cv2.GaussianBlur(b, (0, 0), 11 * q) + .13 * cv2.GaussianBlur(b, (0, 0), 40 * q); return img + cv2.resize(g, (QW, QH), interpolation=cv2.INTER_LINEAR)


# ---------- near the hole ----------
@njit(fastmath=True, cache=True)
def first_hit(vx, vy, vz, cam, n, e, f_, D, far0, o):
    """Follow one ray to where it first meets the disc. o: kind (1 disc, 0 sky, -1 dark), place on the disc (A, B), shift g, or the sky direction."""
    x, y, z = cam[0], cam[1], cam[2]; s1 = x * n[0] + y * n[1] + z * n[2]
    for st in range(420):
        q = x * x + y * y + z * z; r1 = math.sqrt(q)
        if r1 < 2.012: o[0] = -1.; return
        dt = max(.02, .13 * r1 if r1 < 14 else .22 * r1 - 1.26)
        if r1 < 5: dt *= .55
        px, py, pz = x, y, z; hx = y * vz - z * vy; hy = z * vx - x * vz; hz = x * vy - y * vx; k1 = -3 * (hx * hx + hy * hy + hz * hz) / (q * q * r1)
        mx = vx + .5 * dt * k1 * x; my = vy + .5 * dt * k1 * y; mz = vz + .5 * dt * k1 * z; ax = x + .5 * dt * vx; ay = y + .5 * dt * vy; az = z + .5 * dt * vz; q = ax * ax + ay * ay + az * az; r1 = math.sqrt(q)
        hx = ay * mz - az * my; hy = az * mx - ax * mz; hz = ax * my - ay * mx; k1 = -3 * (hx * hx + hy * hy + hz * hz) / (q * q * r1)
        x += dt * mx; y += dt * my; z += dt * mz; vx += dt * k1 * ax; vy += dt * k1 * ay; vz += dt * k1 * az; s = x * n[0] + y * n[1] + z * n[2]; s0 = s1; s1 = s
        if s * s0 < 0:
            u = s0 / (s0 - s); X = px + (x - px) * u; Y = py + (y - py) * u; Z = pz + (z - pz) * u; rho = math.sqrt(X * X + Y * Y + Z * Z)
            if D[0] < rho < D[1]:
                A = X * e[0] + Y * e[1] + Z * e[2]; B = X * f_[0] + Y * f_[1] + Z * f_[2]; be = 1 / math.sqrt(rho); vl = math.sqrt(vx * vx + vy * vy + vz * vz)
                w = ((f_[0] * A - e[0] * B) * vx + (f_[1] * A - e[1] * B) * vy + (f_[2] * A - e[2] * B) * vz) / rho / vl; o[0] = 1.; o[1] = A; o[2] = B; o[3] = math.sqrt(max(1 - 3 / rho, .02)) / (1 + be * w); o[4] = rho; return
        if x * x + y * y + z * z > far0 * far0 and x * vx + y * vy + z * vz > 0: break
    vl = 1 / math.sqrt(vx * vx + vy * vy + vz * vz); o[0] = 0.; o[1] = vx * vl; o[2] = vy * vl; o[3] = vz * vl


@njit(fastmath=True, cache=True)
def trace1(W, H, f, cx, cy, cam, R, n, D, t, at, noise, gain, out):
    """One hole and its disc. Light paths are smooth, so they are followed on a 3-pixel grid and the gas is drawn pixel by pixel; full rays at every edge."""
    e = np.array([n[1], -n[0], 0.0]); e /= math.sqrt(e[0] ** 2 + e[1] ** 2); f_ = np.array([n[1] * e[2] - n[2] * e[1], n[2] * e[0] - n[0] * e[2], n[0] * e[1] - n[1] * e[0]])
    far0 = max(60. + math.sqrt(cam[0] ** 2 + cam[1] ** 2 + cam[2] ** 2), 1.05 * D[1]); K = 3; bw = (W + K - 1) // K; bh = (H + K - 1) // K; G = np.zeros((bh + 1, bw + 1, 5)); px3 = np.zeros(3); c0 = np.zeros(3); c9 = np.array([1e7, 0., 0.]); no = np.zeros(4)
    lv = max(0, int(round(math.log2(at.shape[1] / 6.2832 / f))))
    for j in range(bh + 1):
        for i in range(bw + 1):
            a = (K * i + .5 - cx) / f; b = -(K * j + .5 - cy) / f; l = 1 / math.sqrt(1 + a * a + b * b)
            first_hit((R[0, 0] * a + R[1, 0] * b + R[2, 0]) * l, (R[0, 1] * a + R[1, 1] * b + R[2, 1]) * l, (R[0, 2] * a + R[1, 2] * b + R[2, 2]) * l, cam, n, e, f_, D, far0, G[j, i])
    for bj in range(bh):
        for bi in range(bw):
            P = G[bj, bi]; Q_ = G[bj, bi + 1]; S_ = G[bj + 1, bi]; U = G[bj + 1, bi + 1]; kd = P[0]; ok = P[0] == Q_[0] and P[0] == S_[0] and P[0] == U[0]
            if ok and kd == 1.:
                lo = min(P[4], Q_[4], S_[4], U[4]); hi = max(P[4], Q_[4], S_[4], U[4]); dd = max(abs(P[1] - U[1]) + abs(P[2] - U[2]), abs(Q_[1] - S_[1]) + abs(Q_[2] - S_[2])); ok = hi < 1.12 * lo + .1 and dd < .30 * lo
            if ok and kd == 0.: ok = (P[1] - U[1]) ** 2 + (P[2] - U[2]) ** 2 + (P[3] - U[3]) ** 2 < .01 and (Q_[1] - S_[1]) ** 2 + (Q_[2] - S_[2]) ** 2 + (Q_[3] - S_[3]) ** 2 < .01
            for y in range(K * bj, min(K * bj + K, H)):
                for x in range(K * bi, min(K * bi + K, W)):
                    r = g = b_ = 0.0
                    if ok:
                        u = (x - K * bi) / K; v = (y - K * bj) / K; w0 = (1 - u) * (1 - v); w1 = u * (1 - v); w2 = (1 - u) * v; w3 = u * v
                        q1 = P[1] * w0 + Q_[1] * w1 + S_[1] * w2 + U[1] * w3; q2 = P[2] * w0 + Q_[2] * w1 + S_[2] * w2 + U[2] * w3; q3 = P[3] * w0 + Q_[3] * w1 + S_[3] * w2 + U[3] * w3
                        if kd == 1.:
                            r, g, b_, al = br.disc_light(math.sqrt(q1 * q1 + q2 * q2), math.atan2(q2, q1), q3, D[0], D[1], t, D[2], noise)
                            if al < .97 and q1 * q1 + q2 * q2 > (.42 * D[1]) ** 2:      # thin outer gas: the sky shows through
                                a = (x + .5 - cx) / f; b = -(y + .5 - cy) / f; l = 1 / math.sqrt(1 + a * a + b * b)
                                q = br.ray((R[0, 0] * a + R[1, 0] * b + R[2, 0]) * l, (R[0, 1] * a + R[1, 1] * b + R[2, 1]) * l, (R[0, 2] * a + R[1, 2] * b + R[2, 2]) * l, cam, c0, c9, n, n, D, no, t, noise, far0); r, g, b_ = q[0], q[1], q[2]
                                if q[3] > .01: U_, V_ = br.lonlat(q[4], q[5], q[6]); br.tap(at, U_, V_, lv, px3); m = q[3] * gain; r += m * px3[0]; g += m * px3[1]; b_ += m * px3[2]
                        elif kd == 0.:
                            U_, V_ = br.lonlat(q1, q2, q3); br.tap(at, U_, V_, lv, px3); r = gain * px3[0]; g = gain * px3[1]; b_ = gain * px3[2]
                    else:
                        for s in (-.25, .25):
                            a = (x + s + .5 - cx) / f; b = -(y + s + .5 - cy) / f; l = 1 / math.sqrt(1 + a * a + b * b)
                            q = br.ray((R[0, 0] * a + R[1, 0] * b + R[2, 0]) * l, (R[0, 1] * a + R[1, 1] * b + R[2, 1]) * l, (R[0, 2] * a + R[1, 2] * b + R[2, 2]) * l, cam, c0, c9, n, n, D, no, t, noise, far0)
                            r += .5 * min(q[0], 6.); g += .5 * min(q[1], 6.); b_ += .5 * min(q[2], 6.)
                            if q[3] > .01:
                                U_, V_ = br.lonlat(q[4], q[5], q[6]); br.tap(at, U_, V_, 3, px3); m = .5 * q[3] * gain; r += m * px3[0]; g += m * px3[1]; b_ += m * px3[2]
                    out[y, x, 0] = r; out[y, x, 1] = g; out[y, x, 2] = b_


def cam_at(d, el, az):
    return d * np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])


def shot(T):
    """Distance (GM/c^2), height angle above the disc, angle around it, zoom, roll."""
    if T < T_TRIP:
        return 46 - 2.6 * T, .115 + .012 * T, .30 + .045 * T, 760, .20, HY + 10
    if T < T_HOLE:
        t = (T - T_DISC) / (T_HOLE - T_DISC); return math.exp(lerp(math.log(2300), math.log(120), ss(t * .96) ** .9)), .26 + .16 * t, .9 + .25 * t, 1050, .16 - .05 * t, HY
    if T < T_GROW:
        t = (T - T_HOLE) / (T_GROW - T_HOLE); k = ss(t / .62); return math.exp(lerp(math.log(118), math.log(27), k)), lerp(.42, 1.12, k), 1.15 + .35 * t, 1050, .11, HY
    t = (T - T_GROW) / (T_LIGHT - T_GROW); return 34 + 26 * t, .20 - .03 * t, 2.2 + .22 * t, 900, -.16, HY - 30


def near(T):
    d, el, az, f, roll, cy = shot(T); cam = cam_at(d, el, az); R = look(cam, (0, 0, 0), roll=roll); k = min(Q, 1.5); w, h = int(W * k), int(H * k); out = np.zeros((h, w, 3), np.float32)
    D = np.array([6.02, 620., 3., 1.0])
    trace1(w, h, f * k, HX * k, cy * k, cam, R, AXIS, D, 9. * T, SKY, NOISE, .9, out)
    if k != Q: out = np.maximum(cv2.resize(out, (QW, QH), interpolation=cv2.INTER_CUBIC), 0)
    ex = .62 if T < T_TRIP else interp(T, [T_DISC, T_HOLE, T_HOLE + 4, T_GROW, T_LIGHT], [1.5, .95, .58, .58, .60])
    img = bloom(out * ex, .7)
    if T >= T_GROW:                                      # darker behind the time bar
        img = img * (1 - .80 * np.clip((_yy - 1290) / 120, 0, 1) * ss((T - T_GROW) / .6))[..., None]
    if T_DISC <= T < T_HOLE:                             # the middle is so bright from far away that it dazzles
        a = 1 - ss((T - T_DISC) / 4.5); img = img + glare(1.5 * a + .02, 1.0) * (a > 0)
    return img


# ---------- a dazzling point ----------
_r = np.hypot(_xx + 540 - HX, _yy - HY); _dx, _dy = _xx + 540 - HX, _yy - HY
_c45 = [(math.cos(a), math.sin(a)) for a in (.28, .28 + math.pi / 2)]
_rays = sum(np.exp(-np.abs(-_dx * s + _dy * c) / (1.0 + .010 * np.abs(_dx * c + _dy * s))) * np.exp(-np.abs(_dx * c + _dy * s) / 150) for c, s in _c45).astype(np.float32)
_halo = (.55 * np.exp(-_r / 30) + .16 * np.exp(-_r / 110) + .055 * np.exp(-_r / 330)).astype(np.float32)
_core = np.exp(-(_r / 9.0) ** 2).astype(np.float32)
GC = np.array([.72, .86, 1.12], np.float32)


def glare(a, sz=1.0, col=GC):
    return ((a * (9 * _core + 2.2 * _halo) + .9 * a * _rays)[..., None] * col).astype(np.float32)


# ---------- flying in through the lit clouds of the young galaxy ----------
def make_clouds():
    o = []
    for i in range(5):
        n = br.fbm(1400, 1400, 4, 4, 8, 50 + i, .58); m = br.fbm(1400, 1400, 7, 7, 7, 70 + i, .6); y, x = np.mgrid[-1:1:1400j, -1:1:1400j]; r = np.hypot(x, y)
        ridged = 1 - np.abs(2 * m - 1) ** .8
        a = np.clip(2.9 * n - 1.25 + .35 * (ridged - .5), 0, 1) ** 1.25 * np.clip((r - .10) / .30, 0, 1) * np.clip((1 - r) / .28, 0, 1)
        gy, gx = np.gradient(cv2.GaussianBlur(a, (0, 0), 3)); lit = np.clip((gx * x + gy * y) / (r + .05) * 55, -.3, 1.6)          # bright rims on the side facing the light
        tint = np.clip(3 * (m - .42), 0, 1); o.append(np.stack([a, lit, tint], -1))
    return np.array(o, np.float32)


CLOUDS = cached("clouds2", make_clouds)


def clouds(T, img, t0, rate, bright, dens=1.0):
    k = .5 * Q; w, h = int(W * k), int(H * k); acc = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA) * 0; tr = np.ones((h, w, 1), np.float32); N = 9; L = []
    for i in range(N):
        u = (i / N + rate * (T - t0)) % 1.0; L.append((u, i))
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); rr = np.hypot(x / k - HX, y / k - HY)[..., None]
    for u, i in sorted(L, reverse=True):                  # nearest first
        s = .55 * math.exp(2.9 * u); a_ = ss(u / .25) * ss((1 - u) / .22) * dens; th = 2.4 * i; c, sn = math.cos(th) / s, math.sin(th) / s; z = 700 / k / 620
        M = np.array([[c * z, -sn * z, 700 - z * (c * HX * k - sn * HY * k)], [sn * z, c * z, 700 - z * (sn * HX * k + c * HY * k)]], np.float32)
        tx = cv2.warpAffine(np.asarray(CLOUDS[i % 5]), M, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0)
        a = tx[..., :1] * a_; lit = tx[..., 1:2]; ti = tx[..., 2:3]; fall = 1.9 * bright * (.20 + 1.6 * np.exp(-rr / 340)) * (.30 + 1.15 * np.maximum(lit, -.2))
        col = (1 - ti) * np.array([.80, .36, .20], np.float32) + ti * np.array([.20, .52, .80], np.float32)
        acc += tr * a * fall * col; tr *= 1 - .72 * a
    return img * cv2.resize(tr, (QW, QH), interpolation=cv2.INTER_CUBIC)[..., None] + np.maximum(cv2.resize(acc, (QW, QH), interpolation=cv2.INTER_CUBIC), 0)


def sky(T, f, az, gain=1.0):
    out = np.zeros((QH, QW, 3), np.float32); R = look((0, 0, 0), (math.cos(az), .28, math.sin(az)), roll=.3)
    br.trace(QW, QH, f * Q, HX * Q, HY * Q, np.zeros(3), R, FAR, -FAR, AXIS, AXIS, NO, NO, 0., SKY, NOISE, gain, out); return out


def dist(T):
    """Light-years to go."""
    if T < T_IRON: return interp(T, [T_FAR, T_FAR + .8, T_IRON - 1.2, T_IRON], [14, 14, 12.5, 6])
    return interp(T, [T_IRON, T_IRON + .8, T_DISC - .4, T_DISC], [.62, .5, .48, .30])


def far(T):
    img = sky(T, 900 + 14 * (T - T_FAR), 2.2, 1.0) * .8; a = .55 + .30 * ss((T - T_FAR) / 6.5)
    return bloom(clouds(T, img, T_FAR, .055, .62) , .6) + glare(a)


# ---------- a block of iron in that light ----------
@njit(fastmath=True, cache=True)
def sdf(x, y, z, m, t):
    b = .52; qx = abs(x) - b + .05; qy = abs(y) - b + .05; qz = abs(z) - b + .05
    c = math.sqrt(max(qx, 0.) ** 2 + max(qy, 0.) ** 2 + max(qz, 0.) ** 2) + min(max(qx, qy, qz), 0.) - .05
    r = math.sqrt(x * x + y * y + z * z); w = .045 * m * (math.sin(4.1 * x + 2.3 * t) + math.sin(3.7 * y - 1.9 * t) + math.sin(4.6 * z + 2.7 * t)) * .5
    return c * (1 - m) + (r - .645 + w) * m


@njit(fastmath=True, cache=True)
def iron(w, h, f, cx, cy, R, m, t, Lx, Ly, Lz, noise, out):
    nh, nw = noise.shape
    for j in range(h):
        for i in range(w):
            a = (i + .5 - cx) / f; b = -(j + .5 - cy) / f; l = 1 / math.sqrt(a * a + b * b + 1); a *= l; b *= l; c = l; D = 4.0
            tm = c * D; q = D * D - tm * tm
            if q > 1.0: continue
            s = tm - math.sqrt(1.0 - q); hit = False; mn = 9.
            for k in range(70):
                x = a * s; y = b * s; z = c * s - D
                X = R[0, 0] * x + R[0, 1] * y + R[0, 2] * z; Y = R[1, 0] * x + R[1, 1] * y + R[1, 2] * z; Z = R[2, 0] * x + R[2, 1] * y + R[2, 2] * z
                d = sdf(X, Y, Z, m, t); mn = min(mn, d / s)
                if d < .0008: hit = True; break
                s += d * .85
                if s > 5.2: break
            al = 1. if hit else max(0., 1 - mn * f)
            if al <= 0: continue
            e = .002; g0 = sdf(X, Y, Z, m, t); nx = sdf(X + e, Y, Z, m, t) - g0; ny = sdf(X, Y + e, Z, m, t) - g0; nz = sdf(X, Y, Z + e, m, t) - g0
            u = X + .7 * Z; v = Y + .4 * Z; n1 = noise[int(abs(v + 3) * 310) % nh, int(abs(u + 3) * 420) % nw]; n2 = noise[int(abs(u + 3) * 95) % nh, int(abs(v + 3) * 130) % nw]
            p = 1 / (math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-12); nx *= p; ny *= p; nz *= p
            Nx = R[0, 0] * nx + R[1, 0] * ny + R[2, 0] * nz; Ny = R[0, 1] * nx + R[1, 1] * ny + R[2, 1] * nz; Nz = R[0, 2] * nx + R[1, 2] * ny + R[2, 2] * nz
            df = max(Nx * Lx + Ny * Ly + Nz * Lz, 0.); nv = -(Nx * a + Ny * b + Nz * c); rx = a + 2 * nv * Nx; ry = b + 2 * nv * Ny; rz = c + 2 * nv * Nz
            sp = max(rx * Lx + ry * Ly + rz * Lz, 0.) ** (18 + 50 * m); fr = (1 - min(max(nv, 0.), 1.)) ** 3
            out[j, i, 0] = df; out[j, i, 1] = sp + .6 * fr * max(Lz * .5 + .5, 0.); out[j, i, 2] = .5 * n1 + .5 * n2; out[j, i, 3] = al; out[j, i, 4] = max(nv, 0.)


def iron_scene(T):
    t = T - T_IRON; img = sky(T, 980 + 20 * t, 2.2, .55) * .7; img = bloom(clouds(T, img, T_FAR, .055, 1.0, .8), .6) + glare(1.25 + .1 * t)
    K = interp(t, [0, .9, 2.9, 5.2], [500, 900, 1811, 2090]); m = ss((K - 1790) / 230); cx, cy = 560 + 8 * math.sin(.5 * t), 1290 + 10 * math.sin(.7 * t + 1)
    a, b = .55 + .38 * t, .50 + .22 * t; ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    R = np.array([[1, 0, 0], [0, cb, -sb], [0, sb, cb]]) @ np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]]); L = np.array([-.22, .74, .30]); L /= np.linalg.norm(L)
    k = Q; x0, x1, y0, y1 = int((cx - 330) * k), int((cx + 330) * k), int((cy - 330) * k), int((cy + 330) * k); o = np.zeros((y1 - y0, x1 - x0, 5), np.float32)
    iron(x1 - x0, y1 - y0, 1020. * k, cx * k - x0, cy * k - y0, R, m, 1.5 * t, *L, NOISE, o)
    al = o[..., 3:4]; n = o[..., 2:3]; e = clamp((K - 800) / 1290) ** 1.5; hot = np.clip(e * (1 + .07 * n * (1 - .75 * m)) * (.42 + .50 * o[..., 4:5] ** .8) * (1 + .30 * o[..., :1]), 0, 2)
    em = np.concatenate([1.55 * hot ** .95, .78 * hot ** 1.6, .50 * hot ** 2.4], -1)
    base = (.030 * (1 + .2 * n) + .05 * o[..., 4:5] + (.34 * (1 + .10 * n)) * o[..., :1] + (.9 + 1.3 * m) * o[..., 1:2]) * np.array([.72, .80, .95], np.float32) * (1 - .25 * e)
    add = np.zeros_like(img); reg = img[y0:y1, x0:x1]; add[y0:y1, x0:x1] = em * al; img[y0:y1, x0:x1] = reg * (1 - al) + (base + em) * al
    s = cv2.resize(add, (QW // 8, QH // 8), interpolation=cv2.INTER_AREA); g = .22 * cv2.GaussianBlur(s, (0, 0), 5 * Q) + .25 * cv2.GaussianBlur(s, (0, 0), 16 * Q)
    return img + cv2.resize(g, (QW, QH), interpolation=cv2.INTER_LINEAR)


# ---------- between the galaxies ----------
def make_galaxies():
    o = []; r0 = np.random.default_rng(8); y, x = np.mgrid[-1:1:384j, -1:1:384j].astype(np.float32)
    for i in range(12):
        inc = r0.uniform(.28, .95); pa = r0.uniform(0, math.pi); X = x * math.cos(pa) + y * math.sin(pa); Y = (-x * math.sin(pa) + y * math.cos(pa)) / inc; r = np.hypot(X, Y) + 1e-4; ph = np.arctan2(Y, X); ed = np.clip((1 - np.hypot(x, y)) / .25, 0, 1)
        n = br.fbm(384, 384, 9, 9, 6, 90 + i, .62)
        if i % 4 == 3:
            Y = Y * inc / max(inc, .7); r = np.hypot(X, Y) + .004; g = (.030 / (r + .035) ** 1.5 * np.exp(-r * 3.2))[..., None] * np.array([1, .80, .58])
        else:
            arm = .5 + .5 * np.cos(2 * ph - 5.2 * np.log(r + .06) * (1 if i % 2 else -1) + 2.2 * (n - .5)); arm = arm ** 2.2; disk = np.exp(-r * 4.2)
            blue = (disk * (.12 + 1.25 * arm) * (.25 + 1.5 * np.clip(2.2 * n - .6, 0, 1.4)))[..., None] * np.array([.50, .68, 1.0]); bul = (.055 / (r + .06) ** 1.3 * np.exp(-r * 8))[..., None] * np.array([1, .78, .52]); g = .9 * blue + bul
        o.append(g * ed[..., None])
    return np.array(o, np.float32)


GAL = cached("gal", make_galaxies); _g = np.random.default_rng(21); NG = 760
GP = np.stack([_g.uniform(-1, 1, NG) * 9, _g.uniform(-1, 1, NG) * 14, _g.uniform(0, 60, NG), _g.uniform(.45, 1.25, NG) ** 1.5, _g.integers(0, 12, NG)], -1); GP = GP[np.hypot(GP[:, 0], GP[:, 1]) > .55]


def galaxies(trav, blur=0.0):
    """Fly along the line of sight; trav = how far you have come. Galaxies drift past on all sides."""
    img = np.zeros((QH, QW, 3), np.float32); f = 1000 * Q
    for gx, gy, gz, sz, k in GP:
        z = (gz - trav) % 60
        if z < .9: continue
        fade = ss((z - .9) / 1.5) * ss((60 - z) / 14); R = f * sz * .55 / z; x = HX * Q + f * gx / z; y = HY * Q + f * gy / z
        if x < -R or x > QW + R or y < -R or y > QH + R: continue
        n = max(int(2 * R), 3); x0 = x - n / 2; y0 = y - n / 2; ix, iy = math.floor(x0), math.floor(y0); M = np.array([[n / 384, 0, x0 - ix], [0, n / 384, y0 - iy]], np.float32)
        src = np.asarray(GAL[int(k)]); q = 384
        while q > 2.2 * n and q > 24: q //= 2
        if q < 384: src = cv2.resize(src, (q, q), interpolation=cv2.INTER_AREA); M[0, 0] = M[1, 1] = n / q
        a0, b0, a1, b1 = max(ix, 0), max(iy, 0), min(ix + n + 1, QW), min(iy + n + 1, QH)
        if a1 <= a0 or b1 <= b0: continue
        M[0, 2] -= a0 - ix; M[1, 2] -= b0 - iy
        img[b0:b1, a0:a1] += cv2.warpAffine(src, M, (a1 - a0, b1 - b0), flags=cv2.INTER_LINEAR) * (3.0 * fade)
    return img


def stretch_colour(s):
    """Colour of the quasar's light when space has stretched it s times (1 to 9.1): blue-white, white, orange, deep red."""
    k = [1, 1.8, 3.2, 5.5, 9.2]; c = [(.72, .86, 1.12), (1.0, .95, .86), (1.05, .66, .34), (1.0, .32, .14), (.85, .14, .07)]
    return np.array([np.interp(s, k, [q[i] for q in c]) for i in range(3)], np.float32)


def trip(T):                                             # flying in: from our side, across the universe, toward a red dot that turns blue
    t = (T - T_TRIP) / (T_FAR - T_TRIP); img = galaxies(4 + 46 * (.35 * t + .65 * t ** 2.2)); s = lerp(9.1, 1.0, ss(t * 1.05)); return bloom(img, .8) + glare(.05 + .5 * ss(t) ** 2.5, 1, stretch_colour(s))


def light_frac(T):
    return ss((T - T_LIGHT - .4) / (T_END - T_LIGHT - 2.0))


def light_out(T):                                        # with the light, looking back at the quasar
    t = light_frac(T); img = galaxies(58 - 50 * t) * (1 - .72 * np.exp(-((_yy - 1445) / 75) ** 4) - .5 * np.exp(-((_yy - 1600) / 40) ** 4))[..., None]
    img *= np.clip((_r - 20) / 50, .15, 1)[..., None]; return bloom(img, .8) + glare(.60 * (1 - t) ** 2 + .075, 1, stretch_colour(lerp(1, 9.1, t)))


# ---------- next time: a star diving past the Milky Way's black hole (illustration) ----------
def star_path(t):
    a = lerp(-2.5, 1.9, clamp(t / 6.0) ** .9); p = 330.0; r = p / (1 + .93 * math.cos(a * .93)); return 540 + r * math.sin(a) * 1.0 + 20, 1010 + .50 * r * math.cos(a) + .25 * r * math.sin(a)


def next_star(T):
    t = T - T_END; cam = cam_at(95, .30, 4.1 + .012 * t); out = np.zeros((QH, QW, 3), np.float32); D = np.array([5.0, 17., 0., .16])
    br.trace(QW, QH, 1050 * Q, 540 * Q, 1010 * Q, cam, look(cam, (0, 0, 0), roll=.12), np.zeros(3), FAR, AXIS, AXIS, D, NO, 5 * T, SKY, NOISE, 1.7, out); img = bloom(out)
    k = .5 * Q; lay = np.zeros((int(H * k), int(W * k), 3), np.float32); P = [star_path(t - .012 * i) for i in range(70)]
    for i in range(69, 0, -1):
        w = (1 - i / 70) ** 1.8; cv2.line(lay, tuple(int(v * k * 16) for v in P[i]), tuple(int(v * k * 16) for v in P[i - 1]), (.9 * w, .72 * w, .42 * w), max(1, int(7 * k * w + 1)), cv2.LINE_AA, 4)
    lay = cv2.GaussianBlur(lay, (0, 0), 1.6 * Q); img = img + 1.2 * cv2.resize(lay, (QW, QH), interpolation=cv2.INTER_LINEAR)
    r = np.hypot(_xx + 540 - P[0][0], _yy - P[0][1]); return img + ((5 * np.exp(-(r / 15) ** 2) + .8 * np.exp(-r / 26) + .18 * np.exp(-r / 110))[..., None] * np.array([1.0, .88, .66], np.float32)).astype(np.float32)


def picture(T):
    if T < T_TRIP: img = near(T)
    elif T < T_FAR: img = trip(T)
    elif T < T_IRON: img = far(T)
    elif T < T_DISC: img = iron_scene(T)
    elif T < T_LIGHT: img = near(T)
    elif T < T_END: img = light_out(T)
    else: img = next_star(T)
    return 1 - np.exp(-1.45 * np.maximum(img, 0))


def backdrop(T):
    a = 1.0
    for x in (T_TRIP, T_GROW, T_LIGHT, T_END):
        a = min(a, ss(abs(T - x) / .22))
    img = np.clip(np.nan_to_num(picture(T)), 0, 1)
    for x in (T_FAR, T_IRON, T_DISC):                     # arriving somewhere: a short flash of its light instead of a dark cut
        q = math.exp(-(abs(T - x) / .16) ** 1.5); img = img + (np.array([.80, .90, 1.0], np.float32) - img) * .92 * q
    img = img * a * _vg; img = np.clip(img + .10 * (img - .5) * img * (1 - img) * 4, 0, 1)
    g = np.random.default_rng(int(T * 997)).normal(0, .5, (QH, QW, 1)).astype(np.float32)               # hides banding
    return Image.fromarray(np.clip(255 * img + g + .5, 0, 255).astype(np.uint8))


# ---------- labels ----------
CUR = None


def note(texts, s, a):
    texts.append((label_sprite(s, size=25, fill=(190, 196, 212)), 540, 1600, a * .9))


def lab_near(d, T, texts):
    note(texts, "computed view · seen through a very dark filter", win(T, -1, T_TRIP, .2, .3))
    note(texts, "illustration", win(T, T_TRIP, T_FAR, .35, .3)); note(texts, "clouds are an illustration · brightness calculated", win(T, T_FAR, T_IRON, .35, .3))
    note(texts, "calculated: bare iron would reach about 1,800 °C here", win(T, T_IRON, T_DISC, .35, .3)); note(texts, "computed view · dark filter · about 2 Suns a year is an estimate", win(T, T_DISC, T_HOLE, .35, .3))
    note(texts, "computed view · orbits to scale for 360 million Suns", win(T, T_HOLE, T_GROW, .35, .3)); note(texts, "computed view · dark filter", win(T, T_GROW, T_LIGHT, .35, .3))
    note(texts, "illustration · the expanding universe stretches blue light to infrared", win(T, T_LIGHT, T_END, .35, .3)); note(texts, "illustration", win(T, T_END, DUR + 9, .35, .1))


def lab_orbits(d, T, texts):
    a = win(T, T_HOLE + 2.9, T_GROW, .8, .3)
    if a <= .004: return
    dd, el, az, f, roll, cy = shot(T); u = f / math.sqrt(dd * dd - 27) / 3.554; k = ss((T - T_HOLE - 2.9) / 1.2)     # layout px per au
    R = 5.2 * u * (.6 + .4 * k); circ(d, HX, cy, R, outline=rgba(GOLD, a), width=3.2); circ(d, HX, cy, 4.5, fill=rgba((255, 236, 170), a))
    an = 1.3 * T; circ(d, HX + R * math.cos(an), cy + R * math.sin(an), 7.5, fill=rgba((235, 200, 160), a))
    texts.append((label_sprite("Jupiter's orbit", size=30, fill=GOLD), HX, cy + R + 30, a)); texts.append((label_sprite("Sun", size=24, fill=(255, 236, 170)), HX, cy - 24, a))


BX0, BX1, BY = 130, 930, 1440
def lab_bar(d, T, texts):
    """The history of the universe: 0 to 13.8 billion years."""
    a = win(T, T_GROW + .5, T_END, .5, .3)
    if a <= .004: return
    x = lambda g: BX0 + (BX1 - BX0) * g / 13.8; q = x(.63); rect(d, BX0, BY - 5, BX1, BY + 5, fill=rgba((120, 130, 160), .55 * a))
    u = .63 + 13.17 * light_frac(T) if T > T_LIGHT else .63 * ss((T - T_GROW - .8) / 1.2); rect(d, BX0, BY - 5, x(u), BY + 5, fill=rgba(GOLD, a)); circ(d, x(u), BY, 11, fill=rgba((255, 236, 190), a))
    s = lambda t, X, Y, al, c=(215, 222, 240): texts.append((label_sprite(t, size=27, fill=c), X, Y, al))
    s("Big Bang", BX0 + 30, BY + 42, a); s("today", BX1 - 20, BY + 42, a)
    b = a * ss((T - T_GROW - 1.6) / .5) * (1 - ss((T - T_LIGHT) / .5)); s("the quasar, as we see it", q + 128, BY - 46, b, GOLD)
    b = a * ss((u - 9.0) / .6); rect(d, x(9.26) - 2, BY - 20, x(9.26) + 2, BY + 20, fill=rgba(CYAN, b)); s("Earth forms", x(9.26), BY - 48, b, CYAN)


def lab_dot(d, T, texts):
    a = win(T, T_END - 2.0, T_END, .5, .3)
    circ(d, HX, HY, 46, outline=rgba(WHITE, .75 * a), width=2.5)
    if a > .004: texts.append((label_sprite("what Euclid found", size=30), HX, HY + 84, a))


def lab_end(d, T, texts):
    texts.append((label_sprite("Subscribe to come along", POP, 48, WHITE), 540, 1510, win(T, T_END + .5, DUR + 9, .4, .1)))


SCENES = tuple((lambda f: (lambda img, d, T, texts: f(d, T, texts)))(f) for f in (lab_near, lab_orbits, lab_bar, lab_dot, lab_end))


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


