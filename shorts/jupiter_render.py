#!/usr/bin/env python3
"""Renderer for jupiter_fall.py: computed pictures, no photos.
- sheet(): Jupiter's cloud map, made by letting a banded pattern be carried along by alternating jets and storms
- planet(): that map on a sphere, seen in perspective from a falling camera
- clouds(): light marched through 3D clouds (towers below, a ceiling above), with sunlight, haze and lightning
- deep(): the hot, glowing hydrogen far below
- figure(): the falling astronaut, a lit 3D shape
- hole(): a black hole with a bright disc, light paths bent by gravity (Schwarzschild)
All in float RGB, 0 to 1. Caches live in build/jupiter_fall."""
import os, math
import numpy as np
import cv2
from numba import njit
from scipy.spatial import cKDTree

BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "jupiter_fall")
TAU = 2 * math.pi
RJ = 71492.0                                            # km, equatorial radius


def cached(name, fn):
    f = os.path.join(BUILD, name + ".npy")
    if not os.path.exists(f):
        os.makedirs(BUILD, exist_ok=True); t = f + f".{os.getpid()}.npy"; np.save(t, fn()); os.replace(t, f)
    return np.load(f, mmap_mode="r")


# ---------- noise that repeats without a seam ----------
def gauss_noise(shape, slope, kmin, seed):
    r = np.random.default_rng(seed); F = np.fft.rfftn(r.normal(size=shape).astype(np.float32))
    k = np.sqrt(sum(np.meshgrid(*[np.fft.fftfreq(n) * n if i < len(shape) - 1 else np.fft.rfftfreq(n) * n for i, n in enumerate(shape)], indexing="ij")[j] ** 2 for j in range(len(shape))))
    F *= np.where(k < kmin, 0, 1 / np.maximum(k, 1) ** slope); o = np.fft.irfftn(F, s=shape); return (o / o.std()).astype(np.float32)


def make_vol():
    n = 128; r = np.random.default_rng(4); g = (np.stack(np.meshgrid(*[np.arange(n)] * 3, indexing="ij"), -1).reshape(-1, 3) + .5) / n
    out = np.zeros(n ** 3, np.float32)
    for c, w in ((4, .56), (9, .28), (20, .16)):
        p = (np.stack(np.meshgrid(*[np.arange(c)] * 3, indexing="ij"), -1).reshape(-1, 3) + r.random((c ** 3, 3))) / c % 1
        d = cKDTree(p, boxsize=1).query(g, workers=-1)[0] * c; out += w * np.clip(1 - d / .95, 0, 1).astype(np.float32)
    f = gauss_noise((n, n, n), 2.3, 2, 9); o = out.reshape(n, n, n); o = (o - o.mean()) / o.std() * .75 + f * .5
    return np.clip(.5 + o * .19, 0, 1).astype(np.float32)


def make_weather():
    w = gauss_noise((512, 512), 2.0, 2, 21); return np.clip(.5 + w * .22, 0, 1).astype(np.float32)


# ---------- Jupiter's cloud map ----------
@njit(cache=True, fastmath=True)
def samp2(a, u, v):
    h, w = a.shape; u -= math.floor(u / w) * w; v -= math.floor(v / h) * h
    i = int(u); j = int(v); fu = u - i; fv = v - j; i %= w; j %= h; i1 = (i + 1) % w; j1 = (j + 1) % h
    return (a[j, i] * (1 - fu) + a[j, i1] * fu) * (1 - fv) + (a[j1, i] * (1 - fu) + a[j1, i1] * fu) * fv


AMP = .00040


@njit(cache=True, fastmath=True)
def advect(lo0, la0, w, h, dpx, psi, steps, dt, gx, gy):
    """Backward paths of the air: returns the starting (lon, lat) of every map point, in radians."""
    out = np.empty((h, w, 2), np.float32); N = psi.shape[0]; k = N / 1.6; e = .004
    for j in range(h):
        for i in range(w):
            x = lo0 + i * dpx; y = la0 - j * dpx
            for s in range(steps):
                u = .9 * math.sin(y * 21 + .6) + .45 * math.sin(y * 44 + 2) + .8 * math.exp(-(y / .11) ** 2)
                a = AMP * (.55 + .75 * abs(math.cos(y * 21 + .6)))
                p0 = samp2(psi, (x + e) * k, y * k); p1 = samp2(psi, (x - e) * k, y * k); q0 = samp2(psi, x * k, (y + e) * k); q1 = samp2(psi, x * k, (y - e) * k)
                vx = u * .05 - a * (q0 - q1) / (2 * e) ; vy = a * (p0 - p1) / (2 * e)
                dx = (x - gx) / .165; dy = (y - gy) / .085; r2 = dx * dx + dy * dy          # the Great Red Spot, turning anticlockwise
                g = math.exp(-(r2 / 1.5) ** 2); vx = vx * (1 - g) - g * dy * .12 * 1.9; vy = vy * (1 - g) + g * dx * .062 * 1.9
                x -= vx * dt; y -= vy * dt
            out[j, i, 0] = x; out[j, i, 1] = y
    return out


GRS = (.12, -.385)


def sheet(lon, lat, px):
    """Colour map for lon = (a, b), lat = (a, b) in radians, px pixels wide."""
    w = px; d = (lon[1] - lon[0]) / w; h = int((lat[1] - lat[0]) / d)
    psi = gauss_noise((1024, 1024), 2.55, 7, 33)
    z = 3 if px > 5000 else 2; o = advect(lon[0] + d * (z - 1) / 2, lat[1] - d * (z - 1) / 2, w // z, h // z, d * z, np.ascontiguousarray(psi), 240, .045, *GRS)
    N = 1024; k = N / 1.6; m = lambda a, b, n: cv2.remap(n, ((a * k) % N).astype(np.float32), ((b * k) % N).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    A, D = gauss_noise((N, N), 1.7, 3, 5), gauss_noise((N, N), 1.4, 6, 6); out = np.empty((h, w, 3), np.uint8)
    pal = np.array([[92, 52, 34], [146, 90, 56], [190, 140, 100], [220, 190, 152], [238, 224, 202], [246, 238, 224]], np.float32)
    X = np.arange(w, dtype=np.float32); hs = 512                              # coloured in strips, to save memory
    for j0 in range(0, h, hs):
        Y = np.arange(j0, min(j0 + hs, h), dtype=np.float32); gx, gy = np.meshgrid((X + .5) / z - .5, (Y + .5) / z - .5)
        x = cv2.remap(o[..., 0], gx, gy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); y = cv2.remap(o[..., 1], gx, gy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        n1 = m(x, y * 3, A); n2 = m(x * 2, y * 5, D); la = y + .010 * n1
        b = .62 * np.sin(la * 14.5 + .4) + .30 * np.sin(la * 31 + 1.1) + .16 * np.sin(la * 67) + .15 * n1 + .16 * n2; q = np.clip((b + 1.0) / 2.0, 0, .999) * 5
        i = q.astype(np.int32); f = (q - i)[..., None]; c = pal[i] * (1 - f) + pal[np.minimum(i + 1, 5)] * f
        xx, yy = np.meshgrid((lon[0] + X * d).astype(np.float32), (lat[1] - Y * d).astype(np.float32)); rr = np.hypot((xx - GRS[0]) / .165, (yy - GRS[1]) / .085)
        m_ = np.clip((1.02 - rr + .03 * n2) / .16, 0, 1)[..., None]; c = c * (1 - m_) + m_ * (np.array([168, 84, 56], np.float32) + (.5 + .5 * np.sin(rr * 9 + 1.5 * n2))[..., None] * np.array([42, 36, 28], np.float32))
        halo = np.exp(-((rr - 1.16) / .10) ** 2)[..., None]; c = c * (1 - .55 * halo) + halo * .55 * np.array([240, 226, 204], np.float32)
        pol = np.clip((np.abs(yy) - .95) / .4, 0, 1)[..., None]; c = c * (1 - .55 * pol) + .55 * pol * np.array([104, 96, 96], np.float32)
        out[j0:j0 + len(Y)] = np.clip(cv2.GaussianBlur(c.astype(np.float32), (0, 0), .7), 0, 255).astype(np.uint8)
    return out


NEAR = ((-.95, 1.05), (-.95, .75))


def warm_up():
    vol(); weather(); near(); globe()


def vol(): return cached("vol2", make_vol)
def weather(): return cached("weather", make_weather)
def near(): return cached("near4", lambda: sheet(*NEAR, 8192))
def globe(): return cached("globe4", lambda: sheet((-math.pi, math.pi), (-math.pi / 2, math.pi / 2), 4096))


@njit(cache=True, fastmath=True)
def planet(img, tex, lon0, lat0, lon1, lat1, det, cam, B, foc, cx, cy, sun, spin, haze, detail):
    """Sphere of radius 1 seen from cam (x right, y north, z toward the viewer). Adds to img; returns nothing."""
    H, W, _ = img.shape; h, w, _ = tex.shape; c2 = cam[0] ** 2 + cam[1] ** 2 + cam[2] ** 2
    for j in range(H):
        for i in range(W):
            a = (i + .5 - cx) / foc; b = (cy - j - .5) / foc
            dx = B[0, 0] * a + B[1, 0] * b + B[2, 0]; dy = B[0, 1] * a + B[1, 1] * b + B[2, 1]; dz = B[0, 2] * a + B[1, 2] * b + B[2, 2]
            n = 1 / math.sqrt(dx * dx + dy * dy + dz * dz); dx *= n; dy *= n; dz *= n
            bb = cam[0] * dx + cam[1] * dy + cam[2] * dz; m2 = c2 - bb * bb; m = math.sqrt(max(m2, 0)); 
            if bb > 0: continue
            hz = .0045 * haze
            if m < 1:
                t = -bb - math.sqrt(1 - m2); x = cam[0] + dx * t; y = cam[1] + dy * t; z = cam[2] + dz * t
                mu = -(x * dx + y * dy + z * dz); l = x * sun[0] + y * sun[1] + z * sun[2]; l = max(l, 0) ** .85
                la = math.asin(min(max(y, -1), 1)); lo = math.atan2(x, z) + spin
                if lo > math.pi: lo -= 2 * math.pi
                if lo < -math.pi: lo += 2 * math.pi
                u = min(max((lo - lon0) / (lon1 - lon0) * w, 0), w - 1.001); v = min(max((lat1 - la) / (lat1 - lat0) * h, 0), h - 1.001)
                i0 = int(u); j0 = int(v); fu = u - i0; fv = v - j0; k = l * (.35 + .65 * mu ** .5)
                q = 1.0
                if detail > 0:
                    q += detail * (samp2(det, lo * 5200, la * 9000) + .7 * samp2(det, lo * 15000 + 90, la * 21000) - .85)
                r = (1 - mu) ** 5 * haze
                for c in range(3):
                    s = (tex[j0, i0, c] * (1 - fu) + tex[j0, i0 + 1, c] * fu) * (1 - fv) + (tex[j0 + 1, i0, c] * (1 - fu) + tex[j0 + 1, i0 + 1, c] * fu) * fv
                    s = (s / 255) ** 1.35 * k * q; hc = (.62, .66, .72)[c] * l
                    img[j, i, c] = s * (1 - r) + hc * r
            elif m < 1 + 4 * hz:
                g = math.exp(-(m - 1) / hz * 1.6); f = -bb; x = cam[0] + dx * f; y = cam[1] + dy * f; z = cam[2] + dz * f
                l = max((x * sun[0] + y * sun[1] + z * sun[2]) / m + .1, 0) ** .85
                for c in range(3):
                    img[j, i, c] = img[j, i, c] * (1 - .8 * g) + g * (.55, .62, .72)[c] * l


# ---------- clouds ----------
@njit(cache=True, fastmath=True)
def samp3(a, x, y, z):
    n = 128; x = (x - math.floor(x)) * n; y = (y - math.floor(y)) * n; z = (z - math.floor(z)) * n
    i = int(x); j = int(y); k = int(z); fx = x - i; fy = y - j; fz = z - k; i &= 127; j &= 127; k &= 127; i1 = (i + 1) & 127; j1 = (j + 1) & 127; k1 = (k + 1) & 127
    c0 = (a[i, j, k] * (1 - fz) + a[i, j, k1] * fz) * (1 - fy) + (a[i, j1, k] * (1 - fz) + a[i, j1, k1] * fz) * fy
    c1 = (a[i1, j, k] * (1 - fz) + a[i1, j, k1] * fz) * (1 - fy) + (a[i1, j1, k] * (1 - fz) + a[i1, j1, k1] * fz) * fy
    return c0 * (1 - fx) + c1 * fx


# P: 0 lo, 1 amp, 2 soft, 3 rough, 4 sigma, 5 carve radius, 6 carve depth, 7 ceiling height, 8 ceiling amp, 9 noise scale, 10 weather scale, 11 px, 12 pz
@njit(cache=True, fastmath=True)
def dens(x, y, z, vo, we, P, fine):
    w = samp2(we, x / P[10] * 512, z / P[10] * 512); q = min(max((w - .40) / .34, 0), 1); q = q * q * (3 - 2 * q)
    r2 = ((x - P[11]) ** 2 + (z - P[12]) ** 2) / (P[5] * P[5])
    s = (P[0] + P[1] * q - P[6] * math.exp(-r2) - y) / P[2]
    if P[7] < 900:
        w2 = samp2(we, x / P[10] * 430 + 200, z / P[10] * 430 + 77); s2 = (y - P[7] - P[8] * (1 - w2) * 2 * 1.0 + P[8]) / P[2]
        s = max(s, s2)
    if s < -P[3]: return s + P[3] - 1e-3
    n = samp3(vo, x / P[9], y / P[9], z / P[9])
    if fine: n = n * .72 + .28 * samp3(vo, x / P[9] * 3.7 + .3, y / P[9] * 3.7, z / P[9] * 3.7 + .6)
    else: n = n * .72 + .14
    return min(s + (n - .5) * 4.2 * P[3], 1.0)


@njit(cache=True, fastmath=True)
def clouds(W, H, cam, B, foc, cx, cy, vo, we, P, sun, C, bolt, far, jit):
    """C rows: 0 sun colour, 1 light from above, 2 light from below, 3 haze colour toward the horizon, 4 haze above, 5 haze below, 6 haze length (km), glow around the Sun, steps toward the Sun"""
    out = np.empty((H, W, 3), np.float32); hl = C[6, 0]
    for j in range(H):
        for i in range(W):
            a = (i + .5 - cx) / foc; b = (cy - j - .5) / foc
            dx = B[0, 0] * a + B[1, 0] * b + B[2, 0]; dy = B[0, 1] * a + B[1, 1] * b + B[2, 1]; dz = B[0, 2] * a + B[1, 2] * b + B[2, 2]
            n = 1 / math.sqrt(dx * dx + dy * dy + dz * dz); dx *= n; dy *= n; dz *= n
            cs = dx * sun[0] + dy * sun[1] + dz * sun[2]
            ph = .55 + 1.5 * (1 - .55 ** 2) / (1 + .55 ** 2 - 2 * .55 * cs) ** 1.5 * .32
            f = max(min(dy * 1.7, 1), -1); u = abs(f) ** .7
            s0 = 0.0; g = max(cs, 0) ** 24 * .35 + max(cs, 0) ** 300 * .8
            hz0 = C[3, 0] * (1 - u) + u * (C[4, 0] if f > 0 else C[5, 0]) + g * C[6, 1] * C[0, 0]
            hz1 = C[3, 1] * (1 - u) + u * (C[4, 1] if f > 0 else C[5, 1]) + g * C[6, 1] * C[0, 1]
            hz2 = C[3, 2] * (1 - u) + u * (C[4, 2] if f > 0 else C[5, 2]) + g * C[6, 1] * C[0, 2]
            T = 1.0; r0 = 0.0; r1 = 0.0; r2 = 0.0; t = .6 + jit[j & 63, i & 63] * .35; jt = jit[j & 63, i & 63]; last = 0.0; fine = 0.0
            for s in range(190):
                x = cam[0] + dx * t; y = cam[1] + dy * t; z = cam[2] + dz * t; st = (.24 + .016 * t) * (.8 + .4 * jt)
                d = dens(x, y, z, vo, we, P, t < 60)
                if d > 0 and last > 1.3 * st:                # jumped into a cloud: go back and find its edge
                    fine = t; t -= last - st * .5; last = 0.0; continue
                if d > 0:
                    last = 0.0; d = d * (.25 + .75 * d) * P[4]; o = 0.0; ls = 1.0 + .5 * jt
                    if T > .5: st *= .65
                    for q in range(int(C[6, 2]) ) :   # how much cloud lies between here and the Sun
                        if o * P[4] > 9: break
                        o += max(dens(x + sun[0] * ls, y + sun[1] * ls, z + sun[2] * ls, vo, we, P, False), 0) * ls * .85; ls *= 2.2
                    o *= P[4]; li = (.72 * math.exp(-o) + .28 * math.exp(-.22 * o)) * ph
                    up = .5 + .5 * min(max((y - P[0]) / (P[1] + 1), 0), 1); dep = math.exp(-d * 1.2); amb = .55 + .45 * dep
                    e0 = 0.0; e1 = 0.0; e2 = 0.0
                    for q in range(bolt.shape[0]):
                        if bolt[q, 3] > 0:
                            rr = (x - bolt[q, 0]) ** 2 + (y - bolt[q, 1]) ** 2 + (z - bolt[q, 2]) ** 2; v = bolt[q, 3] / (rr + 30) * math.exp(-math.sqrt(rr) / 26); e0 += v * .80; e1 += v * .86; e2 += v
                    c0 = C[0, 0] * li + (C[1, 0] * up + C[2, 0] * (1 - up)) * amb + e0; c1 = C[0, 1] * li + (C[1, 1] * up + C[2, 1] * (1 - up)) * amb + e1; c2 = C[0, 2] * li + (C[1, 2] * up + C[2, 2] * (1 - up)) * amb + e2
                    fg = 1 - math.exp(-t / hl); al = 1 - math.exp(-d * st)
                    r0 += T * al * (c0 * (1 - fg) + hz0 * fg); r1 += T * al * (c1 * (1 - fg) + hz1 * fg); r2 += T * al * (c2 * (1 - fg) + hz2 * fg); T *= 1 - al
                    if T < .02: break
                    t += st
                else:
                    last = st if t < fine else max(st, min(-d * P[2] * .45, 7.0)); t += last
                if t > far: break
            for q in range(bolt.shape[0]):               # haze lit by lightning
                if bolt[q, 3] > 0:
                    ex = bolt[q, 0] - cam[0]; ey = bolt[q, 1] - cam[1]; ez = bolt[q, 2] - cam[2]; e = math.sqrt(ex * ex + ey * ey + ez * ez); ca = (ex * dx + ey * dy + ez * dz) / e
                    v = bolt[q, 3] / (e * e + 60) * math.exp((ca - 1) * 9) * .55; r0 += v * .7; r1 += v * .8; r2 += v
            out[j, i, 0] = r0 + T * hz0; out[j, i, 1] = r1 + T * hz1; out[j, i, 2] = r2 + T * hz2
    return out


# ---------- the hot deep ----------
@njit(cache=True, fastmath=True)
def heat(q):
    """Colour of glowing gas; q 0 = dark, 1 = yellow-white."""
    return min(max(q * 2.3, 0), 1.25) ** 1.7, min(max(q * 1.65 - .30, 0), 1.1) ** 1.6, min(max(q * 1.5 - .72, 0), .9) ** 1.5


@njit(cache=True, fastmath=True)
def deep(W, H, cam, B, foc, cx, cy, vo, base, gain, jit):
    out = np.empty((H, W, 3), np.float32)
    for j in range(H):
        for i in range(W):
            a = (i + .5 - cx) / foc; b = (cy - j - .5) / foc
            dx = B[0, 0] * a + B[1, 0] * b + B[2, 0]; dy = B[0, 1] * a + B[1, 1] * b + B[2, 1]; dz = B[0, 2] * a + B[1, 2] * b + B[2, 2]
            n = 1 / math.sqrt(dx * dx + dy * dy + dz * dz); dx *= n; dy *= n; dz *= n; T = 1.0; r0 = 0.0; r1 = 0.0; r2 = 0.0; t = .5 + .8 * jit[j & 63, i & 63]
            for s in range(34):
                x = cam[0] + dx * t; y = cam[1] + dy * t; z = cam[2] + dz * t; st = .7 + .05 * t
                w1 = samp3(vo, x / 61, y / 120, z / 61); w2 = samp3(vo, x / 61 + .4, y / 120 + .3, z / 61 + .7)
                n = samp3(vo, x / 30 + w1 * .9, y / 46 + w2 * .9, z / 30 - w1 * .6)
                d = .05 + .55 * max(n - .42, 0); al = 1 - math.exp(-d * st)
                q = base - gain * (y - cam[1]) / 40 + (n - .5) * .75 * (.35 + base); h0, h1, h2 = heat(q)
                r0 += T * al * h0; r1 += T * al * h1; r2 += T * al * h2; T *= 1 - al; t += st
            out[j, i, 0] = r0; out[j, i, 1] = r1; out[j, i, 2] = r2
    return out


# ---------- the astronaut ----------
@njit(cache=True, fastmath=True)
def cap(x, y, z, a, b, r):
    bx = b[0] - a[0]; by = b[1] - a[1]; bz = b[2] - a[2]; px = x - a[0]; py = y - a[1]; pz = z - a[2]
    h = min(max((px * bx + py * by + pz * bz) / (bx * bx + by * by + bz * bz), 0), 1)
    return math.sqrt((px - bx * h) ** 2 + (py - by * h) ** 2 + (pz - bz * h) ** 2) - r


@njit(cache=True, fastmath=True)
def rbox(x, y, z, cx, cy, cz, hx, hy, hz, r):
    a = abs(x - cx) - hx + r; b = abs(y - cy) - hy + r; c = abs(z - cz) - hz + r
    return math.sqrt(max(a, 0) ** 2 + max(b, 0) ** 2 + max(c, 0) ** 2) + min(max(a, b, c), 0) - r


@njit(cache=True, fastmath=True)
def smin(a, b, k):
    h = max(k - abs(a - b), 0) / k; return min(a, b) - h * h * k * .25


@njit(cache=True, fastmath=True)
def body(x, y, z, J):
    """Distance to the suit and which part is nearest: 0 suit, 1 pack, 2 helmet, 3 gloves and boots, 4 stripe."""
    d = rbox(x, y, z, 0, .02, 0, .205, .30, .145, .12); m = 0
    for q in range(4):
        r = .080 if q < 2 else .112; a = J[q, 0]; b = J[q, 1]; c = J[q, 2]
        e = min(cap(x, y, z, a, b, r), cap(x, y, z, b, c, r * .88)); d2 = smin(d, e, .07)
        if e < d and q < 4:
            u = math.sqrt((x - b[0]) ** 2 + (y - b[1]) ** 2 + (z - b[2]) ** 2); v = math.sqrt((x - a[0]) ** 2 + (y - a[1]) ** 2 + (z - a[2]) ** 2); m = 4 if ((q < 2 and .11 < v < .17) or (q > 1 and .10 < u < .15 and y < b[1])) else 0
        d = d2
        ex = c[0] - b[0]; ey = c[1] - b[1]; ez = c[2] - b[2]; l = 1 / math.sqrt(ex * ex + ey * ey + ez * ez)
        if q < 2: g = math.sqrt((x - c[0] - ex * l * .05) ** 2 + (y - c[1] - ey * l * .05) ** 2 + (z - c[2] - ez * l * .05) ** 2) - .085
        else: g = cap(x, y, z, c, np.array([c[0], c[1] - .02, c[2] - .17]), .098)
        if g < d: d = g; m = 3
    p = rbox(x, y, z, 0, -.01, .215, .185, .25, .095, .05)
    if p < d: d = p; m = 1
    p = rbox(x, y, z, 0, .10, .315, .12, .07, .02, .015)
    if p < d: d = p; m = 3
    h = math.sqrt(x * x + (y - .50) ** 2 + (z + .01) ** 2) - .195
    if h < d: d = h; m = 2
    return d, m


@njit(cache=True, fastmath=True)
def _fig(n, R, J, sun, sc, sky, gnd, half):
    out = np.zeros((n, n, 4), np.float32); pal = np.array([[.80, .80, .80], [.62, .63, .66], [.86, .86, .86], [.24, .25, .28], [.86, .36, .08]])
    for j in range(n):
        for i in range(n):
            a = (i + .5 - n / 2) / (n / 2) * half; b = (n / 2 - j - .5) / (n / 2) * half
            if a * a + b * b > 1.96: continue
            ox = R[0, 0] * a + R[1, 0] * b + R[2, 0] * 2; oy = R[0, 1] * a + R[1, 1] * b + R[2, 1] * 2; oz = R[0, 2] * a + R[1, 2] * b + R[2, 2] * 2
            t = .4; near = 9.0; hit = False; px = half * 2 / n; m = 0
            for s in range(46):
                d, m = body(ox - R[2, 0] * t, oy - R[2, 1] * t, oz - R[2, 2] * t, J); near = min(near, d)
                if d < .0025: hit = True; break
                t += d * .92
                if t > 3.5: break
            if not hit:
                if near < px * .9: hit = True; al = 1 - near / (px * .9); 
                else: continue
            else: al = 1.0
            t = min(t, 3.4); x = ox - R[2, 0] * t; y = oy - R[2, 1] * t; z = oz - R[2, 2] * t; e = .004
            gx = body(x + e, y, z, J)[0] - body(x - e, y, z, J)[0]; gy = body(x, y + e, z, J)[0] - body(x, y - e, z, J)[0]; gz = body(x, y, z + e, J)[0] - body(x, y, z - e, J)[0]
            l = 1 / (math.sqrt(gx * gx + gy * gy + gz * gz) + 1e-9); gx *= l; gy *= l; gz *= l
            wx = R[0, 0] * gx + R[0, 1] * gy + R[0, 2] * gz; wy = R[1, 0] * gx + R[1, 1] * gy + R[1, 2] * gz; wz = R[2, 0] * gx + R[2, 1] * gy + R[2, 2] * gz   # view space
            ao = min(max(.35 + body(x + gx * .09, y + gy * .09, z + gz * .09, J)[0] / .09 * .65, 0), 1)
            sx = R[0, 0] * sun[0] + R[1, 0] * sun[1] + R[2, 0] * sun[2]; sy = R[0, 1] * sun[0] + R[1, 1] * sun[1] + R[2, 1] * sun[2]; sz = R[0, 2] * sun[0] + R[1, 2] * sun[1] + R[2, 2] * sun[2]
            sh = 1.0; q = .04
            for s in range(12):
                d = body(x + sx * q, y + sy * q, z + sz * q, J)[0]; sh = min(sh, 9 * d / q); q += max(d, .03)
                if sh < .02 or q > 1.4: break
            nl = max(wx * sun[0] + wy * sun[1] + wz * sun[2], 0) * max(sh, 0); fr = (1 - max(wz, 0)) ** 3; hh = .5 + .5 * wy
            hx = sun[0]; hy = sun[1]; hz = sun[2] + 1; hn = 1 / math.sqrt(hx * hx + hy * hy + hz * hz); sp = max((wx * hx + wy * hy + wz * hz) * hn, 0) ** 40 * (.8 if m == 2 else .12) * max(sh, 0)
            for c in range(3):
                am = (sky[c] * hh + gnd[c] * (1 - hh)) * ao
                out[j, i, c] = pal[m, c] * (sc[c] * nl + am) + sp * sc[c] + fr * am * .55
            out[j, i, 3] = al
    return out


def rot(ax, ay, az):
    c, s = math.cos, math.sin
    X = np.array([[1, 0, 0], [0, c(ax), -s(ax)], [0, s(ax), c(ax)]]); Y = np.array([[c(ay), 0, s(ay)], [0, 1, 0], [-s(ay), 0, c(ay)]]); Z = np.array([[c(az), -s(az), 0], [s(az), c(az), 0], [0, 0, 1]])
    return Z @ X @ Y


def figure(px, t, sun, sc, sky, gnd, tilt=-.50, turn=0.0, roll=0.0, half=1.25, flap=1.0):
    """Astronaut falling face down, seen from behind and above. px = picture pixels across. Colours are light colours."""
    w = lambda f, p: math.sin(t * f + p) * .035 * flap
    J = np.zeros((4, 3, 3))
    for q, s in ((0, -1), (1, 1)):
        J[q] = [[s * .21, .23, 0], [s * .50, .27 + w(5.1, q), .10 + w(6.3, q * 2)], [s * .66, .55 + w(6.7, q * 1.7), .20 + 1.6 * w(5.7, 1 + q)]]
    for q, s in ((2, -1), (3, 1)):
        J[q] = [[s * .10, -.27, 0], [s * .23, -.66, .03 + w(4.7, q)], [s * .30, -.90 + w(5.2, q), .36 + 1.4 * w(5.9, q * 2.2)]]
    R = rot(tilt, 0, 0) @ rot(0, 0, roll) @ rot(0, turn, 0)
    s = np.array(sun, float); s /= np.linalg.norm(s)
    return _fig(int(px), R, J, s, np.array(sc, float), np.array(sky, float), np.array(gnd, float), half)


# ---------- black hole with a disc ----------
@njit(cache=True, fastmath=True)
def hole(n, half, inc, T, nz, spin):
    """RGB + opacity; lengths in horizon radii. Light rays are bent with the exact Schwarzschild ray equation."""
    out = np.zeros((n, n, 4), np.float32); ci = math.cos(inc); si = math.sin(inc)
    for j in range(n):
        for i in range(n):
            a = (i + .5 - n / 2) / (n / 2) * half; b = (n / 2 - j - .5) / (n / 2) * half
            x = a; y = b * ci + 22 * si; z = -b * si + 22 * ci; vx = 0.0; vy = -si; vz = -ci
            hx = y * vz - z * vy; hy = z * vx - x * vz; hz = x * vy - y * vx; h2 = hx * hx + hy * hy + hz * hz; T_ = 1.0
            for s in range(260):
                r2 = x * x + y * y + z * z; r = math.sqrt(r2)
                if r < 1.0: out[j, i, 3] = 1; break
                if r > 26: break
                dt = .05 + .07 * max(r - 1, 0); k = -1.5 * h2 / (r2 * r2 * r)
                vx += k * x * dt; vy += k * y * dt; vz += k * z * dt; oy = y; x += vx * dt; y += vy * dt; z += vz * dt
                if oy * y < 0:
                    q = math.sqrt(x * x + z * z)
                    if 2.6 < q < 9:
                        an = math.atan2(z, x); w = an + spin * T * 6 / q ** 1.5
                        g = samp2(nz, w / 6.2831853 * 512 * 2, q * 26) * .8 + .2 * samp2(nz, w / 6.2831853 * 512 * 4, q * 48)
                        e = min((q - 2.6) * 1.6, 1) * min((9 - q) / 3.5, 1) * (3.2 / q) ** 1.7 * (.25 + 1.6 * g * g)
                        be = math.sqrt(.5 / q) * spin; do = 1 / (1 - be * (-z * vx + x * vz) / q / math.sqrt(vx * vx + vy * vy + vz * vz) * -1); e *= do ** 3 * 2.6
                        f = min(e, 1.4); al = min(f * 1.1, .92)
                        out[j, i, 0] += T_ * e * 1.0; out[j, i, 1] += T_ * e * (.50 + .28 * f); out[j, i, 2] += T_ * e * (.20 + .42 * f); T_ *= 1 - al
            out[j, i, 3] = max(out[j, i, 3], 1 - T_)
    return out
