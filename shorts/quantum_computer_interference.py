#!/usr/bin/env python3
"""Quantum computers don't try every answer at once: they make the wrong answers cancel out (interference).
A bit is 0 or 1; a qubit can be in a superposition of both, each possibility carrying an amplitude that behaves like a
wave and can be positive or negative. n qubits have 2^n possibilities (300 qubits: about 2 x 10^90, more than the
roughly 10^80 atoms in the observable universe). Measuring gives one answer at random, so an even superposition just
gives a random answer. A quantum algorithm choreographs interference so that for each wrong answer the contributions
cancel and for the right answer they reinforce (Scott Aaronson, Quanta Magazine, 8 June 2021; Popular Science).
Only helps for some problems with structure, e.g. factoring (Shor, 1994).
Standard output: 2160x3840 (4K vertical), 60 fps. Set PS_SCALE=1 PS_FPS=30 for a fast 1080p draft.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw

W, H, DUR = 1080, 1920, 45.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, "QUANTUM COMPUTERS", "They *don't* try | *every answer* at once"),
    (5.0, 11.0, "BIT VS QUBIT", "A bit is *0 or 1.* | A qubit can be *both*"),
    (11.0, 17.0, "MORE QUBITS", "*300 qubits:* more than | the atoms in the universe"),
    (17.0, 22.0, "THE CATCH", "Look, and you get | *one random answer*"),
    (22.0, 28.0, "THE TRICK", "Waves can *add up* | or *cancel out*"),
    (28.0, 34.0, None, "Wrong answers *cancel.* | The right one *grows*"),
    (34.0, 40.0, None, "It doesn't search. | Wrong answers *cancel*"),
    (40.0, 45.0, "@question", "*What would you ask* | *a quantum computer* | *to solve?*"),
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

VIOLET = (190, 140, 255)
GREEN = (120, 230, 150)

T_BIT, T_DBL, T_MEAS, T_INT, T_ALG, T_PAY, T_Q = 5.0, 11.0, 17.0, 22.0, 28.0, 34.0, 40.0
LABELS = [format(i, "03b") for i in range(8)]
RIGHT = 5                       # "101" plays the right answer in the illustration
BX0, BDX, BASE, BH, BW = 150, 100, 1270, 420, 64


def glowdot(d, x, y, r, col, a):
    for k, al in ((4.0, .06), (2.4, .14), (1.5, .3), (1.0, 1.0)):
        circ(d, x, y, r * k, fill=rgba(col if k > 1 else WHITE, al * a))


def wave(d, x0, x1, y, amp, k, ph, col, a, width=5, n=60):
    if a <= 0.004:
        return
    pts = [(lerp(x0, x1, i / n), y - amp * math.sin(k * lerp(0, x1 - x0, i / n) / 60 + ph)) for i in range(n + 1)]
    line(d, pts, rgba(col, a), width)


def bars(d, texts, amps, a, T, cols=None, dim=None, outline_right=False):
    """Eight answers as bars; height = how strongly that answer is present. A small wave rides on each top."""
    line(d, [(BX0 - 60, BASE), (BX0 + 7 * BDX + 60, BASE)], rgba(GREY, 0.6 * a), 3)
    for i, h in enumerate(amps):
        x = BX0 + i * BDX
        col = cols[i] if cols else CYAN
        al = a * (dim[i] if dim else 1.0)
        top = BASE - h * BH
        if h > 0.01:
            rect(d, x - BW / 2, top, x + BW / 2, BASE, fill=rgba(col, 0.55 * al))
            rect(d, x - BW / 2, top, x + BW / 2, top + 6, fill=rgba(WHITE, 0.8 * al))
            wave(d, x - BW / 2, x + BW / 2, top - 14, 8 * min(1.0, h * 2), 3.0, 5 * T + i, col, al, 4, 16)
        texts.append((label_sprite(LABELS[i], POP, 34, GOLD if (outline_right and i == RIGHT) else GREY), x, BASE + 40, al))


def power(texts, base, exp, path, size, col, cx, cy, a):
    """Text with a raised exponent ("10" + small "90"), centred on cx."""
    sb = label_sprite(base, path, size, col); se = label_sprite(exp, path, int(size * 0.62), col)
    w = (sb.width + se.width) / S
    texts.append((sb, cx - w / 2 + sb.width / S / 2, cy, a))
    texts.append((se, cx - w / 2 + sb.width / S + se.width / S / 2 - 6, cy - size * 0.38, a))


def scene_hook(img, d, T, texts):
    """0 - 5: the popular picture: every answer at once, all bars pulsing; then a red cross over it."""
    a = win(T, -1.0, T_BIT + 0.1, 0.2, 0.5)
    if a <= 0.004:
        return
    amps = [0.55 + 0.12 * math.sin(4 * T + 0.8 * i) for i in range(8)]
    bars(d, texts, amps, a, T)
    texts.append((label_sprite("the popular picture: every answer at once", size=32, fill=GREY), 520, 720, a))
    c = a * clamp((T - 1.3) / 0.4)
    if c > 0:
        x0, y0, x1, y1 = BX0 - 50, 790, BX0 + 7 * BDX + 50, 1300
        line(d, [(x0, y0), (x1, y1)], rgba(RED, 0.85 * c), 16)
        line(d, [(x1, y0), (x0, y1)], rgba(RED, 0.85 * c), 16)
        texts.append((label_sprite("MYTH", POP, 60, RED), 520, 1420, c))


def scene_bit(img, d, T, texts):
    """5 - 11: a bit sits at 0 or 1; a qubit has a wave on 0 and a wave on 1 at the same time."""
    a = win(T, T_BIT, T_DBL + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_BIT
    y0, y1 = 930, 1180
    # bit
    bx = 250
    rect(d, bx - 110, 820, bx + 110, 1290, outline=rgba(GREY, 0.6 * a), width=3)
    for yy, lab in ((y0, "0"), (y1, "1")):
        circ(d, bx, yy, 46, outline=rgba(GREY, 0.7 * a), width=3)
        texts.append((label_sprite(lab, POP, 40, GREY), bx - 80, yy, a))
    s = ss((math.sin(t * 2.2) + 1) / 2 * 1.6 - 0.3)
    glowdot(d, bx, lerp(y0, y1, s), 26, GOLD, a)
    texts.append((label_sprite("bit", POP, 44, GOLD), bx, 760, a))
    texts.append((label_sprite("0 or 1", size=30, fill=GREY), bx, 1340, a))
    # qubit
    qx0, qx1 = 520, 930
    rect(d, qx0 - 20, 820, qx1 + 20, 1290, outline=rgba(GREY, 0.6 * a), width=3)
    for yy, lab, ph in ((y0, "0", 0.0), (y1, "1", 1.3)):
        wave(d, qx0 + 60, qx1 - 10, yy, 46, 2.2, -4 * T + ph, CYAN, a, 6)
        texts.append((label_sprite(lab, POP, 40, CYAN), qx0 + 25, yy, a))
    texts.append((label_sprite("qubit", POP, 44, CYAN), 725, 760, a))
    texts.append((label_sprite("0 and 1, each a wave", size=30, fill=GREY), 725, 1340, a))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 540, 1450, a))


def scene_double(img, d, T, texts):
    """11 - 17: each extra qubit doubles the possibilities: 2, 4, 8 ... 256 dots, then the 300-qubit number."""
    a = win(T, T_DBL, T_MEAS + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_DBL
    n = 1 + min(7, int(max(0.0, t - 0.3) / 0.42))
    k = 2 ** n
    for j in range(k):
        cx, cy = 175 + (j % 16) * 40, 760 + (j // 16) * 38
        pop = 1.0 if j < k // 2 else clamp((t - 0.3 - (n - 1) * 0.42) / 0.25)
        circ(d, cx, cy, 11 * (0.5 + 0.5 * pop), fill=rgba(CYAN if j < k // 2 else GOLD, a * (0.5 + 0.5 * pop)))
    big = clamp((t - 3.5) / 0.5)
    texts.append((label_sprite(f"{n} qubit{'s' if n > 1 else ''}: {k} possibilities", POP, 40, WHITE), 500, 1390,
                  a * (1 - big)))
    if big > 0:
        power(texts, "300 qubits: about 2 × 10", "90", POP, 42, GOLD, 500, 1385, a * big)
        power(texts, "atoms in the observable universe: about 10", "80", INT, 30, GREY, 500, 1440, a * big)


SEQ = (2, 7, 0, 3)


def scene_measure(img, d, T, texts):
    """17 - 22: measuring the even mix gives one random answer each time, usually wrong."""
    a = win(T, T_MEAS, T_INT + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_MEAS
    k = int(max(0.0, t - 0.5) / 1.15)
    ph = (max(0.0, t - 0.5) % 1.15)
    on = t > 0.5
    pick = SEQ[k % len(SEQ)]
    amps = [0.5] * 8
    dim = [1.0] * 8
    if on:
        dim = [0.25 if i != pick else 1.0 for i in range(8)]
        amps = [0.5 if i != pick else 0.5 + 0.35 * ss(ph / 0.25) for i in range(8)]
    bars(d, texts, amps, a, T, cols=[WHITE if (on and i == pick) else CYAN for i in range(8)], dim=dim, outline_right=True)
    texts.append((label_sprite("right answer", size=28, fill=GOLD), BX0 + RIGHT * BDX, BASE + 85, a))
    if on:
        fl = clamp(1 - ph / 0.35)
        if fl > 0:
            glowdot(d, BX0 + pick * BDX, BASE - 0.85 * BH - 100, 30 * fl, WHITE, a * fl)
        texts.append((label_sprite(f"you look: {LABELS[pick]}", POP, 44, WHITE), 520, 720, a))
        texts.append((label_sprite("wrong", POP, 36, RED), BX0 + pick * BDX, BASE - 0.85 * BH - 50, a * clamp(ph / 0.3)))


def scene_interf(img, d, T, texts):
    """22 - 28: two waves in step add up; two waves out of step cancel."""
    a = win(T, T_INT, T_ALG + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_INT
    ph = -3.5 * T
    for x0, x1, shift, lab, col in ((80, 470, 0.0, "add up", GOLD), (570, 950, math.pi, "cancel out", RED)):
        wave(d, x0, x1, 820, 40, 2.0, ph, CYAN, a, 5)
        wave(d, x0, x1, 960, 40, 2.0, ph + shift, VIOLET, a, 5)
        texts.append((label_sprite("+", POP, 50, GREY), (x0 + x1) / 2, 890, a))
        texts.append((label_sprite("=", POP, 50, GREY), (x0 + x1) / 2, 1060, a))
        g = clamp((t - 0.6) / 0.6)
        amp = 80 if shift == 0 else 0
        wave(d, x0, x1, 1180, amp * g + 40 * (1 - g) * (1 if shift == 0 else 1 - g), 2.0, ph, col if g > 0.5 else WHITE, a * max(0.4, g), 7)
        texts.append((label_sprite(lab, POP, 44, col), (x0 + x1) / 2, 1320, a * g))


def scene_alg(img, d, T, texts):
    """28 - 34: the program makes the wrong answers' waves cancel and the right answer grow."""
    a = win(T, T_ALG, T_PAY + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_ALG
    g = ss((t - 0.4) / 4.0)
    amps = []
    for i in range(8):
        if i == RIGHT:
            amps.append(lerp(0.5, 0.95, g))
        else:
            amps.append(max(0.0, 0.5 * (1 - g) * (0.75 + 0.25 * math.cos(6 * t + i))))
    cols = [GOLD if (i == RIGHT and g > 0.3) else CYAN for i in range(8)]
    bars(d, texts, amps, a, T, cols=cols)
    texts.append((label_sprite("right answer grows", POP, 38, GOLD), BX0 + RIGHT * BDX - 60, BASE - amps[RIGHT] * BH - 70, a * clamp((t - 1.2) / 0.5)))
    texts.append((label_sprite("wrong answers cancel", POP, 34, CYAN), 400, 1400, a * clamp((t - 0.8) / 0.5)))
    texts.append((label_sprite("illustration", size=26, fill=GREY), 900, 1450, a))


def scene_pay(img, d, T, texts):
    """34 - 40: now looking gives the right answer; only for problems with the right structure."""
    a = win(T, T_PAY, T_Q + 0.1, 0.5, 0.45)
    if a <= 0.004:
        return
    t = T - T_PAY
    amps = [0.95 if i == RIGHT else 0.0 for i in range(8)]
    bars(d, texts, amps, a, T, cols=[GOLD] * 8)
    ph = (max(0.0, t - 0.4) % 1.3)
    fl = clamp(1 - ph / 0.35) if t > 0.4 else 0
    if fl > 0:
        glowdot(d, BX0 + RIGHT * BDX, BASE - 0.95 * BH - 45, 30 * fl, GOLD, a * fl)
    texts.append((label_sprite("you look: 101", POP, 44, GOLD), 520, 720, a * clamp((t - 0.4) / 0.3)))
    texts.append((label_sprite("for problems with hidden structure,", size=30, fill=GREY), 520, 1395, a))
    texts.append((label_sprite("like factoring huge numbers (Shor, 1994)", size=30, fill=GREY), 520, 1435, a))


def scene_q(img, d, T, texts):
    """40 - end: calm drifting waves for the viewer question."""
    a = win(T, T_Q, DUR + 5, 0.6, 0.1)
    if a <= 0.004:
        return
    for j, (yy, col, sp) in enumerate(((900, CYAN, 1.2), (1050, GOLD, -0.9), (1200, VIOLET, 0.7))):
        wave(d, 60, 960, yy, 50, 1.4 + 0.3 * j, sp * T + j, col, 0.55 * a, 5, 90)


SCENES = (scene_hook, scene_bit, scene_double, scene_measure, scene_interf, scene_alg, scene_pay, scene_q)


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

