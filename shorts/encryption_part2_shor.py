#!/usr/bin/env python3
"""The Encryption Trilogy, Part 2/3: a quantum computer could open the internet's padlocks.
Shor's algorithm (Peter Shor, 1994) factors numbers by finding the period of a^x mod N. Example N = 15, a = 2: 2, 4, 8, 1
repeats with period 4; 2^(4/2) = 4, gcd(4 - 1, 15) = 3, gcd(4 + 1, 15) = 5. For a real key the period is found by
quantum interference (quantum Fourier transform): contributions of wrong periods cancel. Resources: about 1 million noisy
qubits running for about one week for RSA-2048 (Gidney, Google, May 2025; previous estimate 20 million in 2019); machines
with relevant error rates have about 100 to 1,000 qubits (Google Security Blog, 23 May 2025). "Harvest now, decrypt later":
traffic recorded today could be decrypted once such a machine exists. No RSA-2048 key has been factored (Dec 2026).
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 47.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, "THE ENCRYPTION TRILOGY · PART 2/3", "A quantum computer | could *open the padlocks*"),
    (5.0, 10.0, "1994", "*Peter Shor* found | a quantum shortcut"),
    (10.0, 17.0, "TAKE 15", "*2, 4, 8, 1,* | *2, 4, 8, 1 ...*"),
    (17.0, 22.0, "THE RHYTHM", "A rhythm of *4* | gives *3 × 5*"),
    (22.0, 29.0, "INTERFERENCE", "Every wrong rhythm | *cancels out*"),
    (29.0, 35.0, "HOW BIG?", "About *1 million qubits* | for *1 week*"),
    (35.0, 40.0, "HARVEST NOW", "Record today, | *open later*"),
    (40.0, 43.0, "PART 2/3", "Tomorrow: locks | *for the quantum age*"),
    (43.0, 47.0, "@question", "*Should we be worried* | *about quantum computers?*"),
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

VIOLET = (190, 140, 255)
GREEN = (120, 230, 150)


def glowdot(d, x, y, r, col, a):
    for k, al in ((4.0, .06), (2.4, .14), (1.5, .3), (1.0, 1.0)):
        circ(d, x, y, r * k, fill=rgba(col if k > 1 else WHITE, al * a))


def wave(d, x0, x1, y, amp, k, ph, col, a, width=5, n=60):
    if a <= 0.004:
        return
    pts = [(lerp(x0, x1, i / n), y - amp * math.sin(k * lerp(0, x1 - x0, i / n) / 60 + ph)) for i in range(n + 1)]
    line(d, pts, rgba(col, a), width)


def arc(d, cx, cy, r, a0, a1, col, a, width=6, n=40):
    pts = [(cx + r * math.cos(lerp(a0, a1, i / n)), cy + r * math.sin(lerp(a0, a1, i / n))) for i in range(n + 1)]
    line(d, pts, rgba(col, a), width)


def padlock(d, cx, cy, s, col, a, lift=0.0, fill_a=0.25):
    """Padlock: body rect and a shackle arc; lift (0..1) raises the shackle (open)."""
    if a <= 0.004:
        return
    bw, bh = 150 * s, 120 * s
    sy = cy - bh / 2 - lift * 45 * s
    r = 48 * s
    arc(d, cx, sy, r, math.pi, 2 * math.pi, col, a, 14 * s)
    line(d, [(cx - r, sy), (cx - r, cy - bh / 2 + 4)], rgba(col, a), 14 * s)
    line(d, [(cx + r, sy), (cx + r, cy - bh / 2 + 4 - lift * 40 * s)], rgba(col, a), 14 * s)
    rect(d, cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2, fill=rgba(col, fill_a * a), outline=rgba(col, a), width=6 * s)
    hole = (10, 14, 34) if fill_a > 0.5 else col
    circ(d, cx, cy - 8 * s, 13 * s, fill=rgba(hole, a))
    rect(d, cx - 5 * s, cy - 8 * s, cx + 5 * s, cy + 28 * s, fill=rgba(hole, a))


def power(texts, base, exp, path, size, col, cx, cy, a):
    sb = label_sprite(base, path, size, col); se = label_sprite(exp, path, int(size * 0.62), col)
    w = (sb.width + se.width) / S
    texts.append((sb, cx - w / 2 + sb.width / S / 2, cy, a))
    texts.append((se, cx - w / 2 + sb.width / S + se.width / S / 2 - 6, cy - size * 0.38, a))


def node(d, texts, x, y, label, col, a, r=46):
    circ(d, x, y, r, fill=rgba(col, 0.18 * a), outline=rgba(col, a), width=4)
    texts.append((label_sprite(label, POP, 30, col), x, y + r + 34, a))


def phone(d, x, y, a, col=CYAN):
    rect(d, x - 38, y - 70, x + 38, y + 70, fill=rgba(col, 0.15 * a), outline=rgba(col, a), width=5)
    rect(d, x - 12, y + 54, x + 12, y + 58, fill=rgba(col, a))


def server(d, x, y, a, col=CYAN):
    for k in range(3):
        rect(d, x - 70, y - 75 + k * 52, x + 70, y - 33 + k * 52, fill=rgba(col, 0.15 * a), outline=rgba(col, a), width=4)
        circ(d, x + 48, y - 54 + k * 52, 6, fill=rgba(GREEN, a))


def keyicon(d, x, y, s, col, a):
    circ(d, x - 30 * s, y, 18 * s, outline=rgba(col, a), width=6 * s)
    line(d, [(x - 12 * s, y), (x + 40 * s, y)], rgba(col, a), 6 * s)
    line(d, [(x + 28 * s, y), (x + 28 * s, y + 14 * s)], rgba(col, a), 6 * s)
    line(d, [(x + 40 * s, y), (x + 40 * s, y + 18 * s)], rgba(col, a), 6 * s)


_rng = np.random.default_rng(11)
NST = 200
ST_X = _rng.uniform(20, 1060, NST)
ST_Y = _rng.uniform(660, 1480, NST)
ST_B = _rng.uniform(0.15, 0.7, NST)


def stars(d, a, T):
    for i in range(NST):
        tw = 0.8 + 0.2 * math.sin(2.3 * T + i)
        circ(d, ST_X[i], ST_Y[i], 1.1 + 0.9 * (ST_B[i] > 0.6), fill=rgba(WHITE, ST_B[i] * tw * a * 0.6))




def tick(d, x, y, ok, a, s=1.0):
    if ok:
        line(d, [(x - 22 * s, y), (x - 6 * s, y + 18 * s), (x + 24 * s, y - 20 * s)], rgba(GREEN, a), 9 * s)
    else:
        line(d, [(x - 18 * s, y - 18 * s), (x + 18 * s, y + 18 * s)], rgba(RED, a), 9 * s)
        line(d, [(x + 18 * s, y - 18 * s), (x - 18 * s, y + 18 * s)], rgba(RED, a), 9 * s)


T_SHOR, T_CLOCK, T_PRIMES, T_INT, T_BIG, T_HARV, T_TEASE, T_Q = 5.0, 10.0, 17.0, 22.0, 29.0, 35.0, 40.0, 43.0


def poly(d, pts, col, a):
    if a <= 0.004:
        return
    d.d.polygon([v * S for p in pts for v in p], aggdraw.Brush(tuple(col[:3]), int(255 * clamp(a))))


def scene_hook(img, d, T, texts):
    """0 - 5: quantum waves wash over a padlock and its shackle lifts."""
    a = win(T, -1.0, T_SHOR + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    stars(d, a, T)
    for k in range(5):
        r = 90 + ((T * 110 + k * 70) % 350)
        circ(d, 540, 1080, r, outline=rgba(VIOLET, a * 0.7 * (1 - (r - 90) / 350)), width=5)
    lift = 0.5 + 0.5 * math.sin(2.2 * T - 1.2)
    padlock(d, 540, 1080, 1.8, GOLD, a, lift=lift, fill_a=0.9)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 540, 1450, a))


def scene_shor(img, d, T, texts):
    """5 - 10: 1994: a quantum algorithm (Shor's) aimed at the huge number."""
    a = win(T, T_SHOR, T_CLOCK + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_SHOR
    texts.append((label_sprite("617-digit number", POP, 40, CYAN), 540, 760, a))
    texts.append((label_sprite("= prime × prime", POP, 40, CYAN), 540, 815, a))
    for j in range(4):
        wave(d, 120, 960, 980 + j * 95, 34, 1.6 + 0.25 * j, -3 * T + j, VIOLET if j % 2 else CYAN, a * 0.8, 5)
    texts.append((label_sprite("Shor's algorithm, 1994", POP, 40, GOLD), 540, 1400, a * clamp((t - 0.5) / 0.4)))


CLK = (540, 1080)
SEQ = (1, 2, 4, 8)          # powers of 2 modulo 15


def clockpos(v, R=250):
    ang = -math.pi / 2 + 2 * math.pi * v / 15
    return CLK[0] + R * math.cos(ang), CLK[1] + R * math.sin(ang)


def scene_clock(img, d, T, texts):
    """10 - 17: doubling on a 15-hour clock: 2, 4, 8, 1, 2, 4, 8, 1 - a rhythm of four."""
    a = win(T, T_CLOCK, T_PRIMES + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_CLOCK
    circ(d, *CLK, 250, outline=rgba(GREY, 0.5 * a), width=3)
    for v in range(15):
        x, y = clockpos(v)
        on = v in SEQ
        circ(d, x, y, 9 if not on else 12, fill=rgba(CYAN if on else GREY, a * (0.9 if on else 0.5)))
        x2, y2 = clockpos(v, 305)
        texts.append((label_sprite(str(v), POP, 30, CYAN if on else GREY), x2, y2, a * (1 if on else 0.6)))
    # hopping marker: 2 -> 4 -> 8 -> 1 -> 2 ...
    st = max(0.0, t - 0.8) / 0.7
    i = int(st); f = ss(st - i)
    p0 = clockpos(SEQ[(i + 1) % 4]); p1 = clockpos(SEQ[(i + 2) % 4])
    if t > 0.8:
        for k in range(4):
            q0 = clockpos(SEQ[(k + 1) % 4], 238); q1 = clockpos(SEQ[(k + 2) % 4], 238)
            line(d, [q0, q1], rgba(GOLD, 0.35 * a), 4)
        glowdot(d, lerp(p0[0], p1[0], f), lerp(p0[1], p1[1], f), 14, GOLD, a)
    seq = "2, 4, 8, 1, 2, 4, 8, 1 ..."
    texts.append((label_sprite("double, keep the remainder after ÷ 15", size=30, fill=GREY), 540, 1440, a))


def scene_primes(img, d, T, texts):
    """17 - 22: half the rhythm: 2 x 2 = 4; 4 - 1 = 3 and 4 + 1 = 5; 3 x 5 = 15."""
    a = win(T, T_PRIMES, T_INT + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_PRIMES
    rows = (("rhythm: 4 steps", WHITE, 0.2), ("half of it: 2 × 2 = 4", WHITE, 0.8),
            ("4 − 1 = 3", GOLD, 1.5), ("4 + 1 = 5", GOLD, 2.1), ("3 × 5 = 15", GREEN, 2.8))
    for k, (txt, col, t0) in enumerate(rows):
        texts.append((label_sprite(txt, POP, 50, col), 540, 790 + k * 125, a * clamp((t - t0) / 0.35)))


RIGHT = 3
BX0, BDX, BASE, BH, BW = 150, 100, 1250, 400, 64


def scene_int(img, d, T, texts):
    """22 - 29: candidate rhythm lengths as waves; wrong ones cancel, the true one grows."""
    a = win(T, T_INT, T_BIG + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_INT
    g = ss((t - 0.5) / 4.0)
    line(d, [(BX0 - 60, BASE), (BX0 + 7 * BDX + 60, BASE)], rgba(GREY, 0.6 * a), 3)
    for i in range(8):
        x = BX0 + i * BDX
        h = lerp(0.45, 0.95, g) if i == RIGHT else 0.45 * (1 - g) * (0.75 + 0.25 * math.cos(6 * t + i))
        col = GOLD if (i == RIGHT and g > 0.3) else CYAN
        if h > 0.01:
            rect(d, x - BW / 2, BASE - h * BH, x + BW / 2, BASE, fill=rgba(col, 0.55 * a))
            wave(d, x - BW / 2, x + BW / 2, BASE - h * BH - 14, 8, 3.0, 5 * T + i, col, a, 4, 16)
        texts.append((label_sprite(str(i + 1), POP, 34, GOLD if i == RIGHT else GREY), x, BASE + 40, a))
    texts.append((label_sprite("possible rhythm lengths", size=28, fill=GREY), 540, BASE + 95, a))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 900, 1450, a))


def scene_big(img, d, T, texts):
    """29 - 35: about a million qubits for a week (Google, 2025) vs today's ~1,000."""
    a = win(T, T_BIG, T_HARV + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_BIG
    g = ss((t - 0.3) / 1.6)
    side = 560 * g
    x0, y0 = 130, 760
    rect(d, x0, y0, x0 + side, y0 + side, fill=rgba(VIOLET, 0.35 * a), outline=rgba(VIOLET, a), width=4)
    texts.append((label_sprite("needed: ~1,000,000 qubits, 1 week", POP, 34, VIOLET), 480, 1380, a * clamp((t - 1.2) / 0.4)))
    # today: 1/1000 of the area -> side / 31.6
    s2 = 560 / 31.6
    rect(d, 840 - s2 / 2, 1300 - s2, 840 + s2 / 2, 1300, fill=rgba(GOLD, a))
    texts.append((label_sprite("today:", POP, 28, GOLD), 840, 1190, a))
    texts.append((label_sprite("up to ~1,000", POP, 28, GOLD), 840, 1225, a))
    texts.append((label_sprite("Google estimate, 2025 · areas to scale", size=26, fill=GREY), 540, 1430, a))


def scene_harv(img, d, T, texts):
    """35 - 40: harvest now, decrypt later: locked messages fall into a store and wait."""
    a = win(T, T_HARV, T_TEASE + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_HARV
    bx0, bx1, by0, by1 = 300, 780, 1060, 1340
    rect(d, bx0, by0, bx1, by1, outline=rgba(GREY, a), width=5)
    texts.append((label_sprite("recorded today", POP, 34, CYAN), 540, 740, a))
    for k in range(6):
        u = ((t * 0.6 + k / 6) % 1.0)
        x = 380 + (k * 67) % 330
        y = lerp(800, by1 - 40, ss(u))
        rect(d, x - 26, y - 18, x + 26, y + 18, fill=rgba(CYAN, 0.6 * a), outline=rgba(WHITE, 0.7 * a), width=2)
        circ(d, x, y, 5, fill=rgba(GOLD, a))
    texts.append((label_sprite("opened later?", POP, 40, RED), 540, 1410, a * clamp((t - 1.2) / 0.5)))


def scene_tease(img, d, T, texts):
    """40 - 43: teaser: a new kind of lock, drawn as a glowing grid."""
    a = win(T, T_TEASE, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    for i in range(-4, 5):
        for j in range(-4, 5):
            x = 540 + i * 70 + j * 22; y = 1080 + j * 62 - i * 10
            circ(d, x, y, 5, fill=rgba(CYAN, 0.6 * a * (0.6 + 0.4 * math.sin(2 * T + i + j))))
    padlock(d, 540, 1080, 1.3, GREEN, a, fill_a=0.9)


def scene_q(img, d, T, texts):
    """43 - end: calm waves for the question."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    stars(d, a, T)
    for j, (yy, col, sp) in enumerate(((950, VIOLET, 1.1), (1100, CYAN, -0.8))):
        wave(d, 60, 960, yy, 50, 1.3 + 0.3 * j, sp * T + j, col, 0.55 * a, 5, 90)


SCENES = (scene_hook, scene_shor, scene_clock, scene_primes, scene_int, scene_big, scene_harv, scene_tease, scene_q)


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

