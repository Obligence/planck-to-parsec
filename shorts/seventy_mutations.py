#!/usr/bin/env python3
"""You carry about 70 DNA changes your parents don't have (a Short that points to the long video "From Atoms to Us").
Facts: each person carries around 70 de novo mutations that neither parent has (Sasani et al., eLife 2019, "New
mutations at different speeds"; Coop & Pritchard, Human Population Genomics); the human genome is about 3 billion
letters (base pairs) long (NHGRI); DNA replication with proofreading and mismatch repair makes fewer than one error per
billion bases copied (Kunkel / Ganai review, PMC3639319); sperm and eggs come from many rounds of cell division, so new
mutations arise in the germline; most new mutations have no noticeable effect, a few are harmful and rarely one is
helpful; natural selection keeps the helpful ones; life is about 4 billion years old (Smithsonian NMNH: microbes
3.5 billion years ago). All pictures are schematic and labelled as illustrations; figures are original drawings.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 44.5            # layout units; output is W*S x H*S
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
    (0.0, 4.5, None, "*About 70* DNA changes | your parents don't have"),
    (4.5, 10.0, "YOUR CODE", "*3 billion* letters, | copied again and again"),
    (10.0, 16.0, "THE COPY", "Less than *1 mistake* | per billion letters"),
    (16.0, 22.0, "BUT", "Many rounds of copying: | *a few slip through*"),
    (22.0, 28.0, "EVERY CHILD", "About *70 brand new* | changes"),
    (28.0, 34.0, "WHAT THEY DO", "Most do nothing. | *Rarely, one helps.*"),
    (34.0, 40.0, "4 BILLION YEARS", "Keep what helps: | chemistry *becomes you*"),
    (40.0, 44.5, "@question", "*What trait do you wish | evolution had given us?*"),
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
    args = []
    if outline is not None and outline[3] > 0:
        args.append(aggdraw.Pen(tuple(outline[:3]), float(max(1.0, width * S)), outline[3]))
    if fill is not None and fill[3] > 0:
        args.append(aggdraw.Brush(tuple(fill[:3]), fill[3]))
    if args:
        d.d.polygon([float(v) * S for p in pts for v in p], *args)


def make_bg():
    y = np.linspace(0, 1, H * S)[:, None, None]
    col = np.array([7, 10, 26]) * (1 - y) + np.array([2, 3, 10]) * y
    return Image.fromarray(np.repeat(col, W * S, axis=1).astype(np.uint8), "RGB")


BG = make_bg()
_rng = np.random.default_rng(27)
STARS = [(_rng.uniform(0, 1080), _rng.uniform(0, 1920), _rng.uniform(0.6, 1.6), _rng.uniform(0.10, 0.34), _rng.uniform(0, 6.3))
         for _ in range(150)]
RED = (255, 95, 95)
BASES = [(255, 120, 120), (120, 220, 140), (110, 180, 255), (255, 210, 100)]


def frame_bg(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def label_at(texts, text, x, y, a, col=WHITE, size=30, path=POP):
    texts.append((label_sprite(text, path, size, col), clamp(x, 170, 880), clamp(y, 690, 1480), a))


# ---------- DNA double helix (3D beads, depth sorted) ----------
_BASEIDX = _rng.integers(0, 4, 400)


def draw_helix(d, cx, cy, length, ang, R, phase, a, n=40, cut=None, gap=0.0, marks=None, bead=9.0):
    """A double helix along direction ang (radians) centred at cx, cy. cut: index where both strands are broken,
    the two halves pushed apart by gap. marks: {index: (colour, alpha)} damage marks on the bases."""
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = -sa, ca                                       # perpendicular in the screen plane
    items = []
    for i in range(n):
        s = (i / (n - 1) - 0.5) * length
        if cut is not None:
            s += (gap / 2 if i >= cut else -gap / 2)
        th = 0.36 * i + phase
        pts = []
        for k, off in enumerate((0.0, 2.3)):
            w = R * math.cos(th + off); z = math.sin(th + off)
            x, y = cx + s * ca + w * px, cy + s * sa + w * py
            pts.append((x, y, z))
            items.append((z, 0, (x, y, k)))
        if cut is None or (i != cut - 1 and i != cut):
            items.append(((pts[0][2] + pts[1][2]) / 2 - 0.01, 1, (pts[0], pts[1], i)))
        elif gap > 0:
            items.append(((pts[0][2] + pts[1][2]) / 2 - 0.01, 1, (pts[0], pts[1], i)))
    items.sort(key=lambda t: t[0])
    for z, kind, dat in items:
        sh = 0.55 + 0.45 * (z + 1) / 2
        if kind == 1:
            (x0, y0, z0), (x1, y1, z1), i = dat
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            c0, c1 = BASES[_BASEIDX[i]], BASES[(_BASEIDX[i] + 2) % 4]
            line(d, [(x0, y0), (mx, my)], rgba(tuple(int(v * sh) for v in c0), 0.95 * a), 5)
            line(d, [(mx, my), (x1, y1)], rgba(tuple(int(v * sh) for v in c1), 0.95 * a), 5)
            if marks and i in marks:
                col, al = marks[i]
                circ(d, mx, my, 22, fill=rgba(col, 0.28 * al * a)); circ(d, mx, my, 11, fill=rgba(col, al * a))
        else:
            x, y, k = dat
            col = (120, 200, 255) if k == 0 else (190, 160, 255)
            circ(d, x, y, bead * 1.9, fill=rgba(col, 0.10 * a * sh))
            circ(d, x, y, bead, fill=rgba(tuple(int(v * sh) for v in col), a))


def streak(d, x0, y0, x1, y1, p, a, col=CYAN, tail=0.22, w=3.0):
    """A particle moving from (x0,y0) to (x1,y1); p = progress 0..1+tail."""
    if a <= 0.004:
        return
    h = clamp(p); t0 = clamp(p - tail)
    if h <= t0:
        return
    for q in range(8):
        f0 = lerp(t0, h, q / 8); f1 = lerp(t0, h, (q + 1) / 8)
        line(d, [(lerp(x0, x1, f0), lerp(y0, y1, f0)), (lerp(x0, x1, f1), lerp(y0, y1, f1))], rgba(col, a * (q + 1) / 8), w * (0.4 + 0.6 * (q + 1) / 8))
    if p <= 1:
        circ(d, lerp(x0, x1, h), lerp(y0, y1, h), w * 1.6, fill=rgba(WHITE, a))
        circ(d, lerp(x0, x1, h), lerp(y0, y1, h), w * 5, fill=rgba(col, 0.2 * a))


def spark(d, x, y, t, a, col=GOLD, r=60):
    if not 0 <= t <= 1 or a <= 0.004:
        return
    f = 1 - t
    circ(d, x, y, r * (0.3 + 0.9 * t), outline=rgba(col, 0.8 * f * a), width=4)
    circ(d, x, y, r * 0.5 * f + 4, fill=rgba(WHITE, 0.9 * f * a))
    for k in range(10):
        an = k * math.pi / 5 + 0.3
        line(d, [(x + r * 0.4 * t * math.cos(an), y + r * 0.4 * t * math.sin(an)),
                 (x + r * (0.4 + 0.8 * t) * math.cos(an), y + r * (0.4 + 0.8 * t) * math.sin(an))], rgba(col, f * a), 3)


# ---------- planets, ship and a person ----------
def earth(d, x, y, r, a):
    circ(d, x, y, r * 1.08, fill=rgba((90, 170, 255), 0.18 * a))
    circ(d, x, y, r, fill=rgba((40, 105, 200), a))
    for ox, oy, rr in ((-0.3, -0.25, 0.35), (0.35, 0.2, 0.3), (-0.1, 0.45, 0.2)):
        circ(d, x + ox * r, y + oy * r, rr * r, fill=rgba((80, 170, 110), 0.9 * a))
    circ(d, x, y, r, outline=rgba(WHITE, 0.5 * a), width=2)


def mars(d, x, y, r, a):
    circ(d, x, y, r * 1.06, fill=rgba((255, 140, 90), 0.15 * a))
    circ(d, x, y, r, fill=rgba((200, 95, 55), a))
    for ox, oy, rr in ((-0.3, -0.2, 0.22), (0.3, 0.3, 0.16), (0.1, -0.45, 0.12), (-0.25, 0.4, 0.1)):
        circ(d, x + ox * r, y + oy * r, rr * r, fill=rgba((150, 65, 40), 0.85 * a))
    circ(d, x, y, r, outline=rgba((255, 220, 200), 0.4 * a), width=2)


def ship(d, x, y, ang, a, sc=1.0, T=0.0):
    """An original small crew ship: a rounded hull, a window and a cyan engine glow."""
    ca, sa = math.cos(ang), math.sin(ang)

    def P(px, py):
        return (x + (px * ca - py * sa) * sc, y + (px * sa + py * ca) * sc)
    fl = 1 + 0.2 * math.sin(35 * T)
    circ(d, *P(-46, 0), 18 * fl * sc, fill=rgba(CYAN, 0.2 * a))
    poly(d, [P(-34, -8), P(-60 * fl, 0), P(-34, 8)], fill=rgba(CYAN, 0.9 * a))
    poly(d, [P(38, 0), P(24, -16), P(-34, -16), P(-34, 16), P(24, 16)], fill=rgba((225, 230, 240), a), outline=rgba((60, 70, 90), a), width=1.5)
    poly(d, [P(-10, -16), P(-26, -30), P(-34, -30), P(-30, -16)], fill=rgba((170, 180, 200), a))
    poly(d, [P(-10, 16), P(-26, 30), P(-34, 30), P(-30, 16)], fill=rgba((170, 180, 200), a))
    circ(d, *P(16, 0), 7 * sc, fill=rgba((40, 90, 160), a), outline=rgba(WHITE, 0.8 * a), width=1.5)


def person(d, x, y, h, a, col=(230, 235, 245)):
    circ(d, x, y - h * 0.88, h * 0.11, fill=rgba(col, a))
    poly(d, [(x - h * 0.13, y - h * 0.74), (x + h * 0.13, y - h * 0.74), (x + h * 0.1, y - h * 0.38), (x - h * 0.1, y - h * 0.38)], fill=rgba(col, a))
    line(d, [(x - h * 0.06, y - h * 0.4), (x - h * 0.1, y)], rgba(col, a), h * 0.07)
    line(d, [(x + h * 0.06, y - h * 0.4), (x + h * 0.1, y)], rgba(col, a), h * 0.07)
    line(d, [(x - h * 0.13, y - h * 0.7), (x - h * 0.2, y - h * 0.42)], rgba(col, a), h * 0.06)
    line(d, [(x + h * 0.13, y - h * 0.7), (x + h * 0.2, y - h * 0.42)], rgba(col, a), h * 0.06)


# ---------- letter tiles ----------
LETTERS = "ATGC"
LCOL = {"A": (255, 120, 120), "T": (255, 210, 100), "G": (120, 220, 140), "C": (110, 180, 255)}
PAIR = {"A": "T", "T": "A", "G": "C", "C": "G"}


def tile(d, texts, x, y, ch, a, size=58, col=None, glow=0.0):
    c = col or LCOL[ch]; h = size / 2
    if glow > 0:
        poly(d, [(x - h - 9, y - h - 9), (x + h + 9, y - h - 9), (x + h + 9, y + h + 9), (x - h - 9, y + h + 9)], fill=rgba(c, 0.28 * glow * a))
    poly(d, [(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)], fill=rgba(tuple(int(v * 0.25) for v in c), 0.95 * a),
         outline=rgba(c, a), width=2.5)
    if a > 0.004:
        texts.append((label_sprite(ch, POP, int(size * 0.6), c), x, y + 1, a))


SEQ = "".join(LETTERS[int(k)] for k in _rng.integers(0, 4, 400))


def lab(texts, text, x, y, a, col=WHITE, size=30, path=POP):
    if a > 0.004:
        texts.append((label_sprite(text, path, size, col), x, y, a))


def note(texts, text, a, y=700):
    lab(texts, text, 540, y, a, GREY, 24, INT)


# ---------- the tree of life (for the payoff) ----------
def _tree():
    segs = []
    def grow(x, y, ang, L, gen, path):
        x1, y1 = x + L * math.sin(ang), y - L * math.cos(ang)
        segs.append((x, y, x1, y1, gen, path))
        if gen < 7:
            for j, da in enumerate((-0.42, 0.38)):
                grow(x1, y1, ang + da + _rng.normal(0, 0.08), L * 0.76, gen + 1, path and j == 1)
    grow(540, 1460, 0.0, 190, 0, True)
    return segs


TREE = _tree()
TIP = [s for s in TREE if s[5] and s[4] == 7][0]

# ---------- scenes ----------
T1, T2, T3, T4, T5, T6, T7, TE = 4.5, 10.0, 16.0, 22.0, 28.0, 34.0, 40.0, 44.5
HOOK_MARKS = sorted(_rng.choice(np.arange(3, 38), 12, replace=False).tolist())


def scene_hook(img, d, T, texts):
    """0 - 4.5: your DNA turning, with new changes lighting up gold, one after another."""
    a = win(T, -1.0, T1 + 0.2, 0.2, 0.5)
    if a <= 0.004:
        return
    marks = {}
    for k, i in enumerate(HOOK_MARKS):
        q = T - 0.15 - 0.3 * k
        if q > 0:
            marks[i] = (GOLD, ss(q / 0.25))
    draw_helix(d, 540, 1030, 600, 1.25, 80, 1.6 * T, a, n=40, marks=marks, bead=10)
    for x, nm in ((250, "mom"), (830, "dad")):
        person(d, x, 1470, 110, a * 0.55, (150, 165, 200)); lab(texts, nm, x, 1495, a * 0.8, GREY, 24, INT)
    person(d, 540, 1470, 90, a); lab(texts, "you", 540, 1495, a, GOLD, 26)
    lab(texts, "new in you", 820, 760, a * ss((T - 0.6) / 0.4), GOLD, 32)
    note(texts, "illustration", a)


def scene_letters(img, d, T, texts):
    """4.5 - 10: three billion letters, scrolling past."""
    a = win(T, T1, T2 + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T1
    for r in range(6):
        off = (t * (90 + 30 * r)) % 78
        for k in range(15):
            x = 80 + k * 78 - off
            if 60 < x < 1000:
                tile(d, texts, x, 820 + r * 90, SEQ[(r * 37 + k + int(t * (90 + 30 * r) // 78)) % 400], a * (0.9 - 0.08 * r), 54)
    n = int(3_000_000_000 * ss((t - 0.3) / 3.5))
    lab(texts, f"{n:,} letters", 540, 1440, a, GOLD, 52)
    note(texts, "about 3 billion letters (NHGRI)", a)


def scene_copy(img, d, T, texts):
    """10 - 16: the copier runs along the strand, pairing A with T and G with C, without a mistake."""
    a = win(T, T2, T3 + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T2
    seq = SEQ[40:51]
    xs = [140 + 80 * k for k in range(len(seq))]
    prog = 11 * ss((t - 0.4) / 4.2)
    for k, ch in enumerate(seq):
        tile(d, texts, xs[k], 960, ch, a, 58)
        if k < prog:
            tile(d, texts, xs[k], 1060, PAIR[ch], a * ss(prog - k), 58)
    xc = lerp(xs[0], xs[-1], min(1.0, prog / 11))
    poly(d, [(xc - 46, 905), (xc + 46, 905), (xc + 46, 1115), (xc - 46, 1115)], fill=rgba(CYAN, 0.14 * a), outline=rgba(CYAN, 0.9 * a), width=3)
    lab(texts, "copier", xc, 880, a, CYAN, 26)
    lab(texts, "template", 160, 900, a * ss((t - 0.2) / 0.4), GREY, 24, INT)
    lab(texts, "new copy", 160, 1130, a * ss((t - 1.0) / 0.4), GREY, 24, INT)
    lab(texts, "fewer than 1 in 1,000,000,000 letters wrong", 540, 1300, a * ss((t - 2.6) / 0.5), GOLD, 34)
    note(texts, "with proofreading and repair · illustration", a)


SLIP = {(3, 2): 5, (3, 6): 8, (2, 1): 3}   # (generation, row): position of the one wrong letter


def scene_slip(img, d, T, texts):
    """16 - 22: copies of copies of copies; a few carry one wrong letter."""
    a = win(T, T3, T4 + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T3
    seq = SEQ[60:69]
    for g in range(4):
        al = a * ss((t - 0.3 - 1.1 * g) / 0.5)
        if al <= 0.004:
            continue
        rows = 2 ** g
        for r in range(rows):
            y = 760 + (r + 0.5) * 680 / rows if g < 3 else 760 + (r + 0.5) * 85
            x0 = 150 + 245 * g
            bads = {SLIP[(gg, r >> (g - gg))] % 4 for gg in range(g + 1)      # new mistakes, plus those inherited
                    if (gg, r >> (g - gg)) in SLIP and t > 1.2 + 1.1 * gg}
            for k, ch in enumerate(seq[:4]):
                bad_seen = k in bads
                c = ("T" if ch != "T" else "A") if bad_seen else ch
                tile(d, texts, x0 + k * 50 - 75, y, c, al, 44, RED if bad_seen else None, glow=1.0 if bad_seen else 0.0)
    lab(texts, "many rounds of copying", 540, 1460, a * ss((t - 0.4) / 0.4), WHITE, 32)
    lab(texts, "a few slip through", 820, 700, a * ss((t - 3.8) / 0.4), RED, 32)
    note(texts, "illustration", a, 1500)


GRID = [(240 + 75 * (k % 9), 800 + 75 * (k // 9)) for k in range(70)]
HARM = {7, 23, 41, 58}; HELP = 33


def scene_seventy(img, d, T, texts):
    """22 - 34: 70 new changes appear in a child; then most fade to grey, a few turn red, one glows gold."""
    a = win(T, T4, T6 + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T4
    sort = ss((T - T5 - 0.3) / 1.2)                         # from 28 s: colour by effect
    n = int(70 * ss((t - 0.3) / 3.2)) if t < 6 else 70
    for k in range(n):
        x, y = GRID[k]
        col = GOLD
        if sort > 0:
            tgt = GOLD if k == HELP else (RED if k in HARM else (95, 105, 135))
            col = tuple(lerp(GOLD[i], tgt[i], sort) for i in range(3))
        r = 17 + (6 * sort * (0.5 + 0.5 * math.sin(4 * T)) if k == HELP else 0)
        if k == HELP and sort > 0:
            circ(d, x, y, r * 2.2, fill=rgba(GOLD, 0.25 * sort * a))
        circ(d, x, y, r, fill=rgba(col, a))
    if T < T5 + 0.3:
        lab(texts, str(n), 540, 1425, a * (1 - ss((T - T5) / 0.3)), GOLD, 120)
        note(texts, "new changes in one child: about 70 (eLife 2019)", a * (1 - ss((T - T5) / 0.3)), 1500)
    else:
        lab(texts, "most: nothing", 300, 1400, a * sort, (150, 160, 190), 30)
        lab(texts, "a few: harmful", 560, 1460, a * ss((T - T5 - 1.4) / 0.4), RED, 30)
        lab(texts, "rarely: helps", 800, 1400, a * ss((T - T5 - 2.4) / 0.4), GOLD, 30)
        note(texts, "illustration", a, 1520)


def scene_tree(img, d, T, texts):
    """34 - 40: the tree of life grows; a gold path runs up to you."""
    a = win(T, T6, T7 + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T6
    grow = 8 * ss((t - 0.2) / 3.4)
    for x0, y0, x1, y1, g, path in TREE:
        f = clamp(grow - g)
        if f <= 0:
            continue
        on = path and t > 3.0
        line(d, [(x0, y0), (lerp(x0, x1, f), lerp(y0, y1, f))], rgba(GOLD if on else (120, 200, 170), a * (0.95 if on else 0.75)),
             max(2.0, 13 - 1.6 * g) + (2 if on else 0))
    x, y = TIP[2], TIP[3]
    al = a * ss((t - 3.4) / 0.4)
    circ(d, x, y, 13, fill=rgba(GOLD, al)); lab(texts, "you", x, y - 40, al, GOLD, 34)
    lab(texts, "first cells, about 4 billion years ago", 540, 1500, a * ss((t - 0.3) / 0.4), GREY, 26, INT)
    note(texts, "illustration", a)


def scene_q(img, d, T, texts):
    """40 - end: you, carrying your 70 new changes; a pointer to the long video."""
    a = win(T, T7, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T7
    person(d, 400, 1440, 520, a)
    marks = {i: (GOLD, 1.0) for i in HOOK_MARKS}
    draw_helix(d, 740, 1110, 560, math.pi / 2, 60, 1.4 * T, a, n=34, marks=marks, bead=8)
    lab(texts, "Full story: “From Atoms to Us”", 540, 720, a * ss((t - 0.5) / 0.4), CYAN, 30)


SCENES = (scene_hook, scene_letters, scene_copy, scene_slip, scene_seventy, scene_tree, scene_q)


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


if __name__ == "__main__":
    for t in sys.argv[1:]:
        frame(float(t)).save(f"frame_{float(t):05.1f}.png")
