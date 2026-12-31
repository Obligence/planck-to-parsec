#!/usr/bin/env python3
"""What you'd really see floating between two giant black holes. Planck to Parsec #43. One continuous first-person view.
Source: Britzen et al., "Detection of a second jet within the nuclear core of Mrk 501" (MNRAS 2026), MPIfR press release 7 April 2026:
  period about 121 days, separation 250 to 540 Earth-Sun distances, may merge in as little as 100 years; the second hole is inferred, not seen.
Our model pair sits inside that range: separation 450 au, period 121 days, so (Kepler) 8.3e8 Suns in all, 4.1e8 each, GM/c^2 = 4.1 au each.
  From the middle (225 au) each dark disc is 2 asin(5.196 x 4.1 / 225) = 10.8 degrees wide = 21 Moons (Moon 0.52 degrees).
  Tides across a 2 m body there: about 1e-11 m/s^2, so you feel nothing. Merger time (Peters 1964) 92 years, falling as separation^4.
What the eyes see (two_bh_render.py): every pixel is a light ray traced back past both holes from the exact middle.
  As the holes close in, their dark discs grow until only a strip of sky is left between them.
  Last seconds (after the merger, inside the new hole): the strip is squeezed to a line, as computed for falls into a single black hole
  (A. Hamilton, JILA: near the center the outside universe is squeezed into a thin, bright, blueshifted band). For a merger this is a simplification.
  Light falling in to you gains energy: frequency x 1 / sqrt(1 - 2U), U = sum of GM/(r c^2), so the last starlight turns blue and bright.
Units in the scenes: GM/c^2 of one hole = 1, so 450 au = 111. Gas and stars are simulated; time is sped up; stars are brightened.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw
import cv2
cv2.setNumThreads(1)
import two_bh_render as br

W, H, DUR = 1080, 1920, 51.0            # layout units; output is W*S x H*S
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
    (0.0, 5.0, None, "Two black holes. | *You're between them.*"),
    (5.0, 11.0, "IN FRONT OF YOU", "A hole | *in the sky*"),
    (11.0, 15.0, "BEHIND YOU", "*Another one*"),
    (15.0, 21.0, "YOU FEEL NOTHING", "But they are | *getting bigger*"),
    (21.0, 27.0, "FASTER AND FASTER", "They swing | *around you*"),
    (27.0, 33.0, "DARKNESS ON BOTH SIDES", "The universe is | *a strip of light*"),
    (33.0, 38.0, "THEY MERGE AROUND YOU", "The last light | *you'd ever see*"),
    (38.0, 46.0, "GALAXY MARKARIAN 501", "In as little as | *100 years*"),
    (46.0, 51.0, "@question", "*Next: the most* | *distant quasar*"),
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


# ---------- the pictures ----------
T_AHEAD, T_BACK, T_FEEL, T_UP, T_STRIP, T_CLOSE, T_GAL, T_END = [c[0] for c in CAPTIONS[1:]]
T_DARK = T_CLOSE + 4.4                                  # the last light goes out
BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "two_black_holes")
Q = 2.0 if S > 1 else 1.0                               # astronaut and glow are composed at Q x layout size
QW, QH = int(W * Q), int(H * Q)
TR = Q                                                  # the sky and the holes are drawn at full output size


def cached(name, fn):
    f = os.path.join(BUILD, name + ".npy")
    if not os.path.exists(f):
        os.makedirs(BUILD, exist_ok=True); t = f + f".{os.getpid()}.npy"; np.save(t, fn()); os.replace(t, f)
    return np.load(f, mmap_mode="r")


SKY = np.asarray(cached("sky5", br.make_sky)); NOISE = np.asarray(cached("noise3", br.make_noise))
N1 = np.array([.17, .10, 1.0]); N1 /= np.linalg.norm(N1); N2 = np.array([-.12, .20, 1.0]); N2 /= np.linalg.norm(N2)


def look(cam, tg, up=(0, 1, 0), roll=0.0):
    f = np.asarray(tg, float) - np.asarray(cam, float); f /= np.linalg.norm(f); x = np.cross(f, up); x /= np.linalg.norm(x); u = np.cross(x, f)
    c, s = math.cos(roll), math.sin(roll); return np.array([c * x + s * u, c * u - s * x, f])


def interp(T, k, v):
    """Smooth curve through key times."""
    from scipy.interpolate import PchipInterpolator
    return float(PchipInterpolator(k, v)(clamp(T, k[0], k[-1])))


_th = {}
def theta(T, k, rate, th0):
    """Orbit angle: the integral of a changing turning rate (radians per second)."""
    key = (tuple(k), tuple(rate), th0)
    if key not in _th:
        tt = np.linspace(k[0], k[-1], 1500); r = np.interp(tt, k, rate); _th[key] = tt, th0 + np.concatenate([[0], np.cumsum((r[1:] + r[:-1]) / 2 * np.diff(tt))])
    return float(np.interp(T, *_th[key]))


KD = ([T_AHEAD, T_BACK, T_FEEL, T_UP, T_STRIP, T_CLOSE, T_CLOSE + 2.2, 99], [111, 104, 92, 38, 15.0, 10.6, 10.0, 10.0])
KT = ([T_AHEAD, T_FEEL, T_UP, T_STRIP, T_CLOSE, T_DARK], [.02, .10, .95, 1.45, 2.2, 3.0])


def shot(T):
    """You are at the exact middle. psi, pit: where you look (turn around the orbit axis, and up toward it)."""
    o = dict(cam=np.zeros(3), t=2.6 * T, cy=1040.0, single=False)
    sway = lambda a, b: .012 * math.sin(a * T + b) + .008 * math.sin(1.7 * a * T + 2 * b)
    if T < T_AHEAD:                                      # a glimpse of what is coming
        o.update(d=12.6 - .22 * T, th=.62 + .20 * T, f=430); psi, pit = 0.0, math.pi / 2
    elif T < T_END:
        d = interp(T, *KD); th = theta(T, *KT, .4); o.update(d=d, th=th, sq=math.exp(4.6 * ss((T - T_CLOSE - .6) / 3.6))); k = ss((T - T_BACK - .1) / 2.2)
        th_up = theta(T_UP + .2, *KT, .4); hold = ss((T - T_UP + .6) / 1.4); psi = lerp(th, th_up, hold) if T > T_UP - .6 else th; psi += math.pi * k
        pit = math.pi / 2 * ss((T - T_UP - 2.4) / 2.6); o["f"] = interp(T, [T_AHEAD, T_AHEAD + 4.5, T_BACK, T_BACK + 1.2, T_FEEL, T_UP, T_UP + 4.5, T_DARK], [560, 1000, 1000, 640, 900, 560, 400, 400])
    else:                                                # the quasar
        t = T - T_END; cam = np.array([4 + 2 * t, 17., -62 + 3.5 * t]); o.update(cam=cam, R=look(cam, (0, 0, 0), roll=.22), f=1000, d=0, th=0, single=True, t=5 * T); return o
    psi += sway(.7, 0); pit += sway(.55, 1.0); h = np.array([math.cos(psi), math.sin(psi), 0]); z = np.array([0, 0, 1.0]); fw = math.cos(pit) * h + math.sin(pit) * z; up = -math.sin(pit) * h + math.cos(pit) * z
    x = np.cross(fw, up); r = sway(.4, 2.0) + .05; c, s = math.cos(r), math.sin(r); o["R"] = np.array([c * x + s * up, c * up - s * x, fw]); return o


def holes(o):
    if o["single"]:
        n = np.array([.25, .95, .10]); n /= np.linalg.norm(n); return np.zeros(3), np.array([1e7, 0, 0.]), n, n
    c = o["d"] / 2 * np.array([math.cos(o["th"]), math.sin(o["th"]), 0]); return c, -c, N1, N2


STAT = [0, 0]
def rays(T, o):
    w, h = int(W * TR), int(H * TR); out = np.zeros((h, w, 3), np.float32); c1, c2, n1, n2 = holes(o); d = o["d"]
    if o["single"]:
        d1 = np.array([4.0, 30., 1., 1.5]); d2 = np.array([4., 5., 1., 0.]); g = 1.0
    else:
        rin = lerp(3.0, 4.4, ss((d - 12) / 14)); b = .75 * ss((d - 7.6) / 3) * (1 - ss((T - T_CLOSE) / 2.0) if T > T_AHEAD else 1); d1 = np.array([rin, min(21.0, .40 * d), 2., b]); d2 = d1.copy()
        g = min(1 / math.sqrt(max(1 - 8 / d, .02)), 3.4) * (1 + 1.1 * ss((T - T_CLOSE - .3) / 3) if T > T_AHEAD else 1)     # light gains energy falling in to you
    m = ss((o.get("sq", 1.0) - 1.15) / 4); sg = 2.6 * max(1955 / (o["f"] * 2), 1) ** .35 * (1 + 3 * m)
    STAT[:] = br.trace(w, h, o["f"] * TR, w / 2, o["cy"] * TR, np.asarray(o["cam"], float), o["R"], c1, c2, n1, n2, d1, d2, float(o["t"]), SKY, NOISE, sg, out, o.get("sq", 1.0), 4.0 * m)
    if g > 1.001:
        g /= 1 / math.sqrt(1 - 8 / 111); q = o.get("sq", 1.0); out = np.maximum(out - .0022 * ss(g - 1), 0) * np.array([g ** .55, g ** 1.05, g ** 1.95], np.float32) * (1 + .16 * (q - 1) ** .55)
    return out


def glove(side, T, lift):
    """One open glove, in arm lengths; side -1 left, 1 right: soft parts, wrist rings, and the frame its cloth pattern is fixed to."""
    q = side; s = lambda a, b: math.sin(a * T + b + q); wx, wy, wz = q * (.285 + .012 * s(.6, 0)), -.66 + .19 * lift + .012 * s(.8, 1), .60 + .012 * s(.5, 2)
    tl = q * (-.16 + .06 * s(.45, 1)); P, G = [], []; c, n = math.cos(tl), math.sin(tl)
    def pt(u, v, w):                                     # hand frame: u across, v along the fingers, w toward the palm side
        return wx + c * u + n * v, wy - n * u + c * v, wz + w + .22 * v
    def add(a, b, r0, r1, k, part=-1):
        P.append((*pt(*a), *pt(*b), r0, r1, k, part))
    elbow = np.array([q * .33, wy - .34, .30]); wr = np.array(pt(0, -.075, 0)); ax = (wr - elbow) / np.linalg.norm(wr - elbow)
    P.append((*(elbow - .20 * ax), *(wr - .035 * ax), .099, .066, .001, -1)); add((0, -.060, 0), (0, -.028, 0), .054, .056, .004)
    for a, b, r in ((-.030, -.012, .0735), (-.012, .002, .0700), (.002, .016, .0735)):
        G.append((*(wr + a * ax), *(wr + b * ax), r, .004))
    for u in (-.030, -.010, .010, .030):                 # the palm: four rays, so tendons and knuckles show
        add((u * .85, -.01, 0), (u * 1.28, .082, .002), .031, .0245, .022)
    for i, (u, l) in enumerate(((-.041, .078), (-.0145, .092), (.0135, .087), (.040, .068))):
        i = i if q > 0 else 3 - i                        # the little finger is on the outside of both hands
        sp = u * (1.62 + .15 * s(.7, i)); cu = .022 + .012 * s(.5, i * .7); x = lambda k: lerp(u * 1.28, sp * 1.22, k); y = lambda k: .088 + l * 1.34 * k
        J = [(x(0), y(0), .002), (x(.42), y(.42), cu * .35), (x(.74), y(.74), cu * 1.0), (x(1), y(1), cu * 1.95)]
        for k, (r0, r1) in enumerate(((.0212, .0190), (.0192, .0176), (.0176, .0150))):
            add(J[k], J[k + 1], r0, r1, .007 if k == 0 else .003, 10 * i + k)
    add((-q * .030, .000, .004), (-q * .066, .040, .013), .029, .0235, .016)
    J = [(-q * .066, .040, .013), (-q * .088, .078, .019), (-q * .101, .112, .028)]; add(J[0], J[1], .0225, .0205, .008, 41); add(J[1], J[2], .0205, .0170, .003, 42)
    al = np.array([n, c, .22]) / math.sqrt(1 + .22 ** 2); ac = np.array([c, -n, 0.]); F = np.array([[wx, wy, wz], ac, al, np.cross(ac, al), wr + G[0][7] * 0, ax]); return np.array(P, float), np.array(G, float), F


def hands(img, T, o):
    """Your gloves, lit by the two glowing holes."""
    lift = 1.0 if T < T_AHEAD else interp(T, [T_AHEAD, T_BACK + 2.5, T_FEEL + .8, T_UP - .5, T_UP + 1.6, T_DARK], [-.6, -.6, 1.0, .9, 1.0, .85])
    if lift < -.5 or T > T_DARK + .1:
        return img
    c1, c2, _, _ = holes(o); L = [o["R"] @ (c / np.linalg.norm(c)) for c in (c1, c2)]; p = .55 * ss((o["d"] - 8.3) / 4) + .02; C = np.array([.80, .92, 1.15]) * p * lerp(1.25, .9, clamp(o["d"] / 60))
    k = Q * .65; y0 = int(1040 * k); w, h = int(W * k), int(H * k) - y0; out = np.zeros((h, w, 4), np.float32)
    for s in (-1, 1):
        P, G, F = glove(s, T, lift); br.gloves(w, h, 680. * k, w / 2, 1000. * k, y0, P, G, F, s, L[0], C, L[1], C, .016 + .11 * ss((T - T_CLOSE) / 2) * (T > T_AHEAD), out)
    Y0 = int(1040 * Q); g = cv2.resize(out, (QW, QH - Y0), interpolation=cv2.INTER_LINEAR); a = np.clip(g[..., 3:], 0, 1); img[Y0:] = img[Y0:] * (1 - a) + g[..., :3] * a; return img


# ---------- the galaxy Markarian 501 (illustration): a round old galaxy, zooming in ----------
def galaxy(T):
    t = T - T_GAL; z = math.exp(-1.6 + 3.6 * ss((t - .3) / 6.5)); h, w = QH, QW; y, x = np.mgrid[0:h, 0:w].astype(np.float32); x = x / Q - 540; y = y / Q - 1060
    R = look((0, 0, 0), (math.cos(2.2 + .01 * t), .35, math.sin(2.2 + .01 * t))); out = np.zeros((int(H * TR), int(W * TR), 3), np.float32); far = np.array([1e7, 0, 0.]); no = np.zeros(4)
    br.trace(out.shape[1], out.shape[0], 1500 * TR, out.shape[1] / 2, 1060 * TR, np.array([0, 0, 0.]), R, far, -far, N1, N2, no, no, 0., SKY, NOISE, 1.1, out)
    img = cv2.resize(out, (w, h), interpolation=cv2.INTER_CUBIC); c, s = math.cos(.5), math.sin(.5); X, Y = (c * x + s * y), (-s * x + c * y) / .80
    r = np.hypot(X, Y) / z; g = 2.6 * np.exp(-5.2 * ((r + 1.2) / 95) ** .25 + 1.75); return img + (g / (1 + .25 * g))[..., None] * np.array([1.0, .83, .62], np.float32)


_yy, _xx = np.mgrid[0:QH, 0:QW].astype(np.float32); _xx = _xx / Q - 540; _yy = _yy / Q
_vg = 1 - .40 * np.clip((np.hypot(_xx / 760, (_yy - 1040) / 1180) - .55) / .75, 0, 1) ** 1.6
_vg = (_vg * (1 - .62 * np.clip((620 - _yy) / 260, 0, 1)))[..., None].astype(np.float32)


def bloom(img):
    s = cv2.resize(np.minimum(img, 5), (QW // 6, QH // 6), interpolation=cv2.INTER_AREA); b = np.maximum(s - .35, 0)
    g = .30 * cv2.GaussianBlur(b, (0, 0), 3) + .16 * cv2.GaussianBlur(b, (0, 0), 11) + .10 * cv2.GaussianBlur(b, (0, 0), 34); return img + cv2.resize(g, (QW, QH), interpolation=cv2.INTER_LINEAR)


_vx = (np.abs(_xx / 590) ** 3.6 + np.abs((_yy - 975) / 1010) ** 3.6) ** (1 / 3.6)          # the helmet opening
_vm = np.clip((1.0 - _vx) * 60, 0, 1)[..., None].astype(np.float32); _ve = (np.exp(-((_vx - 1.012) / .010) ** 2) * (.35 + .65 * np.clip((_yy - 300) / 1500, 0, 1)))[..., None].astype(np.float32)
_vr = (np.exp(-((_vx - .93) / .016) ** 2) * np.clip(-(_xx + 180) / 300, 0, 1) * np.clip(1 - np.abs(_yy - 900) / 560, 0, 1))[..., None].astype(np.float32)


def helmet(img, o):
    b = float(np.clip(img[::16, ::16].mean() * 3.0, .02, .5)); c = np.array([.75, .88, 1.1], np.float32) * b
    return img * _vm + _ve * c * .55 + (1 - _vm) * np.array([.010, .012, .016], np.float32) + _vr * c * .10


def picture(T):
    if T_GAL <= T < T_END:
        img = bloom(galaxy(T))
    elif T_DARK + .25 < T < T_GAL:
        img = np.zeros((QH, QW, 3), np.float32) + .0015
    else:
        o = shot(T); img = rays(T, o); img = np.maximum(cv2.resize(img, (QW, QH), interpolation=cv2.INTER_CUBIC), 0) if (QW, QH) != (img.shape[1], img.shape[0]) else img
        if o["single"]:
            img = bloom(img)
        else:
            img = helmet(hands(bloom(img), T, o), o)
    if T_DARK - .3 < T < T_GAL:
        img = img * (1 - ss((T - T_DARK + .1) / .30))
    return 1 - np.exp(-1.45 * img)


def backdrop(T):
    a = 1.0
    for x in (T_AHEAD, T_GAL, T_END):
        a = min(a, ss(abs(T - x) / .25))
    img = np.clip(np.nan_to_num(picture(T)), 0, 1) * a * _vg; img = np.clip(img + .10 * (img - .5) * img * (1 - img) * 4, 0, 1)
    g = np.random.default_rng(int(T * 997)).normal(0, .55, (QH, QW, 1)).astype(np.float32)               # hides banding
    out = Image.fromarray(np.clip(255 * img + g + .5, 0, 255).astype(np.uint8)); return out.resize((W * S, H * S), Image.BICUBIC) if Q != S else out


# ---------- labels ----------
CUR = None


def note(texts, s, a):
    texts.append((label_sprite(s, size=25, fill=(190, 196, 212)), 540, 1600, a * .9))


def lab_all(d, T, texts):
    note(texts, "computed view · seen through a dark visor", win(T, -1, T_AHEAD, .2, .3))
    note(texts, "computed view · gas simulated · stars brightened", win(T, T_AHEAD, T_FEEL, .35, .3))
    a = win(T, T_AHEAD + .4, T_BACK, .35, .3)
    y = 92 * (shot(min(T, T_END - .01))["d"] / 111) ** 4 if T_FEEL < T < T_DARK else 0; y = y if T < T_STRIP else y * (.35 / 2.4) ** clamp((T - T_STRIP) / 6); a = win(T, T_FEEL + .3, T_CLOSE + .2, .35, .3)
    if a > .004:
        n = y * 365.25; s = f"{y:.0f} years left" if y >= 9.5 else f"{y:.0f} years left" if y >= 1.5 else f"{12 * y:.0f} months left" if y >= .16 else f"{n:.0f} days left" if n >= 1.5 else "hours left"
        texts.append((label_sprite(s, POP, 44, WHITE), 540, 540, a))
    note(texts, "computed view · simplified · sped up", win(T, T_FEEL, T_DARK, .35, .3))
    note(texts, "illustration · the second black hole has not been seen directly", win(T, T_GAL, T_END, .35, .3))


def lab_end(d, T, texts):
    note(texts, "illustration", win(T, T_END, DUR + 9, .35, .1)); texts.append((label_sprite("Subscribe to come along", POP, 48, WHITE), 540, 1510, win(T, T_END + .5, DUR + 9, .4, .1)))


SCENES = tuple((lambda f: (lambda img, d, T, texts: f(d, T, texts)))(f) for f in (lab_all, lab_end))


# ---------- frame ----------
def frame(T):
    global CUR
    img = backdrop(T)
    d = CUR = Canvas(img)
    texts = []
    for sc in SCENES:
        sc(img, d, T, texts)
    d.flush()
    small = img.reduce(4 * S)
    glow = small.filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v * 0.24))
    wide = small.filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.20))
    out = ImageChops.add(img, ImageChops.add(glow, wide).resize((W * S, H * S), Image.BILINEAR))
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


