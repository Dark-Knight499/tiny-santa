"""The realistic look: path-traced light baked at build time, brought to life here.

Every scene ships two light layers, moon and sky ("base") and lamps, fire or aurora ("light").
Mixing them at different strengths gives real flicker. Depth lets snow fall behind things.
"""
import json
import math
import os
import random
import struct
import zlib
from itertools import accumulate

from .canvas import Canvas, mix

SIN, PI = math.sin, math.pi
SNOW = {"light": 0.45, "normal": 1.0, "blizzard": 3.0}
BULB = (0xFF4A3A, 0xFFB93E, 0x46E56C, 0x4A9CFF, 0xFFA048)
HORIZON = 0.687
FLICKER = {"village": (0.85, 0.95, 1.05, 1.15), "tree": (0.8, 0.93, 1.07, 1.2),
           "fireplace": (0.62, 0.8, 1.0, 1.2), "aurora": (0.7, 0.9, 1.1, 1.3)}
_files = {}


def load(name):
    if name not in _files:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "real", name + ".bin"), "rb") as f:
            raw = zlib.decompress(f.read())
        n = struct.unpack("<I", raw[:4])[0]
        head = json.loads(raw[4:4 + n])
        w, h, at, planes = head["w"], head["h"], 4 + n, []
        while at < len(raw):
            plane = bytearray()
            for _ in range(h):
                plane += bytes(v & 255 for v in accumulate(raw[at:at + w]))
                at += w
            planes.append(bytes(plane))
        _files[name] = head, planes
    return _files[name]


def _tone(lin):
    v = lin * 1.15
    return int(255 * min(1, max(0, v * (2.51 * v + 0.03) / (v * (2.43 * v + 0.59) + 0.14))) ** (1 / 2.2) + 0.5)


TONE = [_tone(i / 256) for i in range(2300)]
SQ = [4 * (i / 255) ** 2 for i in range(256)]


def add(a, b, t):
    """Screen blend: light added on top of a colour."""
    if t <= 0:
        return a
    k = int(min(1, t) * 256)
    r, g, bl = a >> 16, a >> 8 & 255, a & 255
    return ((r + ((b >> 16) * k * (255 - r) >> 16)) << 16 | (g + ((b >> 8 & 255) * k * (255 - g) >> 16)) << 8
            | bl + ((b & 255) * k * (255 - bl) >> 16))


_rng = random.Random(7)
_lattice = [_rng.random() for _ in range(4096)]


def noise(x, y):
    xi, yi = math.floor(x), math.floor(y)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b, y0, y1 = xi & 63, (xi + 1) & 63, (yi & 63) * 64, ((yi + 1) & 63) * 64
    top = _lattice[y0 + a] + (_lattice[y0 + b] - _lattice[y0 + a]) * fx
    return top + (_lattice[y1 + a] + (_lattice[y1 + b] - _lattice[y1 + a]) * fx - top) * fy


FIRE = ((0, 0x2A0600), (0.18, 0x8A1C02), (0.36, 0xE0500A), (0.58, 0xFF9420), (0.8, 0xFFD060), (1.01, 0xFFF4C8))


def fire_colour(v):
    for (a, ca), (b, cb) in zip(FIRE, FIRE[1:]):
        if v <= b:
            return mix(ca, cb, (v - a) / (b - a))
    return FIRE[-1][1]


FIRE_LUT = [fire_colour(i / 63) for i in range(64)]


class Flakes:
    def __init__(self, scene, amount):
        self.s, self.list = scene, []
        self.resize(amount)

    def resize(self, amount):
        cells = self.s.bg.cols * self.s.bg.rows
        n = int(cells / 20 * amount)
        while len(self.list) < n:
            self.list.append([random.random(), random.random(), random.choice((0.12, 0.2, 0.3, 0.45, 0.7, 1.0)), random.random() * 6.3])
        del self.list[n:]
        self.wind = 0.05 if amount > 2 else 0.012

    def draw(self, cv, t, dt):
        s, w, h = self.s, cv.w, cv.h
        gust = self.wind * (0.7 + 0.5 * SIN(t * 0.35))
        for f in self.list:
            z = f[2]
            f[1] += dt * (0.035 + 0.13 * z)
            f[0] = (f[0] + dt * z * (gust + 0.02 * SIN(t * 1.2 + f[3])) * 1.5) % 1
            if f[1] >= 1:
                f[1], f[0] = 0.0, random.random()
            x, y = int(f[0] * w), int(f[1] * h)
            i = y * w + x
            if s.depth[i] < 118 - 100 * z:  # something stands between us and this flake
                continue
            a = 0.16 + 0.62 * z
            cv.buf[i] = mix(cv.buf[i], 0xF4F7FF, a)
            if z > 0.25 and x + 1 < w:
                cv.buf[i + 1] = mix(cv.buf[i + 1], 0xF4F7FF, a * (0.55 if z < 0.6 else 0.95))


class RealScene:
    """One class for all four pictures; `kind` picks what moves."""

    def __init__(self, kind, cols, rows, opts):
        self.kind, self.opts = kind, opts
        self.bg = Canvas(cols, rows, 2)
        self.w, self.h = w, h = self.bg.w, self.bg.h
        self.pw = 0.5  # a pixel is half as wide as it is tall
        head, planes = load(kind)
        iw, ih = head["w"], head["h"]
        # cover the terminal, keep the picture's proportions, crop the rest
        want = cols / (2 * rows)
        cw, ch = (iw, iw / want) if want > iw / ih else (ih * want, ih)
        self.x0, self.y0 = (iw - cw) / 2, (ih - ch) * (0.55 if kind != "tree" else 0.5)
        self.cw, self.ch, self.iw, self.ih = cw, ch, iw, ih
        taps = []
        for q in (0.25, 0.75):
            xs = [min(iw - 1, int(self.x0 + (x + q) * cw / w)) for x in range(w)]
            taps.append(xs)
        rows4 = [[min(ih - 1, int(self.y0 + (y + q) * ch / h)) * iw for q in (0.25, 0.75)] for y in range(h)]

        def sample(p):
            out = []
            for ra, rb in rows4:
                out += [(p[ra + a] + p[ra + b] + p[rb + a] + p[rb + b]) >> 2 for a, b in zip(*taps)]
            return out
        s = [sample(p) for p in planes]
        self.sky, self.ice, self.depth = s[6], s[7], s[8]
        base, light = [[SQ[v] for v in p] for p in s[:3]], [[SQ[v] for v in p] for p in s[3:6]]
        self.levels = []
        for k in FLICKER[kind]:
            r, g, b = ([TONE[int((u + k * v) * 256)] for u, v in zip(bp, lp)] for bp, lp in zip(base, light))
            self.levels.append([x << 16 | y << 8 | z for x, y, z in zip(r, g, b)])
        self.level, self.clock = 1, 0.0
        self.bulbs = [(self.px(x), self.py(y), k) for x, y, k in head["bulbs"]]
        rng = random.Random(25)
        self.stars = []
        for _ in range(cols * rows // 14 if kind != "fireplace" else 0):
            x, y = rng.randrange(w), rng.randrange(int(h * 0.6))
            if self.sky[y * w + x] > 250:
                self.stars.append((y * w + x, rng.random() * 6.3, rng.uniform(0.5, 2.2), rng.random() ** 3))
        self.snow = Flakes(self, SNOW[opts["snow"]])
        self.smoke = []
        getattr(self, "init_" + kind)()

    def px(self, x):
        return (x * self.iw - self.x0) / self.cw * self.w

    def py(self, y):
        return (y * self.ih - self.y0) / self.ch * self.h

    def draw(self, cv, t, dt):
        self.clock += dt
        speed = 0.16 if self.kind == "fireplace" else 0.45
        if self.clock > speed:
            self.clock = 0.0
            self.level = max(0, min(3, self.level + random.choice((-1, 1))))
        cv.buf[:] = self.levels[self.level]
        buf = cv.buf
        for i, p, s, m in self.stars:
            buf[i] = add(buf[i], 0xFFF8E8, (0.25 + 0.75 * m) * (0.65 + 0.35 * SIN(t * s + p)))
        getattr(self, "draw_" + self.kind)(cv, t, dt)
        if self.kind != "fireplace":
            self.snow.draw(cv, t, dt)
        self.sign(cv)

    def blob(self, cv, x, y, r, c, a, only=None):
        """Soft round light, corrected for the pixel shape. r is in pixel heights."""
        rx, w, buf = r / self.pw, self.w, cv.buf
        for yy in range(max(0, int(y - r)), min(self.h, int(y + r) + 2)):
            dy = ((yy + 0.5 - y) / r) ** 2
            if dy >= 1:
                continue
            for xx in range(max(0, int(x - rx)), min(w, int(x + rx) + 2)):
                d = dy + ((xx + 0.5 - x) / rx) ** 2
                if d < 1:
                    i = yy * w + xx
                    buf[i] = add(buf[i], c, a * (1 - d) ** 2 * (only[i] / 255 if only else 1))

    def twinkle(self, cv, t):
        r = max(1.1, self.h / 62)
        for i, (x, y, k) in enumerate(self.bulbs):
            on = 0.5 + 0.5 * SIN(t * (1.6 + i % 3 * 0.5) + i * 2.4)
            self.blob(cv, x, y, r, BULB[k], 0.12 + 0.75 * on)

    def sign(self, cv):
        s, name = self.opts["message"], self.opts["name"]
        mid = cv.cols // 2 if self.kind != "tree" else int(cv.cols * 0.25)
        lines = [" ".join(s.upper())] if 2 * len(s) < cv.cols * (0.42 if self.kind == "tree" else 0.9) else [s.upper()]
        if name:
            lines.append(name)
        for i, ln in enumerate(lines):
            cv.label(mid - len(ln) // 2, 1 + 2 * i, ln, 0xFFE6A6, True, -1)

    # village ---------------------------------------------------------------
    def init_village(self):
        head, p = load("sleigh")
        iw, ih = head["w"], head["h"]
        self.sw = sw = max(24, int(self.w * 0.44))
        self.sh = sh = max(5, int(sw * self.pw * ih / iw))
        self.frames = []
        for f in (0, 4):
            out = []
            for y in range(sh):
                for x in range(sw):
                    acc, n = [0, 0, 0, 0], 0
                    for sy in range(int(y * ih / sh), max(int(y * ih / sh) + 1, int((y + 1) * ih / sh))):
                        for sx in range(int(x * iw / sw), max(int(x * iw / sw) + 1, int((x + 1) * iw / sw))):
                            i, n = sy * iw + sx, n + 1
                            a = p[f + 3][i]
                            for c in range(3):
                                acc[c] += SQ[p[f + c][i]] * a
                            acc[3] += a
                    if acc[3] > 12 * n:
                        r, g, b = (TONE[min(2299, int(acc[c] / acc[3] * 256))] for c in range(3))
                        out.append((x, y, r << 16 | g << 8 | b, acc[3] / n / 255))
            self.frames.append(out)
        self.chimneys = [(self.px(x), self.py(y)) for x, y in CHIMNEYS]
        self.dust = []

    def draw_village(self, cv, t, dt):
        w, h, buf = self.w, self.h, cv.buf
        for x, y in self.chimneys:
            if random.random() < dt * 4:
                self.smoke.append([x, y, 0.0, random.random() * 6])
        for p in self.smoke:
            p[2] += dt
            p[1] -= dt * h * 0.028
            p[0] += dt * w * (0.006 + 0.006 * SIN(t * 0.7 + p[3]))
            self.blob(cv, p[0], p[1], h * (0.012 + 0.010 * p[2]), 0x8C98BC, 0.20 * (1 - p[2] / 4.5))
        self.smoke = [p for p in self.smoke if p[2] < 4.4]
        lap = 15.0
        q = ((t + 3) % lap) / 11.0
        x = int(-self.sw + q * (w + self.sw))
        climb = 0.40 * h / w  # rises this many pixels per column, so the whole team flies on a diagonal
        y = h * 0.40 - climb * x + 0.010 * h * SIN(t * 1.7)
        if q < 1.05:
            self.dust += [[x + random.random() * self.sw * 0.25, y + self.sh * random.uniform(0.7, 1), random.random() * 0.3] for _ in range(2)]
        for d in self.dust:
            d[2] += dt
            d[1] += dt * h * 0.035
            i = int(d[1]) * w + int(d[0])
            if 0 <= d[0] < w and 0 <= d[1] < h:
                buf[i] = add(buf[i], 0xFFDF9A, (1 - d[2] / 1.8) * (0.35 + 0.3 * SIN(t * 13 + d[0])))
        self.dust = [d for d in self.dust if d[2] < 1.7]
        y = int(y)
        for sx, sy, c, a in self.frames[int(t * 5) % 2]:
            xx, yy = x + sx, y + sy - int(climb * sx)
            if 0 <= xx < w and 0 <= yy < h:
                i = yy * w + xx
                buf[i] = mix(buf[i], c, a)
        self.blob(cv, x + self.sw * 0.985, y + self.sh * 0.41 - climb * self.sw * 0.985, max(1.5, h * 0.035), 0xFF3420, 0.6 + 0.2 * SIN(t * 5))

    # tree --------------------------------------------------------------------
    def init_tree(self):
        self.star = self.px(0.5), self.py(STAR_Y)

    def draw_tree(self, cv, t, dt):
        self.twinkle(cv, t)
        self.blob(cv, *self.star, self.h * 0.16, 0xFFC45A, 0.42 + 0.10 * SIN(t * 2.2))

    # fireplace -----------------------------------------------------------------
    def init_fireplace(self):
        x0, y0, x1, y1 = FIREBOX
        self.box = [int(self.px(x0)), int(self.py(y0)), int(self.px(x1)), int(self.py(y1))]
        x0, y0, x1, y1 = PANE
        self.pane = [self.px(x0), self.py(y0), self.px(x1), self.py(y1)]
        self.pane_snow = [[random.random(), random.random(), random.uniform(0.08, 0.2)] for _ in range(26)]
        self.sparks = []
        x0, y0, x1, y1 = self.box
        for lv in self.levels:  # the flames are the bright part, so let the firebox itself sit darker
            for y in range(max(0, y0), min(self.h, y1)):
                for x in range(max(0, x0), min(self.w, x1)):
                    i = y * self.w + x
                    lv[i] = mix(lv[i], 0x1A0703, 0.80 - 0.45 * (y - y0) / (y1 - y0))

    def draw_fireplace(self, cv, t, dt):
        w, h, buf = self.w, self.h, cv.buf
        x0, y0, x1, y1 = self.pane
        for f in self.pane_snow:
            f[1] = (f[1] + dt * f[2]) % 1
            x, y = int(x0 + (f[0] + 0.03 * SIN(t + f[2] * 40)) % 1 * (x1 - x0)), int(y0 + f[1] * (y1 - y0))
            if 0 <= x < w and 0 <= y < h:
                buf[y * w + x] = add(buf[y * w + x], 0xDCE6FF, 0.55)
        self.twinkle(cv, t)
        x0, y0, x1, y1 = self.box
        bw, bh = max(1, x1 - x0), max(1, y1 - y0)
        for y in range(max(0, y0), min(h, y1)):
            v = (y1 - y) / bh
            for x in range(max(0, x0), min(w, x1)):
                u = (x + 0.5 - x0) / bw * 2 - 1
                sway = (noise(v * 1.6 - t * 1.1, 9) - 0.5) * 0.5 * v
                body = 1.12 - abs(u + sway) ** 1.7 * 1.25
                n = noise(u * 2.6 + sway * 2, v * 1.9 - t * 1.9) * 0.62 + noise(u * 6.1 + 7, v * 3.8 - t * 3.3) * 0.38
                f = body * (1.66 - v * 0.9) - (1 - n) * (0.95 + 0.9 * v)
                if f > 0.02:
                    i = y * w + x
                    buf[i] = mix(buf[i], FIRE_LUT[min(63, int(f * 62))], min(1, f * 3.2) * min(1, v * 9 + 0.25))
        if random.random() < dt * 5:
            self.sparks.append([x0 + bw * random.uniform(0.3, 0.7), y1 - bh * 0.4, 0.0])
        for s in self.sparks:
            s[2] += dt
            s[1] -= dt * bh * 0.5
            s[0] += SIN(t * 5 + s[1]) * 0.4
            if s[1] > y0:
                cv.blend(s[0], s[1], 0xFFC45A, 1 - s[2] / 1.4)
        self.sparks = [s for s in self.sparks if s[2] < 1.3]

    # aurora ------------------------------------------------------------------
    def init_aurora(self):
        self.hz = self.py(HORIZON)
        self.acc, self.glowing = 1.0, []

    def draw_aurora(self, cv, t, dt):
        self.acc += dt
        if self.acc > 0.12:  # the slow sky is repainted a few times a second
            self.acc = 0.0
            self.glowing = self.curtains(t)
        buf = cv.buf
        for i, c, a in self.glowing:
            buf[i] = add(buf[i], c, a)

    def curtains(self, t):
        w, h, sky, ice, out = self.w, self.h, self.sky, self.ice, []
        for n, (y0, amp, tall, low, high, far) in enumerate(AURORA):
            for x in range(0, w, 2):
                f = x / w * 1.5
                foot = h * (y0 + amp * SIN(f * 3.4 + t * 0.16 + n * 2.1) + amp * 0.45 * SIN(f * 8.3 - t * 0.21 + n))
                ray = 0.35 + 0.65 * noise(f * 26 + 2 * SIN(f * 4 + t * 0.1), t * 0.45 + n * 9)
                ray *= 0.55 + 0.45 * noise(f * 7 - t * 0.12, 30 + n * 5)
                power = ray * (0.5 + 0.5 * SIN(f * 2.3 + t * 0.23 + n * 2.6)) ** 0.7 * 1.5
                height = h * tall * (0.55 + 0.6 * ray)
                for y in range(max(0, int(foot - height)), int(foot + h * 0.03)):
                    q = min(1, (foot - y) / height)
                    a = power * (1 - q) ** 1.6 if q >= 0 else power * max(0, 1 + q * height / (h * 0.03)) ** 2
                    if a < 0.02:
                        continue
                    c = mix(low, high, q * 1.7) if q < 0.6 else mix(high, far, (q - 0.6) * 2.5)
                    m = int(2 * self.hz - y + SIN(y * 0.9 + t) * 0.6)
                    for xx in (x, x + 1):
                        if y < h and xx < w:
                            i = y * w + xx
                            if sky[i] > 20:
                                out.append((i, c, a * sky[i] / 255))
                        if self.hz < m < h and xx < w:
                            i = m * w + xx
                            if ice[i] > 20:
                                out.append((i, c, a * 0.6 * ice[i] / 255))
        return out


CHIMNEYS = ((0.22, 0.42), (0.85, 0.43))
STAR_Y = 0.10
FIREBOX = (0.39, 0.60, 0.61, 0.81)
PANE = (0.07, 0.24, 0.20, 0.55)
AURORA = ((0.36, 0.055, 0.34, 0x36F09A, 0x20B8A8, 0x5A3CC0), (0.24, 0.05, 0.26, 0x4CF0C0, 0x3A78E0, 0xA040B8))
