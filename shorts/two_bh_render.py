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


def make_sky(w=8192, seed=4):
    """A star-crowded sky, as near the center of a big galaxy: simulated stars, soft warm glow."""
    h = w // 2; r = np.random.default_rng(seed); sky = np.zeros((h, w, 3), np.float32)
    la = np.linspace(-math.pi / 2, math.pi / 2, h)[:, None]; n = fbm(h // 8, w // 8, 5, 10, 6, 3); n = cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
    g = np.exp(-(np.sin(la - .25 * np.sin(np.linspace(0, 2 * math.pi, w))[None]) / .42) ** 2) * np.clip(1.7 * n - .42, 0, 1)
    sky += (.030 * g)[..., None] * np.array([1.0, .80, .62], np.float32) + np.array([.0035, .004, .007], np.float32)
    N = 70000; z = r.uniform(-1, 1, N); lat = np.arcsin(z); lon = r.uniform(0, w, N); m = r.pareto(1.45, N) * .085 + .04; m = np.minimum(m, 6)
    bv = np.clip(r.normal(.45, .33, N), 0, 1); c = np.array([.72, .84, 1])[None] * (1 - bv[:, None]) + np.array([1, .74, .48])[None] * bv[:, None]
    y = (lat / math.pi + .5) * h
    for i in range(N):
        sy = .80 + .30 * m[i] ** .5; sx = sy / max(math.cos(lat[i]), .05); ry, rx = int(sy * 3) + 1, min(int(sx * 3) + 1, 200); yi, xi = int(y[i]), int(lon[i])
        if yi - ry < 0 or yi + ry + 1 >= h:
            continue
        yy = np.arange(yi - ry, yi + ry + 1) - y[i]; xx = np.arange(xi - rx, xi + rx + 1) - lon[i]
        p = np.exp(-.5 * (yy / sy) ** 2)[:, None] * np.exp(-.5 * (xx / sx) ** 2)[None]; ix = np.arange(xi - rx, xi + rx + 1) % w
        sky[yi - ry:yi + ry + 1, ix] += (m[i] * p)[..., None] * c[i]
    return np.clip(255 * (1 - np.exp(-sky * 1.3)) + r.random((h, w, 1)), 0, 255).astype(np.uint8)


def make_noise():
    a = fbm(256, 1024, 26, 5, 6, 11, .62); b = fbm(256, 1024, 9, 3, 6, 12, .6); n = .6 * a + .4 * b
    return ((n - n.mean()) / n.std()).astype(np.float32)


@njit(**FM)
def tex(n, u, v):
    h, w = n.shape; v = min(max(v, 0.), .999) * (h - 1); u = (u - math.floor(u)) * w; i = int(v); j = int(u) % w; f = v - i; g = u - math.floor(u); k = (j + 1) % w; q = min(i + 1, h - 1)
    return (n[i, j] * (1 - g) + n[i, k] * g) * (1 - f) + (n[q, j] * (1 - g) + n[q, k] * g) * f


@njit(**FM)
def disc_light(rho, phi, g, rin, rout, t, hue, n):
    """Brightness, colour and opacity of the gas at one point; g = Doppler and gravity shift."""
    om = rho ** -1.5; P = 46.0; e = 0.0
    lr = math.log(rho / 3.0) / math.log(14.0)
    for k in range(2):                                       # two copies of the pattern, faded in turn so it never winds up
        ph = t / P + .5 * k; fr = ph - math.floor(ph); w = 1 - abs(2 * fr - 1)
        e += w * tex(n, (phi - om * (fr - .5) * P) / (2 * math.pi) + .37 * k + .31 * math.floor(ph), lr)
    x = rho / rin; prof = x ** -1.9 * (1 - .93 / math.sqrt(x)) * 14.0
    ed = min(max((rout - rho) / (.42 * rout), 0.), 1.); ed = ed * ed * (3 - 2 * ed)
    dens = max(.0, 1.0 + .62 * e) * ed
    I = prof * dens * min(g, 1.9) ** 2.7
    a = min(1.0, (.35 + .62 * dens) * min(1., ed * 2.2)) if ed > 0 else 0.
    q = min(1.0, .33 * x ** -.75 * 1.55 * g)                 # hotter = whiter
    if hue > 1.5:                                            # as eyes would see it: blue-white, because the gas is very hot
        return I * (.62 + .30 * q), I * (.76 + .20 * q), I * 1.02, a
    if hue < .5:
        return I * 1.0, I * (.34 + .50 * q), I * (.07 + .62 * q * q), a
    return I * (.22 + .62 * q), I * (.44 + .48 * q), I * 1.05, a


@njit(**FM)
def trace(W, H, f, cx, cy, cam, R, c1, c2, n1, n2, d1, d2, t, sky, noise, gain, out, sq=1.0):
    """d1, d2 = (rin, rout, hue, brightness) of each disc."""
    # sq > 1 squeezes the visible sky toward the plane between the holes (the last moments, see two_black_holes.py)
    exx = c1[0] - c2[0]; eyx = c1[1] - c2[1]; ezx = c1[2] - c2[2]; elx = math.sqrt(exx * exx + eyx * eyx + ezx * ezx) + 1e-12; exx /= elx; eyx /= elx; ezx /= elx
    hS, wS = sky.shape[0], sky.shape[1]; sep = math.sqrt((c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2)
    if sep > 1e4: sep = 0.0                                  # one hole only: the other is parked far away
    far0 = max(3.0 * sep, 60.0) + math.sqrt(cam[0] ** 2 + cam[1] ** 2 + cam[2] ** 2)
    for j in range(H):
        for i in range(W):
            a = (i + .5 - cx) / f; b = -(j + .5 - cy) / f; l = 1 / math.sqrt(1 + a * a + b * b)
            vx = (R[0, 0] * a + R[1, 0] * b + R[2, 0]) * l; vy = (R[0, 1] * a + R[1, 1] * b + R[2, 1]) * l; vz = (R[0, 2] * a + R[1, 2] * b + R[2, 2]) * l
            if sq > 1.001:
                pq = (vx * exx + vy * eyx + vz * ezx) * (sq - 1); vx += pq * exx; vy += pq * eyx; vz += pq * ezx; pq = 1 / math.sqrt(vx * vx + vy * vy + vz * vz); vx *= pq; vy *= pq; vz *= pq
            x, y, z = cam[0], cam[1], cam[2]; tr = 1.0; cr = cg = cb = 0.0; dead = False
            s1 = (x - c1[0]) * n1[0] + (y - c1[1]) * n1[1] + (z - c1[2]) * n1[2]; s2 = (x - c2[0]) * n2[0] + (y - c2[1]) * n2[1] + (z - c2[2]) * n2[2]
            for st in range(420):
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
            if not dead:
                vl = math.sqrt(vx * vx + vy * vy + vz * vz); u = (math.atan2(vz, vx) / (2 * math.pi) + .5) * wS; v = (math.asin(min(max(vy / vl, -1.), 1.)) / math.pi + .5) * (hS - 1.001)
                k0 = int(u); fu = u - k0; k0 %= wS; k1_ = (k0 + 1) % wS; q0 = int(v); fv = v - q0; q1 = min(q0 + 1, hS - 1)
                w00 = (1 - fu) * (1 - fv); w10 = fu * (1 - fv); w01 = (1 - fu) * fv; w11 = fu * fv; T = tr * gain / 255
                sr = sky[q0, k0, 0] * w00 + sky[q0, k1_, 0] * w10 + sky[q1, k0, 0] * w01 + sky[q1, k1_, 0] * w11
                sg = sky[q0, k0, 1] * w00 + sky[q0, k1_, 1] * w10 + sky[q1, k0, 1] * w01 + sky[q1, k1_, 1] * w11
                sb = sky[q0, k0, 2] * w00 + sky[q0, k1_, 2] * w10 + sky[q1, k0, 2] * w01 + sky[q1, k1_, 2] * w11
                cr += T * sr; cg += T * sg; cb += T * sb
            out[j, i, 0] = cr; out[j, i, 1] = cg; out[j, i, 2] = cb
    return out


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
def hand(x, y, z, H):
    """H: list of capsules (ax, ay, az, bx, by, bz, r0, r1, blend)."""
    d = 9.0
    for k in range(H.shape[0]):
        h = H[k]; d = smin(d, cap(x, y, z, h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7]), h[8])
    return d


@njit(**FM)
def gloves(w, h, f, cx, cy, y0, H, L1, C1, L2, C2, amb, out):
    """Perspective view of one glove; only picture rows from y0 down are computed. H is in the same units as the rays."""
    mx = my = mz = 0.0; n = H.shape[0]
    for k in range(n):
        mx += (H[k, 0] + H[k, 3]) / (2 * n); my += (H[k, 1] + H[k, 4]) / (2 * n); mz += (H[k, 2] + H[k, 5]) / (2 * n)
    R = 0.0
    for k in range(n):
        for q in (0, 3):
            R = max(R, math.sqrt((H[k, q] - mx) ** 2 + (H[k, q + 1] - my) ** 2 + (H[k, q + 2] - mz) ** 2) + H[k, 6])
    N = np.empty((n, 9)); ID = np.empty(n, np.int64)
    for j in range(h):
        for i in range(w):
            a = (i + .5 - cx) / f; b = -(j + y0 + .5 - cy) / f; l = 1 / math.sqrt(a * a + b * b + 1); a *= l; b *= l; c = l
            tm = a * mx + b * my + c * mz; q2 = mx * mx + my * my + mz * mz - tm * tm
            if q2 > R * R: continue
            n_near = 0                                       # keep only the parts this ray passes close to (same picture, much faster)
            for k in range(n):
                ux = .5 * (H[k, 0] + H[k, 3]); uy = .5 * (H[k, 1] + H[k, 4]); uz = .5 * (H[k, 2] + H[k, 5]); hl = .5 * math.sqrt((H[k, 0] - H[k, 3]) ** 2 + (H[k, 1] - H[k, 4]) ** 2 + (H[k, 2] - H[k, 5]) ** 2) + H[k, 6] + .06
                td = a * ux + b * uy + c * uz
                if ux * ux + uy * uy + uz * uz - td * td < hl * hl:
                    for q in range(9): N[n_near, q] = H[k, q]
                    ID[n_near] = k; n_near += 1
            if n_near == 0: continue
            G = N[:n_near]
            t = max(tm - math.sqrt(R * R - q2), .02); te = tm + math.sqrt(R * R - q2); mn = 9.0; hit = False; tn = t
            for k in range(60):
                d = hand(a * t, b * t, c * t, G)
                if d / t < mn: mn = d / t; tn = t
                if d < .0008: hit = True; break
                t += d * .9
                if t > te: break
            al = 1. if hit else max(0., 1 - mn * f)
            if al <= 0 or al < out[j, i, 3]: continue
            t = tn                                           # soft edge pixels take the colour of the nearest glove surface
            x = a * t; y = b * t; z = c * t; e = .002; d0 = hand(x, y, z, G)
            nx = hand(x + e, y, z, G) - d0; ny = hand(x, y + e, z, G) - d0; nz = hand(x, y, z + e, G) - d0; m = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9; nx /= m; ny /= m; nz /= m
            ao = min(1., max(.2, hand(x + .05 * nx, y + .05 * ny, z + .05 * nz, G) / .05)); fre = min(max(0., 1 + nx * a + ny * b + nz * c), .8) ** 3
            fold = 1 + .10 * math.sin(150 * y + 60 * x) * math.sin(70 * z); kb = 0; db = 9.0
            for k in range(n_near):
                u = cap(x, y, z, G[k, 0], G[k, 1], G[k, 2], G[k, 3], G[k, 4], G[k, 5], G[k, 6], G[k, 7])
                if u < db: db = u; kb = ID[k]
            ab = .88 if kb == 0 else .26 if kb == 1 else .50
            for q in range(3):
                v = amb
                for L, C in ((L1, C1), (L2, C2)):
                    nl = nx * L[0] + ny * L[1] + nz * L[2]; v += C[q] * (max(0., .82 * nl + .18) ** 1.3 * fold + 1.2 * fre * max(0., nl + .4))
                out[j, i, q] = v * ao * ab
            out[j, i, 3] = al
    return out
