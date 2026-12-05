#!/usr/bin/env python3
"""Inside the LHC, Part 1/3: protons lap this 27 km ring 11,245 times a second.
Facts (CERN): 26,659 m ring, 100 m underground, 11,245 turns per second; protons come from hydrogen gas and pass
Linac4 (160 MeV), the PS Booster (2 GeV), the PS (26 GeV) and the SPS (450 GeV) before the LHC (6.8 TeV per beam);
16 radio-frequency cavities at 400 MHz push them, full energy in about 20 minutes; 1,232 dipole magnets at 1.9 K
(-271.3 C), colder than outer space (2.7 K). At full energy protons travel about 3 m/s slower than light (CERN,
"99.9999991%", for 7 TeV). The percentages of light speed at each stage are computed from these kinetic energies
with the proton mass 938.272 MeV: 52%, 94.8%, 99.94%, 99.99978% and, at 6.8 TeV, 99.999999% (2.85 m/s short of c).
6.8 TeV / 450 GeV = 15.1. Ends with a teaser for Part 2 and a viewer question.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.

Usage:
  python3 lhc_part1_laps.py preview 0 6.4 12      -> frame_<t>.png files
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
    (0.0, 4.0, None, "*11,245 laps* | every second"),
    (4.0, 8.5, "THE LARGE HADRON COLLIDER", "A *27 km* ring, | *100 m* underground"),
    (8.5, 14.5, "4 SMALLER ACCELERATORS", "Hydrogen gas to | *99.9998%* of light speed"),
    (14.5, 18.5, "THE PUSH", "*16 cavities* push it | on every lap"),
    (18.5, 23.0, "THE BEND", "*1,232 magnets* | colder than space"),
    (23.0, 28.0, "THE TWIST", "*15 times* the energy, | barely any faster"),
    (28.0, 33.0, None, "Just *3 m/s* | slower than light"),
    (33.0, 35.5, "PART 1/3", "Tomorrow: | *two protons, head-on*"),
    (35.5, 39.0, "@question", "*Would you visit | CERN if you could?*"),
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
    rng = np.random.default_rng(7)
    y = np.linspace(0, 1, H * S)[:, None, None]
    col = np.array([9, 13, 32]) * (1 - y) + np.array([2, 3, 10]) * y
    img = Image.fromarray(np.repeat(col, W * S, axis=1).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)
    for _ in range(520):
        x, yy = int(rng.integers(0, W * S)), int(rng.integers(0, H * S))
        b = int(rng.integers(70, 230)); r = int(rng.choice([1, 1, 1, 2, 2, 3]))
        c = [(b, b, b), (int(b * .8), int(b * .9), b), (b, int(b * .9), int(b * .75))][int(rng.integers(0, 3))]
        d.ellipse([x - r, yy - r, x + r, yy + r], fill=c)
    return img


BG = make_bg()
ORANGE = (255, 150, 70)
ICE = (170, 220, 255)


def arrow(d, x0, y0, x1, y1, col, a, w=5, head=22):
    line(d, [(x0, y0), (x1, y1)], rgba(col, a), w)
    L = math.hypot(x1 - x0, y1 - y0) or 1
    tx, ty = (x1 - x0) / L, (y1 - y0) / L; nx, ny = -ty, tx
    line(d, [(x1 - head * tx + 0.6 * head * nx, y1 - head * ty + 0.6 * head * ny), (x1, y1),
             (x1 - head * tx - 0.6 * head * nx, y1 - head * ty - 0.6 * head * ny)], rgba(col, a), w)


def proton(d, x, y, a, r=13):
    """A glowing proton dot."""
    for k, al in ((3.0, .10), (2.0, .22), (1.4, .4)):
        circ(d, x, y, r * k, fill=rgba(ORANGE, al * a))
    circ(d, x, y, r, fill=rgba((255, 230, 180), a))


def streak(d, pts, col, a, w=8):
    """A fading trail along pts (oldest first)."""
    n = len(pts)
    for i in range(n - 1):
        f = (i + 1) / n
        line(d, [pts[i], pts[i + 1]], rgba(col, a * f * 0.9), w * (0.3 + 0.7 * f))


def ring_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(lerp(a0, a1, i / (n - 1))), cy + ry * math.sin(lerp(a0, a1, i / (n - 1)))) for i in range(n)]


T_RING, T_CHAIN, T_RF, T_MAG, T_TWIST, T_RACE, T_TEASE, T_Q = 4.0, 8.5, 14.5, 18.5, 23.0, 28.0, 33.0, 35.5
RCX, RCY = 540, 1080   # ring centre


def scene_ring(img, d, T, texts):
    """0 - 10: the ring with a proton racing round it; then the 27 km and 100 m underground."""
    a = win(T, -1.0, T_CHAIN + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    u = ss((T - T_RING) / 1.2)               # tilt into perspective for the "underground" view
    rx, ry = 380, lerp(380, 170, u)
    cy = lerp(RCY, 1240, u)
    circ_pts = ring_pts(RCX, cy, rx, ry, 0, 2 * math.pi, 120)
    line(d, circ_pts, rgba(CYAN, 0.18 * a), 26)
    line(d, circ_pts, rgba(CYAN, 0.85 * a), 5)
    # the proton: on screen 1.6 laps per second (the real one does 11,245)
    ph = -math.pi / 2 + 2 * math.pi * 1.6 * (T + 0.15)
    streak(d, ring_pts(RCX, cy, rx, ry, ph - 2.0, ph, 30), GOLD, a, 9)
    proton(d, RCX + rx * math.cos(ph), cy + ry * math.sin(ph), a)
    if T < T_RING + 0.3:
        laps = int(11245 * ((T % 1.0)))
        texts.append((label_sprite(f"{laps:,}", POP, 64, GOLD), RCX, RCY - 30, a * (1 - u)))
        texts.append((label_sprite("laps this second", size=32, fill=GREY), RCX, RCY + 30, a * (1 - u)))
        texts.append((label_sprite("proton (not to scale) · motion slowed down", size=26, fill=GREY), 540, 1520, a * (1 - u)))
    # surface and depth
    au = u * a
    if au > 0.01:
        gy = 760
        line(d, [(60, gy), (1020, gy)], rgba((150, 200, 120), 0.9 * au), 5)
        for x in range(70, 1020, 46):
            line(d, [(x, gy + 4), (x - 18, gy + 26)], rgba((120, 140, 110), 0.5 * au), 2)
        texts.append((label_sprite("surface", size=30, fill=GREY), 140, gy - 30, au))
        arrow(d, 900, gy + 12, 900, cy - ry - 14, WHITE, au, 4, 18)
        arrow(d, 900, cy - ry - 14, 900, gy + 12, WHITE, au, 4, 18)
        texts.append((label_sprite("100 m", POP, 46, WHITE), 980 - 30, (gy + cy - ry) / 2, au))
        texts.append((label_sprite("27 km around", POP, 50, CYAN), RCX, cy, au))
        texts.append((label_sprite("not to scale", size=26, fill=GREY), 540, 1520, au))


CHAIN = [  # name, x, y, ring radius (0 = straight linac), % of light speed (from CERN's energies), energy
    ("Linac4", 190, 840, 0, "52%", "160 MeV"),
    ("Booster", 470, 850, 70, "95%", "2 GeV"),
    ("PS", 790, 900, 105, "99.94%", "26 GeV"),
    ("SPS", 470, 1170, 150, "99.9998%", "450 GeV"),
]


def scene_chain(img, d, T, texts):
    """10 - 17: hydrogen gas through the four smaller accelerators."""
    a = win(T, T_CHAIN, T_RF + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_CHAIN
    # hydrogen bottle
    bx, by = 110, 760
    rect(d, bx - 26, by - 50, bx + 26, by + 50, fill=rgba((60, 80, 120), a), outline=rgba(GREY, a), width=3)
    rect(d, bx - 10, by - 66, bx + 10, by - 50, fill=rgba(GREY, a))
    texts.append((label_sprite("hydrogen", size=28, fill=GREY), bx + 10, by - 100, a))
    stage = min(int(t / 1.5), 3)
    for i, (nm, x, y, r, pct, en) in enumerate(CHAIN):
        on = ss((t - 1.5 * i + 0.2) / 0.5)
        al = a * (0.35 + 0.65 * on)
        if r == 0:
            line(d, [(x - 40, y), (x + 120, y)], rgba(CYAN, al), 8)
            nx, ny = x + 40, y + 50
        else:
            circ(d, x, y, r, outline=rgba(CYAN, al), width=5)
            nx, ny = x, y - 20
        texts.append((label_sprite(nm, POP, 32, WHITE), nx, ny, al))
        texts.append((label_sprite(pct, POP, 34, GOLD), nx, ny + 40, a * on))
    # the proton hops from stage to stage
    nm, x, y, r, pct, en = CHAIN[stage]
    if r == 0:
        px, py = lerp(x - 40, x + 120, (t / 1.5) % 1.0), y
    else:
        ph = 2 * math.pi * 1.4 * t
        px, py = x + r * math.cos(ph), y + r * math.sin(ph)
    proton(d, px, py, a, 11)
    # speed bar
    bx0, bx1, byy = 140, 940, 1430
    fr = {0: 0.52, 1: 0.948, 2: 0.9994, 3: 1.0}
    f = lerp(fr[max(stage - 1, 0)] if stage else 0.0, fr[stage], ss((t - 1.5 * stage) / 0.8))
    rect(d, bx0, byy - 16, bx1, byy + 16, outline=rgba(GREY, 0.7 * a), width=3)
    rect(d, bx0 + 4, byy - 12, lerp(bx0 + 4, bx1 - 4, f), byy + 12, fill=rgba(GOLD, 0.9 * a))
    line(d, [(bx1, byy - 34), (bx1, byy + 34)], rgba(WHITE, a), 3)
    texts.append((label_sprite("speed of light", size=28, fill=WHITE), bx1 - 70, byy - 56, a))
    texts.append((label_sprite("proton speed", size=28, fill=GREY), bx0 + 90, byy + 50, a))


def scene_rf(img, d, T, texts):
    """17 - 22: a cavity's electric field flips and kicks each passing bunch."""
    a = win(T, T_RF, T_MAG + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_RF
    y = 1060
    line(d, [(40, y), (1040, y)], rgba(GREY, 0.5 * a), 3)
    # three cavity cells
    for cx in (380, 540, 700):
        d.ellipse([(cx - 70) * S, (y - 150) * S, (cx + 70) * S, (y + 150) * S], outline=rgba(ICE, a), width=4 * S)
    rect(d, 300, y - 40, 780, y + 40, fill=rgba((9, 13, 32), a))
    line(d, [(300, y - 40), (780, y - 40)], rgba(ICE, 0.6 * a), 3)
    line(d, [(300, y + 40), (780, y + 40)], rgba(ICE, 0.6 * a), 3)
    # oscillating field arrows
    ph = math.sin(2 * math.pi * 1.2 * t)
    for cx in (380, 540, 700):
        for dy in (-95, 95):
            L = 46 * ph
            if abs(L) > 6:
                arrow(d, cx - L, y + dy, cx + L, y + dy, GOLD, a * min(1, abs(ph) * 1.5), 5, 16)
    # bunches pass when the field points forward
    for k in range(3):
        s = ((t * 1.2 + k / 3) % 1.0)
        px = lerp(40, 1040, s)
        kick = math.exp(-((px - 540) / 140) ** 2)
        proton(d, px, y, a, 11 + 6 * kick)
        if kick > 0.3:
            circ(d, px, y, 30 + 40 * kick, outline=rgba(GOLD, 0.6 * kick * a), width=4)
    texts.append((label_sprite("radio-frequency cavity (illustration)", size=28, fill=GREY), 540, 1300, a))
    texts.append((label_sprite("field flips 400 million times a second", size=30, fill=GOLD), 540, 1350, a))
    texts.append((label_sprite("electric field", size=28, fill=GOLD), 540, y - 200, a))


def scene_mag(img, d, T, texts):
    """22 - 27: magnets colder than space bend the path."""
    a = win(T, T_MAG, T_TWIST + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_MAG
    cx, cy, R = 540, 1700, 820
    pts = ring_pts(cx, cy, R, R, math.radians(205), math.radians(335), 80)
    line(d, pts, rgba(CYAN, 0.7 * a), 4)
    for k in range(7):
        ang = math.radians(212 + 19 * k)
        mx, my = cx + R * math.cos(ang), cy + R * math.sin(ang)
        tx, ty = -math.sin(ang), math.cos(ang)
        hw, hh = 62, 44
        corners = [(mx + tx * sx * hw - math.cos(ang) * sy * hh, my + ty * sx * hw - math.sin(ang) * sy * hh)
                   for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
        line(d, corners, rgba(ICE, 0.95 * a), 4)
        frost = 0.25 + 0.1 * math.sin(3 * T + k)
        circ(d, mx, my, 30, fill=rgba(ICE, frost * a))
    # proton bending round
    s = (t * 0.35) % 1.0
    ang = math.radians(lerp(205, 335, s))
    streak(d, ring_pts(cx, cy, R, R, ang - 0.25, ang, 20), GOLD, a, 8)
    proton(d, cx + R * math.cos(ang), cy + R * math.sin(ang), a)
    # straight-line ghost: where it would go without magnets
    ag = a * win(t, 1.0, 9, 0.5, 0.3)
    x0, y0 = cx + R * math.cos(math.radians(250)), cy + R * math.sin(math.radians(250))
    tx, ty = -math.sin(math.radians(250)), math.cos(math.radians(250))
    for i in range(0, 10, 2):
        line(d, [(x0 + tx * 60 * i, y0 + ty * 60 * i), (x0 + tx * 60 * (i + 1), y0 + ty * 60 * (i + 1))], rgba(GREY, 0.5 * ag), 3)
    texts.append((label_sprite("without magnets", size=26, fill=GREY), 900, 720, ag))
    texts.append((label_sprite("magnets at 1.9 K  (−271.3 °C)", POP, 38, ICE), 540, 1290, a))
    texts.append((label_sprite("deep space: 2.7 K", size=32, fill=GREY), 540, 1345, a))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 540, 1400, a))


def scene_twist(img, d, T, texts):
    """27 - 32: energy x15, speed barely moves."""
    a = win(T, T_TWIST, T_RACE + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_TWIST
    g = ss((t - 0.6) / 2.6)
    # energy bars
    base = 1440; x0, x1 = 300, 540
    h0, h1 = 36, 36 * 15.1
    rect(d, x0 - 60, base - h0, x0 + 60, base, fill=rgba(CYAN, 0.85 * a))
    hh = lerp(h0, h1, g)
    rect(d, x1 - 60, base - hh, x1 + 60, base, fill=rgba(GOLD, 0.9 * a))
    line(d, [(200, base), (640, base)], rgba(GREY, 0.7 * a), 3)
    texts.append((label_sprite("450 GeV", POP, 34, CYAN), x0, base - h0 - 34, a))
    texts.append((label_sprite("6.8 TeV", POP, 40, GOLD), x1, base - hh - 36, a * g))
    texts.append((label_sprite("energy", size=30, fill=GREY), 420, base + 40, a))
    texts.append((label_sprite("15×", POP, 64, GOLD), 360, 1150, a * ss((t - 2.6) / 0.5)))
    # speed readout
    sp = 99.9997835 + (99.9999990 - 99.9997835) * g
    texts.append((label_sprite("speed", size=30, fill=GREY), 830, 990, a))
    texts.append((label_sprite(f"{sp:.7f}%", POP, 40, WHITE), 830, 1050, a))
    texts.append((label_sprite("of light speed", size=28, fill=GREY), 830, 1100, a))
    texts.append((label_sprite("+0.0002%", POP, 40, GOLD), 830, 1180, a * ss((t - 2.6) / 0.5)))
    texts.append((label_sprite("in about 20 minutes", size=30, fill=GREY), 830, 1240, a))


def scene_race(img, d, T, texts):
    """32 - 37: proton vs light: 3 metres per second behind."""
    a = win(T, T_RACE, T_TEASE + 0.1, 0.45, 0.45)
    if a <= 0.004:
        return
    t = T - T_RACE
    x = lerp(110, 900, ss(t / 4.2))
    gap = 58 * ss((t - 0.8) / 3.0)
    yl, yp = 1000, 1160
    line(d, [(60, yl), (1000, yl)], rgba(GREY, 0.25 * a), 2)
    line(d, [(60, yp), (1000, yp)], rgba(GREY, 0.25 * a), 2)
    streak(d, [(max(60, x - 260 + 13 * i), yl) for i in range(21)], WHITE, a, 8)
    circ(d, x, yl, 16, fill=rgba(WHITE, a)); circ(d, x, yl, 34, fill=rgba(WHITE, 0.25 * a))
    px = x - gap
    streak(d, [(max(60, px - 260 + 13 * i), yp) for i in range(21)], GOLD, a, 8)
    proton(d, px, yp, a)
    texts.append((label_sprite("light", POP, 36, WHITE), 150, yl - 56, a))
    texts.append((label_sprite("LHC proton", POP, 36, GOLD), 190, yp + 60, a))
    ag = a * ss((t - 3.0) / 0.5)
    line(d, [(x, yl + 40), (x, yp - 40)], rgba(CYAN, ag), 3)
    line(d, [(px, yl + 40), (px, yp - 40)], rgba(CYAN, ag), 3)
    texts.append((label_sprite("3 m behind after 1 second", POP, 38, CYAN), 540, 1300, ag))
    texts.append((label_sprite("gap enlarged", size=26, fill=GREY), 540, 1350, ag))


def scene_tease(img, d, T, texts):
    """37 - end: two protons heading for each other (the collision is tomorrow)."""
    a = win(T, T_TEASE, DUR + 5, 0.45, 0.1)
    if a <= 0.004:
        return
    t = T - T_TEASE
    y = 1100
    k = ss(t / 3.2)
    xl, xr = lerp(80, 440, k), lerp(1000, 640, k)
    streak(d, [(max(40, xl - 240 + 12 * i), y) for i in range(21)], GOLD, a, 8)
    streak(d, [(min(1040, xr + 240 - 12 * i), y) for i in range(21)], CYAN, a, 8)
    proton(d, xl, y, a, 16)
    proton(d, xr, y, a, 16)
    if t > 3.2:   # hold just before impact with a gentle pulse
        q = 0.5 + 0.5 * math.sin(4 * (t - 3.2))
        circ(d, 540, y, 60 + 20 * q, outline=rgba(WHITE, 0.25 * q * a), width=3)
    texts.append((label_sprite("6.8 TeV", POP, 34, GOLD), xl, y + 70, a))
    texts.append((label_sprite("6.8 TeV", POP, 34, CYAN), xr, y + 70, a))


SCENES = (scene_ring, scene_chain, scene_rf, scene_mag, scene_twist, scene_race, scene_tease)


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

