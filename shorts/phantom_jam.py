#!/usr/bin/env python3
"""Why traffic jams appear out of nowhere. Planck to Parsec #39. A computed simulation.
22 cars on a 230 m ring road, as in Sugiyama et al., New J. Phys. 10, 033001 (2008). Each driver follows one rule
(optimal-velocity model with relative speed, Bando et al. 1995 type):
  acceleration = K (V(gap) - v) + LAM (v_ahead - v),  V(h) = VM (tanh(B(h-HC)) + tanh(B HC)) / (1 + tanh(B HC))
Parameters were tuned to resemble the experiment (start about 30 km/h, free cars about 40 km/h, jam moving backward at
about 20 km/h). This model gives 28, 42 and 19 km/h. All cars start equal; car 0 brakes at 2 m/s^2 for 1.5 s.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 46.0            # layout units; output is W*S x H*S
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
    (0.0, 4.5, "NO CRASH. NO ROADWORKS.", "Nothing is | *blocking this road*"),
    (4.5, 10.0, "22 CARS", "Same speed, | *same spacing*"),
    (10.0, 16.0, "ONE SMALL MISTAKE", "One driver | *taps the brakes*"),
    (16.0, 23.0, "THE RIPPLE GROWS", "Each car brakes | *a little harder*"),
    (23.0, 30.0, "NOW WATCH THE JAM", "Cars go forward. | The jam goes *backward*"),
    (30.0, 36.5, "JAPAN, 2008: 22 REAL CARS", "A jam formed | *all by itself*"),
    (36.5, 42.0, "STUCK, AND YOU CAN'T SEE WHY?", "You drove into | *a wave*"),
    (42.0, 46.0, "@question", "*Where is the worst* | *traffic you've ever* | *been stuck in?*"),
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



T_EVEN, T_TAP, T_GROW, T_BACK, T_REAL, T_PAY, T_Q = 4.5, 10.0, 16.0, 23.0, 30.0, 36.5, 42.0
TAU = 2 * math.pi

# ---------- traffic model ----------
NC, LR = 22, 230.0
VM, B_, HC, K_, LAM = 11.87, 0.388, 9.664, 1.337, 0.658
TAP0, TAP1 = 13.5, 15.0                                 # seconds: car 0 brakes
DTS = 0.1


def simulate(tmax=300.0, dt=0.02):
    V = lambda h: VM * (np.tanh(B_ * (h - HC)) + math.tanh(B_ * HC)) / (1 + math.tanh(B_ * HC))
    x = np.arange(NC) * LR / NC; v = np.full(NC, V(LR / NC)); X, U, A = [], [], []
    for i in range(int(tmax / dt)):
        t = i * dt
        h = (np.roll(x, -1) - x) % LR
        a = np.clip(K_ * (V(h) - v) + LAM * (np.roll(v, -1) - v), -6, 3)
        if TAP0 <= t < TAP1:
            a[0] = -2.0
        if i % int(round(DTS / dt)) == 0:
            X.append(x.copy()); U.append(v.copy()); A.append(a.copy())
        v = np.maximum(v + a * dt, 0); x = x + v * dt
    return np.array(X), np.array(U), np.array(A)


XS, VS, AS_ = simulate()


def state(t):
    u = min(max(t / DTS, 0), len(XS) - 1.001); i = int(u); f = u - i
    return tuple(M[i] * (1 - f) + M[i + 1] * f for M in (XS, VS, AS_))


_w = np.maximum(VS.max() - VS, 0) ** 3                  # jam position: centre of the slow cars, unwrapped
JAM = np.unwrap(np.angle((_w * np.exp(1j * TAU * XS / LR)).sum(1)))

# picture time -> simulated seconds, scene by scene
SEG = [(0.0, T_EVEN, 200.0, 214.0), (T_EVEN, T_TAP, 0.0, 11.0), (T_TAP, T_GROW, 11.0, 19.0), (T_GROW, T_BACK, 19.0, 62.0),
       (T_BACK, T_REAL, 62.0, 86.0), (T_REAL, T_PAY, 0.0, 130.0), (T_PAY, T_Q, 150.0, 163.0), (T_Q, 99.0, 163.0, 163.0 + 57 * 2.4)]


def sim_t(T):
    for a, b, s0, s1 in SEG:
        if T < b:
            u = (T - a) / (b - a)
            if a == T_GROW:                              # ease from real time into fast forward
                u = 0.35 * u + 0.65 * u * u if u < 1 else u
            return lerp(s0, s1, u)
    return 170.0


# ---------- 3D scene ----------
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



U = 10.0                                                # scene units per metre
RR = LR / TAU * U                                       # ring radius (driving line)
LIGHT = np.array([-0.45, 0.8, 0.4]); LIGHT /= np.linalg.norm(LIGHT)
_cs = np.array([0, 10, 22, 30, 42.0])
_cc = np.array([[255, 48, 48], [255, 112, 40], [250, 200, 70], [150, 215, 95], [70, 215, 160]], float)


def speed_col(v):
    return tuple(float(np.interp(v * 3.6, _cs, _cc[:, i])) for i in range(3))


def on_ring(x, r=RR, y=0.0):
    th = x / LR * TAU
    return np.array([r * math.cos(th), y, -r * math.sin(th)])


def poly(d, pts, col, a):
    if a > 0.004:
        d.d.polygon([float(c) * S for x, y in pts for c in (x, y)], aggdraw.Brush(tuple(int(clamp(c, 0, 255)) for c in col), int(255 * clamp(a))))


def quad(d, cam, P, col, a):
    poly(d, [cam.proj(p)[:2] for p in P], col, a)


def camera(T):
    yaw = 0.10 * math.sin(0.21 * T) - 0.05
    q = ss((T - T_TAP) / 1.5) * (1 - ss((T - T_GROW - 0.2) / 1.9)) if T_EVEN < T < T_BACK else 0.0
    f = 1430 * (4.1 ** q)
    tgt = np.zeros(3)
    if q > 0:
        x = state(sim_t(T))[0][0]
        w = (1 - 4.1 ** -q) / (1 - 1 / 4.1)              # keeps the target steady while zooming
        tgt = on_ring(x - 9.0) * w
    return Cam(yaw, 0.98, 1500, cy=1040, f=f, target=tgt)


_tr = np.random.default_rng(8)
TREES = []
while len(TREES) < 30:
    r, th = _tr.uniform(465, 640), _tr.uniform(0, TAU)
    p = np.array([r * math.cos(th), 0, -r * math.sin(th)])
    if all(np.linalg.norm(p - q) > 60 for q, _ in TREES):
        TREES.append((p, _tr.uniform(15, 25)))


def ground(d, cam, a, speeds=None, xs=None):
    for k, r in enumerate((660, 600, 540)):
        quad(d, cam, [on_ring(LR * i / 72, r) for i in range(72)], (17, 38 + 3 * k, 40), 0.33 * a)
    n = 120
    for r0, r1, col in ((RR + 34, RR - 34, (46, 50, 62)),):
        for i in range(n):
            x0, x1 = LR * i / n, LR * (i + 1.04) / n
            quad(d, cam, [on_ring(x0, r0), on_ring(x1, r0), on_ring(x1, r1), on_ring(x0, r1)], col, a)
    for r in (RR + 31, RR - 31):
        pts = [cam.proj(on_ring(LR * i / n, r))[:2] for i in range(n + 1)]
        line(d, pts, rgba((205, 210, 220), 0.75 * a), 2.2 * cam.f / 1430)
    if xs is not None:                                   # glowing strip: local speed of the traffic
        o = np.argsort(xs % LR); px = (xs % LR)[o]; pv = speeds[o]
        px = np.concatenate([[px[-1] - LR], px, [px[0] + LR]]); pv = np.concatenate([[pv[-1]], pv, [pv[0]]])
        m = 180
        for i in range(m):
            x0, x1 = LR * i / m, LR * (i + 1.05) / m
            v = float(np.interp((x0 + x1) / 2, px, pv)); c = speed_col(v)
            quad(d, cam, [on_ring(x0, RR + 62), on_ring(x1, RR + 62), on_ring(x1, RR + 42), on_ring(x0, RR + 42)],
                 tuple(k * (0.36 + 0.30 * (1 - min(v / 8, 1))) for k in c), a)


def draw_tree(d, cam, p, s, a):
    x, y, z = cam.proj(p + np.array([0, s * 1.3, 0])); r = cam.f * s / z
    gx, gy, _ = cam.proj(p)
    line(d, [(gx, gy), (x, y)], rgba((70, 52, 40), a), r * 0.28)
    for k, c in ((1.0, (22, 66, 52)), (0.74, (32, 88, 66)), (0.42, (48, 112, 82))):
        circ(d, x - r * (1 - k) * 0.45, y - r * (1 - k) * 0.5, r * k, fill=rgba(c, a))


def draw_car(d, cam, x, v, acc, a, col=None):
    c = np.array(col if col else speed_col(v))
    th = x / LR * TAU
    fw = np.array([-math.sin(th), 0, -math.cos(th)]); rt = np.array([math.cos(th), 0, -math.sin(th)]); up = np.array([0, 1.0, 0])
    o = on_ring(x)
    P = lambda l, w, h: o + fw * l + rt * w + up * h
    quad(d, cam, [P(-23, -11, 0), P(23, -11, 0), P(23, 11, 0), P(-23, 11, 0)], (8, 9, 14), 0.75 * a)
    F = []

    def box(l0, l1, w, h0, L0, L1, W, h1, cols):
        b = [P(l0, -w, h0), P(l1, -w, h0), P(l1, w, h0), P(l0, w, h0)]
        t = [P(L0, -W, h1), P(L1, -W, h1), P(L1, W, h1), P(L0, W, h1)]
        for q, nrm, cc in (([b[0], b[1], t[1], t[0]], -rt, cols[0]), ([b[2], b[3], t[3], t[2]], rt, cols[0]),
                           ([b[1], b[2], t[2], t[1]], fw, cols[1]), ([b[3], b[0], t[0], t[3]], -fw, cols[1]), (t, up, cols[2])):
            F.append((q, nrm, np.array(cc, float)))
    glass = (30, 42, 62)
    box(-21.5, 21.5, 9, 2.5, -21, 20.5, 8.6, 8.5, (c, c, c))
    nb = len(F)
    box(-15, 8, 8, 8.5, -11, 2.5, 6.6, 14, (glass, glass, c))
    for part in (F[:nb], F[nb:]):                        # body first, then the cabin on top of it
        for q, nrm, cc in sorted(part, key=lambda f: -np.mean([cam.proj(p)[2] for p in f[0]])):
            if (cam.M @ nrm)[2] < -0.05:
                continue
            quad(d, cam, q, cc * (0.34 + 0.72 * max(float(nrm @ LIGHT), 0)), a)
    brake = clamp((-acc - 0.35) / 1.2) if v > 0.3 else 0.8
    for w in (-6, 6):
        x_, y_, z = cam.proj(P(-21.6, w, 6.5)); r = cam.f * 2.0 / z
        if brake > 0.02:
            circ(d, x_, y_, r * 3.6, fill=rgba((255, 40, 40), 0.28 * brake * a))
        circ(d, x_, y_, r, fill=rgba((255, 60, 50) if brake > 0.05 else (120, 24, 28), a))
        x_, y_, z = cam.proj(P(21.2, w, 6)); circ(d, x_, y_, r * 0.8, fill=rgba((255, 250, 220), 0.9 * a))


def draw_ring(d, T, a, hot=None, gold=None, strip=True):
    cam = camera(T); xs, vs, acc = state(sim_t(T))
    ground(d, cam, a, vs if strip else None, xs if strip else None)
    items = [(cam.proj(p)[2], "t", p, s) for p, s in TREES] + [(cam.proj(on_ring(x))[2], "c", i, x) for i, x in enumerate(xs)]
    for z, k, p, s in sorted(items, key=lambda it: -it[0]):
        if k == "t":
            draw_tree(d, cam, p, s, a)
        else:
            draw_car(d, cam, s, vs[p], acc[p], a, col=(255, 255, 255) if p == gold else None)
    return cam, xs, vs, acc


def legend(texts, d, a, y=1500):
    if os.environ.get("PS_COVER"):
        return
    for i in range(50):
        rect(d, 390 + 6 * i, y - 9, 397 + 6 * i, y + 9, fill=rgba(tuple(int(0.75 * c) for c in speed_col(42 / 3.6 * i / 49)), a))
    texts.append((label_sprite("stopped", POP, 28, WHITE), 310, y, a))
    texts.append((label_sprite("40 km/h", POP, 28, WHITE), 768, y, a))


def clock(texts, T, a, y=1030):
    t = sim_t(T)
    texts.append((label_sprite(f"{int(t) // 60}:{int(t) % 60:02d}", POP, 60, WHITE), 540, y, a))


def shade_top(d, a):
    """Darken the caption area while the camera is close, so the text stays readable."""
    if a > 0.004:
        h = 720 * S
        g = np.array([255 * a * (1 - ss((y / h - 0.62) / 0.38)) for y in range(h)], np.uint8)
        CUR.paste(Image.new("RGB", (W * S, h), (4, 7, 20)), (0, 0), Image.fromarray(np.repeat(g[:, None], W * S, 1), "L"))


def arc_arrow(d, cam, x0, x1, r, col, a, w=9):
    n = 30
    P = [cam.proj(on_ring(lerp(x0, x1, i / n), r))[:2] for i in range(n + 1)]
    line(d, P, rgba(col, a), w)
    (xa, ya), (xb, yb) = P[-3], P[-1]
    an = math.atan2(yb - ya, xb - xa)
    for s in (-1, 1):
        line(d, [(xb, yb), (xb - 30 * math.cos(an + s * .55), yb - 30 * math.sin(an + s * .55))], rgba(col, a), w)


def scene_hook(img, d, T, texts):
    a = win(T, -1.0, T_EVEN, 0.2, 0.3)
    if a <= 0.004:
        return
    draw_ring(d, T, a); legend(texts, d, a)
    texts.append((label_sprite("computer simulation", size=30, fill=GREY), 540, 1040, a))


def scene_ring(img, d, T, texts):
    a = win(T, T_EVEN, T_REAL, 0.35, 0.35)
    if a <= 0.004:
        return
    cam, xs, vs, acc = draw_ring(d, T, a)
    zoom = clamp((cam.f / 1430 - 1) / 3.1)
    legend(texts, d, a * (1 - clamp(zoom * 4)))
    shade_top(d, 0.8 * a * clamp(zoom * 1.6))
    ck = a * (1 - clamp(zoom * 4)) * (1 - ss((T - T_BACK) / 0.5))
    clock(texts, T, ck)
    b = win(T, T_EVEN + 0.6, T_TAP + 0.2, 0.4, 0.4)
    texts.append((label_sprite("28 km/h, every car", size=32, fill=GREY), 540, 1095, b))
    b = win(T, T_TAP + 1.5, T_TAP + 4.0, 0.3, 0.4)
    if b > 0.004:
        x, y, _ = cam.proj(on_ring(xs[0], RR, 14))
        texts.append((label_sprite("taps the brakes", POP, 38, RED), min(max(x, 260), 820), y - 80, b))
        line(d, [(x, y - 52), (x, y - 14)], rgba(RED, b), 5)
    b = win(T, T_BACK + 0.3, T_REAL, 0.5, 0.35)
    if b > 0.004:
        j = JAM[int(sim_t(T) / DTS)] * LR / TAU
        arc_arrow(d, cam, j + 12, j - 24, RR - 62, RED, b)
        arc_arrow(d, cam, j + 95, j + 131, RR - 62, (90, 225, 165), b)
        x, y, _ = cam.proj(on_ring(j - 6, RR - 135))
        texts.append((label_sprite("jam", POP, 40, RED), x, y, b))
        x, y, _ = cam.proj(on_ring(j + 113, RR - 135))
        texts.append((label_sprite("cars", POP, 40, (90, 225, 165)), x, y, b))
        texts.append((label_sprite("about 20 km/h", POP, 36, WHITE), 540, 1060, b * ss((T - T_BACK - 1.6) / 0.4)))
        texts.append((label_sprite("backward", size=32, fill=RED), 540, 1108, b * ss((T - T_BACK - 1.6) / 0.4)))


GX0, GX1, GY0, GY1 = 150, 930, 730, 1420


def scene_trace(img, d, T, texts):
    """Every line is one car: position across, time downward, colour = speed. The jam is the red band leaning left."""
    a = win(T, T_REAL, T_PAY, 0.35, 0.35)
    if a <= 0.004:
        return
    t = T - T_REAL
    TM = 130.0
    tt = TM * ss(clamp((t - 0.2) / 4.6)) if t < 4.8 else TM
    rect(d, GX0 - 14, GY0 - 14, GX1 + 14, GY1 + 14, fill=rgba((10, 14, 30), 0.9 * a), outline=rgba(GREY, 0.6 * a), width=3)
    st = 5
    n = int(tt / DTS)
    for c in range(NC):
        for i in range(0, n - st, st):
            x0, x1 = XS[i, c] % LR, XS[i + st, c] % LR
            if x1 < x0:
                continue
            v = VS[i, c]
            p = [(lerp(GX0, GX1, x / LR), lerp(GY0, GY1, k * DTS / TM)) for x, k in ((x0, i), (x1, i + st))]
            line(d, p, rgba(tuple(int(0.85 * k) for k in speed_col(v)), a), 3.2 if v > 3 else 5)
    texts.append((label_sprite("every line is one car", POP, 32, WHITE), 540, 690, a))
    texts.append((label_sprite("position across, time downward", size=28, fill=GREY), 540, 1465, a))
    texts.append((label_sprite("our simulation, tuned to match the experiment", size=25, fill=GREY), 540, 1510, a))
    b = a * ss((t - 4.0) / 0.5)
    k = int(95 / DTS); jx = (JAM[k] * LR / TAU) % LR
    x, y = lerp(GX0, GX1, jx / LR), lerp(GY0, GY1, 95 / TM)
    texts.append((label_sprite("the jam", POP, 40, WHITE), min(max(x + 150, 290), 800), y, b))


def pick_you():
    """The car that is moving freely at the start of the payoff scene and hits the jam about halfway through it."""
    i0, i1 = int(151.5 / DTS), int(161 / DTS)
    best = max(range(NC), key=lambda c: VS[i0, c] - VS[i1, c])
    return best


YOU = pick_you()


def scene_pay(img, d, T, texts):
    a = win(T, T_PAY, DUR + 9, 0.35, 0.1)
    if a <= 0.004:
        return
    cam, xs, vs, acc = draw_ring(d, T, a, gold=YOU if T < T_Q + 0.4 else None)
    b = a * (1 - ss((T - T_Q) / 0.4))
    x, y, _ = cam.proj(on_ring(xs[YOU], RR, 14))
    line(d, [(x, y - 60), (x, y - 16)], rgba(WHITE, b), 6)
    for s in (-1, 1):
        line(d, [(x, y - 16), (x + s * 14, y - 32)], rgba(WHITE, b), 6)
    texts.append((label_sprite("you", POP, 44, WHITE), x, y - 92, b))
    legend(texts, d, a)


SCENES = (scene_hook, scene_ring, scene_trace, scene_pay)


# ---------- frame ----------
def frame(T):
    global CUR
    img = BG.copy()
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

