#!/usr/bin/env python3
"""The Encryption Trilogy, Part 1/3: every secret online rests on one math problem.
The browser padlock (TLS) lets a device and a website agree on a secret key over a public line, using math that is easy
one way and hard the other; the classic example is RSA: multiplying two primes is easy (7 x 13 = 91), splitting the
product is hard. An RSA-2048 key's modulus has 617 decimal digits (Wikipedia, RSA numbers). Largest RSA challenge number
ever factored: RSA-896, 270 digits, 19 September 2026, Stephen Weis with Claude-assisted CADO-NFS on up to 2,048 GPUs over
about 10 days (Crypto Briefing; PostQuantumSecurity.org). RSA-2048 has not been factored.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 45.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, "THE ENCRYPTION TRILOGY · PART 1/3", "Your secrets hang on | *one math problem*"),
    (5.0, 11.0, "THE PADLOCK", "A secret key, agreed | where *anyone can listen*"),
    (11.0, 16.0, "RSA", "Easy one way, | *very hard* the other"),
    (16.0, 21.0, "EASY", "*7 × 13 = 91*"),
    (21.0, 26.0, "HARD", "*91 = ? × ?*"),
    (26.0, 32.0, "A REAL KEY", "*617 digits* long"),
    (32.0, 38.0, "THE RECORD", "Ever split: *270 digits.* | A real key: *out of reach*"),
    (38.0, 41.0, "PART 1/3", "Tomorrow: the machine | *that could open it*"),
    (41.0, 45.0, "@question", "*Do you check for the* | *padlock before you pay?*"),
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


T_KEY, T_ONEWAY, T_MUL, T_DIV, T_REAL, T_REC, T_TEASE, T_Q = 5.0, 11.0, 16.0, 21.0, 26.0, 32.0, 38.0, 41.0
LOCK = (540, 1060)


def flow(d, x0, y0, x1, y1, T, col, a, n=6, sp=0.5):
    for k in range(n):
        u = (T * sp + k / n) % 1.0
        al = a * clamp(u / 0.1) * clamp((1 - u) / 0.1)
        circ(d, lerp(x0, x1, u), lerp(y0, y1, u), 9, fill=rgba(col, al))


def scene_hook(img, d, T, texts):
    """0 - 5: a big padlock; messages stream through it."""
    a = win(T, -1.0, T_KEY + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    stars(d, a, T)
    for k in range(5):
        y = 880 + k * 90
        flow(d, 60, y, 1020, y, T + k * 0.13, CYAN if k % 2 else WHITE, 0.6 * a, 7, 0.35)
    padlock(d, *LOCK, 1.9 + 0.04 * math.sin(3 * T), GOLD, a, fill_a=0.9)
    texts.append((label_sprite("messages · passwords · payments", size=30, fill=GREY), 540, 1420, a))


def scene_key(img, d, T, texts):
    """5 - 11: phone and website agree on a key in public; a listener can hear everything."""
    a = win(T, T_KEY, T_ONEWAY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_KEY
    px, sx, y = 190, 860, 960
    phone(d, px, y, a)
    server(d, sx, y, a)
    texts.append((label_sprite("your phone", POP, 32, CYAN), px, y + 120, a))
    texts.append((label_sprite("website", POP, 32, CYAN), sx, y + 120, a))
    flow(d, px + 60, y - 20, sx - 90, y - 20, T, WHITE, a, 6, 0.5)
    flow(d, sx - 90, y + 20, px + 60, y + 20, T + 0.3, WHITE, a, 6, 0.5)
    # a listener below, tapping the line
    lx, ly = 525, 1260
    for k in range(10):
        yy = lerp(y + 40, ly - 50, k / 10)
        circ(d, lx, yy, 3, fill=rgba(RED, 0.6 * a))
    circ(d, lx, ly, 46, fill=rgba(RED, 0.15 * a), outline=rgba(RED, a), width=4)
    circ(d, lx, ly, 14, fill=rgba(RED, a))
    texts.append((label_sprite("anyone could be listening", POP, 30, RED), lx, ly + 85, a))
    k = clamp((t - 2.0) / 0.6)
    keyicon(d, px, y - 130, 1.2, GOLD, a * k)
    keyicon(d, sx, y - 140, 1.2, GOLD, a * k)
    texts.append((label_sprite("same secret key", POP, 30, GOLD), 525, y - 140, a * k))


def scene_oneway(img, d, T, texts):
    """11 - 16: a one-way door: easy forwards, very hard backwards."""
    a = win(T, T_ONEWAY, T_MUL + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_ONEWAY
    y1, y2 = 900, 1200
    # forward arrow, fast
    line(d, [(140, y1), (900, y1)], rgba(GREEN, 0.5 * a), 6)
    for k in range(3):
        u = (t * 0.9 + k / 3) % 1.0
        x = lerp(140, 900, u)
        poly(d, [(x + 30, y1), (x - 10, y1 - 26), (x - 10, y1 + 26)], GREEN, a)
    texts.append((label_sprite("easy", POP, 44, GREEN), 520, y1 - 70, a))
    # backward arrow, stuck at a wall
    line(d, [(900, y2), (330, y2)], rgba(RED, 0.5 * a), 6)
    rect(d, 280, y2 - 90, 310, y2 + 90, fill=rgba(GREY, 0.8 * a))
    u = 0.5 + 0.5 * math.sin(t * 2.5)
    x = lerp(860, 360, u)
    poly(d, [(x - 30, y2), (x + 10, y2 - 26), (x + 10, y2 + 26)], RED, a)
    texts.append((label_sprite("very hard", POP, 44, RED), 600, y2 + 70, a))
    texts.append((label_sprite("RSA: a one-way door", POP, 36, GOLD), 520, 760, a))


def poly(d, pts, col, a):
    if a <= 0.004:
        return
    d.d.polygon([v * S for p in pts for v in p], aggdraw.Brush(tuple(col[:3]), int(255 * clamp(a))))


def scene_mul(img, d, T, texts):
    """16 - 21: 7 x 13 = 91, as a 7 by 13 grid of dots filling up in an instant."""
    a = win(T, T_MUL, T_DIV + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_MUL
    g = clamp((t - 0.3) / 0.8)
    n = int(g * 91)
    for i in range(91):
        r, c = i // 13, i % 13
        x, y = 240 + c * 50, 800 + r * 62
        on = i < n
        circ(d, x, y, 15, fill=rgba(GOLD if on else GREY, a * (1.0 if on else 0.25)))
    texts.append((label_sprite("13", POP, 40, CYAN), 540, 750, a))
    texts.append((label_sprite("7", POP, 40, CYAN), 180, 986, a))
    texts.append((label_sprite("7 × 13 = 91", POP, 60, WHITE), 540, 1330, a * clamp((t - 1.1) / 0.3)))
    texts.append((label_sprite("instant", POP, 34, GREEN), 540, 1410, a * clamp((t - 1.3) / 0.3)))


def scene_div(img, d, T, texts):
    """21 - 26: going back means trying divisors one by one: 2, 3, 5, 7."""
    a = win(T, T_DIV, T_REAL + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_DIV
    tries = (("91 ÷ 2", False), ("91 ÷ 3", False), ("91 ÷ 5", False), ("91 ÷ 7 = 13", True))
    for k, (txt, ok) in enumerate(tries):
        al = a * clamp((t - 0.3 - k * 0.9) / 0.3)
        y = 800 + k * 140
        texts.append((label_sprite(txt, POP, 56, GOLD if ok else WHITE), 470, y, al))
        tick(d, 820, y, ok, al)
    texts.append((label_sprite("search, one by one", POP, 34, GREY), 540, 1400, a))


DIG = "".join(str(int(v)) for v in np.random.default_rng(3).integers(0, 10, 617))


def scene_real(img, d, T, texts):
    """26 - 32: a real key's number: 617 digits filling the screen."""
    a = win(T, T_REAL, T_REC + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_REAL
    n = int(clamp((t - 0.2) / 2.5) * 617)
    per = 29
    for r in range(22):
        s_ = DIG[r * per:(r + 1) * per]
        k = clamp((n - r * per) / per)
        if k <= 0:
            break
        texts.append((label_sprite(s_[:int(len(s_) * k)] if k < 1 else s_, INT, 30, CYAN, spacing=2, stroke=2), 540, 730 + r * 32, a))
    texts.append((label_sprite("one real key: 617 digits", POP, 40, GOLD), 540, 1460, a * clamp((t - 2.7) / 0.4)))


def scene_rec(img, d, T, texts):
    """32 - 38: the record so far: 270 digits split; a real key is 617."""
    a = win(T, T_REC, T_TEASE + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_REC
    x0, x1 = 120, 920
    y1, y2 = 920, 1180
    w270 = (x1 - x0) * 270 / 617
    g = ss((t - 0.2) / 1.5)
    rect(d, x0, y1 - 40, x0 + w270 * g, y1 + 40, fill=rgba(GOLD, 0.85 * a))
    texts.append((label_sprite("largest ever split: 270 digits", POP, 34, GOLD), 520, y1 - 85, a))
    texts.append((label_sprite("September 2026: up to 2,048 GPUs, 10 days", size=26, fill=GREY), 520, y1 + 75, a))
    rect(d, x0, y2 - 40, x1, y2 + 40, outline=rgba(CYAN, a), width=4)
    rect(d, x0, y2 - 40, x0 + (x1 - x0) * 0.03 * (0.5 + 0.5 * math.sin(2 * t)), y2 + 40, fill=rgba(CYAN, 0.5 * a))
    texts.append((label_sprite("a real key: 617 digits", POP, 34, CYAN), 520, y2 - 85, a))
    texts.append((label_sprite("each extra digit makes it much harder", size=28, fill=GREY), 520, y2 + 80, a * clamp((t - 1.5) / 0.5)))


def scene_tease(img, d, T, texts):
    """38 - 41: teaser: a strange machine glows; the padlock trembles."""
    a = win(T, T_TEASE, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    for k in range(4):
        r = 120 + ((T * 70 + k * 60) % 240)
        circ(d, 540, 1060, r, outline=rgba(VIOLET, a * 0.6 * (1 - (r - 120) / 240)), width=4)
    padlock(d, 540 + 4 * math.sin(30 * T), 1060, 1.3, GOLD, a, fill_a=0.9)


def scene_q(img, d, T, texts):
    """41 - end: calm padlock for the viewer question."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    stars(d, a, T)
    padlock(d, 540, 1080, 1.6, GOLD, a, fill_a=0.9)


SCENES = (scene_hook, scene_key, scene_oneway, scene_mul, scene_div, scene_real, scene_rec, scene_tease, scene_q)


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

