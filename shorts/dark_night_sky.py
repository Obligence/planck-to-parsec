#!/usr/bin/env python3
"""Why is the night sky dark? (Olbers' paradox.) In an endless, eternal, unchanging universe every line of sight would
end on the surface of a star, so the whole sky would be as bright as a star's surface (Wikipedia "Olbers's paradox";
Penn State ASTRO 801, lesson 10). It is dark mainly because the universe has a finite age, 13.8 billion years (ESA
Planck), and light travels at a finite speed, so only the light that has had time to arrive can be seen (Penn State;
Scientific American, "Why is the night sky dark?"). The pictures are schematic and are labelled as illustrations.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 41.0            # layout units; output is W*S x H*S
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
    (0.0, 4.0, None, "The night sky | *should be blazing*"),
    (4.0, 10.0, "IN AN ENDLESS UNIVERSE", "Every direction | ends on *a star*"),
    (10.0, 15.0, "STAR BEHIND STAR", "The whole sky glows | like *the Sun's surface*"),
    (15.0, 20.0, "OLBERS' PARADOX", "So why is | *the night dark?*"),
    (20.0, 26.0, "THE ANSWER IS TIME", "The universe is | *13.8 billion years* old"),
    (26.0, 32.0, "LIGHT TAKES TIME", "We see only the light | that has *arrived*"),
    (32.0, 37.0, "SO THE DARK MEANS", "The universe | had *a beginning*"),
    (37.0, 41.0, "@question", "*How many stars can you see from your home?*"),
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
_rng = np.random.default_rng(23)
STARS = [(_rng.uniform(0, 1080), _rng.uniform(0, 1920), _rng.uniform(0.6, 1.5), _rng.uniform(0.10, 0.32), _rng.uniform(0, 6.3))
         for _ in range(130)]
T_LINES, T_FILL, T_WHY, T_TIME, T_ARR, T_BEG, T_Q = 4.0, 10.0, 15.0, 20.0, 26.0, 32.0, 37.0
CX, CY, RH = 520, 1075, 290              # the viewer (Earth) and the radius light has had time to cross (not to scale)
EARTH, WARM, DIM = (90, 160, 255), (255, 236, 190), (120, 130, 160)
STAR_COLS = ((255, 255, 255), (255, 236, 190), (255, 214, 150), (200, 225, 255))

# hook: a sky that fills up with stars
HOOK = [(_rng.uniform(20, 1060), _rng.uniform(650, 1500), _rng.uniform(2.0, 5.5), 4.0 * _rng.uniform(0, 1) ** 1.4 - 1.3,
         STAR_COLS[int(_rng.integers(0, 4))]) for _ in range(1500)]
# sight lines: one star per direction
NL = 44
SIGHT = [(2 * math.pi * (k + _rng.uniform(-0.3, 0.3)) / NL, _rng.uniform(130, 385), int(_rng.permutation(NL)[0])) for k in range(NL)]
_order = _rng.permutation(NL)
# shells of stars, star behind star
SHELLS = []
for j in range(9):
    r = 62 + 37 * j
    n = int(2 * math.pi * r / 26)
    off = _rng.uniform(0, 6.3)
    SHELLS.append([(r + _rng.uniform(-9, 9), off + 2 * math.pi * (q + _rng.uniform(-0.25, 0.25)) / n,
                    STAR_COLS[int(_rng.integers(0, 4))]) for q in range(n)])
# a real-looking sparse sky
SPARSE = [(_rng.uniform(80, 940), _rng.uniform(680, 1470), _rng.uniform(1.6, 4.2), _rng.uniform(0, 6.3)) for _ in range(46)]
# stars around the viewer for the "time" scenes: (radius, angle, size)
FIELD = []
while len(FIELD) < 150:
    r, th = 420 * math.sqrt(_rng.uniform(0.02, 1)), _rng.uniform(0, 6.3)
    if abs(r - RH) > 14 and r > 45:
        FIELD.append((r, th, _rng.uniform(2.6, 4.6), _rng.uniform(0, 1)))
# skyline for the closing question
SKY = []
_x = 40
while _x < 950:
    _w = int(_rng.uniform(46, 110)); SKY.append((_x, _w, int(_rng.uniform(60, 190)))); _x += _w + int(_rng.uniform(2, 10))
WINDOWS = [(b, _rng.uniform(0.15, 0.85), _rng.uniform(0.12, 0.8)) for b in range(len(SKY)) for _ in range(3) if _rng.uniform() < 0.55]
ENDSTARS = sorted([(_rng.uniform(70, 950), _rng.uniform(760, 1230), _rng.uniform(2.4, 5.0), _rng.uniform(0, 6.3)) for _ in range(34)],
                  key=lambda s: _rng.uniform())


def frame_bg(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def star(d, x, y, r, col, a, glow=True):
    if a <= 0.004:
        return
    if glow:
        circ(d, x, y, r * 2.6, fill=rgba(col, 0.16 * a))
    circ(d, x, y, r, fill=rgba(col, a))


def earth(d, texts, a, label=True):
    if a <= 0.004:
        return
    circ(d, CX, CY, 30, fill=rgba(EARTH, 0.18 * a))
    circ(d, CX, CY, 15, fill=rgba(EARTH, a), outline=rgba(WHITE, 0.9 * a), width=2)
    if label:
        texts.append((label_sprite("Earth", POP, 28, WHITE), CX, CY + 48, a))


def scene_hook(img, d, T, texts):
    """0 - 4: the night sky fills with stars until it blazes (what an endless, eternal universe would look like)."""
    a = win(T, -1.0, T_LINES + 0.1, 0.2, 0.45)
    if a <= 0.004:
        return
    g = ss((T + 0.6) / 4.2)
    for k in range(6):                                       # soft-edged glow behind the stars
        rect(d, 0, 640 - 12 * k, 1080, 1510 + 12 * k, fill=rgba(WARM, 0.075 * g * a))
    for x, y, r, t0, col in HOOK:
        if T > t0:
            p = ss((T - t0) / 0.25)
            star(d, x, y, r * (1.5 - 0.5 * p), col, p * a, glow=r > 4.4)


def scene_lines(img, d, T, texts):
    """4 - 10: from Earth, every line of sight ends on a star."""
    a = win(T, T_LINES, T_FILL + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_LINES
    for k, (th, r, _) in enumerate(SIGHT):
        t0 = 0.5 + 0.085 * int(_order[k])
        g = ss((t - t0) / 0.55)
        x, y = CX + r * math.cos(th), CY + r * math.sin(th)
        if g > 0:
            line(d, [(CX, CY), (lerp(CX, x, g), lerp(CY, y, g))], rgba(CYAN, 0.55 * a), 2.5)
        hit = ss((t - t0 - 0.5) / 0.25)
        star(d, x, y, 5 + 4 * hit, lerp_col(DIM, GOLD, hit), a * (0.55 + 0.45 * hit))
    earth(d, texts, a)
    texts.append((label_sprite("every line of sight hits a star", POP, 34, WHITE), 520, 1500, a * ss((t - 1.6) / 0.5)))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def lerp_col(c0, c1, t):
    return tuple(int(lerp(c0[i], c1[i], clamp(t))) for i in range(3))


def scene_fill(img, d, T, texts):
    """10 - 15: star behind star, shell after shell, until there are no gaps and the whole sky glows."""
    a = win(T, T_FILL, T_WHY + 0.25, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_FILL
    g = ss((t - 1.6) / 2.6)
    for rr, al in ((420, 0.10), (405, 0.22), (394, 1.0)):
        circ(d, CX, CY, rr, fill=rgba(WARM, 0.78 * al * g * a))
    for j, shell in enumerate(SHELLS):
        p = ss((t - 0.25 - 0.3 * j) / 0.5)
        if p <= 0:
            continue
        for r, th, col in shell:
            star(d, CX + r * math.cos(th), CY + r * math.sin(th), 7 + 3 * g, col, p * a, glow=False)
    earth(d, texts, a, label=False)
    texts.append((label_sprite("no dark gaps left", POP, 34, WHITE), 520, 1506, a * ss((t - 2.6) / 0.5)))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 150, 700, a))


def scene_why(img, d, T, texts):
    """15 - 20: but the real night sky is dark, with stars far apart."""
    a = win(T, T_WHY + 0.15, T_TIME + 0.1, 0.6, 0.45)
    if a <= 0.004:
        return
    t = T - T_WHY
    for x, y, r, ph in SPARSE:
        if math.hypot(x - 520, y - 1075) < 150:
            continue
        star(d, x, y, r, WHITE, a * (0.7 + 0.3 * math.sin(2.2 * T + ph)))
    q = ss((t - 0.9) / 0.5)
    texts.append((label_sprite("?", POP, 190, GOLD), 532, 1065 - 10 * math.sin(1.5 * t), a * q))
    texts.append((label_sprite("a puzzle for centuries", POP, 34, WHITE), 520, 1490, a * ss((t - 2.2) / 0.5)))


def field(d, T, a, R, t_arr=None):
    """Stars around Earth: those within radius R (as far as light has had time to travel) are bright, the rest dim."""
    for r, th, sz, u in FIELD:
        x, y = CX + r * math.cos(th), CY + r * math.sin(th)
        inside = ss((R - r) / 14 + 0.5)
        star(d, x, y, sz * (0.8 + 0.5 * inside), lerp_col(DIM, WARM, inside), a * (0.4 + 0.6 * inside), glow=inside > 0.5)
        if t_arr is None:
            continue
        ux, uy = (CX - x) / r, (CY - y) / r
        if r < RH:                                   # light that has arrived: pulses running in to Earth
            if u < 0.4:
                line(d, [(x, y), (CX, CY)], rgba(GOLD, 0.16 * a), 1.5)
                q = (t_arr * 0.45 + u * 2.5) % 1.0
                circ(d, x + ux * r * q, y + uy * r * q, 4, fill=rgba(GOLD, 0.9 * a * math.sin(math.pi * q) ** 0.5))
        elif u < 0.62:                               # light still on its way: a short trail creeping inwards
            L = min(r - RH - 16, 26 + 5.0 * t_arr)
            if L > 6:
                line(d, [(x + ux * 9, y + uy * 9), (x + ux * L, y + uy * L)], rgba(DIM, 0.75 * a), 2.5)
                circ(d, x + ux * L, y + uy * L, 4, fill=rgba(WHITE, 0.85 * a))


def ring(d, R, a, w=4):
    if R > 1:
        circ(d, CX, CY, R + 8, outline=rgba(GOLD, 0.2 * a), width=12)
        circ(d, CX, CY, R, outline=rgba(GOLD, 0.95 * a), width=w)


def scene_time(img, d, T, texts):
    """20 - 26: the universe is 13.8 billion years old: the distance light has had time to cross grows with its age."""
    a = win(T, T_TIME, T_ARR + 0.6, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_TIME
    g = ss((t - 0.5) / 3.6)
    R = RH * g
    field(d, T, a, R)
    ring(d, R, a)
    earth(d, texts, a)
    age = 13.8 * g
    txt = f"age: {age:4.1f} billion years"
    texts.append((label_sprite(txt, POP, 44, GOLD), 520, 1500, a))
    texts.append((label_sprite("illustration · not to scale", size=26, fill=GREY), 240, 700, a))


def scene_arr(img, d, T, texts):
    """26 - 32: inside the ring the light has arrived; farther out it is still on its way."""
    a = win(T, T_ARR, T_BEG + 0.1, 0.6, 0.45)
    if a <= 0.004:
        return
    t = T - T_ARR
    field(d, T, a, RH, t)
    ring(d, RH, a)
    earth(d, texts, a, label=False)
    a1, a2 = a * ss((t - 0.6) / 0.5), a * ss((t - 2.0) / 0.5)
    texts.append((label_sprite("light has arrived", POP, 32, GOLD), CX, CY + 62, a1))
    texts.append((label_sprite("light still on its way", POP, 32, WHITE), 520, 1512, a2))
    texts.append((label_sprite("illustration · not to scale", size=26, fill=GREY), 240, 700, a))


def scene_beg(img, d, T, texts):
    """32 - 37: run the clock back: the ring shrinks to a single point, the beginning."""
    a = win(T, T_BEG, T_Q + 0.1, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_BEG
    g = ss((t - 0.3) / 2.8)
    R = RH * (1 - g)
    field(d, T, a, R)
    ring(d, R, a * (1 - 0.6 * g))
    p = ss((t - 2.7) / 0.7)
    pulse = 1 + 0.12 * math.sin(3.0 * t)
    for rr, al in ((120, 0.07), (64, 0.16), (30, 0.4)):
        circ(d, CX, CY, rr * pulse * p, fill=rgba(WARM, al * p * a))
    circ(d, CX, CY, 11 * p, fill=rgba(WHITE, p * a))
    circ(d, CX, CY, 15 * (1 - p), fill=rgba(EARTH, (1 - p) * a))
    texts.append((label_sprite("13.8 billion years ago", POP, 36, GOLD), 520, 1500, a * ss((t - 3.0) / 0.5)))


def scene_q(img, d, T, texts):
    """37 - end: a town skyline at night; stars come out one by one above it."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    for k, (x, y, r, ph) in enumerate(ENDSTARS):
        p = ss((t - 0.25 - 0.09 * k) / 0.3)
        star(d, x, y, r, WHITE, a * p * (0.75 + 0.25 * math.sin(2.4 * T + ph)))
    base = 1500
    for x, w, h in SKY:
        rect(d, x, base - h, x + w, base, fill=rgba((16, 22, 48), a), outline=rgba((60, 80, 130), 0.7 * a), width=2)
    for b, fx, fy in WINDOWS:
        x, w, h = SKY[b]
        rect(d, x + fx * w - 5, base - h + fy * h, x + fx * w + 5, base - h + fy * h + 12, fill=rgba(GOLD, 0.8 * a))
    line(d, [(0, base), (1080, base)], rgba((60, 80, 130), 0.8 * a), 3)


SCENES = (scene_hook, scene_lines, scene_fill, scene_why, scene_time, scene_arr, scene_beg, scene_q)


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

