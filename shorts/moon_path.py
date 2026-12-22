#!/usr/bin/env python3
"""The Moon's path around Earth, and why. Planck to Parsec #35.
Sun's pull on the Moon is about 2.2 times Earth's ((Msun/Mearth) x (384,400 km / 149.6 million km)^2).
Mean perigee 363,300 km, apogee 405,500 km; the line of apsides turns once in about 8.85 years (NASA Moon fact sheet).
Seen from the Sun the Moon's path is always concave toward the Sun (no loops).
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 43.0            # layout units; output is W*S x H*S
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
    (0.0, 4.5, "THE MOON", "The Sun pulls the Moon | *harder than Earth does*"),
    (4.5, 10.0, "AROUND EARTH", "An *oval:* closer | on one side"),
    (10.0, 15.5, "AND IT TURNS", "The path *never* | *quite repeats*"),
    (15.5, 21.5, "WHY A CIRCLE?", "Always *falling,* | always *missing*"),
    (21.5, 28.0, "WHY NOT STOLEN?", "Earth and Moon fall | around the Sun *together*"),
    (28.0, 35.0, "SEEN FROM THE SUN", "*No loops.* | It always curves inward"),
    (35.0, 39.0, None, "It circles Earth while | *both circle the Sun*"),
    (39.0, 43.0, "@question", "*Did you think* | *the Moon's path* | *had loops?*"),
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



T_OVAL, T_TURN, T_FALL, T_TOG, T_SUNV, T_PAY, T_Q = 4.5, 10.0, 15.5, 21.5, 28.0, 35.0, 39.0


def glowdot(d, x, y, r, col, a):
    for k, al in ((2.6, .08), (1.6, .2), (1.0, 1.0)):
        circ(d, x, y, r * k, fill=rgba(col, al * a))


def earth(d, x, y, r, a):
    glowdot(d, x, y, r, (70, 140, 240), a)
    circ(d, x - r * .25, y - r * .2, r * .35, fill=rgba((90, 190, 120), a))


def moon(d, x, y, r, a):
    glowdot(d, x, y, r, (200, 205, 215), a)
    circ(d, x + r * .3, y + r * .1, r * .25, fill=rgba((150, 155, 170), a))


def sun(d, x, y, r, a):
    glowdot(d, x, y, r, (255, 185, 60), a)


def arrow(d, x0, y0, x1, y1, col, a, w=10):
    if a <= 0.004:
        return
    an = math.atan2(y1 - y0, x1 - x0)
    line(d, [(x0, y0), (x1 - 14 * math.cos(an), y1 - 14 * math.sin(an))], rgba(col, a), w)
    for s in (-1, 1):
        line(d, [(x1, y1), (x1 - 30 * math.cos(an + s * .5), y1 - 30 * math.sin(an + s * .5))], rgba(col, a), w)


def kepler(M, e):
    E = M
    for _ in range(6):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    return E


def orbit_pt(cx, cy, A, e, E, rot):
    x = A * (math.cos(E) - e); y = A * math.sqrt(1 - e * e) * math.sin(E)
    c, s = math.cos(rot), math.sin(rot)
    return (cx + x * c - y * s, cy + x * s + y * c)


def path(d, pts, col, a, w=4):
    if a > 0.004 and len(pts) > 1:
        line(d, pts, rgba(col, a), w)


def dashed(d, p0, p1, col, a, n=14, w=4):
    for i in range(n):
        u0, u1 = i / n, (i + .55) / n
        line(d, [(lerp(p0[0], p1[0], u0), lerp(p0[1], p1[1], u0)), (lerp(p0[0], p1[0], u1), lerp(p0[1], p1[1], u1))], rgba(col, a), w)


def scene_hook(img, d, T, texts):
    a = win(T, -1.0, T_OVAL + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    sun(d, -40, 1070, 190, a)
    ex, ey = 760, 1070
    ang = -2.0 + 0.55 * T
    mx, my = ex + 170 * math.cos(ang), ey + 170 * math.sin(ang)
    circ(d, ex, ey, 170, outline=rgba(GREY, 0.3 * a), width=3)
    earth(d, ex, ey, 52, a)
    us = math.atan2(1070 - my, -40 - mx); ue = math.atan2(ey - my, ex - mx)
    arrow(d, mx, my, mx + 286 * math.cos(us), my + 286 * math.sin(us), GOLD, a, 12)
    arrow(d, mx, my, mx + 130 * math.cos(ue), my + 130 * math.sin(ue), CYAN, a, 12)
    moon(d, mx, my, 26, a)
    texts.append((label_sprite("Sun's pull: about 2×", POP, 40, GOLD), 450, 1370, a))
    texts.append((label_sprite("Earth's pull: 1×", POP, 40, CYAN), 450, 1430, a))
    texts.append((label_sprite("not to scale", size=26, fill=GREY), 800, 1480, a))


def scene_oval(img, d, T, texts):
    a = win(T, T_OVAL, T_TURN + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    cx, cy, A, e = 560, 1070, 340, 0.3
    path(d, [orbit_pt(cx, cy, A, e, i / 120 * 2 * math.pi, 0) for i in range(121)], CYAN, 0.8 * a)
    earth(d, cx, cy, 58, a)
    mx, my = orbit_pt(cx, cy, A, e, kepler(1.5 * (T - T_OVAL), e), 0)
    line(d, [(cx, cy), (mx, my)], rgba(GREY, 0.35 * a), 3)
    moon(d, mx, my, 30, a)
    texts.append((label_sprite("closest", POP, 34, GOLD), 770, 1440, a))
    texts.append((label_sprite("about 363,000 km", size=30, fill=WHITE), 750, 1485, a))
    texts.append((label_sprite("farthest", POP, 34, CYAN), 260, 1440, a))
    texts.append((label_sprite("about 405,000 km", size=30, fill=WHITE), 280, 1485, a))
    texts.append((label_sprite("oval exaggerated", size=26, fill=GREY), 540, 690, a))


def scene_turn(img, d, T, texts):
    a = win(T, T_TURN, T_FALL + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_TURN
    cx, cy, A, e = 540, 1060, 290, 0.33
    w, wr = 4.2, 0.42
    n = int(t * 60) + 2
    pts = [orbit_pt(cx, cy, A, e, kepler(w * t * i / (n - 1), e), wr * t * i / (n - 1)) for i in range(n)]
    path(d, pts, CYAN, 0.6 * a, 3)
    earth(d, cx, cy, 52, a)
    moon(d, pts[-1][0], pts[-1][1], 26, a)
    texts.append((label_sprite("the oval turns once in about 8.85 years", size=32, fill=GOLD), 540, 1465, a * clamp((t - 0.8) / 0.4)))
    texts.append((label_sprite("speed and shape exaggerated", size=26, fill=GREY), 540, 690, a))


def scene_fall(img, d, T, texts):
    a = win(T, T_FALL, T_TOG + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_FALL
    cx, cy, R = 500, 1150, 300
    circ(d, cx, cy, R, outline=rgba(CYAN, 0.5 * a), width=4)
    earth(d, cx, cy, 70, a)
    ang = -math.pi / 2 + 0.8 * t
    mx, my = cx + R * math.cos(ang), cy + R * math.sin(ang)
    tx, ty = -math.sin(ang), math.cos(ang)
    dashed(d, (mx, my), (mx + 260 * tx, my + 260 * ty), GREY, 0.8 * a)
    arrow(d, mx, my, mx + 150 * tx, my + 150 * ty, WHITE, a, 8)
    arrow(d, mx, my, mx - 140 * math.cos(ang), my - 140 * math.sin(ang), CYAN, a, 10)
    moon(d, mx, my, 34, a)
    texts.append((label_sprite("sideways speed: about 1 km every second", size=30, fill=WHITE), 540, 690, a))
    texts.append((label_sprite("gravity bends the path", POP, 34, CYAN), 540, 745, a * clamp((t - 1.0) / 0.4)))


def scene_together(img, d, T, texts):
    a = win(T, T_TOG, T_SUNV + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_TOG
    sun(d, 540, 760, 100, a)
    ex, ey = 540 + 30 * math.sin(0.4 * t), 1250
    ang = 0.9 * t
    mx, my = ex + 190 * math.cos(ang), ey + 110 * math.sin(ang)
    path(d, [(ex + 190 * math.cos(i / 60 * 6.2832), ey + 110 * math.sin(i / 60 * 6.2832)) for i in range(61)], GREY, 0.35 * a, 3)
    for x, y in ((ex, ey), (mx, my)):
        an = math.atan2(760 - y, 540 - x)
        arrow(d, x, y, x + 190 * math.cos(an), y + 190 * math.sin(an), GOLD, a * clamp((t - 0.5) / 0.4), 10)
    earth(d, ex, ey, 62, a)
    moon(d, mx, my, 28, a)
    texts.append((label_sprite("the Sun pulls both, almost equally", POP, 32, GOLD), 540, 1440, a * clamp((t - 1.0) / 0.4)))
    texts.append((label_sprite("not to scale", size=26, fill=GREY), 850, 700, a))


def scene_sunview(img, d, T, texts):
    a = win(T, T_SUNV, T_PAY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_SUNV
    if t < 2.8:   # what many people picture: loops
        b = a * (1 - clamp((t - 2.4) / 0.4))
        n = int(clamp(t / 1.6) * 300) + 2
        pts = []
        for i in range(n):
            u = i / 299 * 3 * 2 * math.pi
            pts.append((140 + 800 * i / 299 - 95 * math.sin(u * 1.0) , 1080 - 120 * math.cos(u)))
        path(d, pts, GREY, b, 6)
        x = clamp((t - 1.6) / 0.3)
        line(d, [(380, 900), (700, 1260)], rgba(RED, b * x), 14)
        line(d, [(700, 900), (380, 1260)], rgba(RED, b * x), 14)
        texts.append((label_sprite("loops like this? no", POP, 36, RED), 540, 1380, b * x))
    else:         # true shape: wobble of 1 part in 390, 12.4 months per year
        u = t - 2.8
        cx, cy, R = 540, 1070, 370
        n = int(clamp(u / 2.6) * 400) + 2
        pts = []
        for i in range(n):
            th = -math.pi / 2 + 2 * math.pi * i / 399
            r = R * (1 + 0.00257 * math.cos(12.37 * th))
            pts.append((cx + r * math.cos(th), cy + r * math.sin(th)))
        sun(d, cx, cy, 70, a)
        path(d, pts, WHITE, a, 6)
        moon(d, pts[-1][0], pts[-1][1], 16, a)
        texts.append((label_sprite("the Moon's real path over one year", POP, 32, WHITE), 540, 1500, a))
        texts.append((label_sprite("orbit shape to scale, bodies enlarged", size=26, fill=GREY), 540, 660, a))


def scene_pay(img, d, T, texts):
    a = win(T, T_PAY, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_PAY
    cx, cy, R = 540, 1070, 310
    circ(d, cx, cy, R, outline=rgba(GREY, 0.35 * a), width=3)
    sun(d, cx, cy, 80, a)
    ang = -1.8 + 0.45 * t
    ex, ey = cx + R * math.cos(ang), cy + R * math.sin(ang)
    circ(d, ex, ey, 90, outline=rgba(CYAN, 0.5 * a), width=3)
    earth(d, ex, ey, 38, a)
    moon(d, ex + 90 * math.cos(3.6 * t), ey + 90 * math.sin(3.6 * t), 18, a)
    texts.append((label_sprite("not to scale", size=26, fill=GREY), 540, 1490, a))


def scene_q(img, d, T, texts):
    a = win(T, T_Q, DUR + 5, 0.5, 0.1)
    if a <= 0.004:
        return
    pts = [(90 + i * 9, 1150 - 70 * math.sin(i / 100 * math.pi) + 8 * math.sin(i / 8 - 3 * T)) for i in range(101)]
    path(d, pts, CYAN, 0.7 * a, 5)
    u = (0.18 * T) % 1.0
    p = pts[int(u * 100)]
    moon(d, p[0], p[1], 60, a)


SCENES = (scene_hook, scene_oval, scene_turn, scene_fall, scene_together, scene_sunview, scene_pay, scene_q)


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

