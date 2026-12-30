#!/usr/bin/env python3
"""What you'd see floating between two giant black holes. Planck to Parsec #43. Computed views (two_bh_render.py).
Source: Britzen et al., "Detection of a second jet within the nuclear core of Mrk 501" (MNRAS 2026), MPIfR press release 7 April 2026:
  period about 121 days, separation 250 to 540 Earth-Sun distances, may merge in as little as 100 years; the second hole is inferred, not seen.
Our model pair sits inside that range: separation 450 au, period 121 days, so (Kepler) 8.3e8 Suns in all, 4.1e8 each, GM/c^2 = 4.1 au each.
  From the middle (225 au) each dark disc is 2 asin(5.196 x 4.1 / 225) = 10.8 degrees wide = 21 Moons (Moon 0.52 degrees).
  Each moves at pi a / P = 6.7% of light speed = 20,000 km/s. Merger time by gravitational waves (Peters 1964) 92 years, falling as separation^4.
  At a separation of 20 GM/c^2 (one hole's mass): about 35 days left, one lap takes about 9 days.
Units in the scenes: GM/c^2 of one hole = 1, so 450 au = 111.
The gas discs, their colours and the stars are simulated; the motion is sped up.
"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import aggdraw
import cv2
cv2.setNumThreads(1)
import two_bh_render as br

W, H, DUR = 1080, 1920, 57.0            # layout units; output is W*S x H*S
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
    (0.0, 5.5, None, "Two black holes. | *You're between them.*"),
    (5.5, 12.0, "IN FRONT OF YOU", "20 times as wide | *as the Moon*"),
    (12.0, 16.0, "BEHIND YOU", "Another one, | *just as big*"),
    (16.0, 24.0, "20,000 KM PER SECOND", "They race. | *You hang still*"),
    (24.0, 31.0, "YEAR AFTER YEAR", "They come | *closer*"),
    (31.0, 37.0, "THE FINAL WEEKS", "Darkness on | *both sides*"),
    (37.0, 43.0, "THEY MEET", "Exactly where | *you are*"),
    (43.0, 52.0, "GALAXY MARKARIAN 501", "Maybe within | *100 years*"),
    (52.0, 57.0, "@question", "*Next: the most* | *distant quasar*"),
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
T_AHEAD, T_BACK, T_RACE, T_NEAR, T_WEEKS, T_MEET, T_GAL, T_END = [c[0] for c in CAPTIONS[1:]]
T_TOUCH = T_MEET + 2.9                                  # the two become one
BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "two_black_holes")
Q = 1.5 if S > 1 else 1.0                               # astronaut and glow are composed at Q x layout size
QW, QH = int(W * Q), int(H * Q)
TR = float(os.environ.get("PS_TRACE", "1.0"))          # rays per layout unit


def cached(name, fn):
    f = os.path.join(BUILD, name + ".npy")
    if not os.path.exists(f):
        os.makedirs(BUILD, exist_ok=True); t = f + f".{os.getpid()}.npy"; np.save(t, fn()); os.replace(t, f)
    return np.load(f)


SKY = cached("sky2", br.make_sky); NOISE = cached("noise1", br.make_noise)
N1 = np.array([.25, .95, .10]); N1 /= np.linalg.norm(N1); N2 = np.array([-.30, .90, -.25]); N2 /= np.linalg.norm(N2)
A_COL, B_COL = np.array([1.5, .88, .36]), np.array([.40, .78, 1.6])      # light of the two discs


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


def shot(T):
    """Everything about one moment: cam, basis, focal length, picture center, separation, orbit angle, discs, disc time, astronaut size."""
    o = dict(cy=1060.0, fig=0.0, b1=.55, b2=.60, rin=4.4, t=2.6 * T, d=111.0, gain=2.3)
    if T < T_AHEAD:                                      # both at once, from outside
        t = T; o.update(d=58 - 1.4 * t, th=.98 + .085 * t, f=1230, fig=128 + 3 * t); cam = np.array([26 - 7 * t, 14 + 2 * t, -95 + 2.4 * t]); o.update(cam=cam, R=look(cam, (0, 0, 0)), cy=1050)
        if os.environ.get("PS_COVER"):                   # the cover: room for the title above and the series number below
            o.update(f=1010, cy=1085, fig=118)
    elif T < T_BACK:                                     # through your eyes, toward the first one
        t = T - T_AHEAD; o.update(th=.18 + .012 * t, f=lerp(640, 1350, ss(t / 4.6)))
        u = np.array([math.cos(o["th"]), math.sin(o["th"]), 0]); o.update(cam=np.zeros(3), R=look((0, 0, 0), u, roll=.10 - .02 * t))
    elif T < T_RACE:                                     # turn around
        t = T - T_BACK; k = ss(t / 2.1); th = .18 + .012 * 6.5 + .012 * t; o.update(th=th, f=lerp(1350, 1300, k) - 620 * math.sin(math.pi * k)); u = np.array([math.cos(th), math.sin(th), 0]); w = np.array([0, 0, 1.])
        o.update(cam=np.zeros(3), R=look((0, 0, 0), math.cos(math.pi * k) * u + math.sin(math.pi * k) * w, roll=-.03 * (1 - k) + .12 * k))
    elif T < T_NEAR:                                     # from above the orbit
        t = T - T_RACE; cam = np.array([10 - 2 * t, -44 + 2 * t, -112]); o.update(d=62, th=1.0 + 1.5 * t, f=960, cam=cam, R=look(cam, (0, 0, 0)), fig=92, t=2.6 * T, cy=1040)
    elif T < T_WEEKS:                                    # through your eyes, following one hole while they spiral in
        t = T - T_NEAR; d = interp(t, [0, 1, 3.5, 6, 7], [111, 106, 78, 48, 38]); th = theta(t, [0, 3, 7], [.12, .35, 1.1], .1)
        u = np.array([math.cos(th), math.sin(th), 0]); up = np.array([-.18 * math.sin(th), .18 * math.cos(th), 1.])
        o.update(d=d, th=th, f=760, cam=np.zeros(3), R=look((0, 0, 0), u, up), follow=True)
    elif T < T_GAL:                                      # from close by: the last weeks and the meeting
        t = T - T_WEEKS; tm = T_TOUCH - T_WEEKS; k = clamp(t / tm)
        d = 23 * max(1 - k, 0) ** .42 if k < 1 else 0.0; d = max(d - .25, 0) if d < 3 else d
        th = theta(t, [0, tm * .55, tm * .9, tm, 14], [.9, 1.7, 4.2, 7.5, 7.5], .8)
        q = ss((T - T_TOUCH + 1.2) / 3.2); cam = np.array([9 - 1.0 * t, 9., -40.]) * lerp(1.0, 1.8, q)
        o.update(d=d, th=th, f=1000, cam=cam, R=look(cam, (0, 0, 0)), fig=112 * (1 - ss((T - T_TOUCH + 1.0) / .75)))
    else:                                                # the quasar
        t = T - T_END; cam = np.array([4 + 2 * t, 17., -62 + 3.5 * t]); o.update(cam=cam, R=look(cam, (0, 0, 0), roll=.22), f=1000, d=0, th=0, single=True, t=5 * T)
    return o


def holes(o):
    if o.get("single"):
        return np.zeros(3), np.array([1e7, 0, 0.]), N1, N2
    c = o["d"] / 2 * np.array([math.cos(o["th"]), math.sin(o["th"]), 0])
    if o.get("follow"):                                  # tilt that keeps the disc in view while we follow it round
        th = o["th"]; r, tn, z = np.array([math.cos(th), math.sin(th), 0]), np.array([-math.sin(th), math.cos(th), 0]), np.array([0, 0, 1.])
        n = .97 * z + .24 * r + .10 * tn; return c, -c, n / np.linalg.norm(n), N2
    return c, -c, N1, N2


def rays(T, o):
    w, h = int(W * TR), int(H * TR); out = np.zeros((h, w, 3), np.float32); c1, c2, n1, n2 = holes(o); d = o["d"]
    rout = max(min(21.0, .33 * d + .6), 6.6); rin = lerp(3.05, o["rin"], ss((d - 12) / 14)); fade = 1.0 if d > 26 else lerp(1.7, 1.0, ss((d - 12) / 14)) * ss((d - 1.0) / 4)
    d1, d2 = np.array([rin, rout, 0., o["b1"] * fade]), np.array([rin, rout, 1., o["b2"] * fade])
    if o.get("single"):
        d1 = np.array([4.0, 30., 1., 1.5]); d2 = np.array([4., 5., 1., 0.])
    elif T_TOUCH < T < T_GAL:                            # a little gas left around the merged hole
        d1 = np.array([10.5, 27., 0., 1.35 * ss((T - T_TOUCH - .02) / .9)]); d2 = d2 * 0
    br.trace(w, h, o["f"] * TR, w / 2, o["cy"] * TR, np.asarray(o["cam"], float), o["R"], c1, c2, n1, n2, d1, d2, float(o["t"]), SKY, NOISE, o["gain"], out)
    return out


_Y, _X = np.mgrid[0:int(H * TR), 0:int(W * TR)].astype(np.float32); _X = _X / TR - 540; _Y = _Y / TR


def ripple(img, t, cy):
    """Waves in space after the meeting, drawn as moving distortions of the picture (hugely exaggerated)."""
    x, y = _X, _Y - cy; r = np.hypot(x, y) + 1; ph = np.arctan2(y, x); front = 620 * t
    a = 15 * math.exp(-t / 2.6) * np.clip((front - r) / 160, 0, 1) * np.exp(-np.clip(front - r, 0, 9999) / 900) * np.clip((r - 150) / 120, 0, 1)
    k = a * np.sin(r / 26 - 24 * t + 2 * ph) / r
    m = cv2.remap(img, ((x * (1 + k) + 540) * TR), ((y * (1 + k) + cy) * TR), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return m * (1 + .030 * a * np.sin(r / 26 - 24 * t + 2 * ph + 1))[..., None]


def astronaut(img, T, o):
    """The figure hangs at the exact middle, lit by both discs."""
    sc = o["fig"] * Q
    if sc < 6:
        return img
    c1, c2, _, _ = holes(o); yaw, pit = 2.75 + .10 * math.sin(.35 * T), -.16 + .05 * math.sin(.5 * T); rol = .16 + .10 * math.sin(.27 * T + 1)
    cy_, sy_, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pit), math.sin(pit), math.cos(rol), math.sin(rol)
    # camera basis (right, up, forward) written in body coordinates; tm turns camera coordinates into body coordinates
    M = np.array([[cy_, 0, sy_], [0, 1, 0], [-sy_, 0, cy_]]) @ np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    R = (M @ np.diag([1, 1, -1.0])).T if False else np.array([M @ v for v in np.eye(3)])
    L = [M @ (o["R"] @ (c / (np.linalg.norm(c) + 1e-9))) for c in (c1, c2)]; g = 1.0 if o["d"] > 18 else lerp(.35, 1, clamp(o["d"] / 18))
    w, h = int(1.9 * sc), int(2.7 * sc); out = np.zeros((h, w, 4), np.float32); br.figure(w, h, sc, R, L[0], A_COL * g, L[1], B_COL * g, math.sin(.8 * T), out)
    x0, y0 = int(QW / 2 - w / 2), int(o["cy"] * Q - h / 2); a = out[..., 3:]; reg = img[y0:y0 + h, x0:x0 + w]; reg[:] = reg * (1 - a) + out[..., :3] * a
    return img


# ---------- the galaxy Markarian 501 (illustration): a round old galaxy, then its core with two jets ----------
def galaxy(T):
    t = T - T_GAL; z = math.exp(3.0 * ss((t - .6) / 4.2)); h, w = QH, QW; y, x = np.mgrid[0:h, 0:w].astype(np.float32); x = x / Q - 540; y = y / Q - 1060
    R = look((0, 0, 0), (math.cos(2.2 + .01 * t), .35, math.sin(2.2 + .01 * t))); out = np.zeros((int(H * TR), int(W * TR), 3), np.float32); far = np.array([1e7, 0, 0.]); no = np.zeros(4)
    br.trace(out.shape[1], out.shape[0], 1500 * TR, out.shape[1] / 2, 1060 * TR, np.array([0, 0, 0.]), R, far, -far, N1, N2, no, no, 0., SKY, NOISE, 1.1, out)
    img = cv2.resize(out, (w, h), interpolation=cv2.INTER_CUBIC); c, s = math.cos(.5), math.sin(.5); X, Y = (c * x + s * y), (-s * x + c * y) / .80
    r = np.hypot(X, Y) / z; k = ss((t - 2.4) / 2.0); g = 2.6 * np.exp(-5.2 * ((r + 1.2) / 95) ** .25 + 1.75) * (1 - .86 * k)
    img = img * (1 - .5 * k) + (g / (1 + .25 * g))[..., None] * np.array([1.0, .83, .62], np.float32)
    if k > 0:
        for (an, wd, ln, col, br_, dl) in ((-.95, .085, 430, (.70, .84, 1.2), 1.5, 0), (-2.35, .075, 300, (1.25, .86, .50), 1.15, 1.6)):
            q = ss((t - 2.8 - dl) / 1.5); ca, sa = math.cos(an), math.sin(an); u, v = ca * x + sa * y, -sa * x + ca * y; L = ln * q + 1
            wid = 7 + wd * np.maximum(u, 0); n = 1 + .35 * np.sin(u / 23 - 3.0 * t + dl) + .2 * np.sin(u / 9.5 - 4.4 * t)
            j = np.exp(-.5 * (v / wid) ** 2) * (7 / wid) ** .55 * np.clip(u / 10, 0, 1) * np.clip((L - u) / (.45 * L), 0, 1) * n * q * br_; img = img + j[..., None] * np.array(col, np.float32)
        img = img + (2.2 * k * np.exp(-np.hypot(x, y) / 13))[..., None] * np.array([1, .95, .88], np.float32)
    return img


_yy, _xx = np.mgrid[0:QH, 0:QW].astype(np.float32); _xx = _xx / Q - 540; _yy = _yy / Q
_vg = 1 - .40 * np.clip((np.hypot(_xx / 760, (_yy - 1040) / 1180) - .55) / .75, 0, 1) ** 1.6
_vg = (_vg * (1 - .62 * np.clip((620 - _yy) / 260, 0, 1)))[..., None].astype(np.float32)


def bloom(img):
    s = cv2.resize(np.minimum(img, 5), (QW // 6, QH // 6), interpolation=cv2.INTER_AREA); b = np.maximum(s - .35, 0)
    g = .30 * cv2.GaussianBlur(b, (0, 0), 3) + .16 * cv2.GaussianBlur(b, (0, 0), 11) + .10 * cv2.GaussianBlur(b, (0, 0), 34); return img + cv2.resize(g, (QW, QH), interpolation=cv2.INTER_LINEAR)


def picture(T):
    if T_GAL <= T < T_END:
        img = galaxy(T)
    else:
        o = shot(T); img = rays(T, o)
        if T_TOUCH < T < T_GAL:
            img = ripple(img, T - T_TOUCH, o["cy"])
        img = np.maximum(cv2.resize(img, (QW, QH), interpolation=cv2.INTER_CUBIC), 0) if (QW, QH) != (img.shape[1], img.shape[0]) else img
        if o.get("single"):                              # the two narrow beams of a quasar
            a = .22 + math.atan2(N1[0], N1[1]); x, y = _xx, _yy - o["cy"]; ca, sa = math.cos(a), math.sin(a); v, u = ca * x + sa * y, sa * x - ca * y; au = np.abs(u); w_ = 9 + .05 * au
            j = np.exp(-.5 * (v / w_) ** 2) * (9 / w_) ** .6 * np.clip((au - 40) / 90, 0, 1) * np.exp(-au / 260) * (1 + .22 * np.sin(au / 31 - 9 * T)) * np.where(u > 0, .9, .45); img = img + j[..., None] * np.array([.62, .82, 1.25], np.float32)
        img = astronaut(img, T, o)
    img = bloom(img)
    return 1 - np.exp(-1.45 * img)


def backdrop(T):
    a = 1.0
    for x in (T_AHEAD, T_RACE, T_NEAR, T_WEEKS, T_GAL, T_END):
        a = min(a, ss(abs(T - x) / .25))
    img = np.clip(np.nan_to_num(picture(T)), 0, 1) * a * _vg; img = np.clip(img + .10 * (img - .5) * img * (1 - img) * 4, 0, 1)
    g = np.random.default_rng(int(T * 997)).normal(0, .55, (QH, QW, 1)).astype(np.float32)               # hides banding
    out = Image.fromarray(np.clip(255 * img + g + .5, 0, 255).astype(np.uint8)); return out.resize((W * S, H * S), Image.BICUBIC) if Q != S else out


# ---------- labels ----------
CUR = None


def note(texts, s, a):
    texts.append((label_sprite(s, size=25, fill=(190, 196, 212)), 540, 1600, a * .9))


def proj(o, p):
    q = o["R"] @ (np.asarray(p, float) - o["cam"]); return 540 + o["f"] * q[0] / q[2], o["cy"] - o["f"] * q[1] / q[2], q[2]


def arrow(d, x0, y0, x1, y1, col, a, w=6):
    L = math.hypot(x1 - x0, y1 - y0) + 1e-6; u, v = (x1 - x0) / L, (y1 - y0) / L; line(d, [(x0, y0), (x1, y1)], rgba(col, a), w)
    for s in (-1, 1):
        line(d, [(x1, y1), (x1 - 22 * u + s * 15 * v, y1 - 22 * v - s * 15 * u)], rgba(col, a), w)


_moon = {}


def lab_all(d, T, texts):
    note(texts, "computed view · you and the distances not to scale", win(T, -1, T_AHEAD, .2, .3))
    a = win(T, T_AHEAD, T_BACK, .35, .2); note(texts, "computed view · gas and stars simulated", win(T, T_AHEAD, T_RACE, .35, .3))
    b = a * ss((T - T_AHEAD - 3.0) / .6)
    if b > .004:
        o = shot(T); r = o["f"] * math.tan(math.radians(.26))
        if S not in _moon:
            n = int(40 * S); y, x = np.mgrid[0:n, 0:n]; q = np.hypot(x - n / 2 + .5, y - n / 2 + .5)
            _moon[S] = q
        circ(d, 250, 1420, r, rgba((226, 226, 220), b)); circ(d, 250 - .3 * r, 1420 - .2 * r, r * .28, rgba((186, 186, 184), b))
        texts.append((label_sprite("the Moon, at the same scale", POP, 30, WHITE), 505, 1421, b))
    a = win(T, T_RACE, T_NEAR, .35, .3)
    if a > .004:
        o = shot(T); P = [proj(o, (o["d"] / 2 * math.cos(q / 120 * 2 * math.pi), o["d"] / 2 * math.sin(q / 120 * 2 * math.pi), 0)) for q in range(121)]
        for i in range(0, 120, 2):
            line(d, [P[i][:2], P[i + 1][:2]], rgba((150, 175, 225), .42 * a), 2.5)
        b = a * ss((T - T_RACE - 3.6) / .5)
        if b > .004:
            for s in (1, -1):
                x, y, _ = proj(o, (s * math.cos(o["th"]) * o["d"] / 2, s * math.sin(o["th"]) * o["d"] / 2, 0)); L = math.hypot(x - 540, y - o["cy"]); u, v = (x - 540) / L, (y - o["cy"]) / L
                arrow(d, 540 + 105 * u, o["cy"] + 105 * v, 540 + 185 * u, o["cy"] + 185 * v, GOLD, b, 6)
            texts.append((label_sprite("equal pulls cancel out", POP, 38, GOLD), 540, 1500, b))
        note(texts, "sped up · one lap takes 121 days · not to scale", a)
    a = win(T, T_NEAR, T_WEEKS, .35, .3)
    if a > .004:
        y = 92 * (shot(T)["d"] / 111) ** 4; s = f"{y:.0f} years left" if y >= 9.5 else f"{y:.1f} years left"
        texts.append((label_sprite(s, POP, 50, WHITE), 540, 1470, a)); note(texts, "computed view · sped up", a)
    a = win(T, T_WEEKS, T_TOUCH - .5, .35, .3)
    if a > .004:
        n = 92 * 365.25 * (shot(T)["d"] / 111) ** 4; s = f"{n:.0f} days left" if n >= 1.5 else "hours left"
        texts.append((label_sprite(s, POP, 50, WHITE), 540, 1538, a))
    note(texts, "simplified simulation · sped up · you not to scale", win(T, T_WEEKS, T_TOUCH, .35, .3))
    note(texts, "simplified simulation · ripples hugely exaggerated", win(T, T_TOUCH + .2, T_GAL, .35, .3))
    a = win(T, T_GAL, T_END, .35, .3); t = T - T_GAL; note(texts, "illustration · the second black hole has not been seen directly", a)
    texts.append((label_sprite("first jet", POP, 34, (190, 220, 255)), 860, 760, a * ss((t - 3.8) / .5)))
    texts.append((label_sprite("second jet:", POP, 34, GOLD), 235, 800, a * ss((t - 5.4) / .5))); texts.append((label_sprite("a second black hole?", POP, 34, GOLD), 235, 844, a * ss((t - 5.4) / .5)))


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


