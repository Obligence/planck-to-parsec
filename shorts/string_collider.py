#!/usr/bin/env python3
"""To see a string we would need a collider about 2,500 light-years around: string theory's strings are thought to be
about a Planck length long, which takes about a million billion times the collision energy of the Large Hadron
Collider (27 km around); with the same magnets the ring grows in step with the energy, to about 2,500 light-years,
and one lap at light speed would take 2,500 years. A simple scaling of the LHC, labelled as such on screen.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 string_collider.py preview 0 6.4 12      -> frame_<t>.png files
  python3 string_collider.py render 0 42 out.mp4   -> renders that time range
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
    (0.0, 4.0, None, "A collider | *2,500 light-years* around"),
    (4.0, 10.0, "STRING THEORY", "Every particle is | a tiny *string.*"),
    (10.0, 16.0, "THE LARGE HADRON COLLIDER", "Our biggest machine: | *27 km* around"),
    (16.0, 22.0, "TO SEE A STRING", "*A million billion* times | more energy"),
    (22.0, 29.0, "SAME MAGNETS", "The ring must grow | *just as much.*"),
    (29.0, 36.0, "ONE LAP AT LIGHT SPEED", "*2,500 years*"),
    (36.0, 42.0, None, "Strings stay *hidden.* | For now."),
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

# ---------- facts used on screen (sources: CERN, "Facts and figures about the LHC" and LHC Run 3 pages: the ring is
# 26.7 km (26,659 m) in circumference, collisions at 13.6 TeV, protons make 11,245 laps per second. NIST CODATA:
# Planck energy 1.22e19 GeV, Planck length 1.6e-35 m; proton charge radius 0.84e-15 m, so a Planck-length string is
# about 1e20 (a hundred billion billion) times smaller than a proton. Planck energy / LHC collision energy =
# 1.22e19 GeV / 1.36e4 GeV = about 9e14 ("about a million billion"). In a ring with the same magnets the radius grows
# in proportion to the beam energy (p = 0.3 B rho), so 26.7 km x 9e14 = 2.4e16 km = about 2,500 light-years
# (1 light-year = 9.461e12 km): our own simple scaling, labelled as such on screen. F. Zimmermann (CERN), "Future
# Colliders for Particle Physics - Big and Small", arXiv:1801.03170: with the strongest fields the vacuum allows the
# Planck scale "can be reached by a circular or linear collider with a size of about 10^10 m". Sizes in the zoom:
# Earth 12,742 km across, Moon's orbit 384,400 km radius, Neptune's orbit 4.5 billion km radius, nearest star 4.2
# light-years (NASA). All drawings are our own schematics.) ----------
CX = 470                           # picture centre (the right-hand edge stays clear for the Shorts buttons)
T1, T2, T3, T4, T5, T6, T7 = 0.0, 4.0, 10.0, 16.0, 22.0, 29.0, 36.0
ORANGE = (255, 150, 60)
WARM = (255, 214, 150)
MAG = (255, 70, 130)
BLUE = (90, 150, 230)
_r = np.random.default_rng(31)
RX, RY, RR = CX, 1085, 300          # the ring


def lerp3(c0, c1, t):
    t = clamp(t)
    return (int(lerp(c0[0], c1[0], t)), int(lerp(c0[1], c1[1], t)), int(lerp(c0[2], c1[2], t)))


def ring(d, a, r=RR, col=CYAN, w=6):
    if a <= 0.004:
        return
    for k in range(5):
        circ(d, RX, RY, r, outline=rgba(col, 0.10 * a), width=w + 30 - 6 * k)
    circ(d, RX, RY, r, outline=rgba(col, a), width=w)


def beam(d, a, q, r=RR, col=WHITE, n=16, step=0.035, size=7):
    for k in range(n):
        qq = q - step * k * (1 if step > 0 else 1)
        circ(d, RX + r * math.cos(qq), RY + r * math.sin(qq), size * (1 - 0.6 * k / n), fill=rgba(col, a * (1 - k / n)))


NS = 46
ST_Q = _r.uniform(0, 6.283, NS); ST_R = RR * 0.93 * np.sqrt(_r.uniform(0.02, 1, NS)); ST_S = _r.uniform(1.5, 4.2, NS)
ST_C = _r.integers(0, 3, NS)


def big_ring(d, a, t, q, texts=None):
    """The scaled-up collider: a ring about 800 light-years across, with the Sun and its neighbour stars inside."""
    if a <= 0.004:
        return
    for i in range(NS):
        tw = 0.75 + 0.25 * math.sin(2.1 * t + i)
        c = (WHITE, (200, 220, 255), WARM)[int(ST_C[i])]
        circ(d, RX + ST_R[i] * math.cos(ST_Q[i]), RY + ST_R[i] * math.sin(ST_Q[i]), ST_S[i], fill=rgba(c, a * tw))
    for k in range(4):
        circ(d, RX, RY, 9 + 5 * k, fill=rgba(GOLD, 0.12 * a))
    circ(d, RX, RY, 7, fill=rgba(GOLD, a))
    ring(d, a)
    beam(d, a, q)
    if texts is not None:
        texts.append((label_sprite("our Sun", POP, 26, GOLD), RX, RY + 34, a))


def scene_hook(img, d, T, texts):
    """0-4 and the last seconds: the finished ring with a beam racing round it (the Short loops here)."""
    late = T > 20
    a = win(T, -1.0, T2 + 0.3, 0.2, 0.4) if not late else 0.0
    if a <= 0.004:
        return
    big_ring(d, a, T, -1.2 + 1.7 * T, texts if CAPTIONS else None)
    if CAPTIONS:
        texts.append((label_sprite("the LHC, scaled up to reach the energy of strings", size=28, fill=WHITE), CX, 1440, a))
        texts.append((label_sprite("simple scaling · illustration, beam not to scale", size=26, fill=GREY), CX, 1484, a))


def string_loop(d, x, y, r, a, t, col=GOLD, w=5):
    pts = []
    for k in range(73):
        q = k * 6.283 / 72
        rr = r * (1 + 0.16 * math.sin(4 * q + 5 * t) * math.cos(3.1 * t) + 0.08 * math.sin(7 * q - 4 * t))
        pts.append((x + rr * math.cos(q), y + rr * math.sin(q)))
    line(d, pts, rgba(col, 0.25 * a), w + 8)
    line(d, pts, rgba(col, a), w)


def scene_string(img, d, T, texts):
    """4-10: a proton, and far below it in size, a vibrating string."""
    a = win(T, T2, T3 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T2
    px, py, sx, sy = 215, 1010, 660, 1110
    circ(d, px, py, 105, fill=rgba((30, 44, 96), 0.9 * a), outline=rgba(CYAN, a), width=4)
    for k, c in enumerate((MAG, (120, 230, 140), BLUE)):
        q = 1.3 * t + k * 2.094
        circ(d, px + 48 * math.cos(q), py + 48 * math.sin(q), 17, fill=rgba(c, a))
    za = a * ss((t - 1.0) / 0.6)
    line(d, [(px + 70, py - 78), (sx - 120, sy - 150)], rgba(GREY, 0.6 * za), 2)
    line(d, [(px + 70, py + 78), (sx - 120, sy + 150)], rgba(GREY, 0.6 * za), 2)
    circ(d, sx, sy, 190, fill=rgba((16, 24, 54), 0.9 * za), outline=rgba(GOLD, za), width=4)
    string_loop(d, sx, sy, 92, za, t)
    if CAPTIONS:
        texts.append((label_sprite("a proton", POP, 30, CYAN), px, py - 142, a))
        texts.append((label_sprite("a string", POP, 32, GOLD), sx, sy - 226, za))
        texts.append((label_sprite("about 100 billion billion times smaller than a proton", size=28, fill=WHITE), CX, 1440, za))
        texts.append((label_sprite("if strings are about one Planck length long · illustration", size=26, fill=GREY), CX, 1484, a))


def scene_lhc(img, d, T, texts):
    """10-16: the Large Hadron Collider: a 27 km ring, two beams, collisions."""
    a = win(T, T3, T4 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T3
    r = 250
    ring(d, a, r)
    beam(d, a, 2.6 * t, r, WHITE)
    beam(d, a, -2.6 * t + 0.4, r, GOLD, step=-0.035)
    for k in range(4):                                   # the four collision points flicker
        q = k * 1.5708 + 0.2
        f = 0.5 + 0.5 * math.sin(11 * t + 2 * k)
        x, y = RX + r * math.cos(q), RY + r * math.sin(q)
        for j in range(3):
            circ(d, x, y, 10 + 9 * j * f, fill=rgba(WHITE, 0.25 * a * f))
        for j in range(6):
            qq = j * 1.047 + 3 * t
            line(d, [(x, y), (x + 34 * f * math.cos(qq), y + 34 * f * math.sin(qq))], rgba(GOLD, 0.8 * a * f), 2.5)
    if CAPTIONS:
        texts.append((label_sprite("27 km", POP, 60, WHITE), RX, RY - 30, a))
        texts.append((label_sprite("around", POP, 34, GREY), RX, RY + 28, a))
        texts.append((label_sprite("collisions at 13.6 TeV · 11,245 laps per second", size=28, fill=WHITE), CX, 1440, a))
        texts.append((label_sprite("illustration, not to scale", size=26, fill=GREY), CX, 1484, a))


def scene_energy(img, d, T, texts):
    """16-22: a million billion times more energy: the multiplier grows digit by digit as the string comes into view."""
    a = win(T, T4, T5 + 0.2, 0.4, 0.4)
    if a <= 0.004:
        return
    t = T - T4
    n = int(clamp((t - 0.5) / 3.4) * 15 + 1e-6)
    g = n / 15
    for k in range(10):
        circ(d, RX, 1210, 60 + 26 * k * (0.4 + g), fill=rgba(lerp3(CYAN, GOLD, g), 0.035 * a * (0.5 + g)))
    string_loop(d, RX, 1210, 30 + 80 * g, a * (0.15 + 0.85 * g), t, w=3 + 3 * g)
    for k in range(18):
        q = k * 0.349 + 0.7 * t
        r0 = 330 - 40 * ((1.4 * t + k * 0.21) % 1.0)
        line(d, [(RX + r0 * math.cos(q), 1210 + r0 * math.sin(q) * 0.75), (RX + (r0 - 36) * math.cos(q), 1210 + (r0 - 36) * math.sin(q) * 0.75)], rgba(CYAN, 0.45 * a * (0.3 + 0.7 * g)), 3)
    if CAPTIONS:
        num = "1" + "".join(("," if (15 - i) % 3 == 0 else "") + "0" for i in range(n))
        texts.append((label_sprite("LHC energy  ×", POP, 34, CYAN), RX, 760, a))
        texts.append((label_sprite(num, POP, 58 if n < 10 else 46, WHITE), RX, 850, a))
        texts.append((label_sprite("Planck energy ÷ LHC collision energy: about 900,000 billion", size=27, fill=WHITE), CX, 1440, a * ss((t - 3.9) / 0.5)))
        texts.append((label_sprite("illustration", size=26, fill=GREY), CX, 1484, a))


LY = 9.461e12
D0, D1 = 8.49, 2.39e16 / math.pi                        # ring diameter in km: the LHC, and the scaled-up ring
OBJ = (("Earth", 12742.0, "ball"), ("the Moon's orbit", 768800.0, "orbit"), ("Earth's orbit", 2.99e8, "orbit"),
       ("Neptune's orbit", 9.0e9, "orbit"), ("one light-year", 2 * LY, "orbit"), ("nearest star: 4.2 light-years", 2 * 4.2 * LY, "star"))


def fmt_len(c):
    def sig(v):
        e = 10 ** (math.floor(math.log10(v)) - 1); v = round(v / e) * e
        return f"{v:,.0f}" if v >= 10 else f"{v:.1f}"
    if c < 1e6:
        return sig(c) + " km"
    if c < 1e9:
        return sig(c / 1e6) + " million km"
    if c < 0.1 * LY:
        return sig(c / 1e9) + " billion km"
    return sig(c / LY) + " light-years"


def scene_grow(img, d, T, texts):
    """22-29: with the same magnets the ring grows in step with the energy: past Earth, the planets, the nearest stars."""
    a = win(T, T5, T6 + 0.1, 0.4, 0.3)
    if a <= 0.004:
        return
    t = T - T5
    u = ss(clamp((t - 0.5) / 6.0)) * 0.5 + clamp((t - 0.5) / 6.0) * 0.5
    lg = round(lerp(math.log10(D0), math.log10(D1), u) / 0.04) * 0.04 if 0 < u < 1 else lerp(math.log10(D0), math.log10(D1), u)
    D = 10 ** lerp(math.log10(D0), math.log10(D1), u)
    for name, size, kind in OBJ:
        r = RR * size / D
        if r < 2.5 or r > 900:
            continue
        oa = a * clamp((r - 2.5) / 6) * clamp((900 - r) / 500)
        if kind == "ball":
            circ(d, RX, RY, r, fill=rgba((40, 100, 190), 0.85 * oa), outline=rgba((140, 200, 255), oa), width=3)
        else:
            n = 90
            for k in range(n):
                q0 = k * 6.283 / n
                x0, y0 = RX + r * math.cos(q0), RY + r * math.sin(q0); x1, y1 = RX + r * math.cos(q0 + 0.04), RY + r * math.sin(q0 + 0.04)
                if 655 < y0 < 1500 and 10 < x0 < 940:
                    line(d, [(x0, y0), (x1, y1)], rgba(WARM if kind == "star" else GREY, 0.8 * oa), 3)
            if kind == "star" and 660 < RY - r:
                circ(d, RX, RY - r, 7, fill=rgba(WARM, oa))
        ly_ = RY - r - 34
        if CAPTIONS and 24 < r < 420 and ly_ > 670:
            texts.append((label_sprite(name, POP, 28, WARM if kind == "star" else WHITE), RX, ly_, oa * clamp((r - 24) / 20)))
    fa = a * ss((u - 0.86) / 0.14)
    if fa > 0.004:
        for i in range(NS):
            c = (WHITE, (200, 220, 255), WARM)[int(ST_C[i])]
            circ(d, RX + ST_R[i] * math.cos(ST_Q[i]), RY + ST_R[i] * math.sin(ST_Q[i]), ST_S[i], fill=rgba(c, fa))
        circ(d, RX, RY, 7, fill=rgba(GOLD, fa))
    ring(d, a)
    beam(d, a, 2.6 * t)
    if CAPTIONS:
        texts.append((label_sprite("ring length", size=28, fill=GREY), CX, 1404, a))
        texts.append((label_sprite(fmt_len(26.7 * 10 ** lg / D0), POP, 46, GOLD), CX, 1456, a))


def scene_final(img, d, T, texts):
    """29-42: the finished ring. One lap at light speed takes 2,500 years; then the closing note and the loop."""
    a = ss((T - T6 + 0.1) / 0.3)
    if a <= 0.004 or T < 20:
        return
    t = T - T6
    q = -1.2 + 1.7 * (T - DUR) if T > DUR - 2 else -1.2 - 3.4 - 0.2 * (DUR - 2 - T)   # slow, then up to the opening speed
    big_ring(d, a, t, q, texts if CAPTIONS else None)
    if CAPTIONS:
        a6 = win(T, T6, T7 + 0.1, 0.4, 0.3)
        texts.append((label_sprite("2,500 light-years around", POP, 40, GOLD), CX, 1436, a6))
        texts.append((label_sprite("LHC protons today: 11,245 laps every second", size=27, fill=GREY), CX, 1486, a6))
        a7 = win(T, T7 + 0.3, DUR - 2.5, 0.4, 0.3)
        texts.append((label_sprite("even with the strongest fields the vacuum allows,", size=27, fill=GREY), CX, 1436, a7))
        texts.append((label_sprite("a CERN study estimates about 10 million km", size=27, fill=GREY), CX, 1476, a7))
        texts.append((label_sprite("How else could we test it?", POP, 46, GOLD), CX, 1462, ss((T - (DUR - 2.3)) / 0.4)))


SCENES = (scene_hook, scene_string, scene_lhc, scene_energy, scene_grow, scene_final)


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
