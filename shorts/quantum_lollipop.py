#!/usr/bin/env python3
"""The largest object ever squeezed to the edge of the quantum world (MIT, LSU, Arizona; Nature Physics, 7 Dec 2026,
"Conditional squeezing of a mechanical oscillator approaching the quantum regime", doi 10.1038/s41567-026-03537-4).
A lollipop-shaped cantilever: a mirror pad about 70 micrometres across (about a hair's width) on a thin arm, cooled to
about 50 K; it starts with thousands of quanta of energy; in an optical cavity each photon interacts with it about 1,000
times; conditional squeezing brings it to "the last few quanta" above the ground state: "the largest object that has been
put into a nearly quantum-squeezed state", about 1,000 times larger than the nanoscale beads used before (MIT News).
Nearly, not fully, quantum; the gravity test is a future goal.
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
    (0.0, 4.0, None, "Almost | *perfectly still*"),
    (4.0, 9.0, "A MIRROR ON AN ARM", "About as wide | as a *human hair*"),
    (9.0, 14.0, "EVEN IN A DEEP FREEZE", "Heat keeps it | *trembling*"),
    (14.0, 20.0, "SO THEY USED LASER LIGHT", "Each photon bounces | *about 1,000 times*"),
    (20.0, 26.0, "TRACKING EVERY MOVE", "Pinned down to the | *last few quanta*"),
    (26.0, 32.0, "A RECORD", "The *largest object* | squeezed this close"),
    (32.0, 37.0, "NEXT", "Is *gravity* | quantum too?"),
    (37.0, 41.0, "@question", "*How big do you think a quantum object can get?*"),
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
T_HAIR, T_HEAT, T_LASER, T_PIN, T_REC, T_GRAV, T_Q = 4.0, 9.0, 14.0, 20.0, 26.0, 32.0, 37.0
MIRROR, MIRROR_HI, ARM, LEDGE, HAIR = (150, 200, 235), (235, 250, 255), (95, 120, 170), (52, 68, 118), (150, 105, 70)
LASER = (255, 120, 110)
LX0, LX1, LYT, LYB, NR = 770, 930, 720, 1390, 34     # energy ladder (not to scale)


def poly(d, pts, col, a):
    if a <= 0.004:
        return
    d.d.polygon([v * S for p in pts for v in p], aggdraw.Brush(tuple(col[:3]), int(255 * clamp(a))))


def frame_bg(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def trem(T, k=1.0):
    """Irregular trembling, between about -1 and 1."""
    return (0.55 * math.sin(2 * math.pi * 2.3 * k * T) + 0.3 * math.sin(2 * math.pi * 3.7 * k * T + 1.1)
            + 0.15 * math.sin(2 * math.pi * 6.1 * k * T + 2.3))


def lolli(d, cx, cy, R, defl, a, amp=0.0):
    """The lollipop: a round mirror pad on a thin arm fixed to a ledge on the left (face-on view, proportions about
    to scale: pad 70 um across, arm about 55 um long and 8 um wide). defl = current shift of the pad, amp = range of
    its trembling (drawn as a faint blur)."""
    if a <= 0.004:
        return
    L, wd = 1.57 * R, max(6.0, 0.23 * R)
    x0, x1 = cx - R - L, cx - R + 6
    rect(d, x0 - 0.9 * R, cy - 1.5 * R, x0, cy + 1.5 * R, fill=rgba(LEDGE, 0.95 * a), outline=rgba(CYAN, 0.35 * a), width=2)
    n = 14
    top = [(lerp(x0, x1, q / n), cy + defl * (q / n) ** 2 - wd / 2) for q in range(n + 1)]
    bot = [(lerp(x0, x1, q / n), cy + defl * (q / n) ** 2 + wd / 2) for q in range(n, -1, -1)]
    poly(d, top + bot, ARM, a)
    if amp > 2:
        for s in (-1, 1):
            circ(d, cx, cy + s * amp, R, outline=rgba(CYAN, 0.22 * a), width=2)
    y = cy + defl
    for g, al in ((1.22, 0.07), (1.1, 0.14)):
        circ(d, cx, y, R * g, fill=rgba(CYAN, al * a))
    circ(d, cx, y, R, fill=rgba(MIRROR, a), outline=rgba(WHITE, 0.9 * a), width=3)
    circ(d, cx, y, R * 0.8, outline=rgba(MIRROR_HI, 0.55 * a), width=2)
    circ(d, cx - 0.33 * R, y - 0.36 * R, 0.2 * R, fill=rgba(MIRROR_HI, 0.75 * a))


def ladder(d, texts, level, a, jit=0.0):
    """Energy ladder: rung 0 at the bottom is the quantum ground state; level 0..1 places the marker."""
    if a <= 0.004:
        return
    for k in range(NR):
        y = lerp(LYB, LYT, k / (NR - 1))
        fade = 1.0 if k < NR - 6 else (NR - k) / 7.0
        col = GOLD if k == 0 else GREY
        line(d, [(LX0, y), (LX1, y)], rgba(col, (0.95 if k == 0 else 0.5) * fade * a), 4 if k == 0 else 2)
    for k in range(3):
        circ(d, (LX0 + LX1) / 2, LYT - 26 - 16 * k, 3, fill=rgba(GREY, 0.6 * a))
    y = lerp(LYB, LYT, clamp(level + jit))
    for r, al in ((30, 0.12), (18, 0.3)):
        circ(d, (LX0 + LX1) / 2, y, r, fill=rgba(CYAN, al * a))
    circ(d, (LX0 + LX1) / 2, y, 10, fill=rgba(WHITE, a))
    
    texts.append((label_sprite("ground state", size=26, fill=GOLD), (LX0 + LX1) / 2, LYB + 34, a))
    texts.append((label_sprite("ladder not to scale", size=24, fill=GREY), (LX0 + LX1) / 2, LYB + 72, a))


def scene_hook(img, d, T, texts):
    """0 - 4: the lollipop trembles hard, then settles until it is almost still."""
    a = win(T, -1.0, T_HAIR + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    amp = 3 + 75 * math.exp(-max(T, 0) / 1.1)
    lolli(d, 640, 1060, 150, amp * trem(T + 0.4), a, amp)
    texts.append((label_sprite("motion hugely exaggerated", size=26, fill=GREY), 540, 1440, a))


def scene_hair(img, d, T, texts):
    """4 - 9: the mirror pad next to a human hair of the same width (about 70 micrometres)."""
    a = win(T, T_HAIR, T_HEAT + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    R, cx, cy = 85, 470, 1060
    lolli(d, cx, cy, R, 6 * trem(T), a)
    hx0, hx1 = 730, 730 + 2 * R
    g = ss((T - T_HAIR - 0.4) / 0.8)
    yb = lerp(690, 1380, g)
    rect(d, hx0, 690, hx1, yb, fill=rgba(HAIR, 0.95 * a))
    for k, sh in enumerate((0.16, 0.42, 0.7)):
        line(d, [(lerp(hx0, hx1, sh), 690), (lerp(hx0, hx1, sh), yb)], rgba((190, 145, 100), 0.5 * a), 5)
    for yy in range(730, int(yb), 62):
        line(d, [(hx0, yy), ((hx0 + hx1) / 2, yy + 22), (hx1, yy)], rgba((95, 62, 40), 0.6 * a), 2)
    a2 = a * ss((T - T_HAIR - 1.3) / 0.5)
    for x0, x1 in ((cx - R, cx + R), (hx0, hx1)):
        yy = 1300 if x0 < 700 else 1420
        line(d, [(x0, yy - 16), (x0, yy), (x1, yy), (x1, yy - 16)], rgba(GOLD, a2), 3)
    texts.append((label_sprite("70 µm", POP, 40, GOLD), cx, 1345, a2))
    texts.append((label_sprite("the mirror", POP, 32, WHITE), cx, 890, a))
    texts.append((label_sprite("a human hair", POP, 32, WHITE), (hx0 + hx1) / 2 - 10, 655, a))
    texts.append((label_sprite("about 70 µm", POP, 34, GOLD), (hx0 + hx1) / 2, 1462, a2))
    texts.append((label_sprite("about the same width", size=26, fill=GREY), 420, 1410, a2))


def scene_heat(img, d, T, texts):
    """9 - 14: cooled to 50 K, yet heat still shakes it: thousands of quanta of energy."""
    a = win(T, T_HEAT, T_LASER + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    amp = 62
    lolli(d, 480, 1040, 110, amp * trem(T), a, amp)
    ladder(d, texts, 0.86, a, 0.05 * trem(T, 0.7))
    a2 = a * ss((T - T_HEAT - 1.2) / 0.5)
    texts.append((label_sprite("thousands of quanta", POP, 34, CYAN), 800, 622, a2))
    texts.append((label_sprite("cooled to 50 K (−223 °C)", POP, 34, WHITE), 360, 1330, a))
    texts.append((label_sprite("motion hugely exaggerated", size=26, fill=GREY), 360, 1385, a))


def scene_laser(img, d, T, texts):
    """14 - 20: an optical cavity: light trapped between a fixed mirror and the lollipop's mirror (side view)."""
    a = win(T, T_LASER, T_PIN + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_LASER
    y = 1010
    xm = 250 + 9 * trem(T)                                   # the lollipop's mirror, seen edge-on
    rect(d, 180, 1290, 330, 1380, fill=rgba(LEDGE, 0.95 * a), outline=rgba(CYAN, 0.35 * a), width=2)
    poly(d, [(xm - 5, y + 90), (xm + 5, y + 90), (260, 1290), (244, 1290)], ARM, a)
    d.ellipse([(xm - 16) * S, (y - 110) * S, (xm + 16) * S, (y + 110) * S], fill=rgba(MIRROR, a), outline=rgba(WHITE, 0.9 * a), width=3 * S)
    xf = 860                                                  # the fixed mirror
    rect(d, xf, y - 150, xf + 34, y + 150, fill=rgba((120, 150, 190), a), outline=rgba(WHITE, 0.8 * a), width=3)
    for w, al in ((30, 0.10), (14, 0.25), (5, 0.8)):
        line(d, [(xm + 16, y), (xf, y)], rgba(LASER, al * a * (0.8 + 0.2 * math.sin(9 * T))), w)
    u = (t * 2.6) % 2.0                                        # one photon going back and forth
    px = lerp(xm + 24, xf - 8, u if u < 1 else 2 - u)
    circ(d, px, y, 20, fill=rgba(LASER, 0.3 * a)); circ(d, px, y, 9, fill=rgba(WHITE, a))
    n = int(min(1000, 1000 * ss((t - 0.5) / 4.2)))
    texts.append((label_sprite(f"bounces: {n:,}" if n < 1000 else "bounces: about 1,000", POP, 42, GOLD), 550, 800, a))
    texts.append((label_sprite("mirror on its arm", POP, 30, WHITE), 300, 1425, a))
    texts.append((label_sprite("fixed mirror", POP, 30, WHITE), 800, 1210, a))
    texts.append((label_sprite("laser light", POP, 30, LASER), 560, 1075, a))
    texts.append((label_sprite("side view · illustration", size=26, fill=GREY), 620, 1470, a))


def scene_pin(img, d, T, texts):
    """20 - 26: the trembling is pinned down: from thousands of quanta to the last few."""
    a = win(T, T_PIN, T_REC + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    g = ss((T - T_PIN - 0.6) / 3.2)
    amp = lerp(62, 3, g)
    lolli(d, 480, 1040, 110, amp * trem(T), a, amp)
    for w, al in ((26, 0.10), (8, 0.5)):                       # laser spot on the mirror
        circ(d, 480, 1040 + amp * trem(T), w, fill=rgba(LASER, al * a))
    ladder(d, texts, lerp(0.86, 2.6 / (NR - 1), g), a, 0.05 * (1 - g) * trem(T, 0.7))
    a2 = a * ss((T - T_PIN - 3.9) / 0.5)
    texts.append((label_sprite("the last few quanta", POP, 34, CYAN), 570, LYB - 130, a2))
    texts.append((label_sprite("nearly quantum, not fully", POP, 32, GOLD), 380, 1330, a2))
    texts.append((label_sprite("motion hugely exaggerated", size=26, fill=GREY), 380, 1385, a))


def scene_rec(img, d, T, texts):
    """26 - 32: the record: about 1,000 times larger than the nanoscale beads squeezed before."""
    a = win(T, T_REC, T_GRAV + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_REC
    lolli(d, 640, 1010, 170, 3 * trem(T), a)
    a2 = a * ss((t - 0.8) / 0.5)
    bx, by = 200, 1330
    circ(d, bx, by, 34, outline=rgba(GREY, 0.8 * a2), width=2)
    circ(d, bx, by, 2.2, fill=rgba(WHITE, a2))
    texts.append((label_sprite("before: nanoscale beads", POP, 30, WHITE), 300, 1400, a2))
    texts.append((label_sprite("(dot enlarged to be visible)", size=24, fill=GREY), 300, 1442, a2))
    a3 = a * ss((t - 1.8) / 0.5)
    texts.append((label_sprite("about 1,000× larger", POP, 50, GOLD), 540, 740, a3))
    texts.append((label_sprite("MIT, LSU, Arizona · Nature Physics, 2026", size=26, fill=GREY), 540, 1490, a))


def scene_grav(img, d, T, texts):
    """32 - 37: the next goal: use objects like this to test whether gravity is quantum (not yet tested)."""
    a = win(T, T_GRAV, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_GRAV
    for cx in (300, 780):
        for g, al in ((1.25, 0.07), (1.1, 0.14)):
            circ(d, cx, 1040, 95 * g, fill=rgba(CYAN, al * a))
        circ(d, cx, 1040 + 3 * trem(T + cx), 95, fill=rgba(MIRROR, a), outline=rgba(WHITE, 0.9 * a), width=3)
        circ(d, cx - 31, 1006, 19, fill=rgba(MIRROR_HI, 0.75 * a))
    for k in (-2, -1, 0, 1, 2):                                # wavy lines between the two: gravity
        pts = [(x, 1040 + k * 34 * math.sin(math.pi * (x - 395) / 290) + 7 * math.sin(0.06 * x - 4 * t + k)) for x in range(395, 686, 10)]
        line(d, pts, rgba(GOLD, 0.55 * a), 3)
    texts.append((label_sprite("?", POP, 120, GOLD), 548, 840, a * ss((t - 0.8) / 0.5)))
    texts.append((label_sprite("gravity between quantum objects", POP, 32, WHITE), 540, 1250, a))
    texts.append((label_sprite("a future goal · not yet tested", size=26, fill=GREY), 540, 1300, a))


def scene_q(img, d, T, texts):
    """37 - end: the lollipop, calm, under the question."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    lolli(d, 640, 1130, 140, 3 * trem(T), a)
    for k in range(3):                                         # slow rings breathing outwards
        u = ((T - T_Q) * 0.35 + k / 3) % 1.0
        circ(d, 640, 1130, 150 + 150 * u, outline=rgba(CYAN, 0.35 * (1 - u) * a), width=3)


SCENES = (scene_hook, scene_hair, scene_heat, scene_laser, scene_pin, scene_rec, scene_grav, scene_q)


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

