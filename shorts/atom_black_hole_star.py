#!/usr/bin/env python3
"""An atom-sized black hole could eat a star: if primordial black holes exist (asteroid mass, about the size of an
atom), a star with a companion can capture one; it sinks to the centre and feeds for millions of years, and in a
fast-spinning star it grows a disc, fires jets and blows the star apart within a few dozen seconds
(Gottlieb et al., The Astrophysical Journal, 2026; MIT News, 19 Nov 2026). Theory and simulations, not an observation.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 atom_black_hole_star.py preview 0 6.4 12      -> frame_<t>.png files
  python3 atom_black_hole_star.py render 0 42 out.mp4   -> renders that time range
All text and timings live in CAPTIONS and the scene functions below.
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
    (0.0, 4.0, None, "Atom-sized black hole | *vs a star*"),
    (4.0, 10.0, "IF THEY EXIST", "Born in the *Big Bang,* | heavy as *an asteroid*"),
    (10.0, 17.0, None, "A star *captures* it. | It sinks to *the core.*"),
    (17.0, 23.0, "FOR MILLIONS OF YEARS", "It eats the star | *from the inside.*"),
    (23.0, 29.0, "IF THE STAR SPINS FAST", "It grows a disc | and fires *jets.*"),
    (29.0, 35.0, "IN A FEW DOZEN SECONDS", "The star | *explodes.*"),
    (35.0, 42.0, None, "No one has seen it. | *Yet.*"),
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


def ell(d, x, y, rx, ry, fill=None, outline=None, width=1.0):
    d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=fill, outline=outline, width=max(1.0, width * S))


def poly(d, pts, fill):
    if fill[3] > 0:
        d.d.polygon([float(v * S) for p in pts for v in p], aggdraw.Brush(tuple(fill[:3]), fill[3]))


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
def _haze(rng, cells, blur):
    n = Image.fromarray((rng.random((H // cells, W // cells)) * 255).astype(np.uint8), "L")
    n = n.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(blur))
    v = np.asarray(n, dtype=np.float32) / 255.0
    return np.clip((v - 0.42) / 0.4, 0, 1)[:, :, None]


def make_bg():
    rng = np.random.default_rng(7)
    y = np.linspace(0, 1, H)[:, None, None]
    col = np.array([9, 13, 32]) * (1 - y) + np.array([2, 3, 10]) * y
    col = np.repeat(col, W, axis=1).astype(np.float32)
    col += _haze(rng, 240, 110) * np.array([11, 6, 21]) + _haze(rng, 200, 100) * np.array([2, 10, 16])   # faint nebula haze
    xx = (np.arange(W)[None, :, None] - W / 2) / (W / 2); yy = (np.arange(H)[:, None, None] - H / 2) / (H / 2)
    col *= np.clip(1.08 - 0.22 * (xx ** 2 + yy ** 2), 0, 1)                                              # vignette
    img = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB").resize((W * S, H * S), Image.BICUBIC)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(900):
        x, yy_ = int(rng.integers(0, W * S)), int(rng.integers(0, H * S))
        b = int(rng.integers(60, 230)); r = float(rng.choice([0.5, 0.5, 0.5, 1, 1, 1.5])) * S
        c = [(b, b, b), (int(b * .8), int(b * .9), b), (b, int(b * .9), int(b * .75))][int(rng.integers(0, 3))]
        if r >= 1.5 * S and b > 170:                       # the few bright ones get a soft halo
            for k in range(4):
                rr = r * (5 - k); d.ellipse([x - rr, yy_ - rr, x + rr, yy_ + rr], fill=c + (14,))
        d.ellipse([x - r, yy_ - r, x + r, yy_ + r], fill=c + (255,))
    return img


BG = make_bg()

# ---------- facts used on screen (sources: MIT News, "If tiny primordial black holes exist, here's how we might
# find them" (19 Nov 2026), on O. Gottlieb, M. Cantiello, C. Norton, M. Kleban, K. Van Tilburg, "The Life and Death
# of Stars that Capture Primordial Black Holes", The Astrophysical Journal 1012, 157 (2026),
# doi:10.3847/1538-4357/aeb7e1, arXiv:2606.02700. Primordial black holes are "tiny, hypothetical" objects that "may
# have formed in the fraction of a second following the Big Bang"; the relics considered "would be about the size of
# an atom, and as massive as an asteroid"; a single star's gravity "would not be enough to trap a passing primordial
# black hole", capture needs "a companion, such as a second star or planet", and the orbit shrinks "over a span of
# thousands to millions of years"; "within several million years, the black hole would have consumed about 1 percent
# of the star's mass"; in a slowly spinning star the black hole eats until the material is gone, in a fast-spinning
# one a disc forms, jets are launched and the star explodes "within a few dozen seconds"; the flash (X-rays and gamma
# rays, then blue and ultraviolet light) would be "bright enough to detect with current telescopes". This is a
# simulation study: no primordial black hole has been found. All drawings are our own schematics, not to scale.) ----
CX = 470                           # picture centre (the right-hand edge stays clear for the Shorts buttons)
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 10.0, 17.0, 23.0, 29.0, 35.0
ORANGE = (255, 150, 60)
WARM = (255, 214, 150)
SUNY = (255, 226, 130)
MAG = (255, 70, 130)
_r = np.random.default_rng(31)


def lerp3(c0, c1, t):
    t = clamp(t)
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


NSPOT = 70
SP_LON = _r.uniform(0, 6.283, NSPOT); SP_LAT = _r.uniform(-1.2, 1.2, NSPOT); SP_S = _r.uniform(0.03, 0.075, NSPOT)


def star(d, x, y, r, a, t, spin=0.25, bright=0.0):
    """Our own schematic star: a glowing disc with drifting surface spots (they show how fast it turns)."""
    if a <= 0.004:
        return
    for k in range(10):
        circ(d, x, y, r * (1.04 + 0.05 * k + 0.012 * math.sin(2.3 * t + k)), fill=rgba(ORANGE, (0.05 + 0.03 * bright) * a))
    circ(d, x, y, r, fill=rgba(lerp3(ORANGE, SUNY, 0.25 + 0.5 * bright), a))
    for k in range(1, 6):
        circ(d, x, y, r * (1 - 0.15 * k), fill=rgba(lerp3(ORANGE, SUNY, 0.3 + 0.14 * k + 0.4 * bright), 0.55 * a))
    for i in range(NSPOT):
        lon = SP_LON[i] + spin * t
        c = math.cos(lon)
        if c > 0.05:
            px = x + r * 0.96 * math.cos(SP_LAT[i]) * math.sin(lon); py = y + r * 0.96 * math.sin(SP_LAT[i])
            circ(d, px, py, r * SP_S[i] * (0.5 + 0.5 * c), fill=rgba((255, 120, 40), 0.42 * a * c))


def pbh(d, x, y, r, a):
    """The tiny black hole, drawn hugely enlarged: a black dot with a thin bright ring."""
    if a <= 0.004:
        return
    for k in range(4):
        circ(d, x, y, r * (1.5 + 0.6 * k), fill=rgba(CYAN, 0.07 * a))
    circ(d, x, y, r, fill=(0, 0, 0, int(255 * clamp(a))), outline=rgba(WHITE, a), width=2.4)


SX1, SY1, SR1 = CX, 1150, 170


def scene_hook(img, d, T, texts):
    """0-4 and 35-42: a star, and a tiny black hole drifting towards it (the Short loops here)."""
    late = T > 20
    a = win(T, -1.0, T2 + 0.3, 0.2, 0.4) if not late else ss((T - (DUR - 2.6)) / 0.9)
    if a <= 0.004:
        return
    t = T - DUR if late else T
    star(d, SX1, SY1, SR1, a, t)
    bx, by = 150 + 58 * t, 740 + 64 * t
    for k in range(1, 14):
        circ(d, bx - 58 * 0.045 * k, by - 64 * 0.045 * k, 2.6, fill=rgba(CYAN, 0.5 * a * (1 - k / 14)))
    pbh(d, bx, by, 9, a)
    if CAPTIONS and not late:
        texts.append((label_sprite("black hole", POP, 30, CYAN), bx + 120, by - 34, a))
        texts.append((label_sprite("(drawn far too big)", size=25, fill=GREY), bx + 160, by + 4, a))
        texts.append((label_sprite("if such black holes exist · illustration", size=26, fill=GREY), CX, 1484, a))
    if CAPTIONS and late:
        texts.append((label_sprite("Is a star near us hiding one?", POP, 44, GOLD), CX, 1462, ss((T - (DUR - 2.4)) / 0.4)))


NB = 90
BB_Q = _r.uniform(0, 6.283, NB); BB_V = _r.uniform(0.35, 1.0, NB)
AST = [(math.cos(q) * rr, math.sin(q) * rr) for q, rr in zip(np.linspace(0, 6.283, 11, endpoint=False), 84 * _r.uniform(0.72, 1.08, 11))]


def scene_born(img, d, T, texts):
    """4-10: born in the first instant after the Big Bang; as heavy as an asteroid, about as small as an atom."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    a1 = a * (1 - ss((t - 2.3) / 0.5)); bx, by = CX, 1070
    if a1 > 0.004:
        g = ss(t / 2.6)
        for k in range(6):
            circ(d, bx, by, 40 + 60 * k * g + 380 * g * (k / 6), outline=rgba(WARM, 0.5 * a1 * (1 - k / 7)), width=3)
        for k in range(8):
            circ(d, bx, by, (60 - 6 * k) * (1.2 - 0.6 * g), fill=rgba(WHITE, 0.12 * a1))
        for i in range(NB):
            rr = 400 * BB_V[i] * (1 - math.exp(-t / 1.1))
            px, py = bx + rr * math.cos(BB_Q[i]), by + rr * math.sin(BB_Q[i])
            if i % 9 == 0:
                pbh(d, px, py, 7, a1)
            else:
                circ(d, px, py, 3.2, fill=rgba(lerp3(WARM, CYAN, BB_V[i]), 0.8 * a1))
        if CAPTIONS:
            texts.append((label_sprite("the Big Bang", POP, 34, WARM), CX, 1440, a1))
    a2 = a * ss((t - 2.6) / 0.5)
    if a2 > 0.004:
        ax, ay, mx = 215, 1080, 700
        q = 0.25 * t; cq, sq = math.cos(q), math.sin(q)
        pts = [(ax + u * cq - v * sq, ay + u * sq + v * cq) for u, v in AST]
        poly(d, pts, rgba((120, 124, 140), a2))
        for u, v, rr in ((-20, -18, 16), (26, 12, 12), (-8, 30, 9), (30, -30, 8)):
            circ(d, ax + u * cq - v * sq, ay + u * sq + v * cq, rr, fill=rgba((84, 88, 104), a2))
        circ(d, mx, ay, 118, fill=rgba((16, 24, 54), 0.9 * a2), outline=rgba(CYAN, a2), width=4)
        pbh(d, mx, ay, 6 + 1.2 * math.sin(3 * t), a2)
        for sgn in (-1, 1):
            line(d, [(CX - 28, ay + sgn * 9), (CX + 22, ay + sgn * 9)], rgba(WHITE, a2), 5)
        if CAPTIONS:
            texts.append((label_sprite("an asteroid", POP, 32, WHITE), ax, 930, a2))
            texts.append((label_sprite("the black hole", POP, 32, CYAN), mx, 930, a2))
            texts.append((label_sprite("same mass", POP, 30, GOLD), CX - 3, 1140, a2))
            texts.append((label_sprite("about the size of an atom", size=29, fill=WHITE), mx - 30, 1240, a2))
            texts.append((label_sprite("hypothetical: none has been found yet", size=26, fill=GREY), CX, 1484, a2))


def scene_capture(img, d, T, texts):
    """10-17: a star with a companion captures the black hole; its orbit shrinks until it sits at the centre."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    x0, y0, r0 = CX, 1090, 125
    cq = 0.9 * t + 0.6
    cx_, cy_ = x0 + 360 * math.cos(cq), y0 + 120 * math.sin(cq)
    for k in range(90):
        q = k * 6.283 / 90
        if k % 2 == 0:
            circ(d, x0 + 360 * math.cos(q), y0 + 120 * math.sin(q), 1.6, fill=rgba(GREY, 0.35 * a))
    back = math.sin(cq) < 0
    if back:
        circ(d, cx_, cy_, 20, fill=rgba((90, 150, 230), a), outline=rgba(CYAN, a), width=2)
    star(d, x0, y0, r0, a, t)

    def pos(tt):
        u = clamp(tt / 6.0)
        rr = 430 * (1 - ss(u)) ** 1.15
        q = 3.9 + 1.5 * tt + 0.22 * tt * tt
        return x0 + rr * math.cos(q), y0 + rr * 0.62 * math.sin(q)
    for k in range(1, 46):
        px, py = pos(t - 0.03 * k)
        if t - 0.03 * k > 0:
            circ(d, px, py, 2.6, fill=rgba(CYAN, 0.6 * a * (1 - k / 46)))
    px, py = pos(t)
    pbh(d, px, py, 9, a)
    if not back:
        circ(d, cx_, cy_, 20, fill=rgba((90, 150, 230), a), outline=rgba(CYAN, a), width=2)
    if CAPTIONS:
        texts.append((label_sprite("companion", POP, 28, CYAN), min(cx_, 800), cy_ - 44, a * (0.0 if back else 1.0) * ss(math.sin(cq) / 0.3)))
        texts.append((label_sprite("at the centre", POP, 32, GOLD), x0, y0 + r0 + 110, a * ss((t - 5.6) / 0.5)))
        texts.append((label_sprite("capture and sinking: thousands to millions of years", size=28, fill=WHITE), CX, 1436, a))
        texts.append((label_sprite("illustration, not to scale", size=26, fill=GREY), CX, 1484, a))


BX, BY, BR = CX, 1080, 300
NIN = 60
IN_Q = _r.uniform(0, 6.283, NIN); IN_P = _r.uniform(0, 1, NIN)
ND = 60
DK_PH = _r.uniform(0, 6.283, ND); DK_R = _r.uniform(1.6, 3.6, ND)


def cutaway(d, a, rc=128):
    circ(d, BX, BY, rc, fill=rgba((70, 26, 14), 0.86 * a), outline=rgba(WHITE, 0.7 * a), width=2.5)


def scene_eat(img, d, T, texts):
    """17-23: at the centre the black hole feeds, while the star keeps shining for millions of years."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    star(d, BX, BY, BR, a, t, spin=0.12)
    cutaway(d, a)
    for i in range(NIN):
        u = (0.22 * t + IN_P[i]) % 1.0
        rr = lerp(120, 14, u * u)
        q = IN_Q[i] + 1.4 * u
        circ(d, BX + rr * math.cos(q), BY + rr * math.sin(q), 3.2, fill=rgba(SUNY, 0.85 * a * math.sin(math.pi * u) ** 0.6))
    pbh(d, BX, BY, 11, a)
    if CAPTIONS:
        texts.append((label_sprite("inside the star", POP, 28, WHITE), BX, BY - 158, a))
        texts.append((label_sprite("still shining", POP, 34, GOLD), BX - 190, 730, a * ss((t - 2.4) / 0.5)))
        texts.append((label_sprite("about 1% of the star eaten in several million years", size=28, fill=WHITE), CX, 1436, a))
        texts.append((label_sprite("illustration, not to scale", size=26, fill=GREY), CX, 1484, a))


def jets(d, a, length, t, w=1.0):
    if a <= 0.004 or length <= 2:
        return
    for sgn in (-1, 1):
        for k in range(5):
            ww = (26 - 5 * k) * w
            line(d, [(BX, BY + sgn * 16), (BX, BY + sgn * length)], rgba(lerp3(CYAN, WHITE, k / 4), (0.16 + 0.16 * k) * a), ww)
        for k in range(7):
            u = (1.8 * t + k / 7) % 1.0
            circ(d, BX + 7 * math.sin(9 * t + k), BY + sgn * (16 + (length - 16) * u), 4.5 * w, fill=rgba(WHITE, 0.9 * a * (1 - u)))


def disc(d, a, t, r=15):
    pts = []
    for i in range(ND):
        q = DK_PH[i] + 9.0 * t / DK_R[i] ** 1.5
        pts.append((BX + DK_R[i] * r * math.cos(q), BY + DK_R[i] * r * 0.3 * math.sin(q), math.sin(q)))
    for px, py, sq in pts:
        if sq < 0:
            circ(d, px, py, 3.0, fill=rgba(WARM, 0.85 * a))
    pbh(d, BX, BY, r, a)
    for px, py, sq in pts:
        if sq >= 0:
            circ(d, px, py, 3.2, fill=rgba(WHITE, 0.95 * a))


def scene_jets(img, d, T, texts):
    """23-29: in a fast-spinning star the gas forms a whirling disc around the black hole, which launches jets."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.3)
    if a <= 0.004:
        return
    t = T - T5
    star(d, BX, BY, BR, a, t, spin=1.5, bright=0.25 * ss((t - 3) / 3))
    cutaway(d, a)
    L = 16 + 210 * ss((t - 2.6) / 3.2)
    jets(d, a * ss((t - 2.6) / 0.4), L, t)
    disc(d, a, t)
    q0 = 1.2 * t                                         # a curved arrow showing the star's fast spin
    for k in range(26):
        q = -2.2 + 0.05 * k
        circ(d, BX + (BR + 44) * math.cos(q), BY + (BR + 44) * math.sin(q), 3 if k < 25 else 8, fill=rgba(WHITE, 0.8 * a * (0.5 + 0.5 * math.sin(q0 * 4 - k * 0.5) ** 2)))
    if CAPTIONS:
        texts.append((label_sprite("fast spin", POP, 30, WHITE), BX - 250, 742, a))
        texts.append((label_sprite("whirling disc", POP, 30, WARM), BX - 225, BY + 60, a * (1 - ss((t - 2.4) / 0.4)) * ss((t - 0.7) / 0.4)))
        texts.append((label_sprite("jets", POP, 34, CYAN), BX + 90, BY - 150, a * ss((t - 3.4) / 0.5)))
        texts.append((label_sprite("a slowly spinning star is quietly swallowed instead", size=28, fill=WHITE), CX, 1436, a))
        texts.append((label_sprite("illustration, not to scale", size=26, fill=GREY), CX, 1484, a))


NX = 260
EX_Q = _r.uniform(0, 6.283, NX); EX_V = _r.uniform(0.25, 1.0, NX); EX_S = _r.uniform(2.5, 6.5, NX)
TB = 3.2                                                # the jets break out and the star comes apart


def debris(d, a, te):
    """Glowing debris flying out from the exploded star, te seconds after it broke up."""
    if a <= 0.004 or te <= 0:
        return
    for i in range(NX):
        rr = 60 + 400 * EX_V[i] * (1 - math.exp(-te / 2.2)) + 14 * te * EX_V[i]
        px, py = BX + rr * math.cos(EX_Q[i]), BY + rr * math.sin(EX_Q[i])
        if 655 < py < 1500 and 20 < px < 930:
            circ(d, px, py, EX_S[i], fill=rgba(lerp3(SUNY, MAG, EX_V[i] * 0.7 + 0.08 * te), 0.85 * a * math.exp(-te / 6.0)))
    for k in range(5):
        circ(d, BX, BY, 30 + 14 * k, fill=rgba(WHITE, 0.10 * a * math.exp(-te / 3.0)))


def scene_explode(img, d, T, texts):
    """29-35: the jets drill out and the star is blown apart within a few dozen seconds."""
    a = win(T, T6 - 0.1, T7 + 0.3, 0.3, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    sa = a * (1 - ss((t - TB) / 0.5))
    star(d, BX, BY, BR * (1 + 0.05 * ss(t / TB)), sa, t, spin=1.5, bright=0.25 + 0.75 * ss(t / TB))
    L = min(226 + 170 * ss(t / 2.6), 385)
    jets(d, a * (1 - ss((t - TB - 0.6) / 1.2)), L, t, w=1 + 0.5 * ss(t / TB))
    debris(d, a, t - TB)
    fl = math.exp(-((t - TB - 0.12) / 0.28) ** 2)
    if fl > 0.01:
        for k in range(6):
            circ(d, BX, BY, 430 - 55 * k, fill=rgba(WHITE, 0.16 * fl * a))
    if CAPTIONS:
        texts.append((label_sprite("simulation result (Gottlieb et al., 2026) · illustration", size=27, fill=WHITE), CX, 1488, a))


def scene_flash(img, d, T, texts):
    """35-42: no such flash has been seen yet, but current telescopes could catch one. Then the loop back."""
    a = win(T, T7, DUR - 2.0, 0.4, 0.7)
    if a <= 0.004:
        return
    t = T - T7
    debris(d, a, t + (T7 - T6 - TB))
    tx, ty = 250, 1360                                   # an original, generic telescope dish
    for k in range(6):
        u = (0.45 * t + k / 6) % 1.0
        circ(d, lerp(BX, tx + 30, u), lerp(BY, ty - 46, u), 16 + 10 * u, outline=rgba(CYAN, 0.7 * a * math.sin(math.pi * u)), width=3)
    line(d, [(tx - 40, ty + 60), (tx, ty), (tx + 40, ty + 60)], rgba(GREY, a), 7)
    line(d, [(tx - 52, ty - 34), (tx + 36, ty - 62)], rgba(WHITE, a), 0)
    poly(d, [(tx - 60, ty - 20), (tx + 44, ty - 70), (tx + 30, ty - 6), (tx - 18, ty + 12)], rgba((200, 208, 228), a))
    circ(d, tx + 30, ty - 46, 7, fill=rgba(CYAN, a))
    if CAPTIONS:
        texts.append((label_sprite("X-rays and gamma rays, then blue and ultraviolet light:", size=27, fill=GREY), CX, 1436, a))
        texts.append((label_sprite("bright enough for today's telescopes, the study says", size=27, fill=GREY), CX, 1476, a))


SCENES = (scene_hook, scene_born, scene_capture, scene_eat, scene_jets, scene_explode, scene_flash)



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
    for sp, x, y, al in texts:
        put(out, sp, x, y, al)
    for t0, t1, kick, txt in CAPTIONS:
        al = win(T, t0 if t0 > 0 else -1.0, t1 if t1 < DUR else DUR + 1, 0.3, 0.25)   # the first caption is there from the first frame
        if al <= 0:
            continue
        rise = (1 - ss((T - t0) / 0.3)) * 16 if t0 > 0 else 0
        if kick:
            put(out, label_sprite(kick, INT, 38, CYAN, spacing=5), 540, 250 + rise, al)
        put(out, caption_sprite(txt), 540, 290 + rise, al, top=True)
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
