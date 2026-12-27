"""Small software-3D helpers shared by shorts: textured quads, shaded polygons, rigid-body rotation."""
import math
import numpy as np
from PIL import Image
import aggdraw

LIGHT = np.array([-0.4, 0.75, 0.55]); LIGHT /= np.linalg.norm(LIGHT)


class View:
    """Camera on +z looking at the target: x right, y up, z toward the viewer. pitch > 0 looks down from above."""
    def __init__(self, yaw=0.0, pitch=0.0, f=1500, dist=1500, cx=540, cy=1070, target=(0, 0, 0)):
        a, b, c, s = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
        self.M = np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) @ np.array([[a, 0, b], [0, 1, 0], [-b, 0, a]])
        self.f, self.dist, self.cx, self.cy, self.t = f, dist, cx, cy, np.array(target, float)

    def p(self, v):
        q = self.M @ (np.asarray(v, float) - self.t); Z = max(self.dist - q[2], 1.0)
        return self.cx + self.f * q[0] / Z, self.cy - self.f * q[1] / Z, Z

    def eye(self):
        return self.t + self.M.T @ np.array([0, 0, self.dist])


def poly(cv, S, pts, col, a):
    if a > 0.004:
        cv.d.polygon([float(c) * S for x, y in pts for c in (x, y)],
                     aggdraw.Brush(tuple(int(min(max(c, 0), 255)) for c in col), int(255 * min(max(a, 0), 1))))


def warp(cv, S, tex, quad, a=1.0, light=1.0):
    """Paste tex (RGB/RGBA image) onto the picture so that its corners TL, TR, BR, BL land on quad (layout units)."""
    if a <= 0.004:
        return
    q = np.array(quad, float) * S
    W, H = cv.img.size
    x0, y0 = np.floor(q.min(0)).astype(int) - 1; x1, y1 = np.ceil(q.max(0)).astype(int) + 2
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    w, h = tex.size
    A, B = [], []
    for (X, Y), (u, v) in zip(q - [x0, y0], ((0, 0), (w, 0), (w, h), (0, h))):
        A += [[X, Y, 1, 0, 0, 0, -u * X, -u * Y], [0, 0, 0, X, Y, 1, -v * X, -v * Y]]; B += [u, v]
    try:
        k = np.linalg.solve(np.array(A), np.array(B))
    except np.linalg.LinAlgError:
        return
    im = tex.convert("RGBA").transform((x1 - x0, y1 - y0), Image.PERSPECTIVE, tuple(k), Image.BICUBIC)
    m = im.getchannel("A").point(lambda v: int(v * min(a, 1)))
    rgb = im.convert("RGB")
    if light != 1.0:
        rgb = rgb.point(lambda v: int(min(v * light, 255)))
    cv.paste(rgb, (int(x0), int(y0)), m)


def rigid(I, om0, T, dt=5e-4, keep=10, R0=None):
    """Free rotation of a rigid body (Euler's equations, body axes = principal axes). Returns times, R(t), omega_body(t)."""
    I = np.array(I, float); om = np.array(om0, float); R = np.eye(3) if R0 is None else np.array(R0, float)
    f = lambda o: np.array([(I[1] - I[2]) * o[1] * o[2] / I[0], (I[2] - I[0]) * o[2] * o[0] / I[1], (I[0] - I[1]) * o[0] * o[1] / I[2]])
    Rs, Os = [], []
    for i in range(int(T / dt) + 1):
        if i % keep == 0:
            Rs.append(R.copy()); Os.append(om.copy())
        k1 = f(om); k2 = f(om + dt / 2 * k1); mid = om + dt / 2 * k1
        om = om + dt * k2
        th = mid * dt; n = np.linalg.norm(th)
        K = np.array([[0, -th[2], th[1]], [th[2], 0, -th[0]], [-th[1], th[0], 0]])
        if n > 0:
            R = R @ (np.eye(3) + math.sin(n) / n * K + (1 - math.cos(n)) / n ** 2 * K @ K)
    return np.arange(len(Rs)) * dt * keep, np.array(Rs), np.array(Os)


def at(ts, Rs, t):
    u = min(max(t / (ts[1] - ts[0]), 0), len(Rs) - 1.001); i = int(u); f = u - i
    R = Rs[i] * (1 - f) + Rs[i + 1] * f
    x = R[:, 0] / np.linalg.norm(R[:, 0]); y = R[:, 1] - x * (x @ R[:, 1]); y /= np.linalg.norm(y)
    return np.stack([x, y, np.cross(x, y)], 1)
