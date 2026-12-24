#!/usr/bin/env python3
"""Peeling sticky tape can make X-rays. Planck to Parsec #36.
Camara, Escobar, Hird, Putterman, Nature 455, 1089 (2008): tape unrolled in a vacuum emits short X-ray pulses, strong
enough to image a finger. Peeling separates charge; electrons cross the gap and give off X-rays on impact. In air there
are no X-rays (NPR interview with Escobar; C&EN; Science News). Peeling in the dark gives a faint glow (triboluminescence).
All pictures are illustrations.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 42.0            # layout units; output is W*S x H*S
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
    (0.0, 4.0, "STICKY TAPE", "Peeling tape can | *make X-rays*"),
    (4.0, 9.0, "UCLA, 2008", "Unrolled inside | a *vacuum*"),
    (9.0, 15.0, "AS IT PEELS", "The *charge splits:* | plus and minus"),
    (15.0, 20.0, "THE JUMP", "*Electrons* leap | the gap and crash"),
    (20.0, 26.0, "X-RAYS", "Bright enough to | *image a finger*"),
    (26.0, 31.5, "AT YOUR DESK", "Safe: *no X-rays* | in air"),
    (31.5, 38.0, "TRY IT IN THE DARK", "Peel fast: a faint | *blue glow*"),
    (38.0, 42.0, "@question", "*Have you ever seen* | *tape glow in the dark?*"),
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



T_VAC, T_SPLIT, T_JUMP, T_XR, T_DESK, T_DARK, T_Q = 4.0, 9.0, 15.0, 20.0, 26.0, 31.5, 38.0
TAU = 2 * math.pi
BLUE, VIOLET, TAN, AMBER = (90, 160, 255), (190, 140, 255), (214, 178, 120), (232, 196, 120)
LIGHT = np.array([-0.45, 0.65, 0.62]); LIGHT /= np.linalg.norm(LIGHT)


class View:
    def __init__(self, yaw, pitch, cx=540, cy=1070, scale=1.0, dist=2200):
        a, b = math.cos(yaw), math.sin(yaw); c, s = math.cos(pitch), math.sin(pitch)
        self.M = np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) @ np.array([[a, 0, b], [0, 1, 0], [-b, 0, a]])
        self.cx, self.cy, self.sc, self.dist = cx, cy, scale, dist

    def p(self, v):
        q = self.M @ np.asarray(v, float); k = self.sc * self.dist / (self.dist - q[2])
        return self.cx + q[0] * k, self.cy - q[1] * k, q[2]


def poly(d, pts, col, a, edge=None, ew=1.0):
    flat = [float(c) * S for x, y in pts for c in (x, y)]
    if a <= 0.004:
        return
    args = [aggdraw.Brush(tuple(int(max(0, min(255, c))) for c in col), int(255 * clamp(a)))]
    if edge is not None:
        args.insert(0, aggdraw.Pen(edge, ew * S, int(255 * clamp(a))))
    d.d.polygon(flat, *args)


def shade(col, n, view, gloss=0.0):
    nv = view.M @ n; nv = nv / np.linalg.norm(nv)
    if nv[2] < 0:
        nv = -nv
    lam = max(float(nv @ LIGHT), 0.0)
    h = LIGHT + np.array([0, 0, 1.0]); h /= np.linalg.norm(h)
    sp = max(float(nv @ h), 0.0) ** 24 * gloss
    return tuple(c * (0.28 + 0.82 * lam) + 255 * sp for c in col)


R_OUT, R_IN, HW = 230.0, 120.0, 85.0


def draw_roll(d, view, spin, a):
    """Tape roll: axis along z. Faces are drawn back to front."""
    n = 72
    faces = []
    for i in range(n):
        t0, t1 = TAU * i / n + spin, TAU * (i + 1.03) / n + spin
        c0, s0, c1, s1 = math.cos(t0), math.sin(t0), math.cos(t1), math.sin(t1)
        nm = np.array([math.cos((t0 + t1) / 2), math.sin((t0 + t1) / 2), 0])
        band = 1.0 if (i % 24) > 1 else 0.86
        for R, sign, col, gl in ((R_OUT, 1, tuple(c * band for c in AMBER), 0.8), (R_IN, -1, (150, 115, 80), 0.1)):
            q = [(R * c0, R * s0, HW), (R * c1, R * s1, HW), (R * c1, R * s1, -HW), (R * c0, R * s0, -HW)]
            faces.append((q, shade(col, nm * sign, view, gl)))
        for z, sz in ((HW, 1), (-HW, -1)):
            for r0, r1, col in ((R_IN, R_IN + 22, (170, 130, 88)), (R_IN + 22, R_OUT, (205, 165, 90))):
                q = [(r0 * c0, r0 * s0, z), (r1 * c0, r1 * s0, z), (r1 * c1, r1 * s1, z), (r0 * c1, r0 * s1, z)]
                faces.append((q, shade(col, np.array([0, 0, sz]), view, 0.25)))
    out = []
    for q, col in faces:
        pr = [view.p(v) for v in q]
        out.append((sum(p[2] for p in pr) / 4, [(p[0], p[1]) for p in pr], col))
    for _, pts, col in sorted(out, key=lambda f: f[0]):
        poly(d, pts, col, a)


def strip_point(u, lift):
    """Strip leaving the top of the roll and curving up to the right. u in 0..1."""
    x = 470 * u
    y = R_OUT + lift * 250 * u ** 1.7
    return x, y


def draw_strip(d, view, a, lift=1.0, wob=0.0, T=0.0):
    n = 30
    for i in range(n):
        x0, y0 = strip_point(i / n, lift); x1, y1 = strip_point((i + 1.05) / n, lift)
        y0 += wob * math.sin(6 * T + i * 0.35) * i / n; y1 += wob * math.sin(6 * T + (i + 1) * 0.35) * (i + 1) / n
        nm = np.array([-(y1 - y0), x1 - x0, 0]); nm = nm / np.linalg.norm(nm)
        q = [(x0, y0, HW), (x1, y1, HW), (x1, y1, -HW), (x0, y0, -HW)]
        pr = [view.p(v) for v in q]
        poly(d, [(p[0], p[1]) for p in pr], shade((240, 215, 150), nm, view, 0.9), a * 0.82)
    for z in (HW, -HW):
        pts = [view.p((*strip_point(i / n, lift), z))[:2] for i in range(n + 1)]
        pts = [(x, y) for x, y in pts]
        line(d, pts, rgba((255, 240, 200), 0.7 * a), 2.5)


def glow(d, x, y, r, col, a):
    for k in range(7, 0, -1):
        circ(d, x, y, r * k / 3.0, fill=rgba(col, a * 0.09))
    circ(d, x, y, r * 0.35, fill=rgba(WHITE, a))


def burst(d, x, y, T, a, scale=1.0, n=14):
    """X-ray pulses: short violet rays that fly outward."""
    for k in range(3):
        u = (T * 1.7 + k / 3) % 1.0
        for i in range(n):
            an = TAU * i / n + k * 0.7 + int(T * 1.7 + k / 3) * 1.3
            r0, r1 = (40 + 330 * u) * scale, (100 + 360 * u) * scale
            pts = [(x + r * math.cos(an) + 7 * math.sin(r / 9) * -math.sin(an),
                    y + r * math.sin(an) + 7 * math.sin(r / 9) * math.cos(an)) for r in np.linspace(r0, r1, 16)]
            line(d, pts, rgba(VIOLET, a * (1 - u)), 6)
    glow(d, x, y, 55 * scale * (0.75 + 0.25 * abs(math.sin(23 * T))), VIOLET, a)


def peel_scene(d, T, a, view, spin, lift=1.0, wob=8.0):
    draw_roll(d, view, spin, a)
    draw_strip(d, view, a, lift, wob, T)
    return view.p((12, R_OUT + 4, HW * 0.4))[:2]


def scene_hook(img, d, T, texts):
    a = win(T, -1.0, T_VAC + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    v = View(-0.55 + 0.11 * T, 0.33, 430, 1150, 1.0)
    px, py = peel_scene(d, T, a, v, 0.9 * T, 0.75 + 0.06 * T)
    burst(d, px, py, T, a)
    texts.append((label_sprite("in a vacuum · illustration", size=26, fill=GREY), 540, 1480, a))


_air = np.random.default_rng(3)
AX0, AY0 = _air.uniform(200, 880, 110), _air.uniform(760, 1360, 110)


def jar(d, a):
    top = [(540 + 390 * math.cos(math.pi + math.pi * i / 40), 930 + 250 * math.sin(math.pi + math.pi * i / 40)) for i in range(41)]
    pts = [(150, 1400)] + top + [(930, 1400)]
    poly(d, pts, (120, 170, 255), 0.06 * a)
    line(d, pts, rgba((180, 215, 255), 0.75 * a), 5)
    line(d, [(215, 1330), (215, 940), (290, 790)], rgba(WHITE, 0.25 * a), 12)
    rect(d, 110, 1400, 970, 1440, fill=rgba((60, 70, 100), a), outline=rgba(GREY, a), width=3)


def scene_vac(img, d, T, texts):
    a = win(T, T_VAC, T_SPLIT + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_VAC
    v = View(-0.4 + 0.08 * t, 0.3, 480, 1200, 0.72)
    peel_scene(d, T, a, v, 0.9 * T, 0.8, 5)
    jar(d, a)
    out = ss((t - 0.6) / 2.6)
    for i, (x, y) in enumerate(zip(AX0, AY0)):
        u = clamp(out * 1.8 - (i % 40) / 50)
        circ(d, lerp(x + 9 * math.sin(3 * T + i), 540, u), lerp(y + 9 * math.cos(2.6 * T + i), 1440, u), 7,
             fill=rgba((150, 200, 255), a * (1 - u ** 3) * 0.85))
    texts.append((label_sprite("air pumped out", POP, 36, BLUE), 540, 1490, a * clamp((t - 1.0) / 0.4)))


def surfaces(d, T, a, opening):
    """Close-up: the backing below and the peeling tape above, as two 3D slabs meeting at a point."""
    v = View(-0.35 + 0.02 * T, 0.42, 540, 1120, 1.0)
    def slab(y0, y1, col):
        n = 16
        for i in range(n):
            u0, u1 = i / n, (i + 1.04) / n
            x0, x1 = -380 + 760 * u0, -380 + 760 * u1
            f0, f1 = y0 + (y1 - y0) * u0 ** 1.4, y0 + (y1 - y0) * u1 ** 1.4
            nm = np.array([-(f1 - f0), x1 - x0, 0]); nm /= np.linalg.norm(nm)
            q = [v.p(p)[:2] for p in ((x0, f0, 140), (x1, f1, 140), (x1, f1, -140), (x0, f0, -140))]
            poly(d, q, shade(col, nm, v, 0.7), a * 0.9)
            q = [v.p(p)[:2] for p in ((x0, f0, 140), (x1, f1, 140), (x1, f1 - 26, 140), (x0, f0 - 26, 140))]
            poly(d, q, tuple(c * 0.45 for c in col), a)
    slab(-40, -110, (170, 140, 100))
    slab(-10, 270 * opening, (240, 214, 150))
    def top(u, z):
        return v.p((-380 + 760 * u, -10 + (270 * opening + 10) * u ** 1.4 - 30, z))[:2]
    def bot(u, z):
        return v.p((-380 + 760 * u, -40 - 70 * u ** 1.4 + 4, z))[:2]
    return top, bot


def sign(d, x, y, plus, a):
    col = (255, 110, 120) if plus else (110, 190, 255)
    circ(d, x, y, 22, fill=rgba(col, a), outline=rgba(WHITE, a), width=2)
    line(d, [(x - 11, y), (x + 11, y)], rgba(WHITE, a), 5)
    if plus:
        line(d, [(x, y - 11), (x, y + 11)], rgba(WHITE, a), 5)


def charges(d, top, bot, T, a, t=9.0):
    k = 0
    for u in (0.3, 0.46, 0.62, 0.78, 0.93):
        for z in (-70, 80):
            al = a * clamp((t - 0.3 - 0.12 * k) / 0.3); k += 1
            sign(d, *top(u, z), True, al)
            sign(d, *bot(u, z), False, al)


def scene_split(img, d, T, texts):
    a = win(T, T_SPLIT, T_JUMP + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_SPLIT
    top, bot = surfaces(d, T, a, 0.25 + 0.75 * ss(t / 3.5))
    charges(d, top, bot, T, a, t)
    texts.append((label_sprite("sticky side", size=30, fill=(255, 150, 150)), 260, 900, a * clamp((t - 1.0) / 0.4)))
    texts.append((label_sprite("tape still on the roll", size=30, fill=(150, 200, 255)), 560, 1400, a * clamp((t - 1.5) / 0.4)))
    texts.append((label_sprite("close-up · illustration", size=26, fill=GREY), 540, 1480, a))


def scene_jump(img, d, T, texts):
    a = win(T, T_JUMP, T_XR + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_JUMP
    top, bot = surfaces(d, T, a, 1.0)
    charges(d, top, bot, T, a)
    for i in range(9):
        u = 0.36 + 0.07 * i; z = -80 + (i * 67) % 170
        x0, y0 = bot(u, z); x1, y1 = top(u, z)
        s = (t * 1.5 + i * 0.37) % 1.0
        f = s ** 2
        for j in range(8):
            g = max(f - 0.035 * j, 0)
            circ(d, lerp(x0, x1, g) + 14 * math.sin(g * 9 + i), lerp(y0, y1, g), 9 - j, fill=rgba(CYAN, a * (1 - j / 8)))
        if s > 0.86 or (s < 0.14 and t > 0.6):
            q = ((s - 0.86) % 1.0) / 0.28
            glow(d, x1, y1, 30 + 50 * q, VIOLET, a * (1 - q))
    texts.append((label_sprite("electrons", POP, 38, CYAN), 540, 1470, a * clamp((t - 0.4) / 0.4)))


def bones(d, a, k):
    """A finger on a detector plate, seen in X-ray: faint flesh outline and three separate phalanges."""
    rect(d, 610, 760, 960, 1440, fill=rgba((6, 20, 42), a), outline=rgba((120, 190, 255), a), width=5)
    cx = 785
    flesh = [(cx - 88, 1425), (cx - 80, 1250), (cx - 86, 1185), (cx - 70, 1080), (cx - 74, 1020), (cx - 60, 900)]
    tip = [(cx + 60 * math.cos(math.pi + math.pi * i / 16), 870 + 66 * math.sin(math.pi + math.pi * i / 16)) for i in range(17)]
    outline = flesh + tip + [(2 * cx - x, y) for x, y in reversed(flesh)]
    poly(d, outline, (60, 110, 165), 0.3 * a * k)
    line(d, outline, rgba((130, 185, 235), 0.7 * a * k), 3)

    def bone(y0, y1, end0, waist, end1):
        ys = np.linspace(y0, y1, 24)
        u = np.linspace(0, 1, 24)
        hw = np.where(u < 0.5, waist + (end0 - waist) * (1 - 2 * u).clip(0) ** 2, waist + (end1 - waist) * (2 * u - 1).clip(0) ** 2)
        hw[0] *= 0.7; hw[-1] *= 0.7
        pts = [(cx - w, y) for w, y in zip(hw, ys)] + [(cx + w, y) for w, y in zip(hw[::-1], ys[::-1])]
        poly(d, pts, (150, 185, 220), 0.85 * a * k)
        line(d, pts + pts[:1], rgba((205, 228, 250), 0.8 * a * k), 2.5)

    bone(850, 975, 14, 12, 34)
    bone(1005, 1175, 34, 20, 42)
    bone(1210, 1420, 44, 26, 52)


def scene_xray(img, d, T, texts):
    a = win(T, T_XR, T_DESK + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_XR
    bones(d, a, ss((t - 0.8) / 1.8))
    v = View(-0.45 + 0.05 * t, 0.3, 200, 1220, 0.55)
    px, py = peel_scene(d, T, a, v, 0.9 * T, 0.9, 5)
    for i in range(7):
        u = (T * 1.6 + i / 7) % 1.0
        y1 = 870 + 75 * i
        x = lerp(px + 40, 610, u); y = lerp(py, y1, u)
        x2 = lerp(px + 40, 610, max(u - 0.18, 0)); y2 = lerp(py, y1, max(u - 0.18, 0))
        line(d, [(x2, y2), (x, y)], rgba(VIOLET, a * 0.9), 6)
    glow(d, px, py, 42, VIOLET, a)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 785, 1470, a))


def scene_desk(img, d, T, texts):
    a = win(T, T_DESK, T_DARK + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_DESK
    v = View(-0.5 + 0.07 * t, 0.33, 430, 1150, 0.95)
    px, py = peel_scene(d, T, a, v, 0.9 * T, 0.85, 6)
    for i, (x, y) in enumerate(zip(AX0, AY0)):
        circ(d, x + 16 * math.sin(2.5 * T + i), y + 16 * math.cos(2.1 * T + 2 * i), 8, fill=rgba((150, 200, 255), a * 0.7))
    for i in range(5):
        an = -math.pi / 2 + (i - 2) * 0.45
        s = (T * 1.4 + i * 0.31) % 1.0
        r = 80 * min(s * 2, 1)
        circ(d, px + r * math.cos(an), py + r * math.sin(an), 8, fill=rgba(CYAN, a * (1 - s)))
    texts.append((label_sprite("air gets in the electrons' way", POP, 34, BLUE), 540, 1470, a * clamp((t - 0.8) / 0.4)))


def scene_dark(img, d, T, texts):
    a = win(T, T_DARK, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_DARK
    v = View(-0.3 + 0.04 * t, 0.36, 430, 1150, 1.05)
    px, py = peel_scene(d, T, a * 0.3, v, 0.7 * T, 0.6 + 0.07 * t, 4)
    q = v.p((12, R_OUT + 4, -HW))[:2]
    r0 = v.p((12, R_OUT + 4, HW))[:2]
    flick = 0.7 + 0.3 * abs(math.sin(17 * T) * math.sin(7.3 * T))
    for i in range(9):
        f = i / 8
        glow(d, lerp(q[0], r0[0], f), lerp(q[1], r0[1], f), 24 * flick, BLUE, a * flick * 0.8)
    for i in range(26):
        u = (T * 1.3 + i * 0.137) % 1.0
        x = lerp(q[0], r0[0], (i * 0.61) % 1.0); y = lerp(q[1], r0[1], (i * 0.61) % 1.0)
        circ(d, x + 70 * u * math.cos(i * 2.4), y + 70 * u * math.sin(i * 2.4), 3, fill=rgba((180, 215, 255), a * (1 - u)))
    texts.append((label_sprite("let your eyes adjust to the dark first", size=30, fill=GREY), 540, 1470, a * clamp((t - 1.0) / 0.4)))


def scene_q(img, d, T, texts):
    a = win(T, T_Q, DUR + 5, 0.5, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    v = View(-0.6 + 0.13 * t, 0.4, 450, 1200, 1.0)
    px, py = peel_scene(d, T, a * 0.75, v, 0.5 * T, 0.8, 4)
    glow(d, px, py, 55 + 8 * math.sin(9 * T), BLUE, a)


SCENES = (scene_hook, scene_vac, scene_split, scene_jump, scene_xray, scene_desk, scene_dark, scene_q)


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

