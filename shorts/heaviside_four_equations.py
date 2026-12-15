#!/usr/bin/env python3
"""Maxwell wrote 20 equations. A school dropout made them 4. (Oliver Heaviside)
Maxwell's theory of the electromagnetic field (A Dynamical Theory of the Electromagnetic Field, 1865) used 20 equations
in 20 variables (MacTutor, St Andrews). Oliver Heaviside (1850-1925) left school at 16, worked as a telegraph operator
from 1868 (Anglo-Danish cable, then Newcastle) and taught himself; in 1884-85 he rewrote the theory in vector form, in
terms of E and H, as the compact set of four equations that "by the late 1890s had become standard": "Maxwell's
equations in their most familiar vector form come from Heaviside" (Physics Today, "Oliver Heaviside: A first-rate
oddity", 2012; MacTutor: "replaced 20 equations in 20 variables with four equations in two variables").
The four lines shown are today's SI notation (with B and epsilon_0), labelled as such. Tiles standing for the 20
equations are illustrations, not Maxwell's actual equations. No likeness of any real person is shown.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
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
MATH = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SYM = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
for p in (POPS, INT):
    if not os.path.exists(p):
        POPS = INT = POP

WHITE, CYAN, GOLD = (255, 255, 255), (110, 225, 255), (255, 196, 92)
GREY = (170, 180, 205)

CAPTIONS = [  # start, end, kicker, text (*...* = highlighted, | = line break)
    (0.0, 5.0, None, "Maxwell never wrote | *his famous four equations*"),
    (5.0, 11.0, "MAXWELL, 1865", "*20* equations | in *20* unknowns"),
    (11.0, 17.0, "OLIVER HEAVISIDE", "Left school at *16.* | Taught himself."),
    (17.0, 23.0, "1884–1885", "He rewrote it all | with *vectors*"),
    (23.0, 30.0, "THE RESULT", "*20* equations | became *4*"),
    (30.0, 37.0, "WE STILL CALL THEM MAXWELL'S", "But every textbook | writes them *Heaviside's way*"),
    (37.0, 42.0, "@question", "*Which scientist do you think deserves more credit?*"),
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
    """Filled polygon in layout units with optional outline."""
    args = []
    if outline is not None and outline[3] > 0:
        args.append(aggdraw.Pen(tuple(outline[:3]), float(max(1.0, width * S)), outline[3]))
    if fill is not None and fill[3] > 0:
        args.append(aggdraw.Brush(tuple(fill[:3]), fill[3]))
    if args:
        d.d.polygon([float(v) * S for p in pts for v in p], *args)


def paste_rgba(d, im, x, y, alpha=1.0):
    if alpha <= 0.004:
        return
    m = im.getchannel("A")
    if alpha < 0.996:
        m = m.point(lambda v: int(v * alpha))
    d.paste(im, (int(round(x * S)), int(round(y * S))), m)


# ---------- background ----------
def make_bg():
    y = np.linspace(0, 1, H * S)[:, None, None]
    col = np.array([7, 10, 26]) * (1 - y) + np.array([2, 3, 10]) * y
    return Image.fromarray(np.repeat(col, W * S, axis=1).astype(np.uint8), "RGB")


BG = make_bg()
_rng = np.random.default_rng(26)
STARS = [(_rng.uniform(0, 1080), _rng.uniform(0, 1920), _rng.uniform(0.6, 1.6), _rng.uniform(0.10, 0.34), _rng.uniform(0, 6.3))
         for _ in range(150)]


# ---------- shared pieces ----------
EQS = ["∇·E = ρ/ε₀", "∇·B = 0", "∇×E = −∂B/∂t", "∇×B = μ₀J + μ₀ε₀ ∂E/∂t"]
T_TWENTY, T_TEL, T_VEC, T_COL, T_PAY, T_Q = 5.0, 11.0, 17.0, 23.0, 30.0, 37.0


def frame_bg(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def label_at(texts, text, x, y, a, col=WHITE, size=30, path=POP):
    texts.append((label_sprite(text, path, size, col), clamp(x, 170, 880), clamp(y, 690, 1480), a))


def eq_sprite(text, size):
    """An equation line; '₀' is drawn as a real lowered, smaller 0 (the font's subscript looks like an o)."""
    k = ("eq", text, size)
    if k in _sprites:
        return _sprites[k]
    sz = int(size * S); f = font(MATH, sz); fs = font(MATH, int(sz * 0.58)); st = int(4 * S)
    parts = [(c, c == "₀") for c in text]
    wtot = sum(fs.getlength("0") if sub else f.getlength(c) for c, sub in parts) + 2 * st + 10
    h = int(sz * 1.6) + 2 * st
    im = Image.new("RGBA", (int(wtot), h), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    x = st + 5
    for c, sub in parts:
        if sub:
            dr.text((x, h / 2 + sz * 0.22), "0", font=fs, fill=WHITE, anchor="lm", stroke_width=int(st * 0.7), stroke_fill=(0, 0, 0))
            x += fs.getlength("0")
        else:
            dr.text((x, h / 2), c, font=f, fill=WHITE, anchor="lm", stroke_width=st, stroke_fill=(0, 0, 0))
            x += f.getlength(c)
    _sprites[k] = im
    return im


def eq_block(texts, cx, cy, a, size=58, gap=104, glow=0.0, reveal=None):
    """The four equations, stacked and centred on (cx, cy)."""
    n = len(EQS)
    for i, e in enumerate(EQS):
        ai = a if reveal is None else a * ss(reveal - i * 0.35)
        y = cy + (i - (n - 1) / 2) * gap
        sz = size if len(e) < 14 else int(size * 0.86)
        texts.append((eq_sprite(e, sz), cx, y, ai))


def eq_glow(d, cx, cy, a, w=820, h=460):
    for k in range(6):
        f = 1 + k * 0.08
        poly(d, [(cx - w / 2 * f, cy - h / 2 * f), (cx + w / 2 * f, cy - h / 2 * f), (cx + w / 2 * f, cy + h / 2 * f),
                 (cx - w / 2 * f, cy + h / 2 * f)], fill=rgba((30, 60, 120), 0.05 * a))
    poly(d, [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)],
         fill=rgba((10, 22, 56), 0.75 * a), outline=rgba(GOLD, 0.8 * a), width=3)


def light_wave(d, a, T, y0=1330, amp=80, x0=90, x1=990, speed=2.2, k=0.022):
    """A travelling light wave: electric field (gold, up and down), magnetic field (cyan, drawn in perspective)."""
    if a <= 0.004:
        return
    xs = np.linspace(x0, x1, 160)
    ph = k * xs - speed * T * 2
    env = np.clip((xs - x0) / 80, 0, 1) * np.clip((x1 - xs) / 80, 0, 1)
    ey = y0 - amp * np.sin(ph) * env
    bx, by = xs + 0.45 * amp * np.sin(ph) * env, y0 + 0.30 * amp * np.sin(ph) * env
    line(d, [(x0, y0), (x1, y0)], rgba(WHITE, 0.25 * a), 1.5)
    for m in range(0, 160, 8):
        line(d, [(xs[m], y0), (xs[m], ey[m])], rgba(GOLD, 0.35 * a), 2)
    line(d, list(zip(bx, by)), rgba(CYAN, 0.30 * a), 7); line(d, list(zip(bx, by)), rgba(CYAN, 0.9 * a), 3)
    line(d, list(zip(xs, ey)), rgba(GOLD, 0.30 * a), 8); line(d, list(zip(xs, ey)), rgba(GOLD, a), 3.5)
    arrow_head(d, x1 + 6, y0, 0.0, WHITE, 0.6 * a, 16)


def arrow_head(d, x, y, ang, col, a, s=13):
    ca, sa = math.cos(ang), math.sin(ang)
    poly(d, [(x + s * ca, y + s * sa), (x - s * 0.7 * ca - s * 0.6 * sa, y - s * 0.7 * sa + s * 0.6 * ca),
             (x - s * 0.7 * ca + s * 0.6 * sa, y - s * 0.7 * sa - s * 0.6 * ca)], fill=rgba(col, a))


def arrow(d, x0, y0, x1, y1, col, a, w=4, s=15):
    line(d, [(x0, y0), (x1, y1)], rgba(col, a), w)
    arrow_head(d, x1, y1, math.atan2(y1 - y0, x1 - x0), col, a, s)


# the 20 tiles: 4 columns x 5 rows
TW, TH = 196, 122
TILES = [(150 + (k % 4) * 260, 770 + (k // 4) * 150) for k in range(20)]
_trng = np.random.default_rng(1865)
SCRIB = [[(_trng.uniform(0.08, 0.30), _trng.uniform(0.40, 0.92), _trng.integers(0, 1000)) for _ in range(3)] for _ in range(20)]


def tile(d, texts, k, cx, cy, a, sc=1.0, num=True):
    """One of the 20 equations, shown as an illustration (scribbled symbols in a card)."""
    if a <= 0.004:
        return
    w, h = TW * sc, TH * sc
    poly(d, [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)],
         fill=rgba((14, 26, 64), 0.9 * a), outline=rgba(CYAN, 0.55 * a), width=2)
    for r, (x0f, x1f, seed) in enumerate(SCRIB[k]):
        y = cy - h * 0.22 + r * h * 0.24
        xs = np.linspace(cx - w / 2 + w * x0f, cx - w / 2 + w * x1f, 22)
        ys = y + 5 * sc * np.sin(xs * 0.35 + seed) * np.sin(xs * 0.09 + seed * 0.3)
        line(d, list(zip(xs, ys)), rgba(WHITE, 0.55 * a), 2.2 * sc)
    if num and sc > 0.6:
        texts.append((label_sprite(str(k + 1), INT, int(22 * sc), GOLD, stroke=2), cx + w / 2 - 20 * sc, cy - h / 2 + 18 * sc, a))


# ---------- scenes ----------
def scene_hook(img, d, T, texts):
    """0 - 5: the four famous equations, a light wave racing beneath them."""
    a = win(T, -1.0, T_TWENTY + 0.2, 0.2, 0.5)
    if a <= 0.004:
        return
    drift = 10 * math.sin(0.9 * T)
    eq_glow(d, 540, 1000 + drift, a)
    eq_block(texts, 540, 1000 + drift, a)
    light_wave(d, a, T, y0=1380, amp=70)
    label_at(texts, "light: electric and magnetic fields", 540, 1475, a * ss((T - 0.8) / 0.5), CYAN, 28)
    label_at(texts, "today's form", 540, 735 + drift, a, GOLD, 30)


def scene_twenty(img, d, T, texts):
    """5 - 11: Maxwell's theory: 20 equations in 20 unknowns (tiles = illustration)."""
    a = win(T, T_TWENTY, T_TEL, 0.4, 0.5)
    if a <= 0.004:
        return
    t = T - T_TWENTY
    for k, (x, y) in enumerate(TILES):
        ak = a * ss((t - 0.15 - k * 0.12) / 0.25)
        jy = 3 * math.sin(2.1 * T + k)
        tile(d, texts, k, x, y + jy, ak, sc=1.0 - 0.15 * (1 - ss((t - 0.15 - k * 0.12) / 0.25)))
    label_at(texts, "illustration", 150, 695, a, GREY, 26, INT)
    label_at(texts, "correct, but very hard to use", 540, 1478, a * ss((t - 3.2) / 0.5), GOLD, 32)


def pole(d, x, y, a):
    line(d, [(x, y), (x, y + 560)], rgba((140, 110, 80), a), 12)
    line(d, [(x - 60, y + 20), (x + 60, y + 20)], rgba((140, 110, 80), a), 9)
    for dx in (-48, 48):
        circ(d, x + dx, y + 10, 8, fill=rgba((200, 220, 240), a))


MORSE = "-.. .- -. -- .- .-. -.-"


def scene_telegraph(img, d, T, texts):
    """11 - 17: a telegraph line: pulses of current racing along the wire."""
    a = win(T, T_TEL - 0.3, T_VEC, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_TEL
    xa, xb, yt = 150, 930, 800
    pole(d, xa, yt, a); pole(d, xb, yt, a)
    for dx in (-48, 48):
        pts = [(x, yt + 10 + 70 * (1 - ((x - xa) / (xb - xa) * 2 - 1) ** 2)) for x in np.linspace(xa + dx, xb + dx, 50)]
        line(d, pts, rgba((190, 200, 215), 0.8 * a), 3)
    # pulses (dots and dashes) travelling along the front wire
    unit = 26.0; pos = 0.0; marks = []
    for ch in MORSE:
        if ch == " ":
            pos += 2 * unit
            continue
        ln = unit if ch == "." else 3 * unit
        marks.append((pos, ln)); pos += ln + unit
    shift = (t * 260) % (pos + 400)
    for p0, ln in marks:
        for q in np.linspace(0, ln, max(2, int(ln / 6))):
            x = xa + 48 + shift - pos + p0 + q
            if xa + 48 < x < xb + 48:
                y = yt + 10 + 70 * (1 - (((x - 48) - xa) / (xb - xa) * 2 - 1) ** 2)
                circ(d, x, y, 9, fill=rgba(GOLD, 0.25 * a)); circ(d, x, y, 4.5, fill=rgba(GOLD, a))
    # ticker tape below
    ty = 1240
    poly(d, [(110, ty - 34), (970, ty - 34), (970, ty + 34), (110, ty + 34)], fill=rgba((230, 222, 200), 0.92 * a))
    tape_shift = (t * 120) % (pos + 200)
    for p0, ln in marks:
        x = 970 - tape_shift + p0 * 1.2
        for rep in (0, pos * 1.2 + 200):
            xx = x + rep
            if 120 < xx < 960 - ln * 1.2:
                poly(d, [(xx, ty - 6), (xx + ln * 1.2, ty - 6), (xx + ln * 1.2, ty + 6), (xx, ty + 6)], fill=rgba((30, 30, 40), a))
    label_at(texts, "telegraph operator, from 1868", 540, 1340, a * ss((t - 0.6) / 0.5), WHITE, 32)
    label_at(texts, "self-taught, on his own time", 540, 1400, a * ss((t - 2.2) / 0.5), GOLD, 32)
    label_at(texts, "illustration", 150, 695, a, GREY, 26, INT)


def scene_vectors(img, d, T, texts):
    """17 - 23: vectors: arrows with a size and a direction (a magnetic field circling a current)."""
    a = win(T, T_VEC - 0.3, T_COL + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_VEC
    cx, cy = 540, 1080
    g = ss((t - 0.3) / 1.4)
    for i in range(-4, 5):
        for j in range(-3, 4):
            x, y = cx + i * 104, cy + j * 104
            r = math.hypot(x - cx, y - cy)
            if r < 40 or y < 730 or y > 1420:
                continue
            L = g * min(70, 5200 / r) * (0.85 + 0.15 * math.sin(3 * T - r / 60))
            ux, uy = -(y - cy) / r, (x - cx) / r
            arrow(d, x - ux * L / 2, y - uy * L / 2, x + ux * L / 2, y + uy * L / 2, CYAN, 0.75 * a, 3.5, 12)
    circ(d, cx, cy, 26, fill=rgba(GOLD, 0.25 * a)); circ(d, cx, cy, 14, fill=rgba(GOLD, a))
    circ(d, cx, cy, 5, fill=rgba((40, 30, 10), a))
    label_at(texts, "current", cx, cy + 46, a * g, GOLD, 26)
    # one highlighted vector
    hx, hy = cx + 104, cy - 104
    r = math.hypot(hx - cx, hy - cy); L = g * min(70, 5200 / r) * 1.6
    ux, uy = -(hy - cy) / r, (hx - cx) / r
    ah = a * ss((t - 1.8) / 0.5)
    arrow(d, hx - ux * L / 2, hy - uy * L / 2, hx + ux * L / 2, hy + uy * L / 2, GOLD, ah, 6, 20)
    label_at(texts, "one vector:", 540, 1430, ah, GOLD, 32)
    label_at(texts, "a size and a direction", 540, 1476, ah, WHITE, 32)
    label_at(texts, "magnetic field around a wire (illustration)", 540, 705, a, GREY, 26, INT)


def scene_collapse(img, d, T, texts):
    """23 - 30: the twenty tiles rush together and become four lines."""
    a = win(T, T_COL, T_PAY + 0.3, 0.4, 0.6)
    if a <= 0.004:
        return
    t = T - T_COL
    pull = ss((t - 0.6) / 1.6)
    for k, (x, y) in enumerate(TILES):
        ang = 2 * math.pi * k / 20 + 2.5 * pull
        tx, ty = 540 + 60 * math.cos(ang) * (1 - pull), 1060 + 60 * math.sin(ang) * (1 - pull)
        px, py = lerp(x, tx, pull), lerp(y, ty, pull)
        tile(d, texts, k, px, py, a * (1 - ss((t - 1.9) / 0.4)), sc=lerp(1.0, 0.35, pull), num=pull < 0.3)
    flash = math.exp(-((t - 2.3) / 0.25) ** 2)
    if flash > 0.01:
        for r_, al in ((220, 0.10), (140, 0.18), (70, 0.35)):
            circ(d, 540, 1060, r_ * (0.6 + flash), fill=rgba(GOLD, al * flash * a))
    ar = a * ss((t - 2.1) / 0.4)
    if ar > 0.004:
        eq_glow(d, 540, 1060, ar)
        eq_block(texts, 540, 1060, ar, reveal=(t - 2.1) / 0.3)
    label_at(texts, "20 → 4", 540, 760, a * ss((t - 2.6) / 0.4), GOLD, 46, SYM)
    label_at(texts, "shown in today's notation", 540, 1370, a * ss((t - 3.0) / 0.5), GREY, 26, INT)


def antenna(d, x, y, a, T):
    line(d, [(x, y), (x, y - 150)], rgba(WHITE, 0.85 * a), 5)
    line(d, [(x - 40, y), (x + 40, y)], rgba(WHITE, 0.85 * a), 5)
    for k in range(5):
        r = ((T * 70 + k * 60) % 300) + 20
        al = a * clamp(1 - r / 320)
        for sg in (-1, 1):
            pts = [(x + sg * r * math.cos(th), y - 150 - r * math.sin(th)) for th in np.linspace(-0.6, 0.6, 20)]
            line(d, pts, rgba(CYAN, 0.8 * al), 3)


def scene_pay(img, d, T, texts):
    """30 - 37: 'Maxwell's equations' -- in Heaviside's form, still powering every radio wave."""
    a = win(T, T_PAY, T_Q + 0.2, 0.3, 0.5)
    if a <= 0.004:
        return
    t = T - T_PAY
    eq_glow(d, 540, 1000, a)
    eq_block(texts, 540, 1000, a)
    label_at(texts, "“Maxwell's equations”", 540, 735, a, WHITE, 36)
    ab = a * ss((t - 1.6) / 0.5)
    line(d, [(160, 1245), (920, 1245)], rgba(GOLD, ab), 4)
    label_at(texts, "Heaviside's four-line form, 1884–85", 540, 1290, ab, GOLD, 32)
    label_at(texts, "(modern symbols)", 540, 1334, ab, GREY, 26, INT)


def scene_q(img, d, T, texts):
    """37 - end: a balance with two names: who deserves more credit?"""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    cx, cy = 540, 1060
    tilt = math.radians(6 * math.sin(1.3 * t))
    poly(d, [(cx, cy), (cx - 70, cy + 330), (cx + 70, cy + 330)], fill=rgba((40, 70, 130), a), outline=rgba(CYAN, 0.8 * a), width=2)
    L = 330
    ex, ey = L * math.cos(tilt), L * math.sin(tilt)
    line(d, [(cx - ex, cy - ey), (cx + ex, cy + ey)], rgba(GOLD, a), 9)
    circ(d, cx, cy, 13, fill=rgba(GOLD, a))
    for sg, name in ((-1, "Maxwell"), (1, "Heaviside")):
        px, py = cx + sg * ex, cy + sg * ey
        line(d, [(px, py), (px - 70, py + 170)], rgba(WHITE, 0.6 * a), 2)
        line(d, [(px, py), (px + 70, py + 170)], rgba(WHITE, 0.6 * a), 2)
        poly(d, [(px - 105, py + 170), (px + 105, py + 170), (px + 80, py + 196), (px - 80, py + 196)], fill=rgba((20, 40, 90), a),
             outline=rgba(CYAN, 0.9 * a), width=2)
        label_at(texts, name, px, py + 238, a, WHITE, 40)


SCENES = (scene_hook, scene_twenty, scene_telegraph, scene_vectors, scene_collapse, scene_pay, scene_q)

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


def main():
    if sys.argv[1] == "preview":
        for t in sys.argv[2:]:
            frame(float(t)).save(f"frame_{float(t):05.1f}.png")


if __name__ == "__main__":
    main()
