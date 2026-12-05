#!/usr/bin/env python3
"""What is the farthest thing you can see with your naked eye?
City sky: the brightest stars only; Deneb (magnitude 1.25) is one of the farthest naked-eye stars, about 1,500
light-years in the most accepted estimate (EarthSky; distance uncertain, older estimates 2,600). Dark country sky: the
Andromeda Galaxy, about 2.5 million light-years (Guinness World Records, Big Think). Darkest skies: the Triangulum Galaxy
M33, magnitude 5.7, about 2.73 million light-years, the most remote permanent naked-eye object (Guinness, Big Think).
2008: gamma-ray burst GRB 080319B (NASA Swift, 19 March 2008, Boötes), peak visual magnitude 5.8, about 30 seconds above
naked-eye visibility, redshift 0.94, about 7.5 billion light-years (light-travel distance), Penn State / NASA. 7.5 billion /
2.5 million = 3,000. Earth formed about 4.5 billion years ago, the Big Bang 13.8 billion years ago.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 farthest_naked_eye.py preview 0 6.4 12      -> frame_<t>.png files
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 36.0            # layout units; output is W*S x H*S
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
    (0.0, 4.0, None, "*7.5 billion light-years* | with the naked eye"),
    (4.0, 8.5, "IN A CITY · THE SUMMER TRIANGLE", "Deneb: roughly | *1,500 light-years*"),
    (8.5, 13.0, "FAR FROM CITY LIGHTS · NEAR CASSIOPEIA", "Andromeda: | *2.5 million* light-years"),
    (13.0, 17.5, "DARKEST SKIES · ATACAMA DESERT, CHILE", "Triangulum: | *2.7 million* light-years"),
    (17.5, 22.5, "MARCH 19, 2008", "A flash, visible | for *30 seconds*"),
    (22.5, 27.0, "A GAMMA-RAY BURST", "*7.5 billion* | light-years away"),
    (27.0, 32.0, None, "Its light is | *older than the Earth*"),
    (32.0, 36.0, "@question", "*Have you ever seen the Andromeda Galaxy with your own eyes?*"),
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


def make_galaxy(rx, ry, ang, bright=1.0):
    """A soft tilted spiral-galaxy glow (illustration)."""
    R = int(max(rx, ry) * 1.3)
    n = 2 * R * S
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx - n / 2) / S; y = (yy - n / 2) / S
    c, s = math.cos(ang), math.sin(ang)
    u = (x * c + y * s) / rx; v = (-x * s + y * c) / ry
    r2 = u * u + v * v
    disc = np.exp(-r2 * 2.2)
    th = np.arctan2(v, u); rr = np.sqrt(r2)
    arms = 0.75 + 0.25 * np.cos(2 * th - 5.5 * rr)
    core = np.exp(-r2 * 30)
    lum = np.clip(disc * arms * 0.75 + core * 1.0, 0, 1) * bright
    rgb = np.dstack([200 + 55 * core, 205 + 40 * core, 255 - 30 * core])
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.clip(lum * 255, 0, 255)]).astype(np.uint8), "RGBA")


def make_band():
    """Soft Milky Way band from lower left to upper right (illustration)."""
    n_w, n_h = W * S, H * S
    yy, xx = np.mgrid[0:n_h:2, 0:n_w:2].astype(float) / S
    # distance from the line through (80, 1380) and (1000, 700)
    dx, dy = 920.0, -680.0; L = math.hypot(dx, dy)
    dist = ((xx - 80) * dy - (yy - 1380) * dx) / L
    rng = np.random.default_rng(5)
    noise = rng.normal(0, 1, (H // 8 + 1, W // 8 + 1))
    from PIL import Image as _I
    nz = np.array(_I.fromarray(((noise + 3) * 40).clip(0, 255).astype(np.uint8)).resize((xx.shape[1], xx.shape[0]), _I.BICUBIC)) / 120.0
    lum = np.exp(-(dist / 95) ** 2) * (0.5 + 0.6 * nz) * 0.17
    rgb = np.dstack([np.full_like(lum, 175), np.full_like(lum, 185), np.full_like(lum, 225)])
    im = _I.fromarray(np.dstack([rgb, np.clip(lum * 255, 0, 255)]).astype(np.uint8), "RGBA")
    return im.resize((n_w, n_h), _I.BILINEAR)


BG = make_bg()
BAND = make_band()
ANDRO = make_galaxy(70, 20, -0.6, 0.9)
TRI = make_galaxy(26, 18, 0.4, 0.55)
ANDRO_BIG = make_galaxy(300, 85, -0.5, 1.0)
ORANGE = (255, 150, 70)
SKYGLOW = (120, 70, 40)

_rng = np.random.default_rng(11)
NST = 900
ST_X = _rng.uniform(20, 1060, NST)
ST_Y = _rng.uniform(660, 1420, NST)
ST_M = np.clip(6.6 - _rng.exponential(1.15, NST), -0.5, 6.6)      # magnitudes: many faint, few bright
DENEB = (720, 880)
ANDRO_P = (360, 860)
TRI_P = (560, 1010)
GRB_P = (800, 760)
VEGA, ALTAIR = (500, 740), (610, 1230)
CAS = [(640, 700), (700, 770), (760, 715), (820, 780), (880, 720)]   # Cassiopeia's W (positions illustrative)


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


def arrow(d, x0, y0, x1, y1, col, a, w=5, head=22):
    line(d, [(x0, y0), (x1, y1)], rgba(col, a), w)
    L = math.hypot(x1 - x0, y1 - y0) or 1
    tx, ty = (x1 - x0) / L, (y1 - y0) / L; nx, ny = -ty, tx
    line(d, [(x1 - head * tx + 0.6 * head * nx, y1 - head * ty + 0.6 * head * ny), (x1, y1),
             (x1 - head * tx - 0.6 * head * nx, y1 - head * ty - 0.6 * head * ny)], rgba(col, a), w)


def marker(d, x, y, r, a, col, T):
    circ(d, x, y, r + 4 * math.sin(4 * T), outline=rgba(col, a), width=3)


T_CITY, T_DARK, T_DARKEST, T_FLASH, T_DIST, T_TIME, T_Q = 4.0, 8.5, 13.0, 17.5, 22.5, 27.0, 32.0


def sky_limit(T):
    """Faintest star magnitude shown: dark hook sky, bright city, dark country, darkest site."""
    if T < T_CITY:
        return lerp(6.5, 2.2, ss((T - (T_CITY - 0.6)) / 0.6))
    if T < T_DARK:
        return 2.2
    if T < T_DARKEST:
        return lerp(2.2, 5.3, ss((T - T_DARK) / 1.2))
    return lerp(5.3, 6.6, ss((T - T_DARKEST) / 1.2))


def scene_sky(img, d, T, texts):
    """0 - 29: the same patch of sky under city, country and darkest-site conditions."""
    a = win(T, -1.0, T_DIST + 0.1, 0.2, 0.6)
    if a <= 0.004:
        return
    lim = sky_limit(T)
    city = win(T, T_CITY - 0.3, T_DARK + 0.4, 0.5, 0.8)
    # skyglow over the city
    for k in range(10):
        y0 = 1420 - 70 * k
        rect(d, 0, y0 - 70, 1080, y0, fill=rgba(SKYGLOW, 0.11 * city * a * (1 - k / 10)))
    # Milky Way band in dark skies
    mw = a * clamp((lim - 4.8) / 1.5)
    if mw > 0.01:
        m_ = BAND.getchannel("A").point(lambda v: int(v * mw))
        CUR.paste(BAND, (0, 0), m_)
    tw = 0.85 + 0.15 * np.sin(3 * T + np.arange(NST))
    for i in range(NST):
        m = ST_M[i]
        if m > lim:
            continue
        b = clamp((lim - m) / 0.8) * clamp(1.15 - m / 9.0) * tw[i]
        r = 0.9 + 0.7 * max(0, 3.5 - m)
        circ(d, ST_X[i], ST_Y[i], r, fill=rgba(WHITE, b * a))
        if m < 1.5:
            circ(d, ST_X[i], ST_Y[i], r * 3, fill=rgba(WHITE, 0.18 * b * a))
    # the hook: a line of sight sweeping out from an observer
    ah = a * win(T, -1.0, T_CITY - 0.2, 0.2, 0.4)
    if ah > 0.01:
        ox, oy = 540, 1420
        ang = math.radians(-90 + 26 * math.sin(1.3 * T))
        ex, ey = ox + 760 * math.cos(ang), oy + 760 * math.sin(ang)
        for k, al in ((14, .08), (7, .2), (3, .7)):
            line(d, [(ox, oy), (ex, ey)], rgba(GOLD, al * ah), k)
        circ(d, ex, ey, 16, fill=rgba(GOLD, ah))
        for k, al in ((60, .08), (32, .18)):
            circ(d, ex, ey, k * (1 + 0.15 * math.sin(6 * T)), fill=rgba((200, 230, 255), al * ah))
        texts.append((label_sprite("7.5 billion ly", POP, 44, GOLD), clamp(ex, 200, 880), ey - 70, ah))
    # bright named stars, visible in every sky
    for (x_, y_) in (VEGA, ALTAIR) + tuple(CAS):
        big = (x_, y_) in (VEGA, ALTAIR)
        circ(d, x_, y_, 4.5 if big else 3.2, fill=rgba(WHITE, a))
        circ(d, x_, y_, 12 if big else 8, fill=rgba(WHITE, 0.22 * a))
    # Summer Triangle (city)
    ast = a * win(T, T_CITY + 0.4, T_DARK - 0.1, 0.4, 0.4)
    if ast > 0.01:
        for p0, p1 in ((DENEB, VEGA), (VEGA, ALTAIR), (ALTAIR, DENEB)):
            for k in range(0, 20, 2):
                q0, q1 = k / 20, (k + 1) / 20
                line(d, [(lerp(p0[0], p1[0], q0), lerp(p0[1], p1[1], q0)), (lerp(p0[0], p1[0], q1), lerp(p0[1], p1[1], q1))],
                     rgba(CYAN, 0.55 * ast), 2)
        texts.append((label_sprite("Vega", size=30, fill=GREY), VEGA[0] - 70, VEGA[1] - 10, ast))
        texts.append((label_sprite("Altair", size=30, fill=GREY), ALTAIR[0] + 80, ALTAIR[1], ast))
        texts.append((label_sprite("the Summer Triangle", size=30, fill=CYAN), 560, 1310, ast))
    # Cassiopeia's W pointing to Andromeda (country)
    acs = a * win(T, T_DARK + 0.4, T_DARKEST - 0.1, 0.4, 0.4)
    if acs > 0.01:
        line(d, CAS, rgba(CYAN, 0.6 * acs), 2)
        arrow(d, CAS[1][0] - 20, CAS[1][1] + 20, ANDRO_P[0] + 110, ANDRO_P[1] - 20, CYAN, 0.7 * acs, 3, 16)
        texts.append((label_sprite("Cassiopeia", size=30, fill=CYAN), 790, 660, acs))
        texts.append((label_sprite("star positions illustrative", size=26, fill=GREY), 540, 1340, acs))
    # Deneb (city)
    ac = a * win(T, T_CITY + 0.4, T_DARK - 0.1, 0.4, 0.4)
    circ(d, *DENEB, 5, fill=rgba(WHITE, a)); circ(d, *DENEB, 13, fill=rgba(WHITE, 0.25 * a))
    if ac > 0.01:
        marker(d, *DENEB, 34, ac, CYAN, T)
        texts.append((label_sprite("Deneb", POP, 40, CYAN), DENEB[0], DENEB[1] - 70, ac))
        texts.append((label_sprite("tail of the Swan", size=28, fill=GREY), DENEB[0] + 110, DENEB[1] + 50, ac))
    # Andromeda (country)
    vis_a = a * clamp((lim - 3.4) / 1.3)
    paste2x(img, ANDRO, *ANDRO_P, 0.8 * vis_a)
    aa = a * win(T, T_DARK + 0.8, T_DARKEST - 0.1, 0.4, 0.4)
    if aa > 0.01:
        marker(d, *ANDRO_P, 96, aa, GOLD, T)
        texts.append((label_sprite("Andromeda Galaxy", POP, 40, GOLD), ANDRO_P[0] + 40, ANDRO_P[1] - 130, aa))
        texts.append((label_sprite("a whole galaxy of stars", size=28, fill=GREY), ANDRO_P[0] + 20, ANDRO_P[1] + 122, aa))
    # Triangulum (darkest)
    vis_t = a * clamp((lim - 5.6) / 0.8)
    paste2x(img, TRI, *TRI_P, vis_t)
    at = a * win(T, T_DARKEST + 0.8, T_FLASH - 0.1, 0.4, 0.4)
    if at > 0.01:
        marker(d, *TRI_P, 52, at, GOLD, T)
        texts.append((label_sprite("Triangulum Galaxy", POP, 40, GOLD), TRI_P[0] + 60, TRI_P[1] + 90, at))
        texts.append((label_sprite("only just visible · glow enlarged", size=28, fill=GREY), TRI_P[0] + 40, TRI_P[1] + 140, at))
    # the 2008 flash: brightens to a naked-eye star, fades over about 30 s (shown fast)
    if T > T_FLASH:
        t = T - T_FLASH
        f = ss(t / 0.35) * math.exp(-max(0, t - 0.6) / 2.2)
        if f > 0.01:
            for k, al in ((150, .06), (70, .14), (36, .3), (16, .6)):
                circ(d, *GRB_P, k * (0.5 + 0.5 * f), fill=rgba((200, 230, 255), al * f * a))
            circ(d, *GRB_P, 6, fill=rgba(WHITE, f * a))
        af = a * win(T, T_FLASH + 0.3, T_DIST, 0.3, 0.4)
        marker(d, *GRB_P, 48, af, CYAN, T)
        secs = min(30, int(30 * t / 5.0))
        texts.append((label_sprite(f"visible: {secs} s", POP, 40, CYAN), GRB_P[0] - 60, GRB_P[1] + 90, af))
        texts.append((label_sprite("in the constellation Boötes · fading shown sped up", size=26, fill=GREY), 540, 1340, af))
    # ground silhouettes
    gy = 1420
    poly(d, [(0, 1920), (0, gy - 20)] + [(x, gy - 20 - 120 * ((x * 7919) % 13 > 6) - 40 * ((x * 31) % 5 == 0))
                                          for x in range(0, 1081, 60)] + [(1080, 1920)], (4, 5, 12), city * a)
    if city > 0.01:   # lit windows
        for x in range(30, 1060, 60):
            hgt = 120 * ((x // 60 * 60 * 7919) % 13 > 6)
            for yy in range(int(gy - hgt), gy - 20, 34):
                if (x * 3 + yy) % 7 < 3:
                    rect(d, x - 6, yy, x + 6, yy + 12, fill=rgba((255, 200, 110), 0.6 * city * a))
    hills = a * (1 - city)
    pts = [(0, 1920)] + [(x, gy - 10 - 50 * math.sin(x / 170) - 25 * math.sin(x / 61 + 1) - 60 * clamp((T - T_DARKEST) / 1.2) * max(0, math.sin(x / 260)))
                         for x in range(0, 1081, 20)] + [(1080, 1920)]
    poly(d, pts, (3, 4, 10), hills)
    kick = None
    texts.append((label_sprite("illustration", size=26, fill=GREY), 980, 1500, a * (1 - ah)))


def scene_dist(img, d, T, texts):
    """29 - 35: how far: Andromeda's distance vs the burst's."""
    a = win(T, T_DIST, T_TIME + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_DIST
    x0, x1, y = 90, 990, 1060
    g = ss((t - 0.3) / 2.6)
    circ(d, x0, y, 12, fill=rgba(CYAN, a))
    texts.append((label_sprite("Earth", POP, 34, CYAN), x0 + 10, y + 52, a))
    xa = x0 + (x1 - x0) / 3000.0
    circ(d, xa + 4, y - 70, 7, fill=rgba(GOLD, a))
    texts.append((label_sprite("Andromeda: 2.5 million ly", POP, 34, GOLD), 360, y - 130, a))
    line(d, [(xa + 4, y - 78), (xa + 4, y - 40)], rgba(GOLD, 0.7 * a), 2)
    xe = lerp(x0, x1, g)
    for k, al in ((12, .15), (5, .9)):
        line(d, [(x0, y), (xe, y)], rgba(WHITE, al * a), k)
    circ(d, xe, y, 14 + 8 * g, fill=rgba((200, 230, 255), a))
    texts.append((label_sprite("the 2008 burst: 7.5 billion ly", POP, 38, WHITE), 540, y + 120, a * g))
    texts.append((label_sprite("3,000 times farther than Andromeda", POP, 36, GOLD), 540, y + 190, a * ss((t - 2.8) / 0.5)))
    texts.append((label_sprite("to scale", size=26, fill=GREY), 540, y + 250, a))


def scene_time(img, d, T, texts):
    """35 - 41: its light is older than the Earth (timeline in billions of years ago)."""
    a = win(T, T_TIME, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_TIME
    x0, x1, y = 110, 970, 1080
    X = lambda gya: lerp(x0, x1, (13.8 - gya) / 13.8)
    line(d, [(x0, y), (x1, y)], rgba(GREY, 0.8 * a), 4)
    for gya, lab, col, dy in ((13.8, "Big Bang", WHITE, -1), (7.5, "light leaves the burst", CYAN, 1),
                              (4.5, "Earth forms", (120, 200, 255), -1), (0, "today", GOLD, 1)):
        x = X(gya)
        line(d, [(x, y - 22), (x, y + 22)], rgba(col, a), 4)
        texts.append((label_sprite(lab, POP, 32, col), clamp(x, 150, 930), y + dy * 70, a))
        texts.append((label_sprite(f"{gya:g} billion years ago" if gya else "", size=26, fill=GREY),
                      clamp(x, 150, 930), y + dy * 112, a if gya else 0))
    g = ss((t - 0.5) / 3.5)
    xs, xe = X(7.5), lerp(X(7.5), X(0), g)
    for k, al in ((12, .15), (5, .9)):
        line(d, [(xs, y - 40), (xe, y - 40)], rgba(CYAN, al * a), k)
    circ(d, xe, y - 40, 11, fill=rgba(WHITE, a))


def scene_q(img, d, T, texts):
    """41 - end: Andromeda close up and the question."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    paste2x(img, ANDRO_BIG, 540, 1080, a)
    texts.append((label_sprite("Andromeda Galaxy · illustration", size=28, fill=GREY), 540, 1340, a))


SCENES = (scene_sky, scene_dist, scene_time, scene_q)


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

