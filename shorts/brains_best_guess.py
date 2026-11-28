#!/usr/bin/env python3
"""You have never seen the universe, only your brain's best guess: our eyes detect a small part of the spectrum of
light (380 to 700 nm), magenta has no wavelength of its own, other animals sense other parts of the same world, and
everything we can observe directly is about 5% of the universe. So we built senses we were not born with.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 brains_best_guess.py preview 0 6.4 12      -> frame_<t>.png files
  python3 brains_best_guess.py render 0 42 out.mp4   -> renders that time range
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
    (0.0, 4.0, None, "You have never seen | *the universe.*"),
    (4.0, 10.0, "LIGHT", "Your eyes catch | *a sliver.*"),
    (10.0, 16.0, "COLOUR", "*Magenta* has | no wavelength."),
    (16.0, 23.5, None, "Same world, | *different pictures.*"),
    (23.5, 29.0, "THE UNIVERSE", "All we can see: | *5%.*"),
    (29.0, 36.0, None, "So we built | *new senses.*"),
    (36.0, 42.0, None, "Physics *checks* | the guess."),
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

# ---------- facts used on screen (sources: NASA Science, "Visible Light": "we can only see a small portion of this
# radiation", and "typically, the human eye can detect wavelengths from 380 to 700 nanometers". NASA Science,
# "Building Blocks": "normal or visible matter (5%), dark matter (27%), and dark energy (68%)"; "normal matter makes
# up everything we can directly observe". S. Burnett, "Perceptual Worlds and Sensory Ecology", Nature Education
# Knowledge (2011): bees see ultraviolet, pit vipers have pits with infrared-sensitive receptors, bats echolocate
# with ultrasound, and every organism inhabits its own perceptual world (umwelt). Magenta is an extra-spectral
# colour: "there is no single wavelength in the visible spectrum corresponding to magenta"; it is seen when the
# long- and short-wavelength cones are stimulated together (Omni Calculator, "Is magenta a real colour?").
# The spectrum bar is schematic, on a logarithmic scale from radio waves to gamma rays, and is labelled so.
# "Built to survive, not to see everything" is framed as a caption on the animal scene, not as a measured result.) ----------
import colorsys
CX = 470                           # picture centre (the right-hand edge stays clear for the Shorts buttons)
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 10.0, 16.0, 23.5, 29.0, 36.0
MAG = (255, 60, 200)
PURPLE = (150, 110, 255)
ORANGE = (255, 150, 60)
DARK = (12, 18, 44)
_r = np.random.default_rng(41)


def lerp3(c0, c1, t):
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


def rainbow(u):
    """Schematic spectral colour, u = 0 (red) to 1 (violet)."""
    r, g, b = colorsys.hsv_to_rgb(0.76 * u, 0.95, 1.0)
    return (int(255 * r), int(255 * g), int(255 * b))


HX, HY, HR = CX, 1090, 150
NP = 170
P_Q = _r.uniform(0, 6.283, NP); P_SP = _r.uniform(0.6, 1.3, NP); P_OFF = _r.uniform(0, 500, NP); P_SEEN = _r.random(NP) < 0.12


def scene_head(img, d, T, texts):
    """0-4 and 36-42: signals stream in from outside; only a few get in, and the head holds a small model of the world."""
    a = win(T, -1.0, T2 + 0.3, 0.2, 0.4) + win(T, T7, DUR + 2, 0.5, 0.3)
    if a <= 0.004:
        return
    late = T > 20
    t = T - DUR if late else T
    for i in range(NP):
        r = 640 - ((t * P_SP[i] * 70 + P_OFF[i]) % 500)
        x = HX + r * math.cos(P_Q[i]); y = HY + r * 0.92 * math.sin(P_Q[i])
        if not 660 < y < 1500 or x > 960:
            continue
        if P_SEEN[i]:
            circ(d, x, y, 4.2, fill=rgba(GOLD, 0.95 * a * clamp((r - 140) / 30)))
        else:
            circ(d, x, y, 3.2, fill=rgba(GREY, 0.75 * a * clamp((r - 215) / 90)))
    ell(d, HX, HY + 282, 235, 135, fill=rgba(DARK, 0.95 * a), outline=rgba(CYAN, a), width=4)
    circ(d, HX, HY, HR, fill=rgba(DARK, 0.96 * a), outline=rgba(CYAN, a), width=4)
    for arm in (0, 1):
        for k in range(34):
            rr = 8 + 2.9 * k; q = 0.2 * k + arm * math.pi + 0.9 * t
            circ(d, HX + rr * math.cos(q), HY + rr * 0.8 * math.sin(q), 3.6 - 0.05 * k, fill=rgba(lerp3(WHITE, GOLD, k / 34), a * (1 - 0.6 * k / 34)))
    circ(d, HX, HY, 9, fill=rgba(WHITE, a))
    if CAPTIONS:
        la = a
        line(d, [(HX + 110, HY - 105), (HX + 190, HY - 190)], rgba(GOLD, 0.8 * la), 3)
        texts.append((label_sprite("your brain's model", POP, 32, GOLD), HX + 250, HY - 222, la))
        texts.append((label_sprite("out there", POP, 32, GREY), 150, 730, la))
        if late:
            qa = a * ss((T - (DUR - 2.4)) / 0.4)
            texts.append((label_sprite("What sense would you add?", POP, 44, GOLD), CX, 1468, qa))


SPX0, SPX1, SPY = 60, 900, 1010
BANDS = [("radio", 0.20), ("microwave", 0.42), ("infrared", 0.555), ("ultraviolet", 0.70), ("X-rays", 0.81), ("gamma", 0.93)]
VIS0, VIS1 = 0.620, 0.638          # 380 to 700 nm on a log scale running from 1 km to 0.001 nm


def scene_spectrum(img, d, T, texts):
    """4-10: the whole spectrum of light, and the hair-thin part our eyes can detect."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    h = 46
    rect(d, SPX0, SPY - h, SPX1, SPY + h, fill=rgba((36, 46, 86), 0.9 * a), outline=rgba(GREY, 0.7 * a), width=2)
    pts = []                                               # a wave whose wavelength shrinks from left to right
    ph = 0.0
    for k in range(421):
        u = k / 420
        ph += 0.035 * math.exp(4.6 * u)
        pts.append((lerp(SPX0, SPX1, u), SPY - 150 - 34 * math.sin(ph - 3 * t) * (0.55 + 0.45 * (1 - u))))
    line(d, pts, rgba(GREY, 0.75 * a), 3)
    va = a * ss((t - 1.0) / 0.5)
    x0, x1 = lerp(SPX0, SPX1, VIS0), lerp(SPX0, SPX1, VIS1)
    for k in range(8):
        xa = lerp(x0, x1, k / 8); xb = lerp(x0, x1, (k + 1) / 8)
        rect(d, xa, SPY - h - 12, xb + 0.5, SPY + h + 12, fill=rgba(rainbow(k / 7), va))
    zy0, zy1 = 1190, 1290                                  # the sliver, magnified
    zx0, zx1 = CX - 250, CX + 250
    line(d, [(x0, SPY + h + 14), (zx0, zy0)], rgba(WHITE, 0.6 * va), 2)
    line(d, [(x1, SPY + h + 14), (zx1, zy0)], rgba(WHITE, 0.6 * va), 2)
    za = a * ss((t - 1.8) / 0.6)
    for k in range(50):
        xa = lerp(zx0, zx1, k / 50); xb = lerp(zx0, zx1, (k + 1) / 50)
        rect(d, xa, zy0, xb + 0.5, zy1, fill=rgba(rainbow(k / 49), za))
    if CAPTIONS:
        for k, (name, u) in enumerate(BANDS):
            texts.append((label_sprite(name, size=26, fill=WHITE), lerp(SPX0, SPX1, u), SPY + (-78 if k % 2 else 82), a * ss((t - 0.3 - 0.12 * k) / 0.4)))
        texts.append((label_sprite("all you can see", POP, 38, GOLD), CX, zy1 + 52, za))
        texts.append((label_sprite("380 to 700 nanometres", size=28, fill=WHITE), CX, zy1 + 100, za))
        texts.append((label_sprite("illustration: logarithmic scale, radio waves to gamma rays", size=26, fill=GREY), CX, 1484, a))


def scene_magenta(img, d, T, texts):
    """10-16: magenta is not on the rainbow; the brain makes it from red and blue signals together."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    x0, x1, y = 90, 860, 850
    for k in range(77):
        xa = lerp(x0, x1, k / 77); xb = lerp(x0, x1, (k + 1) / 77)
        rect(d, xa, y - 38, xb + 0.5, y + 38, fill=rgba(rainbow(k / 76), a))
    s = ss((t - 0.4) / 2.2)                                # a marker searches the rainbow for magenta
    mx = lerp(x0 + 10, x1 - 10, 0.5 - 0.5 * math.cos(2 * math.pi * s))
    ma = a * (1 - ss((t - 2.6) / 0.4))
    poly(d, [(mx - 16, y - 70), (mx + 16, y - 70), (mx, y - 44)], rgba(WHITE, ma))
    dx, dy, dr = CX, 1200, 105
    ja = a * ss((t - 2.8) / 0.6)
    for sx_, col in ((x0 + 30, rainbow(0.0)), (x1 - 60, rainbow(0.88))):
        pts = [((1 - u) ** 2 * sx_ + 2 * u * (1 - u) * sx_ + u * u * dx, (1 - u) ** 2 * (y + 40) + 2 * u * (1 - u) * dy + u * u * dy) for u in np.linspace(0, 1, 30)]
        line(d, pts, rgba(col, 0.9 * ja), 5)
        for j in range(3):
            u = (0.5 * t + j / 3) % 1.0
            px = (1 - u) ** 2 * sx_ + 2 * u * (1 - u) * sx_ + u * u * dx; py = (1 - u) ** 2 * (y + 40) + 2 * u * (1 - u) * dy + u * u * dy
            circ(d, px, py, 8, fill=rgba(col, ja))
    for g in range(5):
        circ(d, dx, dy, dr + 6 + 8 * g, fill=rgba(MAG, 0.06 * a))
    circ(d, dx, dy, dr * (1 + 0.02 * math.sin(3 * t)), fill=rgba(MAG, a))
    if CAPTIONS:
        texts.append((label_sprite("every colour of the rainbow", size=28, fill=WHITE), CX, y - 100, a * (1 - ss((t - 0.5) / 0.3)) + a * ss((t - 2.8) / 0.4)))
        texts.append((label_sprite("not here", POP, 32, WHITE), clamp(mx, 150, 800), y - 104, ma * ss((t - 0.6) / 0.3)))
        texts.append((label_sprite("magenta", POP, 38, (40, 8, 40), stroke=0), dx, dy, a))
        texts.append((label_sprite("red signal", POP, 28, rainbow(0.0)), x0 + 95, 1090, ja))
        texts.append((label_sprite("blue signal", POP, 28, (120, 150, 255)), x1 - 100, 1090, ja))
        texts.append((label_sprite("made by your brain", POP, 34, GOLD), CX, dy + dr + 56, ja))
        texts.append((label_sprite("no single wavelength of light is magenta", size=26, fill=GREY), CX, 1484, a))


AN_X = (165, 470, 775)
AN_Y, AN_R = 1040, 132


def scene_animals(img, d, T, texts):
    """16-23.5: a bee, a pit viper and a bat each sense a different part of the same world."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    al = [a * ss((t - 0.2 - 1.3 * k) / 0.5) for k in range(3)]
    for k in range(3):
        circ(d, AN_X[k], AN_Y, AN_R, fill=rgba((6, 8, 22), 0.95 * al[k]), outline=rgba(WHITE, 0.8 * al[k]), width=3)
    # bee: a flower with an ultraviolet bullseye
    x, y = AN_X[0], AN_Y
    for j in range(8):
        q = j * math.pi / 4 + 0.15 * t
        ell(d, x + 62 * math.cos(q), y + 62 * math.sin(q), 34, 34, fill=rgba(PURPLE, 0.75 * al[0]))
    circ(d, x, y, 52, fill=rgba((90, 40, 200), al[0]))
    circ(d, x, y, 26 + 3 * math.sin(4 * t), fill=rgba(WHITE, al[0]))
    # viper: a warm body glowing in infrared
    x, y = AN_X[1], AN_Y
    bx = x + 14 * math.sin(1.2 * t)
    for g in range(7):
        ell(d, bx, y + 10, 78 - 9 * g, 50 - 6 * g, fill=rgba(lerp3((160, 30, 60), (255, 240, 150), g / 6), 0.5 * al[1]))
    ell(d, bx + 62, y - 8, 30, 24, fill=rgba((255, 190, 90), 0.8 * al[1]))
    circ(d, bx + 72, y - 34, 11, fill=rgba((255, 170, 80), 0.8 * al[1])); circ(d, bx + 50, y - 34, 11, fill=rgba((255, 170, 80), 0.8 * al[1]))
    # bat: echoes coming back from a moth
    x, y = AN_X[2], AN_Y
    for j in range(4):
        rr = ((0.9 * t + j / 4) % 1.0) * 150
        if rr < AN_R - 6:
            pts = [(x - 96 + rr * math.cos(q), y + 70 + rr * math.sin(q)) for q in np.linspace(-1.35, -0.2, 16)]
            pts = [p for p in pts if math.hypot(p[0] - x, p[1] - y) < AN_R - 4]
            if len(pts) > 1:
                line(d, pts, rgba(CYAN, 0.8 * al[2] * (1 - rr / 150)), 3)
    for j in range(22):
        q = j * 2 * math.pi / 22; rx_, ry_ = (34, 20) if j % 2 else (30, 17)
        circ(d, x + 34 + rx_ * math.cos(q) * (1.0 + 0.5 * abs(math.cos(q))), y - 26 + ry_ * math.sin(q), 3.2, fill=rgba(CYAN, al[2] * (0.6 + 0.4 * math.sin(5 * t + j))))
    if CAPTIONS:
        names = (("bee", "ultraviolet", PURPLE), ("pit viper", "infrared heat", ORANGE), ("bat", "echoes", CYAN))
        for k, (n1, n2, col) in enumerate(names):
            texts.append((label_sprite(n1, POP, 34, WHITE), AN_X[k], AN_Y + AN_R + 44, al[k]))
            texts.append((label_sprite(n2, POP, 28, col), AN_X[k], AN_Y + AN_R + 88, al[k]))
        ba = a * ss((t - 4.3) / 0.6)
        texts.append((label_sprite("built to survive,", POP, 36, GOLD), CX, 1368, ba))
        texts.append((label_sprite("not to see it all", POP, 36, GOLD), CX, 1416, ba))
        texts.append((label_sprite("illustration of what each animal senses", size=26, fill=GREY), CX, 1484, a))


def wedge(d, x, y, r, q0, q1, col):
    if q1 - q0 < 1e-3:
        return
    pts = [(x, y)] + [(x + r * math.cos(q), y + r * math.sin(q)) for q in np.linspace(q0, q1, max(3, int((q1 - q0) * 30)))]
    poly(d, pts, col)


def scene_pie(img, d, T, texts):
    """23.5-29: everything we can see or touch is 5% of the universe."""
    a = win(T, T5, T6 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T5
    x, y, r = CX, 1070, 270
    sw = ss(t / 1.8) * 2 * math.pi
    q0 = -math.pi / 2
    parts = ((0.05, GOLD, 1.0), (0.27, (70, 96, 170), 0.9), (0.68, (74, 40, 130), 0.9))
    acc = 0.0
    for frac, col, al in parts:
        b0 = acc * 2 * math.pi; b1 = (acc + frac) * 2 * math.pi
        wedge(d, x, y, r, q0 + b0, q0 + min(b1, sw), rgba(col, al * a)) if sw > b0 else None
        acc += frac
    circ(d, x, y, r, outline=rgba(WHITE, 0.8 * a), width=3)
    pop = 1 + 0.1 * math.sin(3 * t)
    qm = q0 + 0.025 * 2 * math.pi
    line(d, [(x + (r + 8) * math.cos(qm), y + (r + 8) * math.sin(qm)), (x + 150, y - r - 62)], rgba(GOLD, a * ss((t - 1.8) / 0.4)), 3)
    if CAPTIONS:
        la = a * ss((t - 1.8) / 0.5)
        texts.append((label_sprite("5%", POP, int(64 * pop), GOLD), x + 215, y - r - 84, la))
        texts.append((label_sprite("everything we can see", POP, 28, GOLD), x + 150, y - r - 22, la)) if False else None
        texts.append((label_sprite("ordinary matter", POP, 30, GOLD), x + 250, y - r - 28, la))
        texts.append((label_sprite("dark matter", POP, 34, WHITE), x + 128, y + 30, la))
        texts.append((label_sprite("27%", POP, 40, WHITE), x + 128, y + 78, la))
        texts.append((label_sprite("dark energy", POP, 34, WHITE), x - 120, y - 30, la))
        texts.append((label_sprite("68%", POP, 40, WHITE), x - 120, y + 18, la))
        texts.append((label_sprite("what the universe is made of (NASA)", size=28, fill=WHITE), CX, 1436, a))
        texts.append((label_sprite("the dark 95% has never been seen directly", size=26, fill=GREY), CX, 1484, la))


def scene_senses(img, d, T, texts):
    """29-36: the senses we built: radio dishes, neutrino detectors, gravitational-wave detectors."""
    a = win(T, T6, T7 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T6
    xs = (165, 470, 775); y = 1120
    al = [a * ss((t - 0.3 - 1.4 * k) / 0.5) for k in range(3)]
    for k in range(3):                                      # signals arriving from the sky
        for j in range(3):
            u = (0.45 * t + j / 3) % 1.0
            yy = lerp(700, y - 110, u)
            col = (GREY, CYAN, GOLD)[k]
            pts = [(xs[k] - 70 + 140 * v, yy + 9 * math.sin(10 * v + 5 * t + k)) for v in np.linspace(0, 1, 20)]
            line(d, pts, rgba(col, 0.7 * al[k] * math.sin(math.pi * u)), 3)
    # radio dish
    x = xs[0]
    pts = [(x + 84 * v, y - 14 - 56 * v * v) for v in np.linspace(-1, 1, 30)]
    poly(d, pts + [(x + 84 * v, y + 8 - 78 * v * v) for v in np.linspace(1, -1, 30)], rgba(WHITE, al[0]))
    line(d, [(x, y - 14), (x, y - 100)], rgba(WHITE, al[0]), 3); circ(d, x, y - 102, 8, fill=rgba(GOLD, al[0]))
    poly(d, [(x - 12, y), (x + 12, y), (x + 36, y + 92), (x - 36, y + 92)], rgba(GREY, al[0]))
    # strings of light sensors deep in ice
    x = xs[1]
    rect(d, x - 92, y - 70, x + 92, y + 96, fill=rgba((40, 80, 130), 0.35 * al[1]), outline=rgba(CYAN, 0.6 * al[1]), width=2)
    for i in range(5):
        xx = x - 64 + 32 * i
        line(d, [(xx, y - 70), (xx, y + 84)], rgba(WHITE, 0.5 * al[1]), 2)
        for j in range(6):
            fl = 0.5 + 0.5 * math.sin(6 * t - 0.9 * (i + j))
            circ(d, xx, y - 52 + 26 * j, 5, fill=rgba(lerp3(GREY, CYAN, fl), al[1]))
    # an L-shaped laser detector
    x = xs[2]
    sq = 1 + 0.05 * math.sin(5 * t)
    line(d, [(x - 60, y + 70), (x - 60, y + 70 - 150 * sq)], rgba(WHITE, al[2]), 5)
    line(d, [(x - 60, y + 70), (x - 60 + 150 * (2 - sq), y + 70)], rgba(WHITE, al[2]), 5)
    circ(d, x - 60, y + 70, 12, fill=rgba(GOLD, al[2]))
    line(d, [(x - 60, y + 70), (x - 60, y + 70 - 150 * sq)], rgba(MAG, 0.8 * al[2]), 2)
    line(d, [(x - 60, y + 70), (x - 60 + 150 * (2 - sq), y + 70)], rgba(MAG, 0.8 * al[2]), 2)
    if CAPTIONS:
        names = (("radio waves", GREY), ("neutrinos", CYAN), ("ripples in space", GOLD))
        for k, (n1, col) in enumerate(names):
            texts.append((label_sprite(n1, POP, 30, col), xs[k], y + 150, al[k]))
        texts.append((label_sprite("senses we were never born with", POP, 34, WHITE), CX, 1390, a * ss((t - 4.0) / 0.5)))
        texts.append((label_sprite("illustration: radio dish, neutrino detector, gravitational-wave detector", size=23, fill=GREY), CX, 1484, a))


SCENES = (scene_head, scene_spectrum, scene_magenta, scene_animals, scene_pie, scene_senses)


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
