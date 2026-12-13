#!/usr/bin/env python3
"""From Atoms to Us: how evolution works (Planck to Parsec's first long video, 16:9).
Facts and sources: about 70 new mutations per child, more with older fathers (Coop & Pritchard, Human Population
Genomics); genome about 3 billion base pairs, letters A T G C (NHGRI); about 30 trillion human cells (Sender, Fuchs &
Milo, PLoS Biol 2016); replication with proofreading and repair: less than one error per billion bases (Kunkel/Ganai
review, PMC3639319); tens of thousands of DNA lesions per cell per day (Jackson & Bartek, Nature 2009); cosmic rays about
1% of new germline mutations is our rough estimate from the BEIR VII doubling dose (1 Gy) and the CDC cosmic dose
(0.33 mSv a year, 11% of natural exposure); lactase persistence: milk used in Europe for about 9,000 years, the trait
common only by about 3,000 years ago, about one third of adults worldwide, selection linked to famine and disease
(Evershed et al., Nature 2022; University of Bristol); Lenski long-term evolution experiment: 12 populations since 1988,
Cit+ by 31,500 generations after earlier potentiating mutations (Blount, Borland & Lenski, PNAS 2008); MEGA-plate:
resistance to 1,000 times the trimethoprim dose in about 10 days (Baym et al., Science 2016; Harvard Gazette); Earth
4.54 billion years (USGS); stromatolites 3.5 billion years and oxygen from cyanobacteria at least 2.4 billion years ago,
Cambrian from 541 million years ago (Smithsonian NMNH); dinosaur extinction 66.0 million years ago (NHM London); Homo
sapiens about 300,000 years (Hublin et al., Nature 2017); LUCA about 4.2 billion years, debated (Moody et al., Nature
Ecology & Evolution 2024); RNA world and a 45-nucleotide RNA that copies other strands; the origin of life is unsolved
(Quanta Magazine, November 2026). Clock times: 24 h x (1 - age / 4.54 billion years).
All pictures are schematic and labelled as illustrations where needed; all figures are original drawings.
Standard output: 3840x2160 (4K, 16:9), 30 fps. Set PS_SCALE=1 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1920, 1080, 524.930
S = int(os.environ.get("PS_SCALE", "2"))
FPS = int(os.environ.get("PS_FPS", "30"))
POP = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
POPS = "/usr/share/fonts/truetype/google-fonts/Poppins-SemiBold.ttf"
INT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
for p in (POPS, INT):
    if not os.path.exists(p):
        POPS = INT = POP

WHITE, CYAN, GOLD = (255, 255, 255), (110, 225, 255), (255, 196, 92)
GREY = (170, 180, 205)
RED, GREEN, VIOLET = (255, 100, 100), (120, 220, 140), (190, 160, 255)

CAPTIONS = [  # start, end, kicker, text (picture time = narration time: each span is the line plus 0.9 s)
    (0.000, 6.570, None, '*70 new changes* in your DNA'),
    (6.570, 15.270, 'FROM ATOMS TO US', 'Mistakes, over *4 billion years*'),
    (15.270, 23.460, 'FROM ATOMS TO US', 'From chemistry to *creatures like us*'),
    (23.460, 29.600, 'FROM ATOMS TO US', 'Step by step'),
    (29.600, 35.830, '1 · THE CODE', 'The same instructions in *every cell*'),
    (35.830, 43.720, '1 · THE CODE', 'A twisted ladder of *4 letters*'),
    (43.720, 51.540, '1 · THE CODE', '*A* pairs with *T* and *G* with *C*'),
    (51.540, 56.760, '1 · THE CODE', 'Unzip, and *copy*'),
    (56.760, 60.610, '1 · THE CODE', '*3 billion* letters'),
    (60.610, 67.650, '1 · THE CODE', '*30 trillion* cells'),
    (67.650, 76.730, '1 · THE CODE', 'Less than *1 mistake per billion* letters'),
    (76.730, 84.800, '1 · THE CODE', 'A few *slip through*'),
    (84.800, 88.850, '2 · MISTAKES IN THE CODE', 'A change is *a mutation*'),
    (88.850, 96.270, '2 · MISTAKES IN THE CODE', 'Swapped, lost, or *copied twice*'),
    (96.270, 105.020, '2 · MISTAKES IN THE CODE', '*Tens of thousands* of hits a day'),
    (105.020, 108.880, '2 · MISTAKES IN THE CODE', 'Repaired. *Almost* all.'),
    (108.880, 117.120, '2 · MISTAKES IN THE CODE', 'Radiation: rocks, air, *space*'),
    (117.120, 125.200, '2 · MISTAKES IN THE CODE', 'Cosmic rays: *about 1 in 100*'),
    (125.200, 132.460, '2 · MISTAKES IN THE CODE', 'Only *eggs and sperm* pass it on'),
    (132.460, 139.860, '2 · MISTAKES IN THE CODE', '*About 70 new* per child'),
    (139.860, 148.520, '2 · MISTAKES IN THE CODE', 'Most do nothing. *A few help.*'),
    (148.520, 151.320, '3 · FROM A LETTER TO A BODY', 'Why does *one letter* matter?'),
    (151.320, 158.920, '3 · FROM A LETTER TO A BODY', '*3 letters* = 1 building block'),
    (158.920, 167.730, '3 · FROM A LETTER TO A BODY', 'Proteins: *the machines of life*'),
    (167.730, 176.030, '3 · FROM A LETTER TO A BODY', 'One letter, *a different protein*'),
    (176.030, 183.280, '3 · FROM A LETTER TO A BODY', 'Or a change in *the switch*'),
    (183.280, 186.930, '3 · FROM A LETTER TO A BODY', 'A real example'),
    (186.930, 195.270, '3 · FROM A LETTER TO A BODY', '*Lactase* digests milk sugar'),
    (195.270, 202.650, '3 · FROM A LETTER TO A BODY', 'The switch *stays on*'),
    (202.650, 206.870, '3 · FROM A LETTER TO A BODY', 'About *1 adult in 3*'),
    (206.870, 219.290, '3 · FROM A LETTER TO A BODY', 'Common only in the last *3,000 years*'),
    (219.290, 228.630, '3 · FROM A LETTER TO A BODY', 'Survivors *pass it on*'),
    (228.630, 234.930, '3 · FROM A LETTER TO A BODY', '*Natural selection*'),
    (234.930, 240.410, '4 · NATURAL SELECTION', 'It needs *3 things*'),
    (240.410, 248.700, '4 · NATURAL SELECTION', 'Vary, inherit, *too many to survive*'),
    (248.700, 258.430, '4 · NATURAL SELECTION', 'Helpful traits *spread*'),
    (258.430, 264.990, '4 · NATURAL SELECTION', 'Random mutations, *non-random* selection'),
    (264.990, 267.680, '4 · NATURAL SELECTION', 'Can we *watch it happen?*'),
    (267.680, 278.490, '4 · NATURAL SELECTION', '*12 flasks,* since 1988'),
    (278.490, 286.040, '4 · NATURAL SELECTION', '*6 or 7 generations* a day'),
    (286.040, 293.990, '4 · NATURAL SELECTION', "*Citrate:* food they can't use"),
    (293.990, 303.620, '4 · NATURAL SELECTION', 'Generation *31,500*'),
    (303.620, 310.920, '4 · NATURAL SELECTION', 'The citrate eaters *took over*'),
    (310.920, 321.680, '4 · NATURAL SELECTION', 'A giant dish with *antibiotic bands*'),
    (321.680, 330.090, '4 · NATURAL SELECTION', '*1,000 times* the dose, in *10 days*'),
    (330.090, 338.070, '4 · NATURAL SELECTION', '*Antibiotic resistance*'),
    (338.070, 343.980, '5 · FOUR BILLION YEARS IN ONE DAY', 'We need *time*'),
    (343.980, 350.970, '5 · FOUR BILLION YEARS IN ONE DAY', "Earth's history in *one day*"),
    (350.970, 354.130, '5 · FOUR BILLION YEARS IN ONE DAY', '*Midnight:* Earth forms'),
    (354.130, 363.090, '5 · FOUR BILLION YEARS IN ONE DAY', '*5:30 am:* microbes'),
    (363.090, 369.830, '5 · FOUR BILLION YEARS IN ONE DAY', 'Single cells, *all morning*'),
    (369.830, 379.000, '5 · FOUR BILLION YEARS IN ONE DAY', '*Late morning:* oxygen'),
    (379.000, 387.800, '5 · FOUR BILLION YEARS IN ONE DAY', '*9 pm:* the Cambrian explosion'),
    (387.800, 397.600, '5 · FOUR BILLION YEARS IN ONE DAY', '*11:39 pm:* the asteroid'),
    (397.600, 406.420, '5 · FOUR BILLION YEARS IN ONE DAY', 'Humans: *the last 6 seconds*'),
    (406.420, 412.970, '5 · FOUR BILLION YEARS IN ONE DAY', 'Copy, mistake, *keep what works*'),
    (412.970, 422.630, '5 · FOUR BILLION YEARS IN ONE DAY', 'An *unbroken chain* of survivors'),
    (422.630, 431.660, '5 · FOUR BILLION YEARS IN ONE DAY', 'One code, *one ancestor*'),
    (431.660, 439.530, '5 · FOUR BILLION YEARS IN ONE DAY', 'About *4.2 billion years* ago (debated)'),
    (439.530, 446.380, '6 · THE FIRST STEP', 'Where did *the first copier* come from?'),
    (446.380, 454.040, '6 · THE FIRST STEP', '*Still an open question*'),
    (454.040, 464.370, '6 · THE FIRST STEP', 'The *RNA world* idea'),
    (464.370, 472.990, '6 · THE FIRST STEP', 'Copy, mutate, *compete*'),
    (472.990, 481.330, '6 · THE FIRST STEP', 'An RNA copier, *45 letters* long'),
    (481.330, 487.070, '6 · THE FIRST STEP', 'Not life, but *a hint*'),
    (487.070, 490.280, 'THE WHOLE STORY', 'The whole story'),
    (490.280, 501.210, 'THE WHOLE STORY', 'Molecules that *copy themselves*'),
    (501.210, 509.150, 'THE WHOLE STORY', '*4 billion years* later'),
    (509.150, 520.130, 'THE WHOLE STORY', 'You: *one of its newest results*'),
    (520.130, 524.930, '@question', '*What was the hardest step from chemistry to us?*'),
]

# ---------- music-only interludes between chapters (Reza, 2026-12-13) ----------
# After the last line of each chapter the narration stops (the line ends in "[6]" in the narration file), the caption
# fades, the picture lingers while the music rises, then a chapter card for what comes next appears. The idea comes
# from long science documentaries such as Cosmos: A Spacetime Odyssey, which let a strong image sit with the music
# before moving on. The timings above are the spoken timeline; each pause pushes everything after it later.
PAUSE = 6.0
CHAPTER_AFTER = {3: ("CHAPTER 1", "The code"), 11: ("CHAPTER 2", "Mistakes in the code"),
                 20: ("CHAPTER 3", "From a letter to a body"), 32: ("CHAPTER 4", "Natural selection"),
                 45: ("CHAPTER 5", "Four billion years in one day"), 58: ("CHAPTER 6", "The first step"),
                 64: ("FINALE", "The whole story")}
_shift, _caps, PAUSES = 0.0, [], []
for _i, (_s, _e, _k, _x) in enumerate(CAPTIONS):
    _s, _e = _s + _shift, _e + _shift
    if _i in CHAPTER_AFTER:
        PAUSES.append((_e, _e + PAUSE, _i)); _e += PAUSE; _shift += PAUSE
    _caps.append((round(_s, 3), round(_e, 3), _k, _x))
CAPTIONS = _caps; DUR = round(DUR + _shift, 3)
LT = [c[0] for c in CAPTIONS] + [DUR]
COVER_VIEW = (960, 640, 1.35)   # the tree of life with 'you' at its tip, for the 16:9 cover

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



# ---------- drawing helpers ----------
def poly(d, pts, fill=None, outline=None, width=1.0):
    args = []
    if outline is not None and outline[3] > 0:
        args.append(aggdraw.Pen(tuple(outline[:3]), float(max(1.0, width * S)), outline[3]))
    if fill is not None and fill[3] > 0:
        args.append(aggdraw.Brush(tuple(fill[:3]), fill[3]))
    if args:
        d.d.polygon([float(v) * S for p in pts for v in p], *args)


def rrect(d, x0, y0, x1, y1, r, fill=None, outline=None, width=1.0):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(7):
            an = math.radians(a0 + 15 * k)
            pts.append((cx + r * math.cos(an), cy + r * math.sin(an)))
    poly(d, pts, fill, outline, width)


def make_bg():
    y = np.linspace(0, 1, H * S)[:, None, None]
    col = np.array([8, 12, 30]) * (1 - y) + np.array([2, 3, 10]) * y
    return Image.fromarray(np.repeat(col, W * S, axis=1).astype(np.uint8), "RGB")


BG = make_bg()
_rng = np.random.default_rng(28)
STARS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(0.6, 1.5), _rng.uniform(0.08, 0.26), _rng.uniform(0, 6.3))
         for _ in range(170)]


def lt(T, i):
    return T - LT[i]


def lab(texts, text, x, y, a, col=WHITE, size=34, path=POP):
    if a > 0.004:
        texts.append((label_sprite(text, path, size, col), x, y, a))


def note(texts, text, a):
    lab(texts, text, 960, 1052, a, GREY, 24, INT)


LETTER_COL = {"A": (255, 120, 120), "T": (255, 210, 100), "G": (120, 220, 140), "C": (110, 180, 255), "U": (255, 170, 230)}
PAIR = {"A": "T", "T": "A", "G": "C", "C": "G"}


def tile(d, texts, x, y, ch, a, size=46, col=None, glow=0.0):
    c = col or LETTER_COL.get(ch, WHITE)
    h = size * 0.62
    if glow > 0:
        rrect(d, x - h - 8, y - h - 8, x + h + 8, y + h + 8, 14, fill=rgba(c, 0.25 * glow * a))
    rrect(d, x - h, y - h, x + h, y + h, 10, fill=rgba(tuple(int(v * 0.28) for v in c), 0.95 * a), outline=rgba(c, a), width=2.5)
    lab(texts, ch, x, y + 1, a, c, int(size * 0.72))


def arrow(d, x0, y0, x1, y1, a, col=WHITE, w=4, head=16):
    line(d, [(x0, y0), (x1, y1)], rgba(col, a), w)
    an = math.atan2(y1 - y0, x1 - x0)
    poly(d, [(x1, y1), (x1 - head * math.cos(an - 0.45), y1 - head * math.sin(an - 0.45)),
             (x1 - head * math.cos(an + 0.45), y1 - head * math.sin(an + 0.45))], fill=rgba(col, a))


# ---------- DNA double helix ----------
_BASEIDX = _rng.integers(0, 4, 400)
BASES4 = [LETTER_COL[c] for c in "ATGC"]


def draw_helix(d, cx, cy, length, ang, R, phase, a, n=40, marks=None, bead=9.0):
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = -sa, ca
    items = []
    for i in range(n):
        s = (i / (n - 1) - 0.5) * length
        th = 0.36 * i + phase
        pts = []
        for k, off in enumerate((0.0, 2.3)):
            w = R * math.cos(th + off); z = math.sin(th + off)
            x, y = cx + s * ca + w * px, cy + s * sa + w * py
            pts.append((x, y, z)); items.append((z, 0, (x, y, k)))
        items.append(((pts[0][2] + pts[1][2]) / 2 - 0.01, 1, (pts[0], pts[1], i)))
    items.sort(key=lambda t: t[0])
    for z, kind, dat in items:
        sh = 0.55 + 0.45 * (z + 1) / 2
        if kind == 1:
            (x0, y0, z0), (x1, y1, z1), i = dat
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            c0, c1 = BASES4[_BASEIDX[i]], BASES4[(_BASEIDX[i] ^ 1)]
            line(d, [(x0, y0), (mx, my)], rgba(tuple(int(v * sh) for v in c0), 0.95 * a), bead * 0.6)
            line(d, [(mx, my), (x1, y1)], rgba(tuple(int(v * sh) for v in c1), 0.95 * a), bead * 0.6)
            if marks and i in marks:
                col, al = marks[i]
                circ(d, mx, my, bead * 2.4, fill=rgba(col, 0.28 * al * a)); circ(d, mx, my, bead * 1.2, fill=rgba(col, al * a))
        else:
            x, y, k = dat
            col = (120, 200, 255) if k == 0 else VIOLET
            circ(d, x, y, bead * 1.9, fill=rgba(col, 0.10 * a * sh))
            circ(d, x, y, bead, fill=rgba(tuple(int(v * sh) for v in col), a))


def streak(d, x0, y0, x1, y1, p, a, col=CYAN, tail=0.22, w=3.0):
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


def spark(d, x, y, t, a, col=GOLD, r=60):
    if not 0 <= t <= 1 or a <= 0.004:
        return
    f = 1 - t
    circ(d, x, y, r * (0.3 + 0.9 * t), outline=rgba(col, 0.8 * f * a), width=4)
    circ(d, x, y, r * 0.5 * f + 4, fill=rgba(WHITE, 0.9 * f * a))


# ---------- icons ----------
def person(d, x, y, h, a, col=(225, 232, 245)):
    circ(d, x, y - h * 0.88, h * 0.11, fill=rgba(col, a))
    poly(d, [(x - h * 0.13, y - h * 0.74), (x + h * 0.13, y - h * 0.74), (x + h * 0.1, y - h * 0.38), (x - h * 0.1, y - h * 0.38)], fill=rgba(col, a))
    line(d, [(x - h * 0.06, y - h * 0.4), (x - h * 0.1, y)], rgba(col, a), h * 0.07)
    line(d, [(x + h * 0.06, y - h * 0.4), (x + h * 0.1, y)], rgba(col, a), h * 0.07)
    line(d, [(x - h * 0.13, y - h * 0.7), (x - h * 0.2, y - h * 0.42)], rgba(col, a), h * 0.06)
    line(d, [(x + h * 0.13, y - h * 0.7), (x + h * 0.2, y - h * 0.42)], rgba(col, a), h * 0.06)


def cell(d, x, y, r, a, col=(120, 200, 180), nuc=True):
    circ(d, x, y, r, fill=rgba(tuple(int(v * 0.3) for v in col), 0.6 * a), outline=rgba(col, 0.85 * a), width=3)
    if nuc:
        circ(d, x + r * 0.1, y - r * 0.05, r * 0.42, fill=rgba((90, 60, 140), 0.6 * a), outline=rgba(VIOLET, 0.8 * a), width=2)


def rod(d, x, y, ang, L, a, col=(150, 230, 170)):
    ca, sa = math.cos(ang), math.sin(ang)
    line(d, [(x - ca * L / 2, y - sa * L / 2), (x + ca * L / 2, y + sa * L / 2)], rgba(col, a), L * 0.42)


def fish(d, x, y, s, a, col=(110, 180, 255)):
    poly(d, [(x + s, y), (x + s * 0.2, y - s * 0.45), (x - s * 0.6, y - s * 0.2), (x - s * 0.6, y + s * 0.2), (x + s * 0.2, y + s * 0.45)], fill=rgba(col, a))
    poly(d, [(x - s * 0.55, y), (x - s * 1.05, y - s * 0.4), (x - s * 1.05, y + s * 0.4)], fill=rgba(col, a))
    circ(d, x + s * 0.55, y - s * 0.08, s * 0.07, fill=rgba((10, 20, 40), a))


def leaf(d, x, y, s, a, col=(120, 220, 140)):
    pts = [(x + s * math.cos(u) * 0.5 * (1 + math.cos(u)) * 0 + s * math.sin(u) * 0.45 * math.sin(u) * 0 + s * 0.5 * math.sin(u) * (1 if u < math.pi else -1) * 0, 0) for u in ()]
    pts = []
    for k in range(25):
        u = math.pi * k / 24
        pts.append((x - s + 2 * s * k / 24, y - s * 0.55 * math.sin(u)))
    for k in range(25):
        u = math.pi * k / 24
        pts.append((x + s - 2 * s * k / 24, y + s * 0.55 * math.sin(u)))
    poly(d, pts, fill=rgba(col, a))
    line(d, [(x - s, y), (x + s, y)], rgba((40, 90, 50), a), 2)


def molecule(d, x, y, s, a):
    pts = [(x - s, y + s * 0.3), (x, y - s * 0.4), (x + s, y + s * 0.3)]
    line(d, pts, rgba(WHITE, 0.6 * a), 4)
    for (px, py), c, r in zip(pts, ((255, 120, 120), (200, 200, 210), (110, 180, 255)), (0.32, 0.42, 0.32)):
        circ(d, px, py, s * r, fill=rgba(c, a))


def rna_strand(d, texts, x0, y, seq, a, step=34, wave=10, phase=0.0, sz=26, cols=None, letters=True):
    pts = [(x0 + k * step, y + wave * math.sin(0.7 * k + phase)) for k in range(len(seq))]
    line(d, pts, rgba((255, 170, 230), 0.8 * a), 4)
    for k, ((x, yy), ch) in enumerate(zip(pts, seq)):
        c = (cols[k] if cols else None) or LETTER_COL.get(ch, WHITE)
        circ(d, x, yy, sz * 0.42, fill=rgba(c, a))
        if letters:
            lab(texts, ch, x, yy + 1, a, (10, 15, 30), int(sz * 0.62), POP)
    return pts


def flask(d, x, y, h, a, level=0.6, col=(150, 220, 255), cloudy=0.0):
    w = h * 0.55
    body = [(x - w * 0.18, y - h), (x + w * 0.18, y - h), (x + w * 0.18, y - h * 0.62), (x + w * 0.5, y - h * 0.08),
            (x + w * 0.42, y), (x - w * 0.42, y), (x - w * 0.5, y - h * 0.08), (x - w * 0.18, y - h * 0.62)]
    poly(d, body, fill=rgba((20, 40, 70), 0.6 * a), outline=rgba(WHITE, 0.75 * a), width=2.5)
    ly = y - h * 0.62 * level
    t = clamp((ly - (y - h * 0.62)) / (h * 0.54))
    xl = w * lerp(0.18, 0.5, t)
    liquid = [(x - xl, ly), (x + xl, ly), (x + w * 0.5, y - h * 0.08), (x + w * 0.42, y), (x - w * 0.42, y), (x - w * 0.5, y - h * 0.08)]
    c = tuple(int(lerp(col[i], GOLD[i], cloudy)) for i in range(3))
    poly(d, liquid, fill=rgba(c, (0.35 + 0.45 * cloudy) * a))


def tree_segments(seed=5, depth=7):
    r = np.random.default_rng(seed)
    segs = []

    def grow(x, y, ang, L, dep, t0, path):
        x1, y1 = x + L * math.cos(ang), y + L * math.sin(ang)
        segs.append((x, y, x1, y1, dep, t0, path))
        if dep < depth:
            for j, da in enumerate((-r.uniform(0.25, 0.55), r.uniform(0.25, 0.55))):
                grow(x1, y1, ang + da, L * r.uniform(0.7, 0.85), dep + 1, t0 + 1, path + (j,))
    grow(960, 1010, -math.pi / 2, 170, 0, 0, ())
    return segs


TREE = tree_segments()
YOU_PATH = (1, 0, 1, 1, 0, 1, 0, 1)


def draw_tree(d, texts, a, grow=1.0, hl=0.0, root_label=0.0):
    for x0, y0, x1, y1, dep, t0, path in TREE:
        f = clamp((grow * 8 - t0))
        if f <= 0:
            continue
        on = path == YOU_PATH[:len(path)]
        col = GOLD if (on and hl > 0) else (120, 200, 160)
        al = a * (0.55 + 0.45 * (hl if on else 1 - 0.5 * hl))
        line(d, [(x0, y0), (lerp(x0, x1, f), lerp(y0, y1, f))], rgba(col, al), max(1.5, 9 - dep * 1.1))
    if hl > 0:
        x, y = TREE[0][0], TREE[0][1]
        for x0, y0, x1, y1, dep, t0, path in TREE:
            if path == YOU_PATH[:len(path)] and dep == 7:
                x, y = x1, y1
        circ(d, x, y, 10, fill=rgba(GOLD, a * hl))
        lab(texts, "you", x, y - 34, a * hl, GOLD, 32)
    if root_label > 0:
        circ(d, 960, 1010, 14, fill=rgba(GOLD, a * root_label))


# ---------- scenes (each covers a range of narration lines) ----------
MARK_ORDER = _rng.permutation(64)


def s_open(d, texts, T, a):
    """Lines 0-1: a long helix; 70 new changes light up in gold."""
    t = lt(T, 0)
    n = int(70 * ss((t - 0.6) / 4.2))
    marks = {int(MARK_ORDER[k]): (GOLD, 1.0) for k in range(min(10, (n + 6) // 7))}   # a few marks only: 70 among 3 billion letters
    draw_helix(d, 960, 640, 1560, -0.05, 120, 0.9 * T, a, n=64, marks=marks, bead=10)
    lab(texts, f"{n} new changes", 960, 900, a * ss((t - 0.8) / 0.4), GOLD, 46)
    lab(texts, "illustration, not to scale", 170, 300, a, GREY, 24, INT)


def s_chain(d, texts, T, a):
    """Line 2: from chemistry to creatures."""
    t = lt(T, 2)
    xs = [260, 610, 960, 1310, 1660]
    names = ["chemistry", "copying molecules", "first cells", "animals", "us"]
    for k, (x, nm) in enumerate(zip(xs, names)):
        al = a * ss((t - 0.5 - 0.9 * k) / 0.4)
        if al <= 0.004:
            continue
        y = 640
        if k == 0:
            molecule(d, x, y, 60, al)
        elif k == 1:
            rna_strand(d, texts, x - 110, y, "ACGUAGC", al, step=36, wave=14, phase=T * 2, sz=26, letters=False)
        elif k == 2:
            cell(d, x, y, 90, al)
        elif k == 3:
            fish(d, x, y, 90, al)
        else:
            person(d, x, y + 110, 230, al)
        lab(texts, nm, x, 820, al, WHITE, 32)
        if k < 4:
            arrow(d, x + 110, 640, x + 240, 640, al * ss((t - 0.9 - 0.9 * k) / 0.4), GREY, 3)


def s_map(d, texts, T, a):
    """Line 3: the road map of chapters."""
    t = lt(T, 3)
    names = ["the code", "mistakes", "letter to body", "selection", "deep time", "the first step"]
    pts = [(260 + 280 * k, 640 + 90 * math.sin(k * 1.3)) for k in range(6)]
    for k in range(5):
        line(d, [pts[k], pts[k + 1]], rgba(CYAN, 0.4 * a * ss((t - 0.3 - 0.5 * k) / 0.4)), 4)
    for k, ((x, y), nm) in enumerate(zip(pts, names)):
        al = a * ss((t - 0.2 - 0.5 * k) / 0.4)
        circ(d, x, y, 34, fill=rgba((20, 40, 80), al), outline=rgba(GOLD, al), width=3)
        lab(texts, str(k + 1), x, y, al, GOLD, 34)
        lab(texts, nm, x, y + 70, al, WHITE, 30)


def s_where(d, texts, T, a):
    """Line 4: body -> cell -> DNA."""
    t = lt(T, 4)
    person(d, 420, 900, 520, a * ss(t / 0.4))
    a1 = a * ss((t - 1.0) / 0.4)
    arrow(d, 560, 640, 700, 640, a1, GREY, 3)
    cell(d, 900, 640, 170, a1)
    a2 = a * ss((t - 2.2) / 0.4)
    arrow(d, 1100, 640, 1240, 640, a2, GREY, 3)
    draw_helix(d, 1520, 640, 420, 0, 60, 1.2 * T, a2, n=22, bead=7)
    lab(texts, "you", 420, 980, a, WHITE, 32); lab(texts, "one of your cells", 900, 860, a1, WHITE, 32); lab(texts, "its DNA", 1520, 780, a2, WHITE, 32)


SEQ = "ATGCGTACCTGAGTCA"


def ladder(d, texts, a, x0, y_top, y_bot, seq, step=78, sep=0.0, newp=0.0, hl=0.0, size=44):
    """A flat DNA ladder: top letters seq, bottom letters their partners. sep pulls the halves apart; newp brings new partners."""
    n = len(seq)
    yt, yb = y_top - sep, y_bot + sep
    line(d, [(x0 - 40, yt - 40), (x0 + step * (n - 1) + 40, yt - 40)], rgba((120, 200, 255), a), 6)
    line(d, [(x0 - 40, yb + 40), (x0 + step * (n - 1) + 40, yb + 40)], rgba(VIOLET, a), 6)
    for k, ch in enumerate(seq):
        x = x0 + k * step
        p = PAIR[ch]
        g = hl * (1.0 if ch in "AT" else 0.0)
        tile(d, texts, x, yt, ch, a, size, glow=hl)
        tile(d, texts, x, yb, p, a, size, glow=hl)
        if sep < 1:
            line(d, [(x, yt + 30), (x, yb - 30)], rgba(WHITE, 0.35 * a), 3)
        if newp > 0:
            f = ss(clamp(newp * 1.6 - k * 0.04))
            # new partner for the top half arrives from below; new partner for the bottom half from above
            tile(d, texts, x, lerp(yt + 260, yt + 95, f), p, a * f, size)
            tile(d, texts, x, lerp(yb - 260, yb - 95, f), ch, a * f, size)


def s_ladder(d, texts, T, a):
    """Lines 5-7: the twisted ladder, the pairing rule, unzipping and copying."""
    t5, t6, t7 = lt(T, 5), lt(T, 6), lt(T, 7)
    hx = 1 - ss((t5 - 1.6) / 1.2)
    if hx > 0.004:
        draw_helix(d, 960, 640, 1300, 0, 110, 0.9 * T, a * hx, n=40, bead=10)
    al = a * (1 - hx)
    if al > 0.004:
        sep = 170 * ss((t7 - 0.3) / 1.4) if t7 > 0 else 0
        newp = ss((t7 - 1.6) / 2.0) if t7 > 0 else 0
        hl = win(t6, 0.4, 6.0, 0.4, 0.6) if t7 < 0.5 else 0
        ladder(d, texts, al, 375, 560, 720, SEQ, sep=sep, newp=newp, hl=hl)
        if t6 > 0 and t7 < 0:
            lab(texts, "A  pairs with  T", 700, 920, al * ss((t6 - 0.5) / 0.4), LETTER_COL["A"], 40)
            lab(texts, "G  pairs with  C", 1220, 920, al * ss((t6 - 1.8) / 0.4), LETTER_COL["G"], 40)
        if t7 > 2.6:
            lab(texts, "two identical copies", 960, 980, al * ss((t7 - 2.6) / 0.4), GOLD, 38)


WALL = "".join(_rng.choice(list("ATGC"), 4000))


def s_letters(d, texts, T, a):
    """Line 8: a scrolling wall of letters, 3 billion of them."""
    t = lt(T, 8)
    off = (t * 220) % 40
    cols = 38
    for r in range(17):
        y = 320 + r * 40 - off
        if y < 300 or y > 1000:
            continue
        row = WALL[(r + int(t * 5.5)) * cols % 3800:][:cols]
        for k, ch in enumerate(row):
            texts.append((label_sprite(ch, POP, 26, LETTER_COL[ch]), 220 + k * 40, y, a * 0.75))
    n = int(3e9 * ss((t - 0.2) / 2.4))
    rrect(d, 660, 520, 1260, 690, 24, fill=rgba((5, 8, 20), 0.88 * a), outline=rgba(GOLD, a), width=3)
    lab(texts, f"{n:,}", 960, 590, a, GOLD, 64)
    lab(texts, "letters in one copy", 960, 655, a, WHITE, 28)


CELLS = [(x, y) for x in range(-30, 31) for y in range(-18, 19)]


def s_cells(d, texts, T, a):
    """Line 9: zoom out over a sea of cells."""
    t = lt(T, 9)
    z = 1.0 / (1 + 3.5 * ss(t / 5.0))
    sp = 140 * z
    for (i, j) in CELLS:
        x, y = 960 + (i + 0.5 * (j % 2)) * sp, 650 + j * sp * 0.87
        if 60 < x < 1860 and 290 < y < 1030:
            cell(d, x, y, sp * 0.42, a, nuc=sp > 30)
    n = 30e12 * ss((t - 0.4) / 3.5)
    rrect(d, 560, 880, 1360, 1010, 24, fill=rgba((5, 8, 20), 0.88 * a), outline=rgba(GOLD, a), width=3)
    lab(texts, f"{int(n):,} cells", 960, 945, a, GOLD, 50)


def s_copy(d, texts, T, a):
    """Lines 10-11: a copying machine reads the letters; mistakes are caught, but one slips through."""
    t10, t11 = lt(T, 10), lt(T, 11)
    mx = 960
    rrect(d, mx - 90, 470, mx + 90, 810, 30, fill=rgba((30, 60, 110), 0.8 * a), outline=rgba(CYAN, a), width=3)
    lab(texts, "copier", mx, 440, a, CYAN, 28)
    speed = 160
    off = (T * speed) % 80
    for k in range(-1, 24):
        x = 1900 - k * 80 - off
        idx = int((T * speed) // 80) + k
        ch = "ATGC"[(idx * 7 + 3) % 4]
        tile(d, texts, x, 560, ch, a, 40)
        if x < mx:
            wrong = (idx % 17 == 0)
            slipped = t11 > 0 and idx == int((LT[11] * speed) // 80) + 12
            if slipped:
                tile(d, texts, x, 720, "G" if PAIR[ch] != "G" else "A", a, 40, col=RED, glow=1)
                lab(texts, "slipped through", x, 800, a, RED, 26)
            elif wrong and x > mx - 260:
                c = RED if x > mx - 140 else CYAN
                tile(d, texts, x, 720, PAIR[ch] if x <= mx - 140 else ("A" if PAIR[ch] != "A" else "C"), a, 40, col=c, glow=1)
            else:
                tile(d, texts, x, 720, PAIR[ch], a, 40)
    lab(texts, "template", 1760, 500, a, WHITE, 26); lab(texts, "new copy", 160, 790, a, WHITE, 26)
    lab(texts, "error caught and fixed", 700, 880, a * (1 - ss((t11 - 0.2) / 0.3)) * ss((t10 - 1.5) / 0.4), CYAN, 30)
    lab(texts, "fewer than 1 in 1,000,000,000 letters", 960, 960, a * ss((t10 - 2.6) / 0.4), GOLD, 34)


STRIP = "GATTACACGTAGCTGA"


def strip(d, texts, x0, y, seq, a, step=74, cols=None, size=44, dx=None):
    for k, ch in enumerate(seq):
        if ch == " ":
            continue
        x = x0 + (dx[k] if dx else k * step)
        tile(d, texts, x, y, ch, a, size, col=(cols[k] if cols else None), glow=1 if cols and cols[k] else 0)


def s_mut(d, texts, T, a):
    """Lines 12-13: a mutation; then swaps, losses and copies."""
    t12, t13 = lt(T, 12), lt(T, 13)
    if t13 < 0:
        f = ss((t12 - 0.8) / 0.4)
        seq = STRIP[:7] + ("C" if f > 0.5 else STRIP[7]) + STRIP[8:]
        cols = [None] * 16; cols[7] = GOLD if f > 0.5 else None
        strip(d, texts, 405, 620, seq, a, cols=cols)
        lab(texts, "one letter changed", 960, 760, a * f, GOLD, 34)
        return
    rows = [(430, "swapped", 0.3), (640, "lost", 2.2), (850, "copied twice", 4.2)]
    for y, nm, tt in rows:
        al = a * ss((t13 - tt + 1.6) / 0.4) if tt > 0.3 else a
        f = ss((t13 - tt) / 0.8)
        if nm == "swapped":
            seq = STRIP[:5] + ("G" if f > 0.5 else STRIP[5]) + STRIP[6:]
            cols = [None] * 16; cols[5] = GOLD if f > 0.5 else None
            strip(d, texts, 520, y, seq, al, step=66, cols=cols, size=40)
        elif nm == "lost":
            dx = [k * 66 - (66 * f if k > 9 else 0) for k in range(16)]
            seq = STRIP[:9] + (STRIP[9] if f < 0.5 else " ") + STRIP[10:]
            strip(d, texts, 520, y, seq, al, step=66, size=40, dx=dx)
            if f > 0:
                tile(d, texts, 520 + 9 * 66, y - 90 * f, STRIP[9], al * (1 - f), 40, col=RED)
        else:
            seq = STRIP[:6] + STRIP[6:9] + STRIP[6:9] + STRIP[9:13]
            dx = [k * 66 if k < 9 else (k * 66 - 3 * 66 * (1 - f)) for k in range(len(seq))]
            cols = [None] * len(seq)
            for k in range(9, 12):
                cols[k] = GOLD if f > 0.1 else None
            al2 = [al] * len(seq)
            strip(d, texts, 520, y, seq[:9] + "   " + seq[12:], al, step=66, size=40, dx=dx)
            for k in range(9, 12):
                tile(d, texts, 520 + dx[k], y, seq[k], al * f, 40, col=GOLD, glow=1)
        lab(texts, nm, 240, y, al, GOLD if nm != "lost" else RED, 34)


DMG = sorted((float(_rng.uniform(0, 14)), int(_rng.integers(2, 62))) for _ in range(140))


def s_damage(d, texts, T, a):
    """Lines 14-15: constant damage, constant repair; one spot stays."""
    t = lt(T, 14)
    marks = {}
    for t0, i in DMG:
        q = t - t0
        if 0 <= q < 1.1:
            marks[i] = (RED, ss(q / 0.1)) if q < 0.5 else (CYAN, 1 - ss((q - 0.7) / 0.4))
    t15 = lt(T, 15)
    if t15 > 0.6:
        marks[33] = (RED, 1.0)
    draw_helix(d, 960, 650, 1500, 0.04, 120, 0.8 * T, a, n=62, marks=marks, bead=10)
    lab(texts, "damage", 500, 380, a, RED, 34); lab(texts, "repaired", 1420, 930, a, CYAN, 34)
    if t15 > 0.6:
        lab(texts, "almost", 960 + 0 * t15, 900, a * ss((t15 - 0.6) / 0.4), RED, 40)
    lab(texts, "illustration", 110, 300, a, GREY, 24, INT)


def s_rad(d, texts, T, a):
    """Lines 16-17: radiation from rocks, air and space; cosmic rays about 1 in 100 of new mutations."""
    t16, t17 = lt(T, 16), lt(T, 17)
    if t17 < 0.3:
        al = a
        for k, (x, nm) in enumerate(((480, "rocks"), (960, "air"), (1440, "space"))):
            ak = al * ss((t16 - 0.3 - 1.0 * k) / 0.4)
            if k == 0:
                poly(d, [(x - 120, 760), (x - 60, 640), (x + 30, 610), (x + 120, 700), (x + 110, 760)], fill=rgba((120, 110, 100), ak))
            elif k == 1:
                for ox, oy, r in ((-50, 0, 60), (20, -30, 70), (80, 10, 50)):
                    circ(d, x + ox, 690 + oy, r, fill=rgba((180, 200, 230), 0.8 * ak))
            else:
                p = ((T - LT[16]) % 1.4) / 0.9
                streak(d, x + 160, 420, x - 40, 760, p, ak, GOLD, 0.35, 4)
                circ(d, x + 120, 440, 10, fill=rgba(WHITE, ak))
            for q in range(3):
                ph = (T * 0.8 + q / 3) % 1
                circ(d, x, 700, 60 + 120 * ph, outline=rgba(GOLD if k == 2 else CYAN, 0.4 * (1 - ph) * ak), width=3)
            lab(texts, nm, x, 860, ak, WHITE, 36)
        return
    al = a * ss((t17 - 0.3) / 0.4)
    for k in range(100):
        i, j = k % 10, k // 10
        x, y = 760 + i * 44, 440 + j * 44
        rrect(d, x - 18, y - 18, x + 18, y + 18, 5, fill=rgba(GOLD if k == 99 else (60, 90, 140), al))
    lab(texts, "1 in 100 new changes: cosmic rays", 960, 920, al, GOLD, 36)
    note(texts, "rough estimate: BEIR VII doubling dose, CDC cosmic dose", al)


def s_germ(d, texts, T, a):
    """Lines 18-19: only changes in eggs and sperm are passed on; about 70 new ones per child."""
    t18, t19 = lt(T, 18), lt(T, 19)
    if t19 < 0.2:
        person(d, 560, 940, 560, a)
        for k in range(40):
            x = 560 + 70 * math.cos(k * 2.4) * (k % 5) / 4
            y = 560 + 300 * ((k * 0.37) % 1)
            circ(d, x, y, 9, fill=rgba(CYAN, 0.6 * a))
        lab(texts, "body cells: stay with you", 560, 1000, a * ss((t18 - 0.3) / 0.4), CYAN, 30)
        ag = a * ss((t18 - 1.8) / 0.4)
        circ(d, 1180, 640, 55, fill=rgba((255, 200, 160), ag), outline=rgba(GOLD, ag), width=3)
        circ(d, 1300, 640, 14, fill=rgba(GOLD, ag)); line(d, [(1314, 640), (1360, 650), (1390, 630)], rgba(GOLD, ag), 3)
        lab(texts, "egg and sperm: passed on", 1240, 760, ag, GOLD, 30)
        arrow(d, 1420, 640, 1560, 640, ag, GOLD, 4)
        person(d, 1660, 760, 260, ag * ss((t18 - 3.0) / 0.4))
        return
    al = a * ss(t19 / 0.4)
    person(d, 640, 820, 380, al, (150, 200, 255)); person(d, 860, 820, 360, al, (255, 180, 200))
    arrow(d, 960, 650, 1130, 650, al, GOLD, 4)
    person(d, 1300, 860, 300, al)
    n = int(70 * ss((t19 - 0.6) / 2.4))
    lab(texts, f"+{n} new", 1300, 470, al, GOLD, 52)


def s_effects(d, texts, T, a):
    """Line 20: most changes do nothing; a few harm; a few help."""
    t = lt(T, 20)
    bars = [("no noticeable effect", 520, (120, 160, 210)), ("harmful", 120, RED), ("useful", 22, GREEN)]
    for k, (nm, h, c) in enumerate(bars):
        x = 640 + 320 * k
        g = ss((t - 0.4 - 1.3 * k) / 0.8)
        rrect(d, x - 90, 940 - h * g, x + 90, 940, 10, fill=rgba(c, 0.9 * a))
        lab(texts, nm, x, 985, a * g, c, 32)
    note(texts, "schematic, not to scale", a)


def s_letter(d, texts, T, a):
    """Line 21: why does one letter matter?"""
    t = lt(T, 21)
    tile(d, texts, 960, 640, "G" if t < 0.9 else "A", a, 150, glow=1)
    lab(texts, "?", 1140, 560, a * ss((t - 0.5) / 0.3), GOLD, 120)


CODON = "ATGGCTTGTAAAGAA"
AA_COL = [(255, 140, 120), (130, 220, 160), (120, 170, 255), (240, 200, 110), (200, 150, 255)]


def chain_pts(n, x0, y0, step, fold):
    pts = []
    for k in range(n):
        x = x0 + k * step
        y = y0
        if fold > 0:
            an = k * 0.9
            rr = 80 + 12 * math.sin(k * 1.7)
            fx, fy = 960 + rr * math.cos(an) * 1.2, 700 + rr * math.sin(an) * 0.8 + (k - n / 2) * 4
            x, y = lerp(x, fx, fold), lerp(y, fy, fold)
        pts.append((x, y))
    return pts


def s_codon(d, texts, T, a):
    """Lines 22-24: three letters per building block; a chain that folds into a protein; one changed bead."""
    t22, t23, t24 = lt(T, 22), lt(T, 23), lt(T, 24)
    n = 5
    if t23 < 0.3:
        strip(d, texts, 450, 460, CODON, a, step=73, size=40)
        for k in range(n):
            x = 450 + 73 * (3 * k + 1)
            al = a * ss((t22 - 0.8 - 0.6 * k) / 0.4)
            rrect(d, x - 103, 420, x + 103, 500, 12, outline=rgba(GOLD, al), width=2.5)
            line(d, [(x, 510), (x, 640)], rgba(GOLD, 0.6 * al), 3)
            circ(d, x, 700, 34, fill=rgba(AA_COL[k], al))
        lab(texts, "one word, one building block", 960, 820, a * ss((t22 - 2.0) / 0.4), GOLD, 34)
        return
    fold = ss((t23 - 0.3) / 1.6)
    m = 24
    pts = chain_pts(m, 400, 700, 48, fold)
    changed = t24 > 0.6
    line(d, pts, rgba(WHITE, 0.4 * a), 4)
    for k, (x, y) in enumerate(pts):
        c = AA_COL[k % 5]
        if changed and k == 11:
            c = GOLD
        circ(d, x, y, 18 if not (changed and k == 11) else 24, fill=rgba(c, a))
    if t24 < 0:
        jobs = [("digest food", 520, 420), ("carry oxygen", 1400, 420), ("build muscle", 520, 960), ("switch genes", 1400, 960)]
        for k, (nm, x, y) in enumerate(jobs):
            lab(texts, nm, x, y, a * ss((t23 - 1.6 - 0.6 * k) / 0.4), CYAN, 34)
    else:
        for k, nm in enumerate(("works better", "works worse", "does not work")):
            lab(texts, nm, 1500, 520 + 90 * k, a * ss((t24 - 1.6 - 0.9 * k) / 0.4), (GREEN, RED, GREY)[k], 34)
        lab(texts, "one building block changed", 960, 960, a * ss((t24 - 0.8) / 0.4), GOLD, 32)


def switch_gene(d, texts, x, y, on, a, label=True):
    rrect(d, x, y - 40, x + 560, y + 40, 12, fill=rgba((40, 70, 120), 0.8 * a), outline=rgba(CYAN, a), width=2.5)
    rrect(d, x - 150, y - 40, x - 30, y + 40, 40, fill=rgba(GOLD if on > 0.5 else (60, 60, 70), a))
    circ(d, lerp(x - 110, x - 70, on), y, 30, fill=rgba(WHITE, a))
    if label:
        lab(texts, "switch", x - 90, y - 75, a, GOLD, 28); lab(texts, "gene", x + 280, y, a, WHITE, 32)


def s_switch(d, texts, T, a):
    """Line 25: a gene and its switch."""
    t = lt(T, 25)
    on = 0.5 + 0.5 * math.sin(2.2 * t)
    switch_gene(d, texts, 760, 640, on, a)
    for k in range(6):
        if on > 0.5:
            ph = (T * 0.9 + k / 6) % 1
            circ(d, 1040 + 380 * ph, 560 - 200 * ph * math.sin(k), 14, fill=rgba(AA_COL[k % 5], a * (1 - ph)))
    lab(texts, "protein made when the switch is on", 960, 900, a, CYAN, 30)


def milk_glass(d, x, y, h, a):
    poly(d, [(x - h * 0.3, y - h), (x + h * 0.3, y - h), (x + h * 0.24, y), (x - h * 0.24, y)], fill=rgba((235, 240, 250), 0.9 * a), outline=rgba(WHITE, a), width=2)
    poly(d, [(x - h * 0.3, y - h), (x + h * 0.3, y - h), (x + h * 0.29, y - h * 0.85), (x - h * 0.29, y - h * 0.85)], fill=rgba((180, 200, 230), a))


def s_milk(d, texts, T, a):
    """Lines 26-29: lactase, the switch that turns off, the switch that stays on; one adult in three."""
    t26, t27, t28, t29 = (lt(T, i) for i in (26, 27, 28, 29))
    if t27 < 0:
        milk_glass(d, 960, 800, 300, a)
        lab(texts, "illustration", 110, 300, a, GREY, 24, INT)
        return
    if t29 < 0.2:
        grow = ss((t27 - 2.5) / 2.0)
        h = lerp(220, 480, grow)
        person(d, 520, 940, h, a)
        on = 1 - ss((t27 - 3.6) / 0.6) if t28 < 0 else ss((t28 - 0.6) / 0.6)
        switch_gene(d, texts, 900, 520, on, a)
        lab(texts, "lactase gene", 1180, 600, a, WHITE, 0 + 26)
        lab(texts, "baby" if grow < 0.5 else "adult", 520, 990, a, WHITE, 30)
        milk_glass(d, 1480, 900, 200, a)
        if t28 > 1.0:
            lab(texts, "can digest milk", 1480, 980, a * ss((t28 - 1.0) / 0.4), GOLD, 30)
        elif t27 > 4.2:
            lab(texts, "switched off after weaning", 1180, 780, a * ss((t27 - 4.2) / 0.4), GREY, 30)
        return
    for k in range(3):
        x = 680 + 280 * k
        person(d, x, 920, 440, a, GOLD if k == 1 else (150, 160, 180))
    lab(texts, "about 1 adult in 3 worldwide", 960, 990, a, GOLD, 34)


def s_lactase_time(d, texts, T, a):
    """Lines 30-31: milk for 9,000 years, the trait common only in the last 3,000 or so; survivors pass it on."""
    t30, t31 = lt(T, 30), lt(T, 31)
    x0, x1, y0 = 300, 1620, 900
    line(d, [(x0, y0), (x1, y0)], rgba(WHITE, 0.6 * a), 3)
    for yrs in (9000, 6000, 3000, 0):
        x = lerp(x1, x0, yrs / 9000)
        line(d, [(x, y0 - 10), (x, y0 + 10)], rgba(WHITE, 0.6 * a), 2)
        lab(texts, f"{yrs:,} years ago" if yrs else "today", x, y0 + 40, a, GREY, 26, INT)
    g = ss((t30 - 0.6) / 1.5)
    rrect(d, x0, 760, lerp(x0, x1, g), 800, 10, fill=rgba((235, 240, 250), 0.8 * a))
    lab(texts, "milk used in Europe", 600, 730, a * g, WHITE, 30)
    pts = []
    for k in range(61):
        yrs = 9000 - 150 * k
        if yrs > 6700:
            v = 0.0
        else:
            v = 1 / (1 + math.exp(-(3500 - yrs) / 700))
        pts.append((lerp(x0, x1, k / 60), 700 - 330 * v))
    h = ss((t30 - 3.0) / 3.0)
    m = max(2, int(61 * h))
    line(d, pts[:m], rgba(GOLD, a), 6)
    lab(texts, "people who can digest milk as adults", 1240, 330, a * ss((t30 - 5.0) / 0.4), GOLD, 30)
    note(texts, "schematic curve; dates from ancient DNA (Evershed et al., Nature 2022)", a)
    lab(texts, "famine and disease: digesting milk helped survival", 960, 1000, a * ss((t31 - 0.5) / 0.4), CYAN, 30)


def s_title(d, texts, T, a):
    """Line 32: the name."""
    t = lt(T, 32)
    for q in range(3):
        ph = (t * 0.5 + q / 3) % 1
        circ(d, 960, 640, 100 + 500 * ph, outline=rgba(GOLD, 0.25 * (1 - ph) * a), width=4)
    lab(texts, "NATURAL SELECTION", 960, 640, a * ss((t - 2.0) / 0.4), GOLD, 96)


POP_COLS = [(110, 180, 255), (255, 140, 120), (130, 220, 160), (200, 150, 255)]


def s_three(d, texts, T, a):
    """Lines 33-34: three ingredients."""
    t33, t34 = lt(T, 33), lt(T, 34)
    names = ["1  living things vary", "2  variation is inherited", "3  too many to all survive"]
    for k in range(3):
        x = 380 + 580 * k
        al = a * ss((t34 - 0.2 - 1.9 * k) / 0.4) if t34 > 0 else a * 0.25
        rrect(d, x - 250, 340, x + 250, 960, 28, fill=rgba((15, 25, 55), 0.85 * a), outline=rgba(CYAN, max(al, 0.25 * a)), width=3)
        lab(texts, names[k], x, 400, max(al, 0.25 * a), GOLD, 32)
        if k == 0:
            for j in range(12):
                circ(d, x - 160 + 64 * (j % 6), 560 + 110 * (j // 6), 22 + 6 * math.sin(j * 1.7), fill=rgba(POP_COLS[j % 4], al))
        elif k == 1:
            circ(d, x, 540, 34, fill=rgba(POP_COLS[1], al))
            for j in range(3):
                line(d, [(x, 580), (x - 120 + 120 * j, 740)], rgba(WHITE, 0.4 * al), 3)
                circ(d, x - 120 + 120 * j, 770, 28, fill=rgba(POP_COLS[1], al))
        else:
            for j in range(15):
                xx, yy = x - 180 + 90 * (j % 5), 520 + 120 * (j // 5)
                live = j in (3, 7, 11)
                circ(d, xx, yy, 22, fill=rgba(POP_COLS[0], al * (1.0 if live else 0.25)))
                if not live:
                    line(d, [(xx - 16, yy - 16), (xx + 16, yy + 16)], rgba(RED, 0.6 * al), 3)


def s_spread(d, texts, T, a):
    """Line 35: a helpful trait spreads over generations."""
    t = lt(T, 35)
    rows = 8
    for r in range(rows):
        al = a * ss((t - 0.3 - 0.8 * r) / 0.4)
        frac = 1 / (1 + math.exp(-(r - 3.5) * 1.1))
        n = 28
        k_gold = int(round(frac * n))
        y = 330 + r * 88
        for j in range(n):
            circ(d, 420 + j * 40, y, 14, fill=rgba(GOLD if j < k_gold else (90, 120, 170), al))
        lab(texts, f"gen {r + 1}", 300, y, al, GREY, 24, INT)
    lab(texts, "helpful trait", 1600, 330, a, GOLD, 28)


def s_dice(d, texts, T, a):
    """Line 36: random dice, non-random filter."""
    t = lt(T, 36)
    rot = 0.6 * math.sin(3 * T)
    for k, x in enumerate((640,)):
        pts = [(x + 120 * math.cos(rot + math.pi / 4 + m * math.pi / 2), 640 + 120 * math.sin(rot + math.pi / 4 + m * math.pi / 2)) for m in range(4)]
        poly(d, pts, fill=rgba((235, 235, 245), a))
        for (ox, oy) in ((-0.4, -0.4), (0, 0), (0.4, 0.4)):
            circ(d, x + 85 * (ox * math.cos(rot) - oy * math.sin(rot)), 640 + 85 * (ox * math.sin(rot) + oy * math.cos(rot)), 13, fill=rgba((20, 30, 60), a))
    lab(texts, "mutations: random", 640, 860, a, WHITE, 34)
    al = a * ss((t - 1.4) / 0.4)
    poly(d, [(1130, 470), (1490, 470), (1350, 700), (1350, 820), (1270, 820), (1270, 700)], fill=rgba((40, 80, 140), 0.8 * al), outline=rgba(CYAN, al), width=3)
    for j in range(8):
        ph = (T * 0.7 + j / 8) % 1
        x = lerp(1160 + 40 * j, 1310, ph); y = lerp(420, 860, ph)
        keep = j % 3 == 0
        if ph < 0.5 or keep:
            circ(d, x, y, 12, fill=rgba(GOLD if keep else (150, 160, 190), al))
    lab(texts, "selection: not random", 1310, 900, al, GOLD, 34)


def s_flasks(d, texts, T, a):
    """Lines 37-42: Lenski's flasks: transfers, citrate, generation 31,500, a take-over."""
    t37, t38, t39, t40, t41, t42 = (lt(T, i) for i in range(37, 43))
    if t38 < 0:
        flask(d, 960, 900, 480, a, 0.6)
        lab(texts, "?", 960, 560, a, GOLD, 120)
        return
    gen = 0
    if t41 > 0:
        gen = int(31500 * ss((t41 - 0.6) / 4.0))
    cloud = ss((t41 - 4.4) / 0.8) if t41 > 0 else 0
    big = ss((t42 - 0.2) / 1.0) if t42 > 0 else 0
    for k in range(12):
        x, y = 250 + 129 * k, 900
        if k == 7:
            continue
        flask(d, x, y, 260, a * (1 - 0.7 * big), 0.6)
    k = 7
    x = lerp(250 + 129 * k, 960, big); y = lerp(900, 980, big); h = lerp(260, 560, big)
    flask(d, x, y, h, a, 0.6 + 0.3 * big, cloudy=cloud)
    lab(texts, "since 1988", 960, 560, a * (1 - ss((t39 + 0.2) / 0.4)) if t39 < 0 else 0, GOLD, 40)
    if t39 > 0 and t40 < 0:
        ph = (t39 % 2.2) / 2.2
        circ(d, lerp(250 + 129 * 3, 250 + 129 * 4, ph), 560 - 120 * math.sin(math.pi * ph), 12, fill=rgba(CYAN, a))
        lab(texts, "1 day = 6 to 7 generations", 960, 420, a, CYAN, 34)
    if t40 > 0 and t41 < 0:
        for j in range(10):
            xx = 400 + 120 * j + 20 * math.sin(T + j); yy = 480 + 40 * math.sin(1.3 * T + j)
            poly(d, [(xx + 22 * math.cos(m * math.pi / 3), yy + 22 * math.sin(m * math.pi / 3)) for m in range(6)], outline=rgba(GOLD, a), width=3)
        lab(texts, "citrate", 960, 400, a, GOLD, 36)
    if t41 > 0:
        lab(texts, f"generation {gen:,}", 960, 440, a * (1 - big), GOLD, 56)
    if t42 > 0:
        lab(texts, "citrate eaters took over this flask", 960, 360, a * ss((t42 - 0.8) / 0.4), GOLD, 36)
        lab(texts, "earlier mutations made it possible", 960, 1040, a * ss((t42 - 1.8) / 0.4), CYAN, 28)


BANDS = [0, 1, 10, 100, 1000, 100, 10, 1, 0]


def s_mega(d, texts, T, a):
    """Lines 43-45: the giant antibiotic dish: bacteria spread band by band to 1,000 times the dose."""
    t43, t44, t45 = lt(T, 43), lt(T, 44), lt(T, 45)
    x0, x1, y0, y1 = 160, 1760, 360, 940
    bw = (x1 - x0) / 9
    for k, v in enumerate(BANDS):
        shade = [12, 30, 55, 85, 120][min(4, [0, 1, 10, 100, 1000].index(v))]
        poly(d, [(x0 + k * bw, y0), (x0 + (k + 1) * bw, y0), (x0 + (k + 1) * bw, y1), (x0 + k * bw, y1)], fill=rgba((shade, int(shade * 0.5), int(shade * 0.9)), a))
        lab(texts, ("no drug" if v == 0 else f"{v:,}x"), x0 + (k + 0.5) * bw, y1 + 34, a, GREY, 24, INT)
    rrect(d, x0, y0, x1, y1, 8, outline=rgba(WHITE, 0.6 * a), width=3)
    days = 10 * ss((t44 + 2.0) / 6.5) if t44 > -2 else 0
    reach = clamp(days / 10)
    rng = np.random.default_rng(3)
    for side in (0, 1):
        for j in range(60):
            yy = y0 + 10 + (y1 - y0 - 20) * (j + 0.5) / 60
            depth = (4.5 * bw) * reach * (0.75 + 0.25 * math.sin(j * 1.9 + side))
            xa = x0 + bw * 0.98 if side == 0 else x1 - bw * 0.98
            xb = xa + depth if side == 0 else xa - depth
            xb = min(xb, 960) if side == 0 else max(xb, 960)
            line(d, [(xa if side == 0 else x1, yy), (xb, yy)], rgba((235, 235, 225), 0.55 * a), 7)
        x_start = x0 if side == 0 else x1 - bw
        poly(d, [(x_start, y0), (x_start + bw, y0), (x_start + bw, y1), (x_start, y1)], fill=rgba((235, 235, 225), 0.55 * a))
    lab(texts, f"day {days:.0f}", 960, 320, a * ss((t43 - 1.0) / 0.4), GOLD, 40)
    if t45 > 0:
        lab(texts, "resistant to 1,000x the dose", 960, 650, a * ss((t45 - 0.3) / 0.4), GOLD, 44)
    note(texts, "illustration (MEGA-plate, Baym et al., Science 2016)", a)


def clock_xy(h, R, cx=640, cy=650):
    an = -math.pi / 2 + 2 * math.pi * h / 24
    return cx + R * math.cos(an), cy + R * math.sin(an)


EVENTS = [(0.0, 48, "0:00", "Earth forms"), (5.5, 49, "5:30", "first microbes"), (11.3, 51, "11:19", "oxygen"),
          (19.8, 52, "7:46 pm", "first animals"), (21.1, 52, "9:08 pm", "Cambrian explosion"), (23.65, 53, "11:39 pm", "asteroid"),
          (24.0, 54, "11:59:54 pm", "Homo sapiens")]


def s_clock(d, texts, T, a):
    """Lines 46-54: the history of Earth squeezed into one day."""
    t46, t47 = lt(T, 46), lt(T, 47)
    if t47 < 0:
        sw = 0.4 * math.sin(2 * T)
        cx, cy = 960, 640
        poly(d, [(cx - 120, 420), (cx + 120, 420), (cx + 10, 640), (cx + 120, 860), (cx - 120, 860), (cx - 10, 640)], outline=rgba(GOLD, a), width=4)
        g = (t46 % 3) / 3
        poly(d, [(cx - 100 * (1 - g), 440 + 180 * g), (cx + 100 * (1 - g), 440 + 180 * g), (cx, 630)], fill=rgba(GOLD, 0.7 * a))
        poly(d, [(cx, 660), (cx + 100 * g, 840), (cx - 100 * g, 840)], fill=rgba(GOLD, 0.7 * a))
        return
    R = 330
    cx, cy = 640, 650
    circ(d, cx, cy, R + 14, fill=rgba((12, 20, 45), 0.9 * a), outline=rgba(WHITE, 0.6 * a), width=3)
    for hh in range(24):
        x0, y0 = clock_xy(hh, R - 6); x1, y1 = clock_xy(hh, R - (30 if hh % 6 == 0 else 16))
        line(d, [(x0, y0), (x1, y1)], rgba(WHITE, 0.7 * a), 3 if hh % 6 == 0 else 2)
    for hh, nm in ((0, "midnight"), (6, "6 am"), (12, "noon"), (18, "6 pm")):
        x, y = clock_xy(hh, R - 70)
        lab(texts, nm, x, y, a, GREY, 24, INT)
    # where the hand is: follow the events as the narration reaches them
    keys = [(LT[48], 0.0), (LT[49] + 0.5, 5.5), (LT[50] + 0.2, 8.5), (LT[51] + 0.5, 11.3), (LT[52] + 0.5, 21.1), (LT[53] + 0.5, 23.65), (LT[54] + 0.5, 23.999)]
    hnow, prev = 0.0, 0.0
    for tk, hk in keys:
        if T >= tk:
            hnow = lerp(prev, hk, ss((T - tk) / 1.6))
        prev = hk if T >= tk else prev
    # life's arc: microbes from 5:30
    if hnow > 5.5:
        pts = [clock_xy(5.5 + (hnow - 5.5) * k / 40, R + 30) for k in range(41)]
        line(d, pts, rgba(GREEN, 0.7 * a), 8)
    x, y = clock_xy(hnow, R - 40)
    line(d, [(cx, cy), (x, y)], rgba(GOLD, a), 7)
    circ(d, cx, cy, 14, fill=rgba(GOLD, a))
    yy = 330
    for (hh, li, tm, nm) in EVENTS:
        if T > LT[li] + 0.4:
            al = a * ss((T - LT[li] - 0.4) / 0.4)
            ex, ey = clock_xy(hh, R + 2)
            circ(d, ex, ey, 9, fill=rgba(GOLD, al))
            lab(texts, tm, 1230, yy, al, GOLD, 34)
            lab(texts, nm, 1560, yy, al, WHITE, 34)
            yy += 76
    t54 = lt(T, 54)
    if t54 > 1.2:
        al = a * ss((t54 - 1.2) / 0.5)
        rrect(d, 1080, 870, 1840, 1030, 16, fill=rgba((10, 16, 36), 0.95 * al), outline=rgba(CYAN, al), width=2)
        lab(texts, "the last minute", 1180, 895, al, CYAN, 24, INT)
        line(d, [(1110, 960), (1810, 960)], rgba(WHITE, 0.6 * al), 3)
        xs = lerp(1110, 1810, 54 / 60)
        poly(d, [(xs, 945), (1810, 945), (1810, 975), (xs, 975)], fill=rgba(GOLD, al))
        lab(texts, "humans: last 6 seconds", 1460, 1005, al, GOLD, 26)
    note(texts, "times = 24 h x (1 - age / 4.54 billion years)", a * ss((T - LT[47] - 1.0) / 0.5))


def s_loop(d, texts, T, a):
    """Line 55: copy, mistake, keep what works."""
    t = lt(T, 55)
    names = [("copy", CYAN), ("small mistakes", RED), ("keep what works", GOLD)]
    for k, (nm, c) in enumerate(names):
        an = -math.pi / 2 + 2 * math.pi * k / 3 + 0.25 * T
        x, y = 960 + 300 * math.cos(an), 650 + 250 * math.sin(an)
        circ(d, x, y, 95, fill=rgba((15, 25, 55), 0.9 * a), outline=rgba(c, a), width=4)
        lab(texts, nm, x, y, a, c, 30)
        an2 = an + 2 * math.pi / 3
        pts = [(960 + 300 * math.cos(an + 0.4 + (an2 - an - 0.8) * q / 12), 650 + 250 * math.sin(an + 0.4 + (an2 - an - 0.8) * q / 12)) for q in range(13)]
        line(d, pts, rgba(WHITE, 0.5 * a), 4)


def s_tree(d, texts, T, a):
    """Lines 56-58: the tree of life; your unbroken chain; one code, one ancestor."""
    t56, t57, t58 = lt(T, 56), lt(T, 57), lt(T, 58)
    grow = ss(t56 / 3.0)
    hl = ss((t56 - 2.6) / 0.8) * (1 - ss((t57 - 0.2) / 0.5) if t57 > 0 else 1)
    f57 = (ss(t57 / 0.4) if t57 > 0 else 0) * (1 - (ss(t58 / 0.4) if t58 > 0 else 0))
    draw_tree(d, texts, a * (1 - 0.85 * f57), grow, hl, root_label=ss((t58 - 0.3) / 0.4) if t58 > 0 else 0)
    if t57 > 0 and t58 < 0.2:
        al = a * ss(t57 / 0.4)
        for k, (x, draw) in enumerate(((420, "rod"), (800, "leaf"), (1180, "fish"), (1560, "person"))):
            if draw == "rod":
                rod(d, x, 560, 0.4, 120, al)
            elif draw == "leaf":
                leaf(d, x, 560, 90, al)
            elif draw == "fish":
                fish(d, x, 560, 80, al)
            else:
                person(d, x, 650, 220, al)
            for j, ch in enumerate("ACGT"):
                tile(d, texts, x - 105 + 70 * j, 760, ch, al, 38)
        lab(texts, "the same letters, nearly the same code", 960, 880, al, GOLD, 34)
    if t58 > 0:
        lab(texts, "common ancestor", 1250, 960, a * ss((t58 - 0.3) / 0.4), GOLD, 32)
        lab(texts, "about 4.2 billion years ago? (debated)", 1330, 1005, a * ss((t58 - 1.0) / 0.4), GOLD, 28)


def s_rna(d, texts, T, a):
    """Lines 59-64: the first copier; the edge of knowledge; the RNA world; a 45-letter copier; not life."""
    i = max(k for k in range(59, 65) if T >= LT[k] - 0.5) if T >= LT[59] - 0.5 else 59
    t = T - LT[i]
    if i == 59:
        rna_strand(d, texts, 600, 640, "AUGGCUAGC", a, step=80, wave=24, phase=T, sz=50)
        lab(texts, "?", 1450, 640, a * ss((t - 1.0) / 0.4), GOLD, 140)
    elif i == 60:
        for k in range(20):
            x = 960 + k * 50
            poly(d, [(x, 290), (x + 50, 290), (x + 50, 1040), (x, 1040)], fill=rgba((40, 50, 80), (0.04 + 0.03 * k) * a))
        lab(texts, "what we know", 520, 640, a, CYAN, 44)
        lab(texts, "?", 1450, 640, a, GOLD, 160)
        line(d, [(960, 300), (960, 1030)], rgba(GOLD, 0.6 * a), 3)
    elif i == 61:
        f = ss((t - 1.5) / 2.0)
        pts = []
        n = 18
        for k in range(n):
            u = k / (n - 1)
            xs, ys = 500 + 920 * u, 640
            an = math.pi * u
            xh, yh = 960 - 260 * math.cos(an) * (1 - 0.15 * math.sin(an)), 640 - 300 * math.sin(an)
            pts.append((lerp(xs, xh, f), lerp(ys, yh, f)))
        line(d, pts, rgba((255, 170, 230), 0.8 * a), 6)
        for k, (x, y) in enumerate(pts):
            circ(d, x, y, 18, fill=rgba(LETTER_COL["ACGU"[k % 4]], a))
        lab(texts, "carries information", 560, 860, a * ss((t - 0.6) / 0.4), CYAN, 32)
        lab(texts, "and folds into a tiny machine", 1360, 860, a * ss((t - 3.2) / 0.4), GOLD, 32)
    elif i == 62:
        seq = "AUGCCGAUAG"
        rna_strand(d, texts, 560, 560, seq, a, step=80, wave=0, sz=46)
        g = ss((t - 0.5) / 2.5)
        m = int(len(seq) * g)
        comp = {"A": "U", "U": "A", "G": "C", "C": "G"}
        cseq = "".join(comp[c] for c in seq[:m])
        cols = [None] * len(cseq)
        if m > 6:
            cseq = cseq[:6] + "G" + cseq[7:]; cols[6] = GOLD
        if cseq:
            rna_strand(d, texts, 560, 720, cseq, a, step=80, wave=0, sz=46, cols=cols)
        lab(texts, "a copy, with a mistake", 960, 860, a * ss((t - 3.0) / 0.4), GOLD, 32)
    elif i == 63:
        seq = "".join("ACGU"[(k * 7 + 1) % 4] for k in range(45))
        n = int(45 * ss((t - 0.3) / 2.5))
        pts = [(330 + 28 * k, 640 + 140 * math.sin(k * 0.28)) for k in range(n)]
        if len(pts) > 1:
            line(d, pts, rgba((255, 170, 230), 0.8 * a), 4)
        for k, (x, y) in enumerate(pts):
            circ(d, x, y, 12, fill=rgba(LETTER_COL[seq[k]], a))
        lab(texts, f"{n} letters", 960, 920, a, GOLD, 48)
        note(texts, "illustration (Quanta Magazine, November 2026)", a)
    else:
        rna_strand(d, texts, 680, 640, "AUGGCUAGC", a, step=70, wave=20, phase=T, sz=40)
        for k in range(40):
            an = 2 * math.pi * k / 40
            if k % 2 == 0:
                x0, y0 = 960 + 440 * math.cos(an), 640 + 260 * math.sin(an)
                x1, y1 = 960 + 440 * math.cos(an + 2 * math.pi / 40), 640 + 260 * math.sin(an + 2 * math.pi / 40)
                line(d, [(x0, y0), (x1, y1)], rgba(GREY, 0.7 * a), 4)
        lab(texts, "not yet a cell, not yet life", 960, 960, a * ss((t - 0.6) / 0.4), GREY, 32)


def s_end(d, texts, T, a):
    """Lines 65-69: atoms -> molecules -> copiers -> cells -> the tree; you; the question."""
    t65, t66, t67, t68, t69 = (lt(T, i) for i in range(65, 70))
    if t67 < 0:
        xs = [300, 640, 980, 1320, 1640]
        for k, x in enumerate(xs):
            al = a * ss((t66 - 0.3 - 1.4 * k) / 0.4) if t66 > 0 else (a if k == 0 else 0)
            if al <= 0.004:
                continue
            if k == 0:
                for j in range(6):
                    circ(d, x + 50 * math.cos(j + T), 640 + 50 * math.sin(1.3 * j + T), 14, fill=rgba(POP_COLS[j % 4], al))
                lab(texts, "atoms", x, 820, al, WHITE, 30)
            elif k == 1:
                molecule(d, x, 640, 60, al); lab(texts, "molecules", x, 820, al, WHITE, 30)
            elif k == 2:
                rna_strand(d, texts, x - 100, 640, "AUGCUA", al, step=40, wave=12, phase=T * 2, sz=24, letters=False)
                lab(texts, "copiers", x, 820, al, WHITE, 30)
            elif k == 3:
                for j in range(3):
                    circ(d, x - 70 + 70 * j, 640, 26, fill=rgba(GOLD if j == 1 else (120, 150, 200), al))
                lab(texts, "mistakes compete", x, 820, al, WHITE, 30)
            else:
                cell(d, x, 640, 80, al); lab(texts, "more copies", x, 820, al, WHITE, 30)
            if k > 0:
                arrow(d, xs[k - 1] + 110, 640, x - 120, 640, al, GREY, 3)
        return
    grow = ss(t67 / 3.0)
    hl = ss((t68 - 0.5) / 0.6) if t68 > 0 else 0
    draw_tree(d, texts, a, grow, hl)
    if t68 < 0:
        for k, (nm, x, y) in enumerate((("bacteria", 520, 420), ("whales", 1420, 420), ("trees", 450, 760), ("a brain that asks", 1480, 760))):
            lab(texts, nm, x, y, a * ss((t67 - 1.0 - 0.7 * k) / 0.4), (CYAN, CYAN, GREEN, GOLD)[k], 34)


SCENES = [(0, 1, s_open), (2, 2, s_chain), (3, 3, s_map), (4, 4, s_where), (5, 7, s_ladder), (8, 8, s_letters), (9, 9, s_cells),
          (10, 11, s_copy), (12, 13, s_mut), (14, 15, s_damage), (16, 17, s_rad), (18, 19, s_germ), (20, 20, s_effects),
          (21, 21, s_letter), (22, 24, s_codon), (25, 25, s_switch), (26, 29, s_milk), (30, 31, s_lactase_time), (32, 32, s_title),
          (33, 34, s_three), (35, 35, s_spread), (36, 36, s_dice), (37, 42, s_flasks), (43, 45, s_mega), (46, 54, s_clock),
          (55, 55, s_loop), (56, 58, s_tree), (59, 64, s_rna), (65, 69, s_end)]


def pause_at(T):
    """(index of the chapter's last line, progress 0..1) while T is inside an interlude, else None."""
    for p0, p1, i in PAUSES:
        if p0 <= T < p1:
            return i, (T - p0) / (p1 - p0)
    return None


def interlude(d, texts, T, i, u):
    """Chapter card plus a small moving motif for the chapter that follows line i."""
    ca = ss((u - 0.38) / 0.15) * (1 - ss((u - 0.90) / 0.10))
    if ca <= 0.004:
        return
    kick, title = CHAPTER_AFTER[i]
    texts.append((label_sprite(kick, INT, 30, CYAN, spacing=6), 960, 330, ca))
    lab(texts, title, 960, 415, ca, WHITE, 76)
    w = 300 * ss((u - 0.45) / 0.3)
    if w > 1:
        line(d, [(960 - w, 488), (960 + w, 488)], rgba(GOLD, 0.9 * ca), 3)
    m = ca * 0.9; y = 720
    if i == 3:      # the code: a slowly turning double helix
        draw_helix(d, 960, y, 1000, 0.0, 70, 1.6 * T, m)
    elif i == 11:   # mistakes: a row of letters, one of them changes
        seq = "ATGCGTACGA"
        for k, ch in enumerate(seq):
            bad = k == 6 and u > 0.6
            tile(d, texts, 960 + (k - 4.5) * 96, y, "T" if bad else ch, m, 52, RED if bad else None, glow=ss((u - 0.6) / 0.1) if bad else 0)
    elif i == 20:   # from a letter to a body: three letters -> one building block -> a cell
        for k, ch in enumerate("GCA"):
            tile(d, texts, 700 + 90 * k, y, ch, m, 52)
        arrow(d, 920, y, 1060, y, m * ss((u - 0.55) / 0.12), GREY, 3)
        cell(d, 1200, y, 90 + 6 * math.sin(2 * T), m * ss((u - 0.62) / 0.12))
    elif i == 32:   # natural selection: a row of flasks, one turns gold
        for k in range(7):
            flask(d, 960 + (k - 3) * 150, y + 120, 220, m, level=0.6 + 0.04 * math.sin(T + k), cloudy=ss((u - 0.6) / 0.2) if k == 4 else 0.0)
    elif i == 45:   # one day: a clock face whose hand sweeps the whole day
        circ(d, 960, y, 160, fill=rgba((12, 20, 45), 0.9 * m), outline=rgba(WHITE, 0.6 * m), width=3)
        for hh in range(24):
            an = 2 * math.pi * hh / 24 - math.pi / 2; r0 = 150; r1 = 130 if hh % 6 == 0 else 140
            line(d, [(960 + r0 * math.cos(an), y + r0 * math.sin(an)), (960 + r1 * math.cos(an), y + r1 * math.sin(an))], rgba(WHITE, 0.7 * m), 2)
        an = 2 * math.pi * ss((u - 0.4) / 0.55) - math.pi / 2
        line(d, [(960, y), (960 + 125 * math.cos(an), y + 125 * math.sin(an))], rgba(GOLD, m), 6)
        circ(d, 960, y, 10, fill=rgba(GOLD, m))
    elif i == 58:   # the first step: a single RNA strand drifting
        rna_strand(d, texts, 600, y, "AUGGCUAGCU", m, step=80, wave=26, phase=1.5 * T, sz=46)
    else:           # the whole story: atoms circling, a person beside them
        for j in range(6):
            circ(d, 820 + 70 * math.cos(j + 0.8 * T), y + 70 * math.sin(1.3 * j + 0.8 * T), 16, fill=rgba(POP_COLS[j % 4], m))
        arrow(d, 930, y, 1040, y, m, GREY, 3)
        person(d, 1130, y + 110, 230, m)


def frame(T):
    img = BG.copy()
    d = Canvas(img)
    texts = []
    pz = pause_at(T)
    # the stars drift slowly sideways during each interlude, as if we were travelling between chapters
    drift = sum(140 * ss(clamp((T - p0) / (p1 - p0))) for p0, p1, _ in PAUSES)
    for x, y, r, b, ph in STARS:
        circ(d, (x - drift) % W, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))
    dim = 1 - ss((pz[1] - 0.30) / 0.22) if pz else 1.0
    for i0, i1, fn in SCENES:
        a = win(T, LT[i0] if i0 > 0 else -1.0, LT[i1 + 1] if i1 < 69 else DUR + 5, 0.4, 0.4) * dim
        if a > 0.004:
            fn(d, texts, T, a)
    if pz:
        interlude(d, texts, T, *pz)
    d.flush()
    glow = img.reduce(4 * S).filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.4))
    out = ImageChops.add(img, glow.resize((W * S, H * S), Image.BILINEAR))
    if not os.environ.get("PS_COVER"):
        for sp, x, y, al in texts:
            put(out, sp, x, y, al)
    for t0, t1, kick, txt in CAPTIONS:
        al = win(T, t0 if t0 > 0 else -1.0, t1 if t1 < DUR else DUR + 5, 0.3, 0.25)
        if pz and t0 <= T < t1:   # the caption leaves at the start of an interlude
            al *= 1 - ss((T - [p0 for p0, p1, i in PAUSES if i == pz[0]][0]) / 0.6)
        if al <= 0:
            continue
        big = kick == "@question"
        if kick and not big:
            put(out, label_sprite(kick, INT, 30, CYAN, spacing=4), 960, 56, al)
        put(out, caption_sprite(txt, size=64 if big else 58, maxw=1700), 960, 84, al, top=True)
    return out


if __name__ == "__main__":
    for t in sys.argv[1:]:
        frame(float(t)).save(f"frame_{float(t):06.1f}.png")
