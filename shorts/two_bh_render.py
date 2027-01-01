#!/usr/bin/env python3
"""Ray tracer for two black holes with glowing gas discs (used by two_black_holes.py). Units: G = c = 1, each hole has mass 1.
Light paths: the exact Schwarzschild light equation x'' = -3 M h^2 x / r^5 for each hole, the two pulls added together.
That is exact far from the pair and near one hole; it is a simplification when the holes nearly touch (labelled on screen).
Darkness: where 1/r1 + 1/r2 > 1/2, which is r = 2M around one hole and becomes one hole of twice the mass when they merge."""
import math, numpy as np, cv2
from numba import njit

FM = dict(fastmath=True, cache=True)


def fbm(h, w, cy, cx, octs, seed, gain=.55):
    """Noise that wraps around in x."""
    r = np.random.default_rng(seed); o = np.zeros((h, w), np.float32); a = 1.0; t = 0
    for i in range(octs):
        g = r.random((min(cy * 2 ** i, h) + 1, min(cx * 2 ** i, w))).astype(np.float32); n = g.shape[1]; g = np.concatenate([g[:, -2:], g, g[:, :3]], 1)
        k = w / n; b = cv2.resize(g, (int(round(g.shape[1] * k)), h), interpolation=cv2.INTER_CUBIC); s = int(2 * k); o += a * b[:, s:s + w]; t += a; a *= gain
    return o / t


def make_sky(w=12288, seed=4):
    """A star-crowded sky, as near the center of a big galaxy: simulated stars, warm glowing star clouds, dark dust lanes.
    Returned as an atlas: the sky, then half size, quarter size ... stacked, so squeezed regions stay smooth."""
    h = w // 2; r = np.random.default_rng(seed); q = 6; hh, ww = h // q, w // q
    la = np.linspace(-math.pi / 2, math.pi / 2, hh)[:, None]; lo = np.linspace(0, 2 * math.pi, ww)[None]
    n1 = fbm(hh, ww, 5, 10, 8, 3); n2 = fbm(hh, ww, 9, 18, 8, 7, .6); n3 = fbm(hh, ww, 3, 6, 5, 9)
    b = np.sin(la - .25 * np.sin(lo)) + .10 * (n3 - .5)
    band = np.exp(-(np.abs(b) / .30) ** 1.6); wide = np.exp(-(b / .62) ** 2)
    cloud = np.clip(2.3 * n1 - .62, 0, 1.3) ** 1.3
    dust = 1 / (1 + np.exp(-(n2 - .53 - .30 * (1 - np.exp(-(b / .20) ** 2))) * 26))            # dark lanes, mostly along the middle of the band
    g = band * (.35 + cloud) * (1 - .88 * dust) + .10 * wide * n1
    warm = np.array([1.0, .66, .38], np.float32); pale = np.array([.95, .84, .74], np.float32); m = np.clip(cloud * band, 0, 1)[..., None]
    glow = (.105 * g)[..., None] * (warm * (1 - m) + pale * m)
    neb = np.clip(3.2 * n3 * n2 - 1.02, 0, 1)[..., None] * wide[..., None]; glow = glow + .055 * neb * np.array([.36, .50, 1.0], np.float32)
    glow = glow.astype(np.float32) + np.array([.0022, .0026, .0046], np.float32); sky = cv2.resize(glow, (w, h), interpolation=cv2.INTER_CUBIC)
    N = 150000; z = r.uniform(-1, 1, N); lat = np.arcsin(z); lon = r.uniform(0, w, N)
    iy = np.clip(((lat / math.pi + .5) * hh).astype(int), 0, hh - 1); ix0 = np.clip((lon / q).astype(int), 0, ww - 1)
    keep = r.random(N) < np.clip(.22 + 1.1 * g[iy, ix0] , 0, 1); lat, lon = lat[keep], lon[keep]; N = len(lat)          # stars crowd in the bright clouds
    m = np.minimum((r.pareto(1.12, N) + 1) * .045, 14); bv = np.clip(r.normal(.50, .30, N), 0, 1)
    c = np.array([.60, .76, 1])[None] * (1 - bv[:, None]) + np.array([1, .68, .40])[None] * bv[:, None]; c = c + .25 * (1 - c); y = (lat / math.pi + .5) * h
    for i in range(N):
        sy = .72 + .20 * min(m[i], 4) ** .5; sx = sy / max(math.cos(lat[i]), .05); big = m[i] > 1.6; e = 6 if big else 3; ry, rx = int(sy * e) + 1, min(int(sx * e) + 1, 260); yi, xi = int(y[i]), int(lon[i])
        if yi - ry < 0 or yi + ry + 1 >= h:
            continue
        yy = np.arange(yi - ry, yi + ry + 1) - y[i]; xx = np.arange(xi - rx, xi + rx + 1) - lon[i]; ix = np.arange(xi - rx, xi + rx + 1) % w
        p = np.exp(-.5 * (yy / sy) ** 2)[:, None] * np.exp(-.5 * (xx / sx) ** 2)[None]
        if big:
            p = p + .035 * np.exp(-np.hypot(yy[:, None] / sy, xx[None] / sx) / 1.5)
        sky[yi - ry:yi + ry + 1, ix] += (m[i] * p)[..., None] * c[i]
    sky = 1 - np.exp(-sky * 1.3); at = np.zeros((2 * h, w, 3), np.uint8); y0 = 0; lv = sky
    while lv.shape[0] >= 48:
        a, bb = lv.shape[:2]; at[y0:y0 + a, :bb] = np.clip(255 * lv + r.random((a, bb, 1)), 0, 255); y0 += a; lv = cv2.resize(lv, (bb // 2, a // 2), interpolation=cv2.INTER_AREA)
    return at


def make_noise():
    """Gas pattern (radius x angle): long streaks with fine threads."""
    a = fbm(1024, 4096, 40, 5, 8, 11, .66); b = fbm(1024, 4096, 9, 3, 8, 12, .6); f = fbm(1024, 4096, 150, 9, 6, 13, .7)
    n = .45 * (a - a.mean()) / a.std() + .35 * (b - b.mean()) / b.std() + .42 * (f - f.mean()) / f.std(); return (n / n.std()).astype(np.float32)


@njit(**FM)
def tex(n, u, v):
    h, w = n.shape; v = min(max(v, 0.), .999) * (h - 1); u = (u - math.floor(u)) * w; i = int(v); j = int(u) % w; f = v - i; g = u - math.floor(u); k = (j + 1) % w; q = min(i + 1, h - 1)
    return (n[i, j] * (1 - g) + n[i, k] * g) * (1 - f) + (n[q, j] * (1 - g) + n[q, k] * g) * f


@njit(**FM)
def disc_light(rho, phi, g, rin, rout, t, hue, n):
    """Brightness, colour and opacity of the gas at one point; g = Doppler and gravity shift."""
    om = rho ** -1.5; P = 46.0; e = 0.0
    lr = math.log(rho / 3.0) / math.log(14.0 if hue < 2.5 else 230.0)
    for k in range(2):                                       # two copies of the pattern, faded in turn so it never winds up
        ph = t / P + .5 * k; fr = ph - math.floor(ph); w = 1 - abs(2 * fr - 1)
        e += w * tex(n, (phi - om * (fr - .5) * P) / (2 * math.pi) + .37 * k + .31 * math.floor(ph), lr)
    if hue > 2.5:                                            # a real hot disc (distant_quasar.py): colour and brightness from its temperature
        ed = min(max((rout - rho) / (.55 * rout), 0.), 1.); ed = ed * ed * (3 - 2 * ed); e = min(max(e, -3.), 2.6)
        T = 547000. * rho ** -.75 * max(1 - math.sqrt(6.0 / max(rho, 6.02)), 1e-4) ** .25 * g * math.exp(.10 * e)     # kelvin; gas moving toward you looks hotter
        r_ = .0262 / (math.exp(min(23587. / T, 60.)) - 1); g_ = .0183 / (math.exp(min(26160. / T, 60.)) - 1); b_ = .0086 / (math.exp(min(30942. / T, 60.)) - 1)
        r_ /= .0262 * .0273; g_ /= .0183 * .0182; b_ /= .0086 * .00863                                                 # white = 6500 K
        Y = .25 * r_ + .6 * g_ + .15 * b_ + 1e-9; I = .26 * Y ** .36 * math.exp(.92 * e - .45) * ed; a = min(1., (.62 + .5 * math.exp(.5 * e)) * min(1., ed * 2.5))
        return I * (r_ / Y) ** 1.5, I * (g_ / Y) ** 1.5, I * (b_ / Y) ** 1.5, a
    x = rho / rin; prof = x ** -1.9 * (1 - .93 / math.sqrt(x)) * 14.0
    ed = min(max((rout - rho) / (.42 * rout), 0.), 1.); ed = ed * ed * (3 - 2 * ed)
    dens = math.exp(.78 * min(max(e, -3.), 2.4) - .25) * ed               # bright threads, dark gaps
    I = prof * dens * min(g, 1.9) ** 2.7
    a = min(1.0, (.30 + .55 * dens) * min(1., ed * 2.2)) if ed > 0 else 0.
    q = min(1.0, .33 * x ** -.75 * 1.55 * g)                 # hotter = whiter
    if hue > 1.5:                                            # as eyes would see it: blue-white, because the gas is very hot
        return I * (.36 + .52 * q), I * (.60 + .33 * q), I * 1.06, a
    if hue < .5:
        return I * 1.0, I * (.34 + .50 * q), I * (.07 + .62 * q * q), a
    return I * (.22 + .62 * q), I * (.44 + .48 * q), I * 1.05, a


@njit(**FM)
def ray(vx, vy, vz, cam, c1, c2, n1, n2, d1, d2, t, noise, far0):
    """Follow one light ray back. Returns gas colour, how much sky shows through, and the sky direction."""
    x, y, z = cam[0], cam[1], cam[2]; tr = 1.0; cr = cg = cb = 0.0; dead = False
    s1 = (x - c1[0]) * n1[0] + (y - c1[1]) * n1[1] + (z - c1[2]) * n1[2]; s2 = (x - c2[0]) * n2[0] + (y - c2[1]) * n2[1] + (z - c2[2]) * n2[2]
    one = abs(c2[0]) > 1e6                                   # single hole: a shorter loop, same light equation
    if one:
        for st in range(420):
            ax = x - c1[0]; ay = y - c1[1]; az = z - c1[2]; q = ax * ax + ay * ay + az * az; r1 = math.sqrt(q)
            if r1 < 2.012: dead = True; break
            dt = max(.02, .13 * r1 if r1 < 14 else .22 * r1 - 1.26)
            if r1 < 5: dt *= .55
            px, py, pz = x, y, z; hx = ay * vz - az * vy; hy = az * vx - ax * vz; hz = ax * vy - ay * vx; h2 = -3 * (hx * hx + hy * hy + hz * hz); k1 = h2 / (q * q * r1)
            mx = vx + .5 * dt * k1 * ax; my = vy + .5 * dt * k1 * ay; mz = vz + .5 * dt * k1 * az
            ax += .5 * dt * vx; ay += .5 * dt * vy; az += .5 * dt * vz; q = ax * ax + ay * ay + az * az; r1 = math.sqrt(q)
            hx = ay * mz - az * my; hy = az * mx - ax * mz; hz = ax * my - ay * mx; k1 = -3 * (hx * hx + hy * hy + hz * hz) / (q * q * r1)
            x += dt * mx; y += dt * my; z += dt * mz; vx += dt * k1 * ax; vy += dt * k1 * ay; vz += dt * k1 * az
            s = (x - c1[0]) * n1[0] + (y - c1[1]) * n1[1] + (z - c1[2]) * n1[2]; s0 = s1; s1 = s
            if s * s0 < 0 and d1[3] > 0:
                u = s0 / (s0 - s); X = px + (x - px) * u - c1[0]; Y = py + (y - py) * u - c1[1]; Z = pz + (z - pz) * u - c1[2]; rho = math.sqrt(X * X + Y * Y + Z * Z)
                if d1[0] < rho < d1[1]:
                    ex, ey, ez = n1[1], -n1[0], 0.0; m = math.sqrt(ex * ex + ey * ey) + 1e-9; ex /= m; ey /= m
                    fx = n1[1] * ez - n1[2] * ey; fy = n1[2] * ex - n1[0] * ez; fz = n1[0] * ey - n1[1] * ex
                    A = X * ex + Y * ey + Z * ez; B = X * fx + Y * fy + Z * fz; phi = math.atan2(B, A); be = 1 / math.sqrt(rho); vl = math.sqrt(vx * vx + vy * vy + vz * vz)
                    tx = (fx * A - ex * B) / rho; ty = (fy * A - ey * B) / rho; tz = (fz * A - ez * B) / rho
                    g = math.sqrt(max(1 - 3 / rho, .02)) / (1 + be * (tx * vx + ty * vy + tz * vz) / vl)
                    lr, lg, lb, al = disc_light(rho, phi, g, d1[0], d1[1], t, d1[2], noise)
                    cr += tr * lr * d1[3]; cg += tr * lg * d1[3]; cb += tr * lb * d1[3]; tr *= 1 - al * min(1., d1[3] * 1.5)
            if tr < .01: dead = True; break
            if x * x + y * y + z * z > far0 * far0 and x * vx + y * vy + z * vz > 0: break
    for st in range(0 if one else 420):
        ax = x - c1[0]; ay = y - c1[1]; az = z - c1[2]; bx = x - c2[0]; by = y - c2[1]; bz = z - c2[2]
        r1 = math.sqrt(ax * ax + ay * ay + az * az); r2 = math.sqrt(bx * bx + by * by + bz * bz)
        if 1 / r1 + 1 / r2 > .497:
            dead = True; break
        rm = min(r1, r2); dt = max(.02, .13 * rm if rm < 14 else .22 * rm - 1.26)
        if rm < 5: dt *= .55
        px, py, pz = x, y, z
        # midpoint step
        hx = ay * vz - az * vy; hy = az * vx - ax * vz; hz = ax * vy - ay * vx; k1 = -3 * (hx * hx + hy * hy + hz * hz) / r1 ** 5
        hx = by * vz - bz * vy; hy = bz * vx - bx * vz; hz = bx * vy - by * vx; k2 = -3 * (hx * hx + hy * hy + hz * hz) / r2 ** 5
        mx = vx + .5 * dt * (k1 * ax + k2 * bx); my = vy + .5 * dt * (k1 * ay + k2 * by); mz = vz + .5 * dt * (k1 * az + k2 * bz)
        qx = x + .5 * dt * vx; qy = y + .5 * dt * vy; qz = z + .5 * dt * vz
        ax = qx - c1[0]; ay = qy - c1[1]; az = qz - c1[2]; bx = qx - c2[0]; by = qy - c2[1]; bz = qz - c2[2]
        r1 = math.sqrt(ax * ax + ay * ay + az * az); r2 = math.sqrt(bx * bx + by * by + bz * bz)
        hx = ay * mz - az * my; hy = az * mx - ax * mz; hz = ax * my - ay * mx; k1 = -3 * (hx * hx + hy * hy + hz * hz) / r1 ** 5
        hx = by * mz - bz * my; hy = bz * mx - bx * mz; hz = bx * my - by * mx; k2 = -3 * (hx * hx + hy * hy + hz * hz) / r2 ** 5
        x += dt * mx; y += dt * my; z += dt * mz
        vx += dt * (k1 * ax + k2 * bx); vy += dt * (k1 * ay + k2 * by); vz += dt * (k1 * az + k2 * bz)
        for h in range(2):
            c = c1 if h == 0 else c2; n = n1 if h == 0 else n2; D = d1 if h == 0 else d2
            s = (x - c[0]) * n[0] + (y - c[1]) * n[1] + (z - c[2]) * n[2]; s0 = s1 if h == 0 else s2
            if h == 0: s1 = s
            else: s2 = s
            if s * s0 < 0 and D[3] > 0:
                u = s0 / (s0 - s); X = px + (x - px) * u - c[0]; Y = py + (y - py) * u - c[1]; Z = pz + (z - pz) * u - c[2]
                rho = math.sqrt(X * X + Y * Y + Z * Z)
                if D[0] < rho < D[1]:
                    # a frame inside the disc plane, for the angle around the hole
                    ex, ey, ez = n[1], -n[0], 0.0; m = math.sqrt(ex * ex + ey * ey) + 1e-9; ex /= m; ey /= m
                    fx = n[1] * ez - n[2] * ey; fy = n[2] * ex - n[0] * ez; fz = n[0] * ey - n[1] * ex
                    A = X * ex + Y * ey + Z * ez; B = X * fx + Y * fy + Z * fz; phi = math.atan2(B, A)
                    be = 1 / math.sqrt(rho); vl = math.sqrt(vx * vx + vy * vy + vz * vz)
                    tx = -A / rho * 0 + (fx * A - ex * B) / rho; ty = (fy * A - ey * B) / rho; tz = (fz * A - ez * B) / rho
                    g = math.sqrt(max(1 - 3 / rho, .02)) / (1 + be * (tx * vx + ty * vy + tz * vz) / vl)
                    lr, lg, lb, al = disc_light(rho, phi, g, D[0], D[1], t, D[2], noise)
                    cr += tr * lr * D[3]; cg += tr * lg * D[3]; cb += tr * lb * D[3]; tr *= 1 - al * min(1., D[3] * 1.5)
        if tr < .01:
            dead = True; break
        if x * x + y * y + z * z > far0 * far0 and x * vx + y * vy + z * vz > 0:
            break
    if dead: return cr, cg, cb, 0.0, 0., 0., 0.
    vl = 1 / math.sqrt(vx * vx + vy * vy + vz * vz); return cr, cg, cb, tr, vx * vl, vy * vl, vz * vl


@njit(**FM)
def lonlat(x, y, z):
    return math.atan2(z, x) / (2 * math.pi) + .5, math.asin(min(max(y, -1.), 1.)) / math.pi + .5


@njit(**FM)
def tap(at, u, v, l, o):
    """Add nothing, just read level l of the sky atlas at (u, v), both 0 to 1."""
    H0 = at.shape[1] // 2; w = at.shape[1] >> l; h = H0 >> l; y0 = 2 * (H0 - h); u = u * w - .5; v = min(max(v * h - .5, 0.), h - 1.001)
    a = math.floor(u); fu = u - a; i0 = int(a) % w; i1 = i0 + 1 if i0 + 1 < w else 0; q = int(v); fv = v - q; j0 = y0 + q; j1 = min(j0 + 1, y0 + h - 1)
    w00 = (1 - fu) * (1 - fv) / 255; w10 = fu * (1 - fv) / 255; w01 = (1 - fu) * fv / 255; w11 = fu * fv / 255
    for k in range(3): o[k] = at[j0, i0, k] * w00 + at[j0, i1, k] * w10 + at[j1, i0, k] * w01 + at[j1, i1, k] * w11


@njit(**FM)
def smooth(N, j, i, s, tc, tt, td):
    """Can the square of nodes (j, i) .. (j+s, i+s) be filled in from its corners?"""
    lo = 9.; hi = -1.; tl = 9.; th = -1.
    for a in (0, s):
        for b in (0, s):
            q = N[j + a, i + b]; c = q[0] + q[1] + q[2]; lo = min(lo, c); hi = max(hi, c); tl = min(tl, q[3]); th = max(th, q[3])
    if hi - lo > tc * (1 + 2 * lo) or th - tl > tt: return False
    if th > .02:
        if tl <= 0: return False
        p = N[j, i]
        for a, b in ((0, s), (s, 0), (s, s)):
            q = N[j + a, i + b]
            if (p[4] - q[4]) ** 2 + (p[5] - q[5]) ** 2 + (p[6] - q[6]) ** 2 > td * td: return False
    return True


@njit(**FM)
def trace(W, H, f, cx, cy, cam, R, c1, c2, n1, n2, d1, d2, t, at, noise, gain, out, sq=1.0, soft=0.0):
    """Full-resolution picture with fewer rays: every 4th pixel first, then every 2nd, then single pixels wherever something changes.
    d1, d2 = (rin, rout, hue, brightness) of each disc. sq > 1 squeezes the visible sky toward the plane between the holes."""
    ex = c1 - c2; sep = math.sqrt(ex[0] ** 2 + ex[1] ** 2 + ex[2] ** 2); ex = ex / (sep + 1e-12)
    if sep > 1e4: sep = 0.0                                  # one hole only: the other is parked far away
    far0 = max(3.0 * sep, 60.0) + math.sqrt(cam[0] ** 2 + cam[1] ** 2 + cam[2] ** 2)
    if d1[2] > 2.5: far0 = max(far0, 1.05 * d1[1])

    def node(px, py):
        a = (px + .5 - cx) / f; b = -(py + .5 - cy) / f; l = 1 / math.sqrt(1 + a * a + b * b)
        vx = (R[0, 0] * a + R[1, 0] * b + R[2, 0]) * l; vy = (R[0, 1] * a + R[1, 1] * b + R[2, 1]) * l; vz = (R[0, 2] * a + R[1, 2] * b + R[2, 2]) * l
        if sq > 1.001:
            pq = (vx * ex[0] + vy * ex[1] + vz * ex[2]) * (sq - 1); vx += pq * ex[0]; vy += pq * ex[1]; vz += pq * ex[2]; pq = 1 / math.sqrt(vx * vx + vy * vy + vz * vz); vx *= pq; vy *= pq; vz *= pq
        return ray(vx, vy, vz, cam, c1, c2, n1, n2, d1, d2, t, noise, far0)
    bw = (W + 3) // 4; bh = (H + 3) // 4; N = np.zeros((2 * bh + 1, 2 * bw + 1, 7), np.float32); has = np.zeros((2 * bh + 1, 2 * bw + 1), np.uint8)
    for j in range(0, 2 * bh + 1, 2):
        for i in range(0, 2 * bw + 1, 2):
            q = node(2 * i, 2 * j); has[j, i] = 1
            for k in range(7): N[j, i, k] = q[k]
    F0 = np.zeros((bh, bw), np.uint8)
    for j in range(bh):
        for i in range(bw):
            if not smooth(N, 2 * j, 2 * i, 2, .012, .012, .03): F0[j, i] = 1
    count = 0; nf = 0; px3 = np.zeros(3)
    for bj in range(bh):
        for bi in range(bw):
            fine = False
            for a in range(max(bj - 1, 0), min(bj + 2, bh)):
                for b in range(max(bi - 1, 0), min(bi + 2, bw)):
                    if F0[a, b]: fine = True
            if fine:
                nf += 1
                for a in range(3):
                    for b in range(3):
                        if not has[2 * bj + a, 2 * bi + b]:
                            q = node(2 * (2 * bi + b), 2 * (2 * bj + a)); has[2 * bj + a, 2 * bi + b] = 1
                            for k in range(7): N[2 * bj + a, 2 * bi + b, k] = q[k]
            s = 1 if fine else 2; st = 2 * s
            for cj in range(2 * bj, 2 * bj + 2, s):
                for ci in range(2 * bi, 2 * bi + 2, s):
                    ok = True if not fine else smooth(N, cj, ci, 1, .16, .14, .04); A = N[cj, ci]; B = N[cj, ci + s]; C = N[cj + s, ci]; D = N[cj + s, ci + s]
                    has_sky = ok and max(A[3], B[3], C[3], D[3]) > .01
                    if has_sky:                              # how far the sky moves per pixel, and along which way it is stretched
                        ax = .5 * (B[4] - A[4] + D[4] - C[4]) / st; ay = .5 * (B[5] - A[5] + D[5] - C[5]) / st; az = .5 * (B[6] - A[6] + D[6] - C[6]) / st
                        bx = .5 * (C[4] - A[4] + D[4] - B[4]) / st; by = .5 * (C[5] - A[5] + D[5] - B[5]) / st; bz = .5 * (C[6] - A[6] + D[6] - B[6]) / st
                        ua, va = lonlat(A[4], A[5], A[6]); ub, vb = lonlat(B[4], B[5], B[6]); uc, vc = lonlat(C[4], C[5], C[6]); ud, vd = lonlat(D[4], D[5], D[6])
                        if ub - ua > .5: ub -= 1             # across the seam
                        if ua - ub > .5: ub += 1
                        if uc - ua > .5: uc -= 1
                        if ua - uc > .5: uc += 1
                        if ud - ua > .5: ud -= 1
                        if ua - ud > .5: ud += 1
                        kt = at.shape[1] / (2 * math.pi); la = math.sqrt(ax * ax + ay * ay + az * az) * kt; lb = math.sqrt(bx * bx + by * by + bz * bz) * kt
                        eu = .5 * (ub - ua + ud - uc) / st; ev = .5 * (vb - va + vd - vc) / st
                        if lb > la: la, lb = lb, la; eu = .5 * (uc - ua + ud - ub) / st; ev = .5 * (vc - va + vd - vb) / st
                        ns = min(max(int(math.ceil(la / max(lb, 1.0) - .3)), 1), 6); lod = min(max(math.log2(max(la / ns, lb, 1e-6)), 0.) + soft, 6.99); l0 = int(lod); lf = lod - l0
                    for y in range(2 * cj, min(2 * cj + st, H)):
                        for x in range(2 * ci, min(2 * ci + st, W)):
                            if ok:
                                u = (x - 2 * ci) / st; v = (y - 2 * cj) / st; w0 = (1 - u) * (1 - v); w1 = u * (1 - v); w2 = (1 - u) * v; w3 = u * v
                                r = A[0] * w0 + B[0] * w1 + C[0] * w2 + D[0] * w3; g = A[1] * w0 + B[1] * w1 + C[1] * w2 + D[1] * w3; b_ = A[2] * w0 + B[2] * w1 + C[2] * w2 + D[2] * w3; tr = A[3] * w0 + B[3] * w1 + C[3] * w2 + D[3] * w3
                                if tr > .01:
                                    U = ua * w0 + ub * w1 + uc * w2 + ud * w3; V = va * w0 + vb * w1 + vc * w2 + vd * w3; gn = tr * gain / ns
                                    for i_ in range(ns):
                                        o = (i_ + .5) / ns - .5; m = gn * (1 - lf) if lf > .04 else gn; tap(at, U + o * eu, V + o * ev, l0, px3); r += m * px3[0]; g += m * px3[1]; b_ += m * px3[2]
                                        if lf > .04 and l0 < 6: m = gn * lf; tap(at, U + o * eu, V + o * ev, l0 + 1, px3); r += m * px3[0]; g += m * px3[1]; b_ += m * px3[2]
                            else:                            # an edge: two rays for this pixel
                                r = g = b_ = 0.0; count += 1
                                for sx, sy in ((-.25, -.25), (.25, .25)):
                                    q = node(x + sx, y + sy); r += .5 * min(q[0], 6.); g += .5 * min(q[1], 6.); b_ += .5 * min(q[2], 6.)
                                    if q[3] > .01:
                                        U, V = lonlat(q[4], q[5], q[6]); tap(at, U, V, min(3 + int(soft), 6), px3); m = .5 * q[3] * gain; r += m * px3[0]; g += m * px3[1]; b_ += m * px3[2]
                            out[y, x, 0] = r; out[y, x, 1] = g; out[y, x, 2] = b_
    return nf / (bw * bh), count / (W * H)


# ---------- the astronaut: a small 3D figure built from rounded shapes ----------
@njit(**FM)
def cap(px, py, pz, ax, ay, az, bx, by, bz, r0, r1):
    ux = bx - ax; uy = by - ay; uz = bz - az; wx = px - ax; wy = py - ay; wz = pz - az
    h = min(max((wx * ux + wy * uy + wz * uz) / (ux * ux + uy * uy + uz * uz), 0.), 1.)
    return math.sqrt((wx - ux * h) ** 2 + (wy - uy * h) ** 2 + (wz - uz * h) ** 2) - (r0 + (r1 - r0) * h)


@njit(**FM)
def box(px, py, pz, cx, cy, cz, sx, sy, sz, r):
    a = abs(px - cx) - sx + r; b = abs(py - cy) - sy + r; c = abs(pz - cz) - sz + r
    return math.sqrt(max(a, 0.) ** 2 + max(b, 0.) ** 2 + max(c, 0.) ** 2) + min(max(a, b, c), 0.) - r


@njit(**FM)
def smin(a, b, k):
    h = max(k - abs(a - b), 0.) / k; return min(a, b) - h * h * k * .25


@njit(**FM)
def body(x, y, z, sw):
    """Distance to the figure and the material: 0 suit, 1 visor, 2 pack, 3 stripe. Facing +z, about 2 units tall."""
    s = smin(cap(x, y, z, 0, .12, 0, 0, .48, 0, .215, .235), cap(x, y, z, 0, -.08, 0, 0, .1, 0, .20, .20), .1)
    for q in (-1., 1.):
        a = .06 * sw * q
        s = smin(s, cap(x, y, z, q * .25, .52, 0, q * .47, .27 + a, .06, .105, .085), .06); s = smin(s, cap(x, y, z, q * .47, .27 + a, .06, q * .60, .02 + 2 * a, .22, .085, .068), .03)
        s = smin(s, cap(x, y, z, q * .60, .02 + 2 * a, .22, q * .63, -.06 + 2 * a, .26, .078, .070), .02)
        s = smin(s, cap(x, y, z, q * .12, -.14, 0, q * .19, -.58, .10 + a, .125, .10), .06); s = smin(s, cap(x, y, z, q * .19, -.58, .10 + a, q * .20, -.98, -.06 + a, .10, .085), .03)
        s = smin(s, cap(x, y, z, q * .20, -1.05, -.05 + a, q * .21, -1.09, .09 + a, .085, .075), .03)
    m = 0; h = math.sqrt(x * x + (y - .86) ** 2 + (z - .01) ** 2) - .215; s = smin(s, h, .03)
    v = math.sqrt((x / 1.0) ** 2 + ((y - .87) / .92) ** 2 + (z - .055) ** 2) - .192
    if v < s: s = v; m = 1
    p = box(x, y, z, 0, .36, -.30, .22, .33, .13, .06)
    if p < s: s = p; m = 2
    for q in (-1., 1.):
        b = cap(x, y, z, q * .385, .365 + .03 * sw * q, .036, q * .405, .345 + .03 * sw * q, .042, .104, .104)
        if b < s: s = b; m = 3
    return s, m


@njit(**FM)
def figure(n_w, n_h, sc, R, L1, C1, L2, C2, sw, out):
    """R rows: right, up, back of the picture in body coordinates. L1, L2: light directions in body coordinates."""
    for j in range(n_h):
        for i in range(n_w):
            a = (i + .5 - n_w / 2) / sc; b = -(j + .5 - n_h / 2) / sc; t = -2.0; hit = False; mn = 9.0; m = 0
            for k in range(70):
                x = R[0, 0] * a + R[1, 0] * b + R[2, 0] * t; y = R[0, 1] * a + R[1, 1] * b + R[2, 1] * t; z = R[0, 2] * a + R[1, 2] * b + R[2, 2] * t
                d, m = body(x, y, z, sw); mn = min(mn, d)
                if d < .0015: hit = True; break
                t += d * .85
                if t > 2: break
            al = 1. if hit else max(0., 1 - mn * sc * 1.0)
            out[j, i, 3] = al
            if al <= 0: continue
            e = .004; d0 = body(x, y, z, sw)[0]; nx = body(x + e, y, z, sw)[0] - d0; ny = body(x, y + e, z, sw)[0] - d0; nz = body(x, y, z + e, sw)[0] - d0
            l = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9; nx /= l; ny /= l; nz /= l
            ao = min(1., max(.25, body(x + .1 * nx, y + .1 * ny, z + .1 * nz, sw)[0] / .1))
            fre = max(0., 1 + (nx * R[2, 0] + ny * R[2, 1] + nz * R[2, 2])) ** 3
            fold = 1 + (.10 * math.sin(46 * y + 9 * math.sin(7 * x)) * math.sin(23 * z + 5 * x) if m == 0 else 0.)
            al3 = (.82, .82, .84) if m == 0 else (.05, .05, .06) if m == 1 else (.62, .63, .66) if m == 2 else (.75, .20, .12)
            for q in range(3):
                c = .055
                for L, C in ((L1, C1), (L2, C2)):
                    nl = nx * L[0] + ny * L[1] + nz * L[2]; c += C[q] * (max(0., nl * .85 + .15) ** 1.3 * fold + 1.3 * fre * max(0., nl + .35))
                c *= al3[q] * ao
                if m == 1:                                   # the visor mirrors both glowing discs
                    rx, ry, rz = R[2, 0], R[2, 1], R[2, 2]; k = 2 * (rx * nx + ry * ny + rz * nz); rx -= k * nx; ry -= k * ny; rz -= k * nz
                    for L, C in ((L1, C1), (L2, C2)):
                        c += 1.6 * C[q] * max(0., rx * L[0] + ry * L[1] + rz * L[2]) ** 22
                out[j, i, q] = c
    return out


# ---------- your own gloves, seen from inside the helmet (camera coordinates: right, up, forward) ----------
@njit(**FM)
def h3(i, j, k):
    n = (i * 374761393 + j * 668265263 + k * 1274126177) & 0xffffffff; n = ((n ^ (n >> 13)) * 1103515245) & 0xffffffff; return ((n ^ (n >> 16)) & 0xffff) / 65535.0


@njit(**FM)
def vn(x, y, z):
    """Smooth 3D noise, 0 to 1."""
    i = math.floor(x); j = math.floor(y); k = math.floor(z); a = x - i; b = y - j; c = z - k; i = int(i); j = int(j); k = int(k); a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b); c = c * c * (3 - 2 * c)
    p = (h3(i, j, k) * (1 - a) + h3(i + 1, j, k) * a) * (1 - b) + (h3(i, j + 1, k) * (1 - a) + h3(i + 1, j + 1, k) * a) * b
    q = (h3(i, j, k + 1) * (1 - a) + h3(i + 1, j, k + 1) * a) * (1 - b) + (h3(i, j + 1, k + 1) * (1 - a) + h3(i + 1, j + 1, k + 1) * a) * b
    return p * (1 - c) + q * c


@njit(**FM)
def tube(x, y, z, r):
    """Hard-edged ring around the wrist: r = (ax, ay, az, bx, by, bz, radius, rounding)."""
    ux = r[3] - r[0]; uy = r[4] - r[1]; uz = r[5] - r[2]; L = math.sqrt(ux * ux + uy * uy + uz * uz); ux /= L; uy /= L; uz /= L
    wx = x - r[0]; wy = y - r[1]; wz = z - r[2]; s = wx * ux + wy * uy + wz * uz; q = math.sqrt(max(wx * wx + wy * wy + wz * wz - s * s, 0.))
    a = q - r[6] + r[7]; b = abs(s - L / 2) - L / 2 + r[7]; return min(max(a, b), 0.) + math.sqrt(max(a, 0.) ** 2 + max(b, 0.) ** 2) - r[7]


@njit(**FM)
def hand(x, y, z, H, G2):
    """H: capsules of the glove and sleeve, softly joined. G2: hard rings. Returns distance and part (-1 glove, 0.. ring)."""
    d = 9.0; m = -1
    for k in range(H.shape[0]):
        h = H[k]; d = smin(d, cap(x, y, z, h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7]), h[8])
    for k in range(G2.shape[0]):
        if k == 0 and (x - G2[1, 0]) ** 2 + (y - G2[1, 1]) ** 2 + (z - G2[1, 2]) ** 2 > (min(d, .3) + .10) ** 2: break    # rings are too far to matter
        e = tube(x, y, z, G2[k])
        if e < d: d = e; m = k
    return d, m


@njit(**FM)
def cloth(x, y, z, F, fs, part, q):
    """Height of the cloth surface: creases, padding, stitching. F: hand frame (origin, across, along); q = 1 right hand, -1 left."""
    X = x - F[0, 0]; Y = y - F[0, 1]; Z = z - F[0, 2]; u = (X * F[1, 0] + Y * F[1, 1] + Z * F[1, 2]) * q; v = X * F[2, 0] + Y * F[2, 1] + Z * F[2, 2]; w = X * F[3, 0] + Y * F[3, 1] + Z * F[3, 2]
    sl = (x - F[4, 0]) * F[5, 0] + (y - F[4, 1]) * F[5, 1] + (z - F[4, 2]) * F[5, 2]
    if sl < -.012:                                           # sleeve: broad folds that run around the arm
        v = sl
        n = vn(u * 13 + 3, v * 34 + 2.2 * vn(u * 7, v * 6, w * 7), w * 13); m = vn(u * 22, v * 60 + 9, w * 22); return .0170 * n + .0048 * m + .0007 * vn(u * 130, v * 130, w * 130)
    h = .0030 * vn(u * 30, v * 46 + 5, w * 30) + .0012 * vn(u * 80, v * 95, w * 80)
    if part >= 0:                                            # fingers: creases at the joints
        for c in (.0, .36, .70):
            t = (fs - c) / .045; h -= .0032 * math.exp(-t * t); t = (fs - c - .085) / .03; h -= .0014 * math.exp(-t * t); t = (fs - c + .085) / .03; h -= .0014 * math.exp(-t * t)
    else:                                                    # back of the hand: a padded panel with a stitched edge
        a = max(abs(u + .004) / .048, abs(v - .052) / .036); h += .0042 / (1 + math.exp((a - 1) * 26)); t = (a - .88) / .03; h -= .0011 * math.exp(-t * t)
        t = (v + .034) / .006; h -= .0022 * math.exp(-t * t)
    return h


@njit(**FM)
def gloves(w, h, f, cx, cy, y0, H, G2, F, q_, L1, C1, L2, C2, amb, out):
    """Perspective view of one glove; only picture rows from y0 down are computed. H is in the same units as the rays."""
    mx = my = mz = 0.0; n = H.shape[0]
    for k in range(n):
        mx += (H[k, 0] + H[k, 3]) / (2 * n); my += (H[k, 1] + H[k, 4]) / (2 * n); mz += (H[k, 2] + H[k, 5]) / (2 * n)
    R = 0.0
    for k in range(n):
        for q in (0, 3):
            R = max(R, math.sqrt((H[k, q] - mx) ** 2 + (H[k, q + 1] - my) ** 2 + (H[k, q + 2] - mz) ** 2) + H[k, 6])
    N = np.empty((n, 10)); ID = np.empty(n, np.int64)
    for j in range(h):
        for i in range(w):
            a = (i + .5 - cx) / f; b = -(j + y0 + .5 - cy) / f; l = 1 / math.sqrt(a * a + b * b + 1); a *= l; b *= l; c = l
            tm = a * mx + b * my + c * mz; q2 = mx * mx + my * my + mz * mz - tm * tm
            if q2 > R * R: continue
            n_near = 0; close = False                        # keep only the parts this ray passes close to (same picture, much faster)
            for k in range(n):
                ux = .5 * (H[k, 0] + H[k, 3]); uy = .5 * (H[k, 1] + H[k, 4]); uz = .5 * (H[k, 2] + H[k, 5]); hl = .5 * math.sqrt((H[k, 0] - H[k, 3]) ** 2 + (H[k, 1] - H[k, 4]) ** 2 + (H[k, 2] - H[k, 5]) ** 2) + max(H[k, 6], H[k, 7]) + .02
                td = a * ux + b * uy + c * uz; q2k = ux * ux + uy * uy + uz * uz - td * td
                if q2k < hl * hl: close = True
                if q2k < (hl + .03) ** 2:
                    for q in range(10): N[n_near, q] = H[k, q]
                    ID[n_near] = k; n_near += 1
            if not close: continue
            G = N[:n_near]; q2 = math.sqrt(R * R - q2)
            t = max(tm - q2, .02); te = tm + q2; mn = 9.0; hit = False; tn = t
            for k in range(60):
                d = hand(a * t, b * t, c * t, G, G2)[0]
                if d / t < mn: mn = d / t; tn = t
                if d < .0010: hit = True; break
                t += d * .97
                if t > te: break
            al = 1. if hit else max(0., 1 - mn * f)
            if al <= 0 or al < out[j, i, 3]: continue
            t = tn; x = a * t; y = b * t; z = c * t; e = .0012; d0, part = hand(x, y, z, G, G2)
            nx = hand(x + e, y, z, G, G2)[0] - d0; ny = hand(x, y + e, z, G, G2)[0] - d0; nz = hand(x, y, z + e, G, G2)[0] - d0; m = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9; nx /= m; ny /= m; nz /= m
            kb = 0; db = 9.0
            for k in range(n_near):
                u = cap(x, y, z, G[k, 0], G[k, 1], G[k, 2], G[k, 3], G[k, 4], G[k, 5], G[k, 6], G[k, 7])
                if u < db: db = u; kb = k
            g_ = G[kb]; fin = int(g_[9]); fs = 0.0            # which finger, and how far along it (0 knuckle, 1 tip)
            if fin >= 0:
                ux = g_[3] - g_[0]; uy = g_[4] - g_[1]; uz = g_[5] - g_[2]; s = min(max(((x - g_[0]) * ux + (y - g_[1]) * uy + (z - g_[2]) * uz) / (ux * ux + uy * uy + uz * uz), -.3), 1.3)
                seg = fin % 10; fs = (seg + s) * .35 if seg < 2 else .70 + .30 * s; fin = fin // 10
            X = x - F[0, 0]; Y = y - F[0, 1]; Z = z - F[0, 2]; v = X * F[2, 0] + Y * F[2, 1] + Z * F[2, 2]; slv = (x - F[4, 0]) * F[5, 0] + (y - F[4, 1]) * F[5, 1] + (z - F[4, 2]) * F[5, 2] < -.012
            if part < 0:                                     # cloth relief tilts the surface
                q = float(q_); e = .0011; c0 = cloth(x, y, z, F, fs, fin, q); d_s = 0.0
                if fin >= 0:
                    L = math.sqrt(ux * ux + uy * uy + uz * uz); d_s = e / L * (.35 if seg < 2 else .30)
                    gx = cloth(x + e, y, z, F, fs + d_s * ux / L, fin, q) - c0; gy = cloth(x, y + e, z, F, fs + d_s * uy / L, fin, q) - c0; gz = cloth(x, y, z + e, F, fs + d_s * uz / L, fin, q) - c0
                else:
                    gx = cloth(x + e, y, z, F, fs, fin, q) - c0; gy = cloth(x, y + e, z, F, fs, fin, q) - c0; gz = cloth(x, y, z + e, F, fs, fin, q) - c0
                nx -= .95 * gx / e; ny -= .95 * gy / e; nz -= .95 * gz / e; m = 1 / math.sqrt(nx * nx + ny * ny + nz * nz); nx *= m; ny *= m; nz *= m
            ao = min(1., max(.25, hand(x + .04 * nx, y + .04 * ny, z + .04 * nz, G, G2)[0] / .04)); nv = -(nx * a + ny * b + nz * c); fre = min(max(0., 1 - max(nv, 0.)), .85) ** 3
            if part >= 0:                                    # wrist joint: metal, with one blue band
                cr, cg, cb, sp, po = (.34, .35, .37, 1.5, 38.) if part != 1 else (.05, .16, .42, .7, 24.)
            elif fin >= 0 and fs > .74 and not slv: cr, cg, cb, sp, po = .20, .22, .25, .55, 20.                                  # rubber fingertips
            elif slv: cr, cg, cb, sp, po = .74, .74, .75, .06, 6.                                               # white sleeve
            else: cr, cg, cb, sp, po = .56, .565, .58, .10, 8.
            if part < 0 and fin < 0 and not slv:
                u = (X * F[1, 0] + Y * F[1, 1] + Z * F[1, 2]) * q_
                if max(abs(u + .004) / .048, abs(v - .052) / .036) < .97: cr, cg, cb, sp, po = .30, .32, .36, .30, 14.   # rubber panel on the back of the hand
            dirt = .86 + .22 * vn(X * 26, Y * 26, Z * 26)
            r = g = b_ = 0.0
            for q in range(2):
                L = L1 if q == 0 else L2; C = C1 if q == 0 else C2; nl = nx * L[0] + ny * L[1] + nz * L[2]; di = max(0., (nl + .22) / 1.22) ** 1.25
                sh = 1.0
                if nl > 0:                                   # soft shadow of the fingers on each other
                    for o in (.022, .05, .09): sh = min(sh, max(0., 1.0 * hand(x + (o * L[0] + .006 * nx), y + (o * L[1] + .006 * ny), z + (o * L[2] + .006 * nz), G, G2)[0] / (o * .30)))
                    sh = .25 + .75 * min(sh, 1.)
                hx = L[0] - a; hy = L[1] - b; hz = L[2] - c; m = 1 / math.sqrt(hx * hx + hy * hy + hz * hz + 1e-9); s = max(0., (nx * hx + ny * hy + nz * hz) * m) ** po * sp
                k_ = di * sh; k2 = s * sh + (.55 + sp) * fre * max(0., nl + .45)
                r += C[0] * (k_ * cr + k2 * .55); g += C[1] * (k_ * cg + k2 * .55); b_ += C[2] * (k_ * cb + k2 * .55)
            out[j, i, 0] = (r * dirt + amb * cr) * ao; out[j, i, 1] = (g * dirt + amb * cg) * ao; out[j, i, 2] = (b_ * dirt + amb * 1.1 * cb) * ao; out[j, i, 3] = al
    return out
