#!/usr/bin/env python3
"""Did empty space just tunnel? (ATLAS hint of QCD instantons, 2026)
The field of the strong force has many lowest-energy states (topologically distinct vacua); an instanton is a tunnelling
transition between them, predicted in 1975-76 (Belavin, Polyakov, Schwartz, Tyupkin; 't Hooft; Callan, Dashen, Gross;
Jackiw, Rebbi). It should leave a soft, isotropic ("round") burst of particles. ATLAS (arXiv:2611.22092, submitted to
Phys. Rev. Lett., preprint posted 17 Nov 2026, not yet peer-reviewed): 2015 pp data at 13 TeV, 1.6 nb^-1; in the signal
region 32,789 events seen, post-fit background (2.88 +- 0.11) x 10^4, fitted signal (3.9 +- 1.1) x 10^3; observed
significance 3.5 sigma (Live Science, 4 Dec 2026: about 1 in 4,300 chance of a fluke; discovery needs 5 sigma); no
background-only model fully describes the data.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 39.0            # layout units; output is W*S x H*S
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
    (0.0, 4.0, None, "Did *empty space* | just *tunnel?*"),
    (4.0, 9.0, "THE STRONG FORCE", "Empty space has | *many valleys*"),
    (9.0, 14.0, "PREDICTED IN 1975-76", "The jump between them: | an *instanton*"),
    (14.0, 19.0, "WHAT IT SHOULD LOOK LIKE", "A *round burst* | of particles"),
    (19.0, 25.0, "ATLAS · LHC · 2015 DATA", "*About 4,000 more* | than expected"),
    (25.0, 30.0, "PRELIMINARY", "*3.5 sigma:* a hint, | not a discovery"),
    (30.0, 35.0, None, "After 50 years, | *maybe caught at last*"),
    (35.0, 39.0, "@question", "*Do you think this hint will survive more data?*"),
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
_rng = np.random.default_rng(7)
STARS = [(_rng.uniform(0, 1080), _rng.uniform(0, 1920), _rng.uniform(0.6, 1.7), _rng.uniform(0.12, 0.45), _rng.uniform(0, 6.3))
         for _ in range(170)]
# particle tracks (schematic): ordinary = mostly along the beam, instanton = round, even burst of soft particles
ORD = [((0 if _rng.random() < 0.5 else math.pi) + _rng.normal(0, 0.22), _rng.uniform(220, 430), _rng.normal(0, 0.25), _rng.uniform(2.5, 4.5))
       for _ in range(26)]
ISO = [(2 * math.pi * (i + _rng.uniform(-0.3, 0.3)) / 46, _rng.uniform(150, 250), _rng.normal(0, 0.45), _rng.uniform(2.5, 4.0))
       for i in range(46)]

T_VAL, T_JUMP, T_BURST, T_COUNT, T_SIG, T_PAY, T_Q = 4.0, 9.0, 14.0, 19.0, 25.0, 30.0, 35.0

X0, X1, YB, HILL = 110, 910, 1200, 190
VALLEYS = [X0 + (X1 - X0) * k / 3 for k in range(4)]


def pot(x):
    """Height of the energy landscape (illustration): three hills between four equal valleys."""
    u = (x - X0) / (X1 - X0)
    return YB - HILL * (0.5 - 0.5 * math.cos(2 * math.pi * 3 * u))


def poly(d, pts, col, a):
    if a <= 0.004:
        return
    d.d.polygon([v * S for p in pts for v in p], aggdraw.Brush(tuple(col[:3]), int(255 * clamp(a))))


def bg_stars(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def landscape(d, a, texts, labels=False):
    xs = list(range(X0 - 60, X1 + 61, 8))
    pts = [(x, pot(x)) for x in xs]
    poly(d, pts + [(X1 + 60, 1330), (X0 - 60, 1330)], (20, 40, 80), 0.55 * a)
    for w, al in ((16, 0.10), (8, 0.25), (4, 0.95)):
        line(d, pts, rgba(CYAN, al * a), w)


def draw_ball(d, x, T, a, ghost=0.0):
    y = YB - 26 + 3 * math.sin(5 * T)
    for r, al in ((52, 0.08), (34, 0.16)):
        circ(d, x, y, r * (1 + 0.08 * math.sin(4 * T)), fill=rgba(GOLD, al * a * (1 - 0.5 * ghost)))
    circ(d, x, y, 20, fill=rgba(GOLD, a * (1 - 0.55 * ghost)))
    circ(d, x - 6, y - 6, 6, fill=rgba(WHITE, 0.7 * a * (1 - 0.6 * ghost)))


def tunnel_x(T, t0, t1, xa, xb):
    return lerp(xa, xb, ss((T - t0) / (t1 - t0)))


def dashed(d, x0, x1, y, col, a, w=3, dash=16):
    x = x0
    while x < x1:
        line(d, [(x, y), (min(x + dash, x1), y)], rgba(col, a), w); x += 2 * dash


def flash(d, x, y, f):
    if f > 0.01:
        for r, al in ((90, 0.10), (55, 0.22), (30, 0.5)):
            circ(d, x, y, r * (0.6 + 0.6 * (1 - f)), fill=rgba((255, 235, 190), al * f))


def scene_land(img, d, T, texts):
    """0 - 14: energy landscape of the strong-force field; the state tunnels through a hill (illustration)."""
    a = win(T, -1.0, T_BURST + 0.1, 0.2, 0.6)
    if a <= 0.004:
        return
    landscape(d, a, texts)
    # hook: tunnel from valley 0 to valley 1; jump scene: valley 1 to valley 2
    if T < T_JUMP:
        xa, xb, t0, t1 = VALLEYS[0], VALLEYS[1], 0.7, 2.3
    else:
        xa, xb, t0, t1 = VALLEYS[1], VALLEYS[2], T_JUMP + 1.2, T_JUMP + 3.0
    x = tunnel_x(T, t0, t1, xa, xb)
    inside = clamp(min(abs(x - xa), abs(x - xb)) / 50)
    if t0 < T < t1 + 0.6:
        dashed(d, xa, x, YB - 26, GOLD, 0.6 * a)
    draw_ball(d, x, T, a, ghost=inside)
    flash(d, xb, YB - 26, a * clamp(1 - (T - t1) / 0.8) if T > t1 else 0)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 900, 1380, a))
    texts.append((label_sprite("energy", size=28, fill=GREY), 120, 900, a * win(T, T_VAL, T_BURST, 0.5, 0.5)))
    ae = a * win(T, T_VAL, T_BURST, 0.5, 0.5)
    line(d, [(60, 1260), (60, 930)], rgba(GREY, 0.8 * ae), 3)
    line(d, [(48, 950), (60, 928), (72, 950)], rgba(GREY, 0.8 * ae), 3)
    av = a * win(T, T_VAL + 0.4, T_JUMP + 0.6, 0.4, 0.5)
    for vx in VALLEYS:
        line(d, [(vx, YB + 40), (vx, YB + 80)], rgba(CYAN, av), 3)
    texts.append((label_sprite("lowest-energy states", POP, 38, CYAN), 510, YB + 120, av))
    texts.append((label_sprite("energy barrier", size=30, fill=GREY), (VALLEYS[1] + VALLEYS[2]) / 2, YB - HILL - 50, av))
    aj = a * win(T, T_JUMP + 1.4, T_BURST, 0.4, 0.5)
    texts.append((label_sprite("instanton", POP, 46, GOLD), (VALLEYS[1] + VALLEYS[2]) / 2, YB - 100, aj))
    texts.append((label_sprite("tunnels straight through the hill", size=30, fill=GREY), 510, YB + 120, aj))


def tracks(d, cx, cy, trk, g, a, col, sc=1.0):
    for th, L, k, w in trk:
        n = 12
        pts = [(cx + sc * s * math.cos(th + k * s / L), cy + sc * s * math.sin(th + k * s / L))
               for s in (L * g * j / n for j in range(n + 1))]
        line(d, pts, rgba(col, 0.85 * a), w)
        circ(d, pts[-1][0], pts[-1][1], w * 1.1, fill=rgba(WHITE, 0.9 * a))


def collide(d, T, t0, a, cx=540, cy=1080):
    """Two protons fly in along the beam and meet; returns the time since they met."""
    t = T - t0
    if t < 0.7:
        g = ss(t / 0.7)
        for sx in (-1, 1):
            x = cx + sx * lerp(470, 0, g)
            circ(d, x, cy, 22, fill=rgba(CYAN, 0.2 * a)); circ(d, x, cy, 11, fill=rgba(CYAN, a))
        return -1
    tm = t - 0.7
    flash(d, cx, cy, a * clamp(1 - tm / 0.6))
    return tm


def scene_burst(img, d, T, texts):
    """14 - 19: ordinary collision (along the beam) versus the predicted instanton (round, even burst)."""
    a = win(T, T_BURST, T_COUNT + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    cx, cy = 540, 1080
    line(d, [(40, cy), (1040, cy)], rgba(GREY, 0.35 * a), 3)
    texts.append((label_sprite("beam", size=26, fill=GREY), 100, cy - 30, a))
    t1 = T_BURST + 1.9
    if T < t1:
        tm = collide(d, T, T_BURST, a)
        ao = a * clamp((t1 - T) / 0.4)
        if tm >= 0:
            tracks(d, cx, cy, ORD, ss(tm / 0.8), ao, CYAN)
        texts.append((label_sprite("ordinary: sprays along the beam", POP, 36, CYAN), 540, 1400, ao * clamp((T - T_BURST - 0.8) / 0.4)))
    else:
        tm = collide(d, T, t1, a)
        if tm >= 0:
            tracks(d, cx, cy, ISO, ss(tm / 0.9), a, GOLD)
        texts.append((label_sprite("instanton: a round, even burst", POP, 38, GOLD), 540, 1400, a * clamp((T - t1 - 0.8) / 0.4)))
    texts.append((label_sprite("schematic", size=26, fill=GREY), 900, 1470, a))


def scene_count(img, d, T, texts):
    """19 - 25: events in the search region: expected about 28,800, seen 32,789 (ATLAS, arXiv:2611.22092)."""
    a = win(T, T_COUNT, T_SIG + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_COUNT
    base, k = 1320, 560 / 33000
    g1, g2 = ss((t - 0.3) / 1.2), ss((t - 1.3) / 1.4)
    he, hs = 28800 * k * g1, 32789 * k * g2
    rect(d, 230, base - he, 450, base, fill=rgba(GREY, 0.75 * a))
    rect(d, 630, base - min(hs, 28800 * k), 850, base, fill=rgba(CYAN, 0.85 * a))
    if hs > 28800 * k:
        rect(d, 630, base - hs, 850, base - 28800 * k, fill=rgba(GOLD, a))
        dashed(d, 230, 850, base - 28800 * k, WHITE, 0.5 * a, 2, 10)
    line(d, [(180, base), (900, base)], rgba(WHITE, 0.8 * a), 3)
    texts.append((label_sprite("expected", POP, 32, GREY), 340, base + 40, a))
    texts.append((label_sprite("~28,800", POP, 44, WHITE), 340, base + 92, a * g1))
    texts.append((label_sprite("seen", POP, 32, CYAN), 740, base + 40, a))
    texts.append((label_sprite("32,789", POP, 44, CYAN), 740, base + 92, a * g2))
    ax = a * ss((t - 2.9) / 0.5)
    if ax > 0.01:
        line(d, [(870, base - hs), (895, base - hs), (895, base - 28800 * k), (870, base - 28800 * k)], rgba(GOLD, ax), 3)
        texts.append((label_sprite("≈4,000 extra", POP, 44, GOLD), 740, base - hs - 45, ax))
    texts.append((label_sprite("events in the search region · ATLAS, 2015 data", size=26, fill=GREY), 540, base + 145, a))


def scene_sig(img, d, T, texts):
    """25 - 30: 3.5 sigma on a scale where 5 sigma means discovery."""
    a = win(T, T_SIG, T_PAY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_SIG
    x0, x1, y = 120, 900, 1060
    X = lambda s: lerp(x0, x1, s / 5)
    rect(d, x0, y - 18, x1, y + 18, fill=rgba((40, 50, 80), a), outline=rgba(GREY, 0.7 * a), width=2)
    g = ss((t - 0.3) / 1.6)
    rect(d, x0, y - 18, X(3.5 * g), y + 18, fill=rgba(GOLD, a))
    for s in range(6):
        line(d, [(X(s), y + 24), (X(s), y + 44)], rgba(GREY, a), 3)
        texts.append((label_sprite(f"{s}", POP, 30, GREY), X(s), y + 72, a))
    texts.append((label_sprite("this result: 3.5", POP, 40, GOLD), X(3.5) - 40, y - 70, a * ss((t - 1.6) / 0.4)))
    texts.append((label_sprite("discovery: 5", POP, 34, CYAN), X(5) - 70, y - 160, a))
    line(d, [(X(5), y - 130), (X(5), y + 20)], rgba(CYAN, a), 4)
    texts.append((label_sprite("sigma (how sure)", size=28, fill=GREY), 510, y + 115, a))
    texts.append((label_sprite("chance of a fluke ≈ 1 in 4,300", size=30, fill=WHITE), 510, y + 180, a * ss((t - 2.2) / 0.4)))
    texts.append((label_sprite("preprint · not yet peer-reviewed", size=30, fill=GREY), 510, y + 230, a * ss((t - 2.2) / 0.4)))


def scene_pay(img, d, T, texts):
    """30 - 35: back to the landscape: the tunnelling jump, and the burst it should leave."""
    a = win(T, T_PAY, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    landscape(d, a, texts)
    t0, t1 = T_PAY + 0.6, T_PAY + 2.2
    xa, xb = VALLEYS[1], VALLEYS[2]
    x = tunnel_x(T, t0, t1, xa, xb)
    inside = clamp(min(abs(x - xa), abs(x - xb)) / 50)
    if t0 < T:
        dashed(d, xa, x, YB - 26, GOLD, 0.6 * a)
    draw_ball(d, x, T, a, ghost=inside)
    mx = (xa + xb) / 2
    if T > (t0 + t1) / 2:
        tracks(d, mx, 830, ISO, ss((T - (t0 + t1) / 2) / 1.0), a, GOLD, 0.75)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 900, 1380, a))


def scene_q(img, d, T, texts):
    """35 - end: a slowly turning round burst under the question."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    rot = [(th + 0.15 * t, L, k, w) for th, L, k, w in ISO]
    circ(d, 540, 1080, 40, fill=rgba(GOLD, 0.15 * a))
    tracks(d, 540, 1080, rot, 1.0, a, GOLD, 1.1 + 0.03 * math.sin(2 * t))
    texts.append((label_sprite("schematic", size=26, fill=GREY), 900, 1470, a))


SCENES = (scene_land, scene_burst, scene_count, scene_sig, scene_pay, scene_q)


def frame_bg(d, T):
    bg_stars(d, T)


# ---------- frame ----------
def frame(T):
    global CUR
    img = BG.copy()
    d = CUR = Canvas(img)
    texts = []
    frame_bg(d, T)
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

