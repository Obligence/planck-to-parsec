#!/usr/bin/env python3
"""Space is hitting your DNA right now (cosmic rays and DNA damage).
Cosmic rays hit the atmosphere and make showers of secondary particles that reach the ground (CDC, "Radiation from
space"); at ground level cosmic radiation gives about 0.33 mSv a year in the US (CDC). Ionizing radiation makes about
36 DNA double-strand breaks per cell per gray (Rothkamm & Lobrich, PNAS 2003, BioNumbers 100423), so 0.33 mSv a year
gives roughly 0.012 breaks per cell per year: about one per cell in a lifetime (our rough estimate, labelled as such).
Each cell's own chemistry causes tens of thousands of DNA lesions a day, almost all repaired (Jackson & Bartek,
Nature 2009). On the way to Mars, Curiosity's RAD instrument measured about 1.8 mSv a day inside the spacecraft
(Zeitlin et al., Science 2013; SwRI), about 5 years of the ground-level cosmic dose each day; about 0.66 Sv for a
round trip. All pictures are schematic and labelled as illustrations; the ship and figures are original drawings.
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
    (0.0, 4.5, None, "Space is hitting | *your DNA* right now"),
    (4.5, 10.0, "COSMIC RAYS", "Particles from space | *shower down on us*"),
    (10.0, 16.0, "A DIRECT HIT", "One can snap | *both strands* of DNA"),
    (16.0, 22.0, "HOW OFTEN?", "About *once per cell* | in a lifetime"),
    (22.0, 28.0, "YOUR OWN CHEMISTRY", "*Tens of thousands* | of hits a day, repaired"),
    (28.0, 34.0, "ON THE WAY TO MARS", "Every day: about *5 years* | of cosmic rays on Earth"),
    (34.0, 39.5, "THE DIFFERENCE", "Air shields us. In space, | only *the ship* does"),
    (39.5, 44.0, "@question", "*Would you risk the radiation to go to Mars?*"),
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


# ---------- the air shower: a branching tree of particle tracks ----------
def _shower():
    segs = []

    def grow(x, y, ang, L, gen, t0):
        x1, y1 = x + L * math.sin(ang), y + L * math.cos(ang)
        segs.append((x, y, x1, y1, gen, t0, t0 + L / 320.0))
        if gen < 6:
            k = 2 if gen < 3 else (2 if _rng.uniform() < 0.6 else 1)
            for j in range(k):
                da = (_rng.uniform(0.12, 0.42) * (1 if j == 0 else -1)) if k == 2 else _rng.normal(0, 0.15)
                grow(x1, y1, ang + da, L * _rng.uniform(0.72, 0.9), gen + 1, t0 + L / 320.0)
    grow(560, 760, -0.08, 150, 0, 0.0)
    return segs


SHOWER = _shower()


# ---------- scenes ----------
T_SH, T_HIT, T_LIFE, T_CHEM, T_MARS, T_DIFF, T_Q = 4.5, 10.0, 16.0, 22.0, 28.0, 34.0, 39.5
HOOK_P = [(_rng.uniform(-0.6, 4.6), _rng.uniform(0, 1080), _rng.uniform(-1.0, 1.0)) for _ in range(14)]


def scene_hook(img, d, T, texts):
    """0 - 4.5: a turning DNA helix with particles from space streaking through."""
    a = win(T, -1.0, T_SH + 0.2, 0.2, 0.5)
    if a <= 0.004:
        return
    for t0, x0, sl in HOOK_P:
        p = (T - t0) / 0.7
        if -0.05 < p < 1.3:
            streak(d, x0, 640, x0 + sl * 500 + 120, 1500, p, a * 0.75, CYAN, 0.3, 2.5)
    draw_helix(d, 540, 1085, 780, 1.25, 78, 1.7 * T, a, n=44, bead=10)
    p = (T - 0.9) / 1.0                                     # one particle goes straight through the helix
    streak(d, 900, 650, 180, 1520, p, a, GOLD, 0.3, 4)
    spark(d, 540 + 0.0, 1085, (T - 1.4) / 0.6, a, GOLD, 70)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_shower(img, d, T, texts):
    """4.5 - 10: a cosmic ray hits the top of the air and showers down to the ground."""
    a = win(T, T_SH, T_HIT + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_SH
    for k in range(12):                                     # the air: thicker toward the ground
        y = 760 + k * 56
        line(d, [(0, y), (1080, y)], rgba((60, 120, 220), (0.025 + 0.012 * k) * a), 56)
    poly(d, [(0, 1432), (1080, 1432), (1080, 1920), (0, 1920)], fill=rgba((12, 24, 30), a))
    line(d, [(0, 1432), (1080, 1432)], rgba((90, 160, 120), 0.8 * a), 3)
    person(d, 590, 1430, 74, a)
    streak(d, 590, 560, 560, 760, (t - 0.1) / 0.7, a, GOLD, 0.4, 5)
    tau = t - 0.75
    if tau > 0:
        spark(d, 560, 760, tau / 0.6, a, GOLD, 50)
        for x0, y0, x1, y1, gen, s0, s1 in SHOWER:
            if tau <= s0:
                continue
            f = clamp((tau - s0) / (s1 - s0))
            y1c = min(y1, 1432); 
            if y0 >= 1432:
                continue
            if y1 > 1432:
                x1 = x0 + (x1 - x0) * (1432 - y0) / (y1 - y0); y1 = 1432
            col = GOLD if gen == 0 else (CYAN if gen % 2 else (200, 230, 255))
            line(d, [(x0, y0), (lerp(x0, x1, f), lerp(y0, y1, f))], rgba(col, a * (0.9 - 0.08 * gen)), max(1.4, 4 - 0.45 * gen))
            if f < 1:
                circ(d, lerp(x0, x1, f), lerp(y0, y1, f), 3.2, fill=rgba(WHITE, a))
    label_at(texts, "a cosmic ray (mostly protons)", 540, 690 + 0 * t, a * ss((t - 0.2) / 0.4), GOLD, 30)
    label_at(texts, "a shower of particles", 300, 1110, a * ss((t - 1.8) / 0.5), CYAN, 30)
    label_at(texts, "you", 680, 1400, a * ss((t - 0.6) / 0.4), WHITE, 30)
    texts.append((label_sprite("illustration · not to scale", size=26, fill=GREY), 240, 1475, a))


def scene_hit(img, d, T, texts):
    """10 - 16: one particle crosses a cell and snaps both strands of its DNA."""
    a = win(T, T_HIT, T_LIFE + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_HIT
    cx, cy = 540, 1090
    circ(d, cx, cy, 345, fill=rgba((40, 70, 90), 0.25 * a), outline=rgba((120, 200, 180), 0.6 * a), width=3)
    circ(d, cx, cy, 225, fill=rgba((90, 60, 140), 0.30 * a), outline=rgba((190, 150, 255), 0.6 * a), width=2.5)
    th = 1.6 + 1.2 * t * (1 - ss((t - 2.0) / 1.0))
    gap = 46 * ss((t - 2.05) / 0.9)
    draw_helix(d, cx, cy, 400, 0.12, 46, th, a, n=30, cut=15 if t > 2.0 else None, gap=gap, bead=7)
    p = (t - 1.45) / 1.1
    streak(d, 990, 640, 90, 1540, p, a, GOLD, 0.3, 4.5)
    spark(d, cx, cy, (t - 2.0) / 0.7, a, GOLD, 80)
    label_at(texts, "a cell", cx - 250, cy - 300, a * ss((t - 0.3) / 0.4), (150, 220, 200), 28)
    label_at(texts, "its DNA", cx, cy + 120, a * ss((t - 0.7) / 0.4) * (1 - ss((t - 1.9) / 0.3)), (200, 180, 255), 28)
    label_at(texts, "both strands broken", cx, cy + 120, a * ss((t - 2.6) / 0.4), GOLD, 32)
    texts.append((label_sprite("illustration · not to scale", size=26, fill=GREY), 240, 700, a))


def scene_life(img, d, T, texts):
    """16 - 22: at ground level, about one such break per cell in a whole lifetime."""
    a = win(T, T_LIFE, T_CHEM + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_LIFE
    age = 80 * ss((t - 0.3) / 4.6)
    x0, x1, yb = 150, 930, 1330
    line(d, [(x0, yb), (x1, yb)], rgba(WHITE, 0.5 * a), 3)
    line(d, [(x0, yb), (x0 + (x1 - x0) * age / 80, yb)], rgba(CYAN, a), 6)
    for k in range(0, 81, 10):
        x = x0 + (x1 - x0) * k / 80
        line(d, [(x, yb - 10), (x, yb + 10)], rgba(WHITE, 0.6 * a), 2)
        label_at(texts, str(k), x, yb + 36, a, GREY, 24, INT)
    xm = x0 + (x1 - x0) * age / 80
    circ(d, xm, yb, 10, fill=rgba(CYAN, a))
    label_at(texts, f"age {int(age)}", xm, yb - 40, a, CYAN, 28)
    hit_age = 47.0
    hit = age >= hit_age
    th = 1.5 * T
    circ(d, 540, 1000, 165, fill=rgba((40, 70, 90), 0.25 * a), outline=rgba((120, 200, 180), 0.6 * a), width=3)
    circ(d, 540, 1000, 110, fill=rgba((90, 60, 140), 0.3 * a), outline=rgba((190, 150, 255), 0.5 * a), width=2)
    th_hit = None
    if hit:
        # time when the marker passed the hit age (invert the age curve numerically)
        ts = np.linspace(0, 6, 600); ages = 80 * np.array([ss((q - 0.3) / 4.6) for q in ts])
        th_hit = float(ts[np.argmax(ages >= hit_age)])
    gap = 22 * ss((t - th_hit) / 0.6) if hit else 0.0
    draw_helix(d, 540, 1000, 190, 0.1, 24, th, a, n=18, cut=9 if hit else None, gap=gap, bead=5)
    if hit:
        spark(d, 540, 1000, (t - th_hit) / 0.6, a, GOLD, 60)
        streak(d, 760, 780, 320, 1220, (t - th_hit + 0.35) / 0.7, a, GOLD, 0.3, 3.5)
    label_at(texts, "one cell, a whole lifetime", 540, 780, a * ss((t - 0.2) / 0.4), WHITE, 30)
    label_at(texts, "about 1 break, ever", 540, 1440, a * ss((t - th_hit - 0.4) / 0.4) if hit else 0, GOLD, 36)
    texts.append((label_sprite("rough estimate, ground level (CDC, PNAS 2003)", size=24, fill=GREY), 330, 700, a))


CHEM_EV = sorted((float(_rng.uniform(T_CHEM - 0.2, T_MARS + 0.3)), int(_rng.integers(2, 46))) for _ in range(110))


def scene_chem(img, d, T, texts):
    """22 - 28: the cell's own chemistry nicks its DNA all the time, and repair fixes almost all of it."""
    a = win(T, T_CHEM, T_MARS + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_CHEM
    marks = {}
    for t0, i in CHEM_EV:
        q = T - t0
        if 0 <= q < 1.0:
            if q < 0.45:
                marks[i] = (RED, ss(q / 0.1))
            else:
                marks[i] = (CYAN, 1 - ss((q - 0.6) / 0.4))
    draw_helix(d, 540, 1070, 780, math.pi / 2 - 0.12, 84, 0.9 * T, a, n=48, marks=marks, bead=9)
    label_at(texts, "damage", 230, 900, a * ss((t - 0.3) / 0.4), RED, 32)
    label_at(texts, "repaired", 850, 1230, a * ss((t - 0.9) / 0.4), CYAN, 32)
    label_at(texts, "every cell, every day", 540, 1440, a * ss((t - 1.6) / 0.4), WHITE, 32)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


MARS_EV = [(float(_rng.uniform(T_MARS - 0.5, T_DIFF + 0.5)), float(_rng.uniform(80, 1000)), float(_rng.uniform(-0.6, 0.6))) for _ in range(60)]


def arc_pt(s):
    """Transfer path from Earth (lower left) to Mars (upper right)."""
    x = lerp(230, 850, s); y = lerp(1360, 830, s) - 260 * math.sin(math.pi * s)
    return x, y


def scene_mars(img, d, T, texts):
    """28 - 34: on the way to Mars, each day brings about 5 years of Earth's ground-level cosmic dose."""
    a = win(T, T_MARS, T_DIFF + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_MARS
    for t0, x0, sl in MARS_EV:
        p = (T - t0) / 0.6
        if -0.05 < p < 1.3:
            streak(d, x0, 660, x0 + sl * 600, 1500, p, a * 0.55, CYAN, 0.3, 2)
    for k in range(40):
        x, y = arc_pt(k / 39)
        if k % 2 == 0:
            circ(d, x, y, 2.5, fill=rgba(WHITE, 0.45 * a))
    earth(d, 230, 1360, 70, a); mars(d, 850, 830, 55, a)
    s = 0.12 + 0.55 * ss(t / 5.8)
    x, y = arc_pt(s); x2, y2 = arc_pt(s + 0.01)
    ship(d, x, y, math.atan2(y2 - y, x2 - x), a, 1.1, T)
    # the two doses, as bars
    bx, base = (640, 840), 1440
    g = ss((t - 1.6) / 1.2)
    for k, (val, name, col) in enumerate(((0.33, "1 year on Earth", (150, 200, 255)), (1.8, "1 day to Mars", GOLD))):
        h = val * 175 * g
        poly(d, [(bx[k] - 45, base - h), (bx[k] + 45, base - h), (bx[k] + 45, base), (bx[k] - 45, base)], fill=rgba(col, 0.85 * a))
        label_at(texts, f"{val:g} mSv", bx[k], base - h - 26, a * g, col, 28)
        label_at(texts, name, bx[k], base - h - 60, a * g, WHITE, 24, INT)
    label_at(texts, "Earth", 230, 1260, a, (150, 200, 255), 28)
    label_at(texts, "Mars", 850, 750, a, (255, 170, 130), 28)
    texts.append((label_sprite("cosmic dose; Mars trip measured inside the craft (NASA Curiosity)", size=22, fill=GREY), 420, 700, a))


DIFF_L = [(float(_rng.uniform(T_DIFF - 0.5, T_Q + 0.5)), float(_rng.uniform(70, 480))) for _ in range(26)]
DIFF_R = [(float(_rng.uniform(T_DIFF - 0.5, T_Q + 0.5)), float(_rng.uniform(600, 1010))) for _ in range(26)]


def scene_diff(img, d, T, texts):
    """34 - 39.5: on Earth the air stops most of it; in deep space only the ship's walls stand in the way."""
    a = win(T, T_DIFF, T_Q + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_DIFF
    for k in range(10):
        y = 1000 + k * 44
        line(d, [(50, y), (520, y)], rgba((60, 120, 220), (0.05 + 0.025 * k) * a), 44)
    poly(d, [(50, 1432), (520, 1432), (520, 1600), (50, 1600)], fill=rgba((12, 24, 30), a))
    line(d, [(50, 1432), (520, 1432)], rgba((90, 160, 120), 0.8 * a), 3)
    person(d, 285, 1430, 74, a)
    for t0, x0 in DIFF_L:
        p = (T - t0) / 0.6
        if -0.05 < p < 1.6:
            yend = 1000 + 260 * ((x0 * 7) % 1.0) * 0.6 + 60
            streak(d, x0, 660, x0 + 40, yend, p, a * 0.75, CYAN, 0.35, 2.5)
            if p > 1:
                spark(d, x0 + 40, yend, (p - 1) / 0.5, a * 0.6, CYAN, 18)
    line(d, [(540, 690), (540, 1470)], rgba(WHITE, 0.25 * a), 2)
    for t0, x0 in DIFF_R:
        p = (T - t0) / 0.6
        if -0.05 < p < 1.3:
            streak(d, x0, 660, x0 - 60, 1500, p, a * 0.75, CYAN, 0.3, 2.5)
    ship(d, 800, 1120, -0.25 + 0.05 * math.sin(T), a, 1.7, T)
    label_at(texts, "a thick blanket of air", 285, 960, a * ss((t - 0.3) / 0.4), (150, 200, 255), 28)
    label_at(texts, "only the ship's walls", 800, 960, a * ss((t - 0.9) / 0.4), GOLD, 28)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_q(img, d, T, texts):
    """39.5 - end: a ship on its way to Mars."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    mars(d, 700, 1080, 230, a)
    ship(d, 300 + 22 * t, 1360 - 14 * t, -0.55, a, 1.6, T)


SCENES = (scene_hook, scene_shower, scene_hit, scene_life, scene_chem, scene_mars, scene_diff, scene_q)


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
