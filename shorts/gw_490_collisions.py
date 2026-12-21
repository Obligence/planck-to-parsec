#!/usr/bin/env python3
"""490 gravitational-wave signals. Planck to Parsec #34.
GWTC-6.0 (LIGO-Virgo-KAGRA, December 2026): 100 new signals, 490 in total since 2015 (candidates at least 50% likely
astrophysical). Nearly 80% from observing run O4 (May 2023 - November 2025). Loudest new one: GW250207, about 35 and 30
solar masses, about 200 Mpc (650 million light-years). The preprints are not yet peer reviewed.
Sources: aei.mpg.de, ligo.org science summary, caltech.edu.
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
    (0.0, 4.0, "GRAVITATIONAL WAVES", "490 collisions. | *All heard from Earth.*"),
    (4.0, 8.5, "NOT WITH EARS", "*Lasers* feel space | *stretch and squeeze*"),
    (8.5, 13.0, "MOSTLY", "Two *black holes* spiral in | and *merge*"),
    (13.0, 18.0, "AT EARTH", "Our mirrors move | *less than a proton's width*"),
    (18.0, 24.5, "LOUDEST NEW ONE", "*35 and 30 Suns,* | *650 million* | light-years away"),
    (24.5, 30.0, "DECEMBER 2026", "*100 new signals* from the | longest listening run yet"),
    (30.0, 37.0, "BEFORE 2015: NONE", "Now they arrive | *every few days*"),
    (37.0, 41.0, "@question", "*What do you imagine* | *a black hole sounds like?*"),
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


def glowdot(d, x, y, r, col, a):
    for k, al in ((3.2, .07), (1.9, .18), (1.0, 1.0)):
        circ(d, x, y, r * k, fill=rgba(col, al * a))


T_LAS, T_BH, T_PRO, T_LOUD, T_NEW, T_FEW, T_Q = 4.0, 8.5, 13.0, 18.0, 24.5, 30.0, 37.0
_rng = np.random.default_rng(34)
# 490 dots, one per signal, on a sunflower spiral
NS = 490
_k = np.arange(NS)
DX = 540 + 17.3 * np.sqrt(_k + 0.5) * np.cos(_k * 2.39996)
DY = 1070 + 17.3 * np.sqrt(_k + 0.5) * np.sin(_k * 2.39996)
ORD = _rng.permutation(NS)
PH = _rng.uniform(0, 6.28, NS)


def field(d, T, a, gold_from=None, gold_frac=1.0, ripples=True):
    """490 dots. gold_from: dots with index >= gold_from turn gold (the new ones)."""
    for i in range(NS):
        tw = 0.75 + 0.25 * math.sin(3.0 * T + PH[i])
        col = CYAN
        if gold_from is not None and i >= gold_from and (i - gold_from) < gold_frac * (NS - gold_from):
            col = GOLD
        circ(d, DX[i], DY[i], 5.2, fill=rgba(col, a * tw))
    if ripples:
        for k in range(9):
            u = (T * 0.8 + k / 9) % 1.0
            j = ORD[(int(T * 0.8 + k / 9) * 9 + k) % NS]
            circ(d, DX[j], DY[j], 6 + 85 * u, outline=rgba(WHITE, 0.75 * a * (1 - u)), width=3)


def black_hole(d, x, y, r, a=1.0, ring=5.0):
    for k, al in ((3.2, .10), (2.2, .18), (1.5, .30)):
        circ(d, x, y, r + ring * k * 1.6, outline=rgba((255, 150, 70), al * a), width=ring * 1.4)
    circ(d, x, y, r + ring * .8, fill=rgba((0, 0, 0), a), outline=rgba((255, 190, 110), a), width=ring)


def scene_hook(img, d, T, texts):
    a = win(T, -1.0, T_LAS + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    field(d, T, a)
    texts.append((label_sprite("one dot = one signal", size=32, fill=GREY), 540, 1480, a))


def scene_laser(img, d, T, texts):
    a = win(T, T_LAS, T_BH + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    cx, cy, L = 320, 1330, 520
    g = math.sin(2 * math.pi * 0.9 * (T - T_LAS))
    Lx, Ly = L + 36 * g, L - 36 * g
    for k in range(5):   # incoming ripples
        u = (T * 0.45 + k / 5) % 1.0
        circ(d, 1050, 650, 120 + 800 * u, outline=rgba(CYAN, 0.35 * a * (1 - u)), width=5)
    beam = rgba(RED, 0.95 * a)
    line(d, [(130, cy), (cx, cy), (cx + Lx, cy)], beam, 6)
    line(d, [(cx, cy - Ly), (cx, cy + 120)], beam, 6)
    for k in range(2):
        s = (T * 0.9 + 0.5 * k) % 1.0; tri = 1 - abs(2 * s - 1)
        circ(d, cx + Lx * tri, cy, 10, fill=rgba((255, 225, 230), a))
        circ(d, cx, cy - Ly * tri, 10, fill=rgba((255, 225, 230), a))
    rect(d, 80, cy - 34, 145, cy + 34, fill=rgba((40, 48, 80), a), outline=rgba(GREY, a), width=3)
    line(d, [(cx - 30, cy + 30), (cx + 30, cy - 30)], rgba(CYAN, a), 6)
    rect(d, cx - 46, cy - Ly - 14, cx + 46, cy - Ly, fill=rgba(CYAN, a))
    rect(d, cx + Lx, cy - 46, cx + Lx + 14, cy + 46, fill=rgba(CYAN, a))
    circ(d, cx, cy + 145, 26, fill=rgba((255, 230, 150), (0.25 + 0.75 * abs(g)) * a), outline=rgba(GOLD, a), width=4)
    texts.append((label_sprite("mirror", size=30, fill=GREY), cx + 110, cy - Ly - 8, a))
    texts.append((label_sprite("mirror", size=30, fill=GREY), cx + Lx - 20, cy - 82, a))
    texts.append((label_sprite("laser", size=30, fill=GREY), 112, cy + 70, a))
    texts.append((label_sprite("4 km", POP, 44, WHITE), cx + L / 2, cy + 70, a))
    texts.append((label_sprite("motion hugely exaggerated", size=28, fill=GREY), 620, 1000, a))


def inspiral(d, T, t0, tm, cx, cy, R0, r1, r2, a):
    """Two holes spiral from t0 and merge at tm, with spiral waves."""
    def ph(t):
        u = max(0.0, min(t - t0, tm - t0)); D = tm - t0
        return 2.2 * u + 7.0 * D * (u / D) ** 4 / 4 + (t - tm if t > tm else 0) * 9.2
    for arm in (0, 1):
        pts = []
        for i in range(120):
            rho = 60 + i * 4.2
            tr = T - rho / 380.0
            ang = ph(tr) + arm * math.pi
            pts.append((cx + rho * math.cos(ang), cy + rho * math.sin(ang), rho, tr))
        for i in range(0, 108, 8):
            seg = pts[i:i + 10]
            if seg[0][3] > tm or seg[-1][3] < t0 - 1.5:
                continue
            al = 0.75 * a * (1 - seg[0][2] / 580)
            line(d, [(p[0], p[1]) for p in seg], rgba(CYAN, al), 6)
    if T < tm:
        u = clamp((T - t0) / (tm - t0))
        R = R0 * (1 - u) ** 0.35 + 30
        ang = ph(T)
        black_hole(d, cx + R * math.cos(ang), cy + R * math.sin(ang), r1, a)
        black_hole(d, cx - R * math.cos(ang), cy - R * math.sin(ang), r2, a)
    else:
        dt = T - tm
        for k in range(4):
            R = 380 * (dt - 0.2 * k)
            if 0 < R < 560:
                circ(d, cx, cy, R, outline=rgba((200, 245, 255), 0.9 * a * 0.65 ** k * (1 - R / 560)), width=10 - 2 * k)
        black_hole(d, cx, cy, r1 + 0.45 * r2, a)
        if dt < 0.8:
            circ(d, cx, cy, 90 + 500 * dt, fill=rgba(WHITE, 0.7 * a * math.exp(-dt / 0.18)))


def scene_merge(img, d, T, texts):
    a = win(T, T_BH, T_PRO + 0.1, 0.4, 0.45)
    if a <= 0.004:
        return
    inspiral(d, T, T_BH - 0.3, T_BH + 3.0, 540, 1070, 220, 60, 50, a)
    texts.append((label_sprite("illustration", size=28, fill=GREY), 540, 1470, a))


def scene_proton(img, d, T, texts):
    a = win(T, T_PRO, T_LOUD + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_PRO
    px, py, R = 540, 1010, 270
    for k in range(14, 0, -1):
        f = k / 14
        circ(d, px, py, R * f, fill=rgba((int(255 - 90 * f), int(225 - 180 * f), int(160 - 130 * f)), a))
    for k, col in enumerate((CYAN, GOLD, WHITE)):
        ang = 2.0 * T + k * 2.09
        glowdot(d, px + 120 * math.cos(ang), py + 120 * math.sin(ang), 20, col, a)
    texts.append((label_sprite("one proton", POP, 48, WHITE), px, py - R - 50, a))
    by = 1370
    line(d, [(px - R, by), (px + R, by)], rgba(WHITE, a), 4)
    for x in (px - R, px + R):
        line(d, [(x, by - 18), (x, by + 18)], rgba(WHITE, a), 4)
    b = a * clamp((t - 1.0) / 0.4)
    sh = 2.0 * math.sin(2 * math.pi * 1.5 * T)
    line(d, [(px + sh, by - 34), (px + sh, by + 34)], rgba(CYAN, b), 3)
    texts.append((label_sprite("the mirrors move less than this width", size=34, fill=CYAN), px, by + 72, b))


def scene_loud(img, d, T, texts):
    a = win(T, T_LOUD, T_NEW + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_LOUD
    tm = T_LOUD + 3.6
    inspiral(d, T, T_LOUD - 0.3, tm, 540, 940, 210, 58, 52, a)
    if T < tm:
        u = clamp((T - (T_LOUD - 0.3)) / (tm - T_LOUD + 0.3))
        texts.append((label_sprite("35 Suns", POP, 40, GOLD), 290, 720, a * (1 - u ** 6)))
        texts.append((label_sprite("30 Suns", POP, 40, GOLD), 790, 1190, a * (1 - u ** 6)))
    glowdot(d, 540, 1350, 22, (80, 160, 255), a)
    texts.append((label_sprite("Earth", size=30, fill=GREY), 640, 1350, a))
    for k in range(12):
        circ(d, 540, 1080 + k * 20, 3, fill=rgba(GREY, 0.6 * a))
    texts.append((label_sprite("GW250207 · 650 million light-years", size=34, fill=WHITE), 540, 1430, a * clamp((t - 1.0) / 0.4)))
    texts.append((label_sprite("illustration, not to scale", size=26, fill=GREY), 540, 1480, a))


def scene_new(img, d, T, texts):
    a = win(T, T_NEW, T_FEW + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_NEW
    field(d, T, a, gold_from=390, gold_frac=ss((t - 0.5) / 1.8), ripples=False)
    texts.append((label_sprite("390 before", POP, 36, CYAN), 300, 1500, a))
    texts.append((label_sprite("+100 new", POP, 36, GOLD), 780, 1500, a * clamp((t - 0.8) / 0.4)))


_FX = _rng.uniform(90, 940, 40); _FY = _rng.uniform(720, 1420, 40)


def scene_few(img, d, T, texts):
    a = win(T, T_FEW, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_FEW
    if t < 2.6:   # silence: a single dot waiting
        b = a * (1 - clamp((t - 2.2) / 0.4))
        glowdot(d, 540, 1070, 8, GREY, b)
        texts.append((label_sprite("silence", size=36, fill=GREY), 540, 1150, b))
    else:
        u0 = t - 2.6
        for k in range(min(40, int(u0 * 7) + 1)):
            age = u0 - k / 7
            u = (age / 1.6) % 1.0
            glowdot(d, _FX[k], _FY[k], 7, GOLD if k % 4 == 0 else CYAN, a)
            circ(d, _FX[k], _FY[k], 10 + 120 * u, outline=rgba(WHITE, 0.6 * a * (1 - u)), width=3)
        texts.append((label_sprite("observing run of 2025: about one every 2 days", size=28, fill=GREY), 520, 1480, a))


def scene_q(img, d, T, texts):
    a = win(T, T_Q, DUR + 5, 0.5, 0.1)
    if a <= 0.004:
        return
    for k in range(6):
        u = (T * 0.5 + k / 6) % 1.0
        circ(d, 540, 1100, 90 + 380 * u, outline=rgba(CYAN, 0.7 * a * (1 - u)), width=6)
    black_hole(d, 540, 1100, 85, a, ring=8)


SCENES = (scene_hook, scene_laser, scene_merge, scene_proton, scene_loud, scene_new, scene_few, scene_q)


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

