#!/usr/bin/env python3
"""An explosion almost 2 billion light-years away hit Earth's atmosphere (GRB 221009A, "the BOAT").
9 October 2022: gamma-ray burst GRB 221009A; its light travelled about 1.9 billion years (NASA), from a galaxy almost
2 billion light-years away (ESA). About 70 times brighter than any burst seen before; it effectively blinded most
gamma-ray instruments in space; a burst this bright is estimated to reach Earth about once in 10,000 years (Burns et al.,
analysis of about 7,000 GRBs; NASA, 28 March 2023). The gamma rays hit for about 800 s and disturbed Earth's ionosphere
for several hours (ESA Integral, 14 November 2023; Piersanti et al., Nature Communications 2023). Cause of long bursts:
a massive, rapidly rotating star's core runs out of fuel and collapses into a black hole, driving jets through the star at
nearly the speed of light (NASA SVS 20378; NASA). Short bursts: mergers of two neutron stars (ESA).
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 grb_boat.py preview 0 6 12      -> frame_<t>.png files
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
    (0.0, 5.0, "9 OCTOBER 2022", "From *2 billion light-years,* | it hit Earth's sky"),
    (5.0, 10.0, "A GAMMA-RAY BURST", "*70 times* brighter than | any burst seen before"),
    (10.0, 15.0, "GRB 221009A", "It *blinded* detectors and | stirred our sky for *hours*"),
    (15.0, 20.0, "WHAT CAUSES IT?", "A giant spinning star | *runs out of fuel*"),
    (20.0, 26.0, None, "Its core becomes | a *black hole* | and fires *two jets*"),
    (26.0, 31.0, None, "We see the burst only | if a jet *points at us*"),
    (31.0, 37.0, None, "*Once in 10,000 years,* | and we were watching"),
    (37.0, 42.0, "@question", "*Where were you* | *on 9 October 2022?*"),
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
GAMMA = (190, 140, 255)      # gamma rays drawn as violet light (illustration colour)
BLUESTAR = (170, 200, 255)
ORANGE = (255, 150, 70)
EARTHB = (60, 130, 230)

_rng = np.random.default_rng(7)
NST = 260
ST_X = _rng.uniform(20, 1060, NST)
ST_Y = _rng.uniform(660, 1480, NST)
ST_B = _rng.uniform(0.15, 0.8, NST)


def stars(d, a, T):
    for i in range(NST):
        tw = 0.8 + 0.2 * math.sin(2.3 * T + i)
        circ(d, ST_X[i], ST_Y[i], 1.1 + 0.9 * (ST_B[i] > 0.65), fill=rgba(WHITE, ST_B[i] * tw * a))


def paste2x(img, sp, cx, cy, alpha):
    if alpha <= 0.004:
        return
    m = sp.getchannel("A")
    if alpha < 0.996:
        m = m.point(lambda v: int(v * alpha))
    CUR.paste(sp, (int(cx * S - sp.width / 2), int(cy * S - sp.height / 2)), m)


def poly(d, pts, col, a):
    if a <= 0.004:
        return
    d.d.polygon([v * S for p in pts for v in p], aggdraw.Brush(tuple(col[:3]), int(255 * clamp(a))))


def glowdot(d, x, y, r, col, a):
    for k, al in ((4.0, .06), (2.4, .14), (1.5, .3), (1.0, 1.0)):
        circ(d, x, y, r * k, fill=rgba(col if k > 1 else WHITE, al * a))


def earth(d, x, y, r, a, atm=0.0, T=0.0):
    """Earth disc with an atmosphere shell that glows when the burst hits (atm 0..1)."""
    if a <= 0.004:
        return
    if atm > 0.01:
        for k, al in ((1.55, .05), (1.35, .1), (1.2, .2), (1.1, .35)):
            circ(d, x, y, r * k * (1 + 0.02 * math.sin(9 * T)), fill=rgba(GAMMA, al * atm * a))
    circ(d, x, y, r * 1.06, fill=rgba((120, 190, 255), 0.35 * a))
    circ(d, x, y, r, fill=rgba(EARTHB, a))
    # continents (simple blobs, rotating slowly)
    for i, (u, v, s_) in enumerate(((-0.35, -0.3, 0.32), (0.25, -0.1, 0.38), (-0.1, 0.4, 0.25), (0.5, 0.45, 0.2))):
        uu = ((u + 0.04 * T + 1) % 2) - 1
        if abs(uu) < 0.75:
            circ(d, x + uu * r, y + v * r, s_ * r * (1 - abs(uu) * 0.5), fill=rgba((70, 170, 110), 0.9 * a))


def jet(d, x, y, ang, length, a, width=26):
    """A narrow jet (cone) from (x, y) in direction ang (radians), with a bright core."""
    if a <= 0.004 or length <= 1:
        return
    ux, uy = math.cos(ang), math.sin(ang); nx, ny = -uy, ux
    for w, al, col in ((width * 1.8, .12, GAMMA), (width, .3, GAMMA), (width * 0.45, .8, (235, 225, 255))):
        poly(d, [(x + nx * 3, y + ny * 3), (x + ux * length + nx * w / 2, y + uy * length + ny * w / 2),
                 (x + ux * length - nx * w / 2, y + uy * length - ny * w / 2), (x - nx * 3, y - ny * 3)], col, al * a)


T_BRIGHT, T_BLIND, T_STAR, T_CORE, T_POINT, T_RARE, T_Q = 5.0, 10.0, 15.0, 20.0, 26.0, 31.0, 37.0
BURST = (190, 760)
EARTH1 = (770, 1240)


def scene_hook(img, d, T, texts):
    """0 - 5: a flash far away; gamma-ray wavefronts cross space and light up Earth's atmosphere."""
    a = win(T, -1.0, T_BRIGHT + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    stars(d, a, T)
    f = 0.75 + 0.25 * math.sin(7 * T)
    glowdot(d, *BURST, 22 * f, GAMMA, a)
    jet(d, *BURST, math.atan2(EARTH1[1] - BURST[1], EARTH1[0] - BURST[0]), 120, 0.7 * a, 30)
    jet(d, *BURST, math.atan2(BURST[1] - EARTH1[1], BURST[0] - EARTH1[0]), 90, 0.5 * a, 30)
    # wavefronts travelling to Earth, already in flight on frame one
    L = math.hypot(EARTH1[0] - BURST[0], EARTH1[1] - BURST[1])
    ang = math.atan2(EARTH1[1] - BURST[1], EARTH1[0] - BURST[0])
    for k in range(5):
        r = ((T * 260 + k * L / 5) % L)
        aw = a * 0.7 * clamp(r / 60) * clamp((L - r) / 80 + 0.3)
        pts = [(BURST[0] + r * math.cos(ang + da), BURST[1] + r * math.sin(ang + da)) for da in np.linspace(-0.35, 0.35, 14)]
        line(d, pts, rgba(GAMMA, aw), 6)
    hit = 0.55 + 0.45 * math.sin(5 * T)
    earth(d, *EARTH1, 95, a, atm=hit, T=T)
    texts.append((label_sprite("gamma-ray burst", POP, 38, GAMMA), BURST[0] + 40, BURST[1] - 90, a))
    texts.append((label_sprite("Earth", POP, 38, CYAN), EARTH1[0] - 20, EARTH1[1] + 170, a))
    texts.append((label_sprite("almost 2 billion light-years", size=30, fill=GREY), 470, 960, a))
    texts.append((label_sprite("illustration · not to scale", size=26, fill=GREY), 540, 1470, a))


def scene_bright(img, d, T, texts):
    """5 - 10: 70 times brighter than the previous record: one dot against seventy."""
    a = win(T, T_BRIGHT, T_BLIND + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_BRIGHT
    glowdot(d, 150, 1000, 11, GOLD, a)
    texts.append((label_sprite("brightest", POP, 32, GOLD), 150, 870, a))
    texts.append((label_sprite("before", POP, 32, GOLD), 150, 910, a))
    line(d, [(250, 760), (250, 1260)], rgba(GREY, 0.5 * a), 2)
    n = int(clamp((t - 0.4) / 3.0) * 70)
    for i in range(n):
        cx, cy = 330 + (i % 10) * 60, 790 + (i // 10) * 66
        pop = clamp((t - 0.4 - i * 3.0 / 70) / 0.25)
        glowdot(d, cx, cy, 11 * (0.6 + 0.4 * pop), GAMMA, a)
    texts.append((label_sprite(f"×{max(n, 1)}", POP, 64, GAMMA), 600, 1330, a * clamp(t / 0.5)))
    texts.append((label_sprite("GRB 221009A, nicknamed the BOAT:", size=28, fill=GREY), 600, 1400, a))
    texts.append((label_sprite("\"brightest of all time\"", size=28, fill=GREY), 600, 1438, a))


def scene_blind(img, d, T, texts):
    """10 - 15: detectors in space saturate; Earth's upper atmosphere glows, disturbed for hours."""
    a = win(T, T_BLIND, T_STAR + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_BLIND
    stars(d, 0.6 * a, T)
    # rays streaming in from the upper left
    for k in range(9):
        off = ((t * 520 + k * 140) % 1260)
        x0, y0 = -200 + k * 70, 600 + off * 0.2
        line(d, [(x0 + off * 0.8, y0 + off * 0.55), (x0 + off * 0.8 + 90, y0 + off * 0.55 + 62)], rgba(GAMMA, 0.6 * a), 5)
    earth(d, 520, 1220, 190, a, atm=0.6 + 0.4 * math.sin(4 * t), T=T)
    # a satellite with a detector meter stuck at the top
    sx, sy = 800, 820
    rect(d, sx - 34, sy - 26, sx + 34, sy + 26, fill=rgba((200, 205, 220), a))
    rect(d, sx - 130, sy - 14, sx - 44, sy + 14, fill=rgba((60, 90, 170), a), outline=rgba(GREY, a), width=2)
    rect(d, sx + 44, sy - 14, sx + 130, sy + 14, fill=rgba((60, 90, 170), a), outline=rgba(GREY, a), width=2)
    mx0, my = 680, 940
    lvl = clamp(t / 0.8)
    rect(d, mx0, my - 16, mx0 + 240, my + 16, outline=rgba(GREY, a), width=2)
    rect(d, mx0 + 3, my - 13, mx0 + 3 + 234 * lvl, my + 13, fill=rgba(RED if lvl > 0.95 else GOLD, a * (0.7 + 0.3 * math.sin(14 * t))))
    texts.append((label_sprite("detector: off the scale", POP, 30, RED), 800, 990, a * clamp((t - 0.8) / 0.3)))
    texts.append((label_sprite("upper atmosphere disturbed for hours", POP, 32, GAMMA), 520, 1470, a * clamp((t - 0.6) / 0.4)))


STAR = (540, 1060)


def scene_star(img, d, T, texts):
    """15 - 31: a giant spinning star runs out of fuel, its core collapses, two jets break out."""
    a = win(T, T_STAR, T_POINT + 0.1, 0.5, 0.5)
    if a <= 0.004:
        return
    t = T - T_STAR
    tc = T - T_CORE
    R = 250
    stars(d, 0.5 * a, T)
    starfade = 1 - 0.55 * ss(tc / 3.0) if tc > 0 else 1.0
    for k, al in ((1.25, .06), (1.1, .14)):
        circ(d, *STAR, R * k, fill=rgba(BLUESTAR, al * a * starfade))
    circ(d, *STAR, R, fill=rgba((90, 120, 200), 0.85 * a * starfade))
    # spin: bands sliding across the face
    for k in range(5):
        u = ((0.35 * T + k * 0.4) % 2) - 1
        if abs(u) < 0.95:
            hh = R * math.sqrt(1 - u * u) * 0.9
            line(d, [(STAR[0] + u * R, STAR[1] - hh), (STAR[0] + u * R, STAR[1] + hh)], rgba(BLUESTAR, 0.25 * a * starfade), 10)
    texts.append((label_sprite("giant star, spinning fast", POP, 34, BLUESTAR), 540, 750, a * clamp(1 - (T - T_CORE) / 0.6)))
    # the core: bright, then dimming as the fuel runs out, then collapsing
    if tc < 0:
        cr = 80 * (1 - 0.3 * ss(t / 4.5)); cb = 1 - 0.6 * ss(t / 4.5)
        glowdot(d, *STAR, cr * 0.6, ORANGE, a * cb)
        texts.append((label_sprite("core: fuel running out", POP, 30, ORANGE), 540, 1350, a * clamp(t / 0.6)))
    else:
        col = clamp(tc / 0.8)
        cr = lerp(56, 24, ss(col))
        # disc and black hole
        circ(d, *STAR, cr * 2.4, outline=rgba(GOLD, 0.8 * a * col), width=6)
        circ(d, *STAR, cr * 3.2, outline=rgba(ORANGE, 0.35 * a * col), width=4)
        circ(d, *STAR, cr, fill=rgba((0, 0, 0), a))
        if tc < 0.8:
            glowdot(d, *STAR, cr * 0.6, ORANGE, a * (1 - col))
        L = 370 * ss((tc - 0.8) / 2.6)
        jet(d, *STAR, -math.pi / 2, L, a, 34)
        jet(d, *STAR, math.pi / 2, L, a, 34)
        texts.append((label_sprite("black hole", POP, 32, GOLD), 690, 1140, a * col))
        texts.append((label_sprite("jets: nearly the speed of light", POP, 32, GAMMA), 540, 1500, a * clamp((tc - 2.0) / 0.5)))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 960, 1440, a))


def scene_point(img, d, T, texts):
    """26 - 31: the jets turn; a burst is seen only when one points at Earth."""
    a = win(T, T_POINT, T_RARE + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_POINT
    stars(d, 0.5 * a, T)
    sx, sy = 400, 860
    ex, ey = 700, 1330
    target = math.atan2(ey - sy, ex - sx)
    ang = lerp(target - 1.4, target, ss((t - 0.3) / 2.6))
    circ(d, sx, sy, 60, fill=rgba((90, 120, 200), 0.5 * a))
    circ(d, sx, sy, 12, fill=rgba((0, 0, 0), a))
    jet(d, sx, sy, ang, 640, a, 40)
    jet(d, sx, sy, ang + math.pi, 340, a, 40)
    hit = clamp((t - 2.6) / 0.3)
    earth(d, ex, ey, 70, a, atm=hit * (0.7 + 0.3 * math.sin(8 * T)), T=T)
    if hit > 0:
        texts.append((label_sprite("burst seen!", POP, 40, GAMMA), ex + 60, ey - 150, a * hit))
    texts.append((label_sprite("Earth", POP, 32, CYAN), ex, ey + 110, a))
    # inset: the short bursts, from two neutron stars colliding
    ix, iy = 830, 740
    ph = 3 * t; rr = 34 * (1 - 0.8 * clamp((t - 2.5) / 1.5))
    circ(d, ix, iy, 78, outline=rgba(GREY, 0.5 * a), width=2)
    for s_ in (1, -1):
        glowdot(d, ix + s_ * rr * math.cos(ph * (1 + (34 - rr) / 10)), iy + s_ * rr * math.sin(ph * (1 + (34 - rr) / 10)), 7, CYAN, a)
    texts.append((label_sprite("short bursts:", size=26, fill=CYAN), ix, iy + 110, a))
    texts.append((label_sprite("neutron stars colliding", size=26, fill=CYAN), ix, iy + 142, a))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 960, 1480, a))


def scene_rare(img, d, T, texts):
    """31 - 37: once in 10,000 years: a marker runs along a 10,000-year line and the flash lands on 2022."""
    a = win(T, T_RARE, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_RARE
    x0, x1, y = 120, 900, 1040
    line(d, [(x0, y), (x1, y)], rgba(GREY, 0.8 * a), 4)
    for k in range(11):
        x = lerp(x0, x1, k / 10)
        line(d, [(x, y - 14), (x, y + 14)], rgba(GREY, 0.7 * a), 3)
    texts.append((label_sprite("10,000 years", POP, 40, WHITE), 510, y + 80, a))
    g = ss((t - 0.2) / 2.4)
    xm = lerp(x0, x1, g)
    for k, al in ((10, .15), (4, .8)):
        line(d, [(x0, y), (xm, y)], rgba(GOLD, al * a), k)
    circ(d, xm, y, 10, fill=rgba(WHITE, a))
    fl = clamp((t - 2.6) / 0.3)
    if fl > 0:
        glowdot(d, x1, y - 150, 26 * (0.85 + 0.15 * math.sin(7 * T)), GAMMA, a * fl)
        texts.append((label_sprite("one burst this bright", POP, 32, GAMMA), 690, y - 250, a * fl))
        texts.append((label_sprite("2022", POP, 44, GOLD), x1 - 10, y + 80, a * fl))
        # a dish watching the sky
        dx, dy = 300, 1290
        poly(d, [(dx - 70, dy - 40), (dx + 70, dy - 100), (dx + 40, dy - 10)], (200, 205, 220), a * fl)
        line(d, [(dx + 5, dy - 40), (dx, dy + 60)], rgba((200, 205, 220), a * fl), 8)
        line(d, [(dx - 50, dy + 60), (dx + 50, dy + 60)], rgba((200, 205, 220), a * fl), 8)
        texts.append((label_sprite("our telescopes", POP, 32, CYAN), 300, 1400, a * fl))


def scene_q(img, d, T, texts):
    """37 - end: a calm Earth under the stars for the viewer question."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    stars(d, a, T)
    earth(d, 540, 1150, 230, a, atm=0.0, T=T)


SCENES = (scene_hook, scene_bright, scene_blind, scene_star, scene_point, scene_rare, scene_q)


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

