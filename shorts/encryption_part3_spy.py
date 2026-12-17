#!/usr/bin/env python3
"""The Encryption Trilogy, Part 3/3: physics can catch a spy.
Two defenses against quantum computers. 1) Post-quantum cryptography: NIST finalized FIPS 203 (ML-KEM), FIPS 204 (ML-DSA)
and FIPS 205 (SLH-DSA) in August 2024; ML-KEM and ML-DSA rest on lattice problems (finding close/short vectors in grids
with hundreds of dimensions) with no known efficient quantum algorithm at the standard sizes. Hybrid ML-KEM key exchange
is on by default in Chrome 131+, Edge 131+, Firefox desktop 132+ and Safari on iOS 26 / macOS Tahoe (Microsoft Tech
Community, 4 Dec 2026). 2) Quantum key distribution (BB84, Bennett and Brassard, 1984): key bits sent as single photons;
measuring disturbs them and unknown quantum states cannot be copied (no-cloning), so eavesdropping shows up as errors when
the two sides compare a sample, and the key is discarded. Limits: special equipment, limited distance, trusted relays;
NSA does not recommend QKD for National Security Systems and prefers post-quantum cryptography.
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

WHITE, CYAN, GOLD, RED = (255, 255, 255), (110, 225, 255), (255, 196, 92), (255, 80, 100)
GREY = (170, 180, 205)

CAPTIONS = [  # start, end, kicker, text (*...* = highlighted, | = line break)
    (0.0, 4.0, "THE ENCRYPTION TRILOGY · PART 3/3", "Physics can | *catch a spy*"),
    (4.0, 7.0, "AGAINST QUANTUM COMPUTERS", "*Two* defenses"),
    (7.0, 12.0, "1. NEW MATH", "*Lattices:* grids with | *hundreds of dimensions*"),
    (12.0, 16.0, "NIST, 2024 · AS FAR AS WE KNOW", "Hard even for | *quantum computers*"),
    (16.0, 19.5, "ALREADY HERE", "Major browsers | *already use them*"),
    (19.5, 24.0, "2. PHYSICS", "The key travels as | *single particles of light*"),
    (24.0, 29.0, "THE SPY", "Looking *disturbs* them. | They *can't be copied*"),
    (29.0, 36.0, "CAUGHT", "Errors found: | *key thrown away*"),
    (36.0, 40.5, None, "A secret that knows | *when it's been seen*"),
    (40.5, 44.0, "@question", "*Would you trust* | *your secrets to math* | *or to physics?*"),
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


T_TWO, T_LAT, T_HARD, T_NOW, T_QKD, T_SPY, T_CHECK, T_PAY, T_Q = 4.0, 7.0, 12.0, 16.0, 19.5, 24.0, 29.0, 36.0, 40.5
AX, BX, LY = 140, 940, 1080
SPYX, SPYY = 540, 1300


def photons(d, T, a, spy=0.0, sp=0.32, n=7):
    """Single photons travelling from A to B; with spy > 0, those past the tap point turn red (disturbed)."""
    line(d, [(AX + 50, LY), (BX - 50, LY)], rgba(GREY, 0.35 * a), 3)
    for k in range(n):
        u = (T * sp + k / n) % 1.0
        x = lerp(AX + 60, BX - 60, u)
        hit = spy > 0 and x > SPYX and (k % 2 == 0)
        col = RED if hit else CYAN
        glowdot(d, x, LY + 22 * math.sin(10 * u + k), 9, col, a * clamp(u / 0.08) * clamp((1 - u) / 0.08))


def ends(d, texts, a):
    node(d, texts, AX, LY, "you", CYAN, a, 44)
    node(d, texts, BX, LY, "bank", CYAN, a, 44)


def spy(d, texts, a, T):
    if a <= 0.004:
        return
    for k in range(8):
        circ(d, SPYX, lerp(LY + 25, SPYY - 50, k / 8), 3, fill=rgba(RED, 0.6 * a))
    circ(d, SPYX, SPYY, 46, fill=rgba(RED, 0.15 * a), outline=rgba(RED, a), width=4)
    circ(d, SPYX, SPYY, 14 + 3 * math.sin(6 * T), fill=rgba(RED, a))
    texts.append((label_sprite("spy", POP, 32, RED), SPYX, SPYY + 80, a))


def scene_hook(img, d, T, texts):
    """0 - 5: photons fly from you to the bank; a spy taps the line and the photons it touches turn red."""
    a = win(T, -1.0, T_TWO + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    ends(d, texts, a)
    photons(d, T, a, spy=1.0)
    spy(d, texts, a, T)
    texts.append((label_sprite("looking leaves a mark", POP, 32, RED), 540, 800, a * clamp((T - 1.0) / 0.4)))


def scene_two(img, d, T, texts):
    """5 - 8: two defenses: 1 math, 2 physics."""
    a = win(T, T_TWO, T_LAT + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_TWO
    texts.append((label_sprite("1", POP, 120, GOLD), 300, 980, a))
    texts.append((label_sprite("new math", POP, 44, WHITE), 300, 1110, a))
    a2 = a * clamp((t - 0.6) / 0.4)
    texts.append((label_sprite("2", POP, 120, CYAN), 780, 980, a2))
    texts.append((label_sprite("physics", POP, 44, WHITE), 780, 1110, a2))


def lattice(d, T, a, cx=540, cy=1060, rot=0.0, n=6, sp=78):
    c, s_ = math.cos(rot), math.sin(rot)
    v1 = (sp * c, sp * s_); v2 = (sp * (0.35 * c - 0.94 * s_), sp * (0.35 * s_ + 0.94 * c))
    pts = []
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x = cx + i * v1[0] + j * v2[0]; y = cy + i * v1[1] + j * v2[1]
            if 80 < x < 950 and 790 < y < 1400:
                pts.append((x, y))
                circ(d, x, y, 6, fill=rgba(CYAN, 0.8 * a))
    return pts


def scene_lat(img, d, T, texts):
    """8 - 14: a lattice, slowly turning; a target point off the grid: which grid point is nearest?"""
    a = win(T, T_LAT, T_HARD + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_LAT
    lattice(d, T, a, rot=0.15 * t)
    tx, ty = 610 + 30 * math.sin(t), 1010 + 20 * math.cos(1.3 * t)
    glowdot(d, tx, ty, 12, GOLD, a)
    texts.append((label_sprite("which point is nearest?", POP, 34, GOLD), 540, 760, a * clamp((t - 0.8) / 0.4)))
    texts.append((label_sprite("drawn in 2 dimensions; real ones have hundreds", size=28, fill=GREY), 520, 1440, a))


def scene_hard(img, d, T, texts):
    """14 - 19: quantum waves wash over a lattice padlock and bounce off."""
    a = win(T, T_HARD, T_NOW + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_HARD
    for k in range(4):
        r = 360 - ((T * 90 + k * 80) % 260)
        circ(d, 540, 1080, r, outline=rgba(VIOLET, a * 0.6 * (1 - (r - 100) / 260)), width=5)
    padlock(d, 540, 1080, 1.8, GREEN, a, fill_a=0.9)
    texts.append((label_sprite("NIST standards, 2024: ML-KEM and others", size=28, fill=GREY), 540, 1420, a))


def browser(d, texts, x, y, name, a, T, k):
    rect(d, x - 120, y - 90, x + 120, y + 90, fill=rgba(CYAN, 0.08 * a), outline=rgba(CYAN, a), width=4)
    rect(d, x - 120, y - 90, x + 120, y - 58, fill=rgba(CYAN, 0.3 * a))
    for m in range(3):
        circ(d, x - 100 + m * 18, y - 74, 5, fill=rgba(WHITE, 0.8 * a))
    padlock(d, x, y + 25, 0.45, GREEN, a * clamp((T - T_NOW - 0.3 - 0.25 * k) / 0.3), fill_a=0.9)
    texts.append((label_sprite(name, POP, 30, WHITE), x, y + 130, a))


def scene_now(img, d, T, texts):
    """19 - 25: major browsers already use post-quantum key exchange by default."""
    a = win(T, T_NOW, T_QKD + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    for k, (x, y, nm) in enumerate(((290, 860, "Chrome"), (790, 860, "Edge"), (290, 1200, "Firefox"), (790, 1200, "Safari"))):
        browser(d, texts, x, y, nm, a, T, k)
    texts.append((label_sprite("on by default in recent versions", size=28, fill=GREY), 540, 1440, a))


def scene_qkd(img, d, T, texts):
    """25 - 30: quantum key distribution: the key travels as single photons."""
    a = win(T, T_QKD, T_SPY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    ends(d, texts, a)
    photons(d, T, a)
    texts.append((label_sprite("one particle of light per bit", POP, 32, CYAN), 540, 860, a))
    texts.append((label_sprite("1   0   1   1   0", POP, 44, GOLD), 540, 1300, a * clamp((T - T_QKD - 0.8) / 0.4)))


def scene_spy(img, d, T, texts):
    """30 - 36: a spy measures some photons: they change; they can't be copied."""
    a = win(T, T_SPY, T_CHECK + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_SPY
    ends(d, texts, a)
    photons(d, T, a, spy=1.0)
    spy(d, texts, a, T)
    texts.append((label_sprite("measured = disturbed", POP, 34, RED), 540, 860, a * clamp((t - 0.5) / 0.4)))
    texts.append((label_sprite("and no way to copy them", size=30, fill=GREY), 540, 910, a * clamp((t - 2.0) / 0.4)))


BITS_A = "1011001110100101"
BITS_B = "1011101110100001"


def scene_check(img, d, T, texts):
    """36 - 42: compare a sample: mismatches reveal the spy; the key is thrown away."""
    a = win(T, T_CHECK, T_PAY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_CHECK
    x0, dx = 150, 52
    for i, (ca, cb) in enumerate(zip(BITS_A, BITS_B)):
        x = x0 + i * dx
        bad = ca != cb
        reveal = clamp((t - 0.5 - i * 0.12) / 0.2)
        texts.append((label_sprite(ca, POP, 40, WHITE), x, 860, a))
        texts.append((label_sprite(cb, POP, 40, RED if (bad and reveal > 0.5) else WHITE), x, 960, a))
        if bad and reveal > 0:
            rect(d, x - 22, 820, x + 22, 1000, outline=rgba(RED, a * reveal), width=4)
    texts.append((label_sprite("you", POP, 28, CYAN), 90, 860, a))
    texts.append((label_sprite("bank", POP, 28, CYAN), 85, 960, a))
    g = clamp((t - 2.8) / 0.5)
    keyicon(d, 540, 1170, 2.0, GOLD, a * (1 - 0.7 * g))
    if g > 0:
        line(d, [(420, 1090), (660, 1250)], rgba(RED, a * g), 12)
        line(d, [(660, 1090), (420, 1250)], rgba(RED, a * g), 12)
        texts.append((label_sprite("key thrown away", POP, 36, RED), 540, 1330, a * g))
    texts.append((label_sprite("needs special links · limited distance", size=26, fill=GREY), 540, 1440, a))


def scene_pay(img, d, T, texts):
    """42 - 47: a secret that knows it has been seen: the line glows, the spy is lit up."""
    a = win(T, T_PAY, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    ends(d, texts, a)
    photons(d, T, a, spy=1.0)
    spy(d, texts, a, T)
    for k in range(3):
        r = 60 + ((T * 80 + k * 50) % 150)
        circ(d, SPYX, SPYY, r, outline=rgba(RED, a * 0.6 * (1 - (r - 60) / 150)), width=4)
    texts.append((label_sprite("caught", POP, 40, RED), 760, SPYY, a))


def scene_q(img, d, T, texts):
    """47 - end: a padlock (math) beside a photon line (physics)."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    stars(d, a, T)
    padlock(d, 300, 1080, 1.2, GOLD, a, fill_a=0.9)
    texts.append((label_sprite("math", POP, 36, GOLD), 300, 1230, a))
    for k in range(4):
        u = (T * 0.3 + k / 4) % 1.0
        glowdot(d, lerp(620, 900, u), 1080 + 18 * math.sin(10 * u), 9, CYAN, a * clamp(u / 0.1) * clamp((1 - u) / 0.1))
    texts.append((label_sprite("physics", POP, 36, CYAN), 760, 1230, a))


SCENES = (scene_hook, scene_two, scene_lat, scene_hard, scene_now, scene_qkd, scene_spy, scene_check, scene_pay, scene_q)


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

