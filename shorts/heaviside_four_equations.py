#!/usr/bin/env python3
"""Oliver Heaviside: he rewrote the laws of light, yet almost nobody knows his name.
Life: born 18 May 1850 in Camden Town, London, in poverty; scarlet fever as a child left him partly deaf; left school at
16; telegraph operator from 1868 (Anglo-Danish cable, then Newcastle, Great Northern Telegraph Company); quit in 1874,
aged 24, and moved back into his parents' London home to study Maxwell full-time (APS News, Feb 2010; Physics Today
2012; IET Archives; MacTutor). Work: in 1884-85 he rewrote Maxwell's 20 equations in 20 variables as four vector
equations in two variables, the familiar form of "Maxwell's equations" (MacTutor; Physics Today; Wikipedia, History of
Maxwell's equations); 3 June 1887, The Electrician: the conditions to send a signal without distortion, and inductive
loading of lines; he never patented it, and Pupin received the US patent in 1904 (MacTutor; APS); predicted a
conducting layer in the upper atmosphere in 1902, found in 1923, the Kennelly-Heaviside layer (MacTutor; APS);
coined "impedance" and "inductance" (Wikipedia); the Heaviside step function is named after him (APS). Later life:
a civil-list pension of 120 pounds a year became his main income; nearly destitute by about 1904, a recluse in
Torquay, where he died on 3 February 1925 (Physics Today; APS; IET).
The four lines are shown in today's SI notation, labelled as such. Tiles standing for the 20 equations, the telegraph,
cable, timeline and sky scenes are illustrations. No likeness of any real person is shown.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 49.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, None, "*Maxwell's equations?* | Their form isn't Maxwell's"),
    (5.0, 10.0, "MAXWELL, 1865", "A sprawling set of | *20* equations"),
    (10.0, 16.0, "OLIVER HEAVISIDE", "Telegraph operator. | Left school at *16.*"),
    (16.0, 24.0, "1880s", "Boiled down to | *4 vector equations*"),
    (24.0, 31.0, "1887", "*Clear signals* | down long cables"),
    (31.0, 37.0, "1902", "A *layer in the sky* | that reflects radio"),
    (37.0, 44.0, "DIED 1925", "Poor, reclusive, and | *his name missing from most of it*"),
    (44.0, 49.0, "@question", "*Which forgotten scientist should we cover next?*"),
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
T_TW, T_TEL, T_MAX, T_CAB, T_SKY, T_LEG, T_Q = 5.0, 10.0, 16.0, 24.0, 31.0, 37.0, 44.0
T_LIFE = T_TW


def scene_hook(img, d, T, texts):
    """0 - 5: the four famous equations, a light wave racing beneath them."""
    a = win(T, -1.0, T_LIFE + 0.2, 0.2, 0.5)
    if a <= 0.004:
        return
    drift = 10 * math.sin(0.9 * T)
    eq_glow(d, 540, 1000 + drift, a)
    eq_block(texts, 540, 1000 + drift, a)
    light_wave(d, a, T, y0=1380, amp=70)
    label_at(texts, "the laws of light, in four lines", 540, 1475, a * ss((T - 0.8) / 0.5), CYAN, 28)


def scene_life(img, d, T, texts):
    """5 - 12: a timeline: born poor in London (1850), scarlet fever, leaves school at 16."""
    a = win(T, T_LIFE, T_TEL, 0.4, 0.5)
    if a <= 0.004:
        return
    t = T - T_LIFE
    y = 1120; x0, x1 = 150, 930
    grow = ss((t - 0.1) / 4.6)
    line(d, [(x0, y), (x0 + (x1 - x0) * grow, y)], rgba(CYAN, 0.8 * a), 4)
    circ(d, x0 + (x1 - x0) * grow, y, 16, fill=rgba(GOLD, 0.25 * a)); circ(d, x0 + (x1 - x0) * grow, y, 8, fill=rgba(GOLD, a))
    stops = ((190, 0.2, "1850", "born poor, London"), (540, 2.0, "scarlet fever", "left partly deaf"), (890, 3.9, "age 16", "leaves school"))
    for x, t0, top, bot in stops:
        al = a * ss((t - t0) / 0.4)
        circ(d, x, y, 13, fill=rgba(WHITE, al))
        label_at(texts, top, x, y - 60, al, GOLD, 38)
        label_at(texts, bot, x, y + 56, al, WHITE, 30)
    # sound fading (hearing)
    al = a * ss((t - 2.0) / 0.4)
    for k in range(4):
        r = 40 + k * 34
        pts = [(540 + r * math.cos(th), 910 + r * math.sin(th)) for th in np.linspace(-0.7, 0.7, 16)]
        line(d, pts, rgba(CYAN, al * (0.9 - 0.22 * k) * (0.7 + 0.3 * math.sin(4 * T - k))), 4)
    circ(d, 515, 910, 12, fill=rgba(CYAN, al))
    # a closed book for school
    al = a * ss((t - 3.9) / 0.4)
    poly(d, [(840, 870), (940, 870), (940, 990), (840, 990)], fill=rgba((40, 70, 130), al), outline=rgba(GOLD, al), width=3)
    line(d, [(856, 870), (856, 990)], rgba(GOLD, al), 3)
    label_at(texts, "illustration", 150, 695, a, GREY, 26, INT)


def scene_twenty(img, d, T, texts):
    """5 - 10: Maxwell's theory: a sprawling set of 20 equations (tiles = illustration)."""
    a = win(T, T_TW, T_TEL, 0.4, 0.5)
    if a <= 0.004:
        return
    t = T - T_TW
    for k, (x, y) in enumerate(TILES):
        ak = a * ss((t - 0.15 - k * 0.10) / 0.25)
        tile(d, texts, k, x, y + 3 * math.sin(2.1 * T + k), ak, sc=1.0 - 0.15 * (1 - ss((t - 0.15 - k * 0.10) / 0.25)))
    label_at(texts, "illustration", 150, 695, a, GREY, 26, INT)
    label_at(texts, "correct, but hard to use", 540, 1478, a * ss((t - 2.8) / 0.5), GOLD, 32)


def pole(d, x, y, a):
    line(d, [(x, y), (x, y + 560)], rgba((140, 110, 80), a), 12)
    line(d, [(x - 60, y + 20), (x + 60, y + 20)], rgba((140, 110, 80), a), 9)
    for dx in (-48, 48):
        circ(d, x + dx, y + 10, 8, fill=rgba((200, 220, 240), a))


MORSE = "-.. .- -. -- .- .-. -.-"


def scene_telegraph(img, d, T, texts):
    """12 - 18: a telegraph line: pulses of current racing along the wire."""
    a = win(T, T_TEL - 0.3, T_MAX, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_TEL
    xa, xb, yt = 150, 930, 800
    pole(d, xa, yt, a); pole(d, xb, yt, a)
    for dx in (-48, 48):
        pts = [(x, yt + 10 + 70 * (1 - ((x - xa) / (xb - xa) * 2 - 1) ** 2)) for x in np.linspace(xa + dx, xb + dx, 50)]
        line(d, pts, rgba((190, 200, 215), 0.8 * a), 3)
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
    ty = 1180
    poly(d, [(110, ty - 34), (970, ty - 34), (970, ty + 34), (110, ty + 34)], fill=rgba((230, 222, 200), 0.92 * a))
    tape_shift = (t * 120) % (pos * 1.2 + 200)
    for p0, ln in marks:
        for rep in (0, pos * 1.2 + 200):
            xx = 970 - tape_shift + p0 * 1.2 + rep - (pos * 1.2 + 200)
            for xx2 in (xx, xx + pos * 1.2 + 200):
                if 120 < xx2 < 960 - ln * 1.2:
                    poly(d, [(xx2, ty - 6), (xx2 + ln * 1.2, ty - 6), (xx2 + ln * 1.2, ty + 6), (xx2, ty + 6)], fill=rgba((30, 30, 40), a))
    label_at(texts, "telegraph operator, from 1868", 540, 1290, a * ss((t - 0.4) / 0.5), WHITE, 32)
    label_at(texts, "left school at 16 · self-taught", 540, 1405, a * ss((t - 2.6) / 0.5), CYAN, 30)
    label_at(texts, "1874: quits to study on his own", 540, 1348, a * ss((t - 1.6) / 0.5), GOLD, 32)
    label_at(texts, "illustration", 150, 695, a, GREY, 26, INT)


def scene_maxwell(img, d, T, texts):
    """18 - 26: Maxwell's 20 equations (tiles = illustration) rush together and become four lines."""
    a = win(T, T_MAX, T_CAB + 0.2, 0.4, 0.5)
    if a <= 0.004:
        return
    t = T - T_MAX
    pull = ss((t - 0.8) / 1.5)
    for k, (x, y) in enumerate(TILES):
        appear = 1.0
        ang = 2 * math.pi * k / 20 + 2.5 * pull
        tx, ty = 540 + 60 * math.cos(ang) * (1 - pull), 1060 + 60 * math.sin(ang) * (1 - pull)
        px, py = lerp(x, tx, pull), lerp(y, ty, pull)
        tile(d, texts, k, px, py + 3 * math.sin(2.1 * T + k), a * appear * (1 - ss((t - 2.1) / 0.4)),
             sc=lerp(1.0, 0.35, pull) - 0.15 * (1 - appear), num=pull < 0.3)
    flash = math.exp(-((t - 2.5) / 0.25) ** 2)
    if flash > 0.01:
        for r_, al in ((220, 0.10), (140, 0.18), (70, 0.35)):
            circ(d, 540, 1060, r_ * (0.6 + flash), fill=rgba(GOLD, al * flash * a))
    ar = a * ss((t - 2.3) / 0.4)
    if ar > 0.004:
        eq_glow(d, 540, 1060, ar)
        eq_block(texts, 540, 1060, ar, reveal=(t - 2.3) / 0.3)
        label_at(texts, "20 → 4", 540, 760, ar, GOLD, 46, SYM)
        label_at(texts, "Heaviside's form, in today's symbols", 540, 1370, a * ss((t - 3.0) / 0.5), GREY, 26, INT)
        label_at(texts, "+ he helped develop vector calculus", 540, 1450, a * ss((t - 4.6) / 0.5), CYAN, 30)


def pulse_shape(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def scene_cable(img, d, T, texts):
    """26 - 33: a long cable smears signals; with Heaviside's fix (added inductance) they arrive clear."""
    a = win(T, T_CAB - 0.2, T_SKY + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_CAB
    x0, x1 = 110, 970
    for k, (yb, fixed) in enumerate(((990, False), (1290, True))):
        ak = a * ss((t - 0.2 - 1.4 * k) / 0.5)
        if ak <= 0.004:
            continue
        line(d, [(x0, yb), (x1, yb)], rgba((190, 200, 215), 0.9 * ak), 6)
        if fixed:
            for cx in np.linspace(x0 + 70, x1 - 70, 7):
                for q in range(4):
                    circ(d, cx - 18 + q * 12, yb, 11, outline=rgba(GOLD, 0.9 * ak), width=2.5)
        xs = np.linspace(x0, x1, 220)
        prog = ((t - 0.2 - 1.4 * k) * 260) % 1300
        ys = []
        for x in xs:
            v = 0.0
            for m in range(4):
                c = x0 + prog - m * 90
                if c < x0:
                    continue
                dist = (c - x0) / (x1 - x0)
                wdt = 14 if fixed else 14 + 38 * dist
                amp = 1.0 if fixed else 1.0 / (1 + 4.5 * dist)
                v += amp * pulse_shape(x, c, wdt)
            ys.append(yb - 26 - 90 * min(v, 1.4))
        line(d, list(zip(xs, ys)), rgba(GOLD if fixed else CYAN, 0.3 * ak), 9)
        line(d, list(zip(xs, ys)), rgba(GOLD if fixed else CYAN, ak), 3.5)
        label_at(texts, "with his fix: signals stay sharp" if fixed else "long cable: signals smear",
                 540, yb + 52, ak, GOLD if fixed else CYAN, 30)
    label_at(texts, "he coined: impedance, inductance", 540, 1450, a * ss((t - 3.6) / 0.5), WHITE, 30)
    label_at(texts, "illustration", 150, 695, a, GREY, 26, INT)


def scene_sky(img, d, T, texts):
    """33 - 39: radio waves bounce between the ground and a layer high in the sky."""
    a = win(T, T_SKY - 0.2, T_LEG + 0.2, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_SKY
    cx, cy, R, Hl = 540, 2900, 1500, 300
    ths = np.linspace(-0.42, 0.42, 120)
    ground = [(cx + R * math.sin(th), cy - R * math.cos(th)) for th in ths]
    poly(d, ground + [(1080, 1920), (0, 1920)], fill=rgba((20, 60, 70), a))
    line(d, ground, rgba((110, 200, 160), a), 4)
    layer = [(cx + (R + Hl) * math.sin(th), cy - (R + Hl) * math.cos(th)) for th in ths]
    for w_, al in ((40, 0.10), (22, 0.18), (8, 0.6)):
        line(d, layer, rgba((150, 120, 255), al * a * (0.85 + 0.15 * math.sin(2 * T))), w_)
    # the bouncing radio path
    pts = []
    for i, th in enumerate(np.linspace(-0.33, 0.33, 7)):
        r = R + (Hl - 6 if i % 2 else 0)
        pts.append((cx + r * math.sin(th), cy - r * math.cos(th)))
    prog = clamp((t - 0.6) / 3.2) * (len(pts) - 1)
    n = int(prog)
    for i in range(min(n, len(pts) - 1)):
        line(d, [pts[i], pts[i + 1]], rgba(GOLD, 0.95 * a), 4)
    if n < len(pts) - 1:
        f = prog - n
        p = (lerp(pts[n][0], pts[n + 1][0], f), lerp(pts[n][1], pts[n + 1][1], f))
        line(d, [pts[n], p], rgba(GOLD, 0.95 * a), 4)
        circ(d, p[0], p[1], 14, fill=rgba(GOLD, 0.35 * a)); circ(d, p[0], p[1], 6, fill=rgba(GOLD, a))
    for (x, y), lab in ((pts[0], "transmitter"), (pts[-1], "far away")):
        line(d, [(x, y), (x, y - 50)], rgba(WHITE, a), 4)
        label_at(texts, lab, x, y + 42, a, WHITE, 26)
    label_at(texts, "the Heaviside layer", 540, 1060, a * ss((t - 0.3) / 0.5), (200, 180, 255), 34)
    label_at(texts, "predicted 1902 · found 1923", 540, 1006, a * ss((t - 1.0) / 0.5), GOLD, 30)
    label_at(texts, "illustration · not to scale", 240, 700, a, GREY, 26, INT)


LEGACY = ("Maxwell's equations in four lines", "clear signals down long cables", "the Heaviside layer",
          "words: impedance, inductance", "the step function")


def scene_legacy(img, d, T, texts):
    """39 - 46: what he left us."""
    a = win(T, T_LEG, T_Q + 0.2, 0.4, 0.5)
    if a <= 0.004:
        return
    t = T - T_LEG
    for i, txt in enumerate(LEGACY):
        al = a * ss((t - 0.3 - 0.45 * i) / 0.35)
        y = 790 + i * 130
        poly(d, [(150, y - 46), (930, y - 46), (930, y + 46), (150, y + 46)], fill=rgba((14, 28, 70), 0.85 * al),
             outline=rgba(CYAN, 0.6 * al), width=2)
        circ(d, 200, y, 12, fill=rgba(GOLD, al))
        texts.append((label_sprite(txt, POP, 32, WHITE), 565, y, al))
    label_at(texts, "his legacy", 540, 705, a, GREY, 26, INT)
    label_at(texts, "Torquay, 1925: poor and reclusive", 540, 1455, a * ss((t - 2.8) / 0.5), GOLD, 28)


def scene_q(img, d, T, texts):
    """46 - end: blank name cards: who should be next?"""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    for i, x in enumerate((250, 540, 830)):
        y = 1100 + 18 * math.sin(1.6 * t + i * 1.3)
        al = a * ss((t - 0.2 * i) / 0.4)
        poly(d, [(x - 115, y - 150), (x + 115, y - 150), (x + 115, y + 150), (x - 115, y + 150)], fill=rgba((20, 40, 90), al),
             outline=rgba(GOLD, 0.9 * al), width=3)
        texts.append((label_sprite("?", POP, 120, GOLD), x, y - 10, al))
        line(d, [(x - 70, y + 105), (x + 70, y + 105)], rgba(WHITE, 0.5 * al), 3)


SCENES = (scene_hook, scene_twenty, scene_telegraph, scene_maxwell, scene_cable, scene_sky, scene_legacy, scene_q)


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
