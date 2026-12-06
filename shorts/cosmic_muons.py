#!/usr/bin/env python3
"""These particles should be dead: cosmic-ray muons and time dilation.
Muons are made when cosmic rays hit the atmosphere, typically about 15 km up (PDG Review of Particle Physics, Cosmic rays);
mean lifetime 2.2 microseconds (PDG), so even at light speed about 660 m (Big Think, "How to prove Einstein's relativity in
the palm of your hand"). At sea level about 1 muon per cm^2 per minute crosses a horizontal surface (PDG), about one per
second through an open palm (Big Think). Mean energy at the ground about 4 GeV (PDG): gamma about 38, speed over 99.9% of c;
to cross 15 km a muon needs gamma of at least about 23, so its clock runs dozens of times slower than ours.
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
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
    (0.0, 4.0, None, "These particles | *should be dead*"),
    (4.0, 9.0, "COSMIC RAYS", "Muons, born | about *15 km* up"),
    (9.0, 14.0, "A MUON'S LIFE", "About *2 millionths* | of a second"),
    (14.0, 19.0, "EVEN AT LIGHT SPEED", "Only *660 m,* | then it's gone"),
    (19.0, 24.0, "AT THE GROUND", "Yet *about 1 a second* | goes through your hand"),
    (24.0, 30.0, "EINSTEIN'S RELATIVITY", "Its clock runs | *dozens of times slower*"),
    (30.0, 35.0, None, "*Relativity,* | right through your hand"),
    (35.0, 39.0, "@question", "*Does it feel strange that time can slow down?*"),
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
RAIN = [(_rng.uniform(200, 880), _rng.uniform(0, 1), _rng.uniform(-0.12, 0.12)) for _ in range(14)]
SHOWER = [(_rng.uniform(-0.35, 0.35), _rng.uniform(0.85, 1.15)) for _ in range(9)]

T_SKY, T_LIFE, T_660, T_HAND, T_CLOCK, T_PAY, T_Q = 4.0, 9.0, 14.0, 19.0, 24.0, 30.0, 35.0
AX, YTOP, YGND = 170, 700, 1400            # altitude column: 15 km at YTOP, ground at YGND (to scale)
KM = (YGND - YTOP) / 15.0


def ykm(km):
    return YGND - km * KM


def poly(d, pts, col, a):
    if a <= 0.004:
        return
    d.d.polygon([v * S for p in pts for v in p], aggdraw.Brush(tuple(col[:3]), int(255 * clamp(a))))


def frame_bg(d, T):
    for x, y, r, b, ph in STARS:
        circ(d, x, y, r, fill=rgba(WHITE, b * (0.75 + 0.25 * math.sin(1.7 * T + ph))))


def flash(d, x, y, f, col=(255, 235, 190)):
    if f > 0.01:
        for r, al in ((80, 0.10), (48, 0.22), (26, 0.5)):
            circ(d, x, y, r * (0.6 + 0.6 * (1 - f)), fill=rgba(col, al * f))


def muon(d, x, y, a, vx=0.0, vy=1.0, tail=90):
    """A muon: bright cyan dot with a streak behind it."""
    for k, (w, al) in enumerate(((10, 0.12), (5, 0.35), (2.5, 0.9))):
        line(d, [(x - vx * tail, y - vy * tail), (x, y)], rgba(CYAN, al * a), w)
    circ(d, x, y, 14, fill=rgba(CYAN, 0.25 * a)); circ(d, x, y, 6.5, fill=rgba(WHITE, a))


def hand(d, cx, cy, a, sc=1.0):
    """A simple, generic open hand: one filled silhouette with a soft glow (illustration)."""
    if a <= 0.004:
        return
    for grow, col, al in ((14, CYAN, 0.10), (6, CYAN, 0.22), (0, (52, 68, 118), 0.95)):
        g = grow
        fill = rgba(col, al * a)
        for dx, dy, r, L in ((-75, -150, 25, 170), (-25, -190, 25, 210), (25, -182, 25, 200), (73, -145, 23, 165)):
            x = cx + dx * sc
            rect(d, x - (r * sc + g), cy + dy * sc, x + r * sc + g, cy + (dy + L) * sc, fill=fill)
            circ(d, x, cy + dy * sc, r * sc + g, fill=fill)
        for k in range(9):                          # thumb: a row of circles along a slanted line
            q = k / 8
            circ(d, cx + lerp(-80, -175, q) * sc, cy + lerp(90, -10, q) * sc, (30 - 6 * q) * sc + g, fill=fill)
        rect(d, cx - 100 * sc - g, cy - 40 * sc - g, cx + 98 * sc + g, cy + 150 * sc + g, fill=fill)
        circ(d, cx - 70 * sc, cy + 140 * sc, 30 * sc + g, fill=fill); circ(d, cx + 68 * sc, cy + 140 * sc, 30 * sc + g, fill=fill)
        rect(d, cx - 72 * sc - g, cy + 150 * sc, cx + 72 * sc + g, cy + 270 * sc, fill=fill)


def scene_hook(img, d, T, texts):
    """0 - 4: muons streaking down through a hand."""
    a = win(T, -1.0, T_SKY + 0.1, 0.2, 0.6)
    if a <= 0.004:
        return
    hand(d, 540, 1120, a)
    for x, ph, sl in RAIN:
        u = (T * 0.75 + ph) % 1.0
        y = lerp(640, 1520, u)
        muon(d, x + sl * (y - 1000), y, a * win(u, 0.0, 1.0, 0.08, 0.1), sl, 1.0, 110)
    texts.append((label_sprite("illustration", size=26, fill=GREY), 900, 1470, a))


def axis(d, texts, a):
    line(d, [(AX, YGND), (AX, YTOP - 20)], rgba(GREY, 0.8 * a), 3)
    for km in (0, 5, 10, 15):
        line(d, [(AX - 14, ykm(km)), (AX, ykm(km))], rgba(GREY, a), 3)
        texts.append((label_sprite(f"{km} km", size=28, fill=GREY), AX - 70, ykm(km), a))
    rect(d, AX + 10, YGND, 1000, YGND + 8, fill=rgba((90, 140, 90), 0.8 * a))
    texts.append((label_sprite("ground", size=26, fill=GREY), 930, YGND + 34, a))
    texts.append((label_sprite("altitude to scale", size=26, fill=GREY), 860, YTOP - 40, a))


def scene_sky(img, d, T, texts):
    """4 - 19: a cosmic ray makes muons 15 km up; a muon lives 2.2 microseconds: 660 m at light speed."""
    a = win(T, T_SKY, T_HAND + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    axis(d, texts, a)
    cx, cy = 560, ykm(15)
    t = T - T_SKY
    if t < 0.8:   # incoming cosmic ray (a proton from space)
        g = ss(t / 0.8)
        x, y = lerp(860, cx, g), lerp(560, cy, g)
        line(d, [(lerp(860, cx, max(0, g - 0.3)), lerp(560, cy, max(0, g - 0.3))), (x, y)], rgba(GOLD, 0.6 * a), 4)
        circ(d, x, y, 9, fill=rgba(GOLD, a))
    texts.append((label_sprite("cosmic ray from space", POP, 32, GOLD), 780, 620, a * win(T, T_SKY, T_LIFE, 0.3, 0.4)))
    flash(d, cx, cy, a * clamp(1 - (t - 0.8) / 0.7) if t > 0.8 else 0)
    # the shower of muons, shown during 4 - 9
    ash = a * win(T, T_SKY + 0.8, T_LIFE + 0.2, 0.2, 0.4)
    if ash > 0.01 and t > 0.8:
        for dx, sp in SHOWER:
            g = clamp((t - 0.8) * 0.18 * sp)
            y = lerp(cy, YGND, g); x = cx + dx * (y - cy)
            muon(d, x, y, ash, dx, 1.0, 60)
        texts.append((label_sprite("muons", POP, 38, CYAN), 700, ykm(11), ash))
    # one muon and its life: 9 - 19
    am = a * win(T, T_LIFE, T_HAND, 0.4, 0.4)
    if am > 0.01:
        tl = T - T_LIFE
        # clock icon
        ccx, ccy, R = 760, 1000, 80
        circ(d, ccx, ccy, R, fill=rgba((25, 32, 60), am), outline=rgba(WHITE, am), width=4)
        ang = -math.pi / 2 + 2 * math.pi * clamp(tl / 3.0)
        line(d, [(ccx, ccy), (ccx + 0.8 * R * math.cos(ang), ccy + 0.8 * R * math.sin(ang))], rgba(GOLD, am), 5)
        texts.append((label_sprite("lifetime: 2.2 millionths of a second", POP, 32, WHITE), 600, 1130, am))
        # muon falls 660 m (to scale), then decays
        if T < T_660:
            y = cy + 4 * math.sin(3 * T)
            muon(d, cx, y, am, 0, 1, 50)
        else:
            t6 = T - T_660
            g = ss(t6 / 1.6)
            y = cy + 0.66 * KM * g
            if t6 < 1.8:
                muon(d, cx, y, am, 0, 1, 30)
            else:
                flash(d, cx, cy + 0.66 * KM, am * clamp(1 - (t6 - 1.8) / 0.6), CYAN)
                texts.append((label_sprite("decays", POP, 30, CYAN), cx + 80, cy + 0.66 * KM, am))
            a6 = am * ss((t6 - 0.3) / 0.4)
            bx = cx - 50
            line(d, [(bx, cy), (bx - 14, cy), (bx - 14, cy + 0.66 * KM), (bx, cy + 0.66 * KM)], rgba(GOLD, a6), 3)
            texts.append((label_sprite("660 m", POP, 36, GOLD), bx - 80, cy + 0.33 * KM, a6))
            for k in range(int(cy + 0.66 * KM + 20), YGND - 10, 26):
                line(d, [(cx, k), (cx, k + 12)], rgba(GREY, 0.5 * a6), 2)
            texts.append((label_sprite("14 km still to go", POP, 32, GREY), cx + 150, ykm(3), a6))


def scene_hand(img, d, T, texts):
    """19 - 24: at the ground, about one muon a second goes through your hand."""
    a = win(T, T_HAND, T_CLOCK + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_HAND
    hand(d, 540, 1120, a)
    n = int(t / 1.0)
    u = (t % 1.0)
    y = lerp(640, 1520, u)
    muon(d, 560 + 0.05 * (y - 1000), y, a * win(u, 0, 1, 0.08, 0.1), 0.05, 1, 110)
    texts.append((label_sprite(f"muons so far: {n + 1 if u > 0.55 else n}", POP, 38, CYAN), 540, 1470, a))
    texts.append((label_sprite("illustration · about 1 per second", size=26, fill=GREY), 540, 1520, 0))


def clock(d, texts, cx, cy, R, ang, a, col, lab, sub):
    circ(d, cx, cy, R, fill=rgba((25, 32, 60), a), outline=rgba(col, a), width=5)
    for k in range(12):
        q = 2 * math.pi * k / 12
        line(d, [(cx + 0.82 * R * math.cos(q), cy + 0.82 * R * math.sin(q)), (cx + 0.94 * R * math.cos(q), cy + 0.94 * R * math.sin(q))], rgba(col, 0.7 * a), 3)
    line(d, [(cx, cy), (cx + 0.78 * R * math.cos(ang), cy + 0.78 * R * math.sin(ang))], rgba(col, a), 6)
    circ(d, cx, cy, 8, fill=rgba(col, a))
    texts.append((label_sprite(lab, POP, 36, col), cx, cy + R + 50, a))
    texts.append((label_sprite(sub, size=28, fill=GREY), cx, cy + R + 95, a))


def scene_clock(img, d, T, texts):
    """24 - 30: our clock versus the muon's clock (slowed; rate illustrative)."""
    a = win(T, T_CLOCK, T_PAY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_CLOCK
    clock(d, texts, 310, 1010, 165, -math.pi / 2 + 2 * math.pi * t * 0.8, a, WHITE, "our clock", "")
    clock(d, texts, 770, 1010, 165, -math.pi / 2 + 2 * math.pi * t * 0.8 / 30, a, CYAN, "the muon's clock", "dozens of times slower")
    texts.append((label_sprite("speed: over 99.9% of light", POP, 34, GOLD), 540, 750, a))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 900, 1470, a))


def scene_pay(img, d, T, texts):
    """30 - 35: with slowed time, the muon crosses all 15 km to the ground."""
    a = win(T, T_PAY, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    axis(d, texts, a)
    t = T - T_PAY
    cx, cy = 560, ykm(15)
    hand(d, cx, YGND - 270 * 0.35, a, 0.35)
    g = ss((t - 0.3) / 2.6)
    y = lerp(cy, YGND - 120, g)
    for k in range(int(cy), int(y), 26):
        line(d, [(cx, k), (cx, k + 12)], rgba(CYAN, 0.45 * a), 3)
    if g < 0.999:
        muon(d, cx, y, a, 0, 1, 80)
    else:
        flash(d, cx, YGND - 120, a * clamp(1 - (t - 2.9) / 0.8), CYAN)
    texts.append((label_sprite("hand not to scale", size=26, fill=GREY), 560, YGND + 34, a))
    texts.append((label_sprite("15 km: it makes it", POP, 40, CYAN), 790, ykm(7.5), a * ss((t - 2.9) / 0.4)))


def scene_q(img, d, T, texts):
    """35 - end: the two clocks again, under the question."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    t = T - T_Q
    clock(d, texts, 310, 1060, 150, -math.pi / 2 + 2 * math.pi * t * 0.8, a, WHITE, "our clock", "")
    clock(d, texts, 770, 1060, 150, -math.pi / 2 + 2 * math.pi * (6 + t * 0.8) / 30, a, CYAN, "the muon's clock", "")


SCENES = (scene_hook, scene_sky, scene_hand, scene_clock, scene_pay, scene_q)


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

