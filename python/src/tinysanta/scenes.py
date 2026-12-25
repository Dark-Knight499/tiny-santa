"""The four scenes. Each paints a static background once, then animates on top of it."""
import math
import random
from datetime import date

from .canvas import SIZE, Canvas, mix, words_width

SIN, PI = math.sin, math.pi
WHITE = 0xF8F9FF
LIGHTS = (0xFF4B4B, 0xFFD257, 0x4BE07A, 0x55B8FF, 0xE07BFF)
SNOW = {"light": 0.45, "normal": 1.0, "blizzard": 3.2}


def greeting(today=None):
    d = today or date.today()
    if d.month == 12 and d.day < 25:
        n = 25 - d.day
        return "%d SLEEP%s TO GO" % (n, "" if n == 1 else "S")
    if d.month == 1 and d.day <= 7:
        return "HAPPY NEW YEAR"
    return "MERRY CHRISTMAS"


class Snow:
    def __init__(self, w, h, amount):
        self.w, self.h, self.flakes = w, h, []
        self.resize(amount)

    def resize(self, amount):
        n = int(self.w * self.h / 75 * amount)
        while len(self.flakes) < n:
            z = random.choice((0.35, 0.35, 0.6, 0.6, 1.0))
            self.flakes.append([random.random() * self.w, random.random() * self.h, z, random.random() * 6.3])
        del self.flakes[n:]
        self.wind = 7 if amount > 2 else 1.5

    def draw(self, cv, t, dt):
        w, h, buf = self.w, self.h, cv.buf
        gust = self.wind * (0.7 + 0.5 * SIN(t * 0.35))
        for f in self.flakes:
            z = f[2]
            f[1] += dt * (4 + 11 * z)
            f[0] = (f[0] + dt * z * (gust + 2.2 * SIN(t * 1.3 + f[3]))) % w
            if f[1] >= h:
                f[1], f[0] = 0.0, random.random() * w
            i = int(f[1]) * w + min(w - 1, int(f[0]))
            buf[i] = mix(buf[i], WHITE, 0.25 + 0.7 * z)


class Scene:
    id = title = ""
    snowy = True

    def __init__(self, cols, rows, opts):
        self.opts = opts
        self.bg = Canvas(cols, rows)
        self.w, self.h = self.bg.w, self.bg.h
        self.rng = random.Random(25)
        self.stars = []
        self.build(self.bg)
        self.snow = Snow(self.w, self.h, SNOW[opts["snow"]])

    def draw(self, cv, t, dt):
        cv.buf[:] = self.bg.buf
        self.animate(cv, t, dt)
        if self.snowy:
            self.snow.draw(cv, t, dt)

    # shared pieces ---------------------------------------------------------
    def add_stars(self, n, y1):
        r = self.rng
        self.stars = [(r.randrange(self.w), r.randrange(max(1, int(y1))), r.random() * 6.3, r.uniform(0.6, 2.4))
                      for _ in range(n)]

    def twinkle(self, cv, t):
        for x, y, p, s in self.stars:
            cv.blend(x, y, 0xFFF6DC, 0.45 + 0.45 * SIN(t * s + p))

    def hills(self, cv, base, amp, freq, phase, top, bottom, cap=None):
        """Rolling silhouette; returns the surface height for every column."""
        ys = []
        for x in range(self.w):
            y = base + amp * (SIN(x * freq + phase) + 0.5 * SIN(x * freq * 2.3 + phase * 2) + 0.25 * SIN(x * freq * 5.1))
            ys.append(int(y))
            for yy in range(max(0, int(y)), self.h):
                k = min(1, (yy - y) / max(1, self.h - base))
                cv.set(x, yy, mix(top, bottom, k))
            if cap is not None:
                cv.set(x, int(y), cap)
        return ys

    def pine(self, cv, cx, base, height, dark, light, snow):
        """A layered pine tree, lit from the left, with snow on the boughs."""
        cv.rect(cx - max(1, height // 14), base - height // 9, max(2, height // 7), height // 9 + 1, 0x3C2618)
        body, tiers = height - height // 9, max(2, min(5, height // 8 + 1))
        for i in range(body):
            p = i / body
            tier = p * tiers
            frac = tier - int(tier)
            half = height * 0.36 * ((int(tier) + 1) / tiers) * (0.42 + 0.58 * frac) if i else 0
            half = max(0.4, half)
            y = base - height + i
            for x in range(int(cx - half), int(cx + half) + 1):
                side = (x - cx + half) / (2 * half + 0.01)
                c = mix(light, dark, side * 0.8 + (0.35 if frac < 0.2 and i > 2 else 0))
                if frac > 0.80 and (x * 7 + i * 3) % 5 < 2:
                    c = mix(c, light, 0.5)
                cv.set(x, y, c)
            if snow is not None and frac > 0.72:
                n = max(1, int(half * 0.45))
                for k in range(n):
                    cv.blend(cx - half + k, y, snow, 0.85 - 0.5 * k / n)
                    if k < n * 0.6:
                        cv.blend(cx + half - k, y, snow, 0.45 - 0.3 * k / n)

    def bulbs(self, cv, pts, t, speed=2.2):
        for i, (x, y) in enumerate(pts):
            on = 0.5 + 0.5 * SIN(t * speed + i * 2.1)
            c = LIGHTS[i % 5]
            cv.set(x, y, mix(mix(c, 0x101018, 0.6), mix(c, WHITE, 0.35), on))
            if on > 0.6:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    cv.blend(x + dx, y + dy, c, 0.3 * on)

    def sign(self, cv, y, color, shadow, t=None):
        s = self.opts["message"]
        name = self.opts["name"]
        scale = 2 if words_width(s, 2) < self.w * 0.62 and self.h > 70 else 1
        lines = [s]
        if words_width(s) > self.w - 6:
            cut = s.rfind(" ", 0, len(s) // 2 + 3)
            lines = [s[:cut], s[cut + 1:]] if cut > 0 else []
        if name and words_width(name, scale) < self.w - 6:
            lines.append(name)
        for ln in lines:
            if words_width(ln, scale) > self.w - 4:
                continue
            cv.words(ln, (self.w - words_width(ln, scale)) // 2, y, color, scale, shadow)
            y += 7 * scale


class Village(Scene):
    id, title = "village", "Santa over the village"

    def build(self, cv):
        w, h = self.w, self.h
        cv.gradient(0, h, [(0, 0x070B22), (0.35, 0x14204F), (0.6, 0x3A3D7C), (0.75, 0x8A6A9C), (1, 0x8A6A9C)])
        self.add_stars(w * h // 130, h * 0.5)
        r = max(4, h // 11)
        mx, my = int(w * 0.84) if w >= 110 else w - r - 2, int(h * 0.19)
        cv.glow(mx, my, r * 4, 0xBFD0FF, 0.55)
        cv.disc(mx, my, r, 0xF6F0D8)
        for dx, dy, q in ((-0.35, -0.2, 0.25), (0.3, 0.3, 0.2), (0.1, -0.5, 0.15), (-0.2, 0.5, 0.14)):
            cv.disc(mx + dx * r, my + dy * r, max(0.6, q * r), 0xDCD3B4)
        # mountains with snowy tops
        for x in range(w):
            a = abs((x * 0.021 + 0.3) % 1 - 0.5) * 2
            b = abs((x * 0.047 + 0.8) % 1 - 0.5) * 2
            top = h * (0.62 - 0.17 * a - 0.07 * b)
            for y in range(int(top), h):
                d = y - top
                snow = d < h * 0.05 * (0.5 + a) + 1.5 * SIN(x * 1.7)
                cv.set(x, y, mix(0xAEB9E2 if snow else 0x3A4377, 0x6D6AA0, min(1, d / (h * 0.3))))
        self.hills(cv, h * 0.66, h * 0.025, 0.05, 1, 0x7F8CC4, 0x5A68A6)
        for i in range(w // 5 + 2):
            x = i * 5 + self.rng.randrange(-1, 3)
            self.pine(cv, x, int(h * 0.70 + SIN(i) * 2), int(h * self.rng.uniform(0.09, 0.17)), 0x14294A, 0x25466B, 0x9FB4E0)
        ground = self.hills(cv, h * 0.75, h * 0.018, 0.035, 2.4, 0xD9E4FF, 0x7C90CC, 0xF4F8FF)
        self.windows, self.chimneys, self.bulb_pts = [], [], []
        u = max(8, int(h * 0.17))
        n = max(2, min(6, w // (u * 3)))
        eaves = []
        for i in range(n):
            cx = int(w * (i + 0.5) / n + self.rng.uniform(-0.12, 0.12) * u)
            hw = int(u * self.rng.uniform(0.95, 1.2))
            hh = int(u * self.rng.uniform(0.8, 1.0))
            base = ground[min(w - 1, max(0, cx))] + int(h * (0.06 if i % 2 else 0.12))
            eaves.append(self.house(cv, cx, base, hw, hh, (0x8C4A3A, 0x6E4B6B, 0x4F6078, 0x94663A)[i % 4]))
        for (_, _, x0, y0), (x1, y1, _, _) in zip(eaves, eaves[1:]):
            for x in range(x0, x1):
                q = (x - x0) / max(1, x1 - x0)
                cv.blend(x, y0 + (y1 - y0) * q + 16 * q * (1 - q), 0x10142C, 0.6)
            m = max(2, (x1 - x0) // 4)
            for k in range(1, m):
                q = k / m
                self.bulb_pts.append((x0 + (x1 - x0) * q, y0 + (y1 - y0) * q + 16 * q * (1 - q) + 1))
        for i in range(n + 1):  # foreground trees stand between the houses
            x = int(w * i / n) + self.rng.randrange(-3, 4)
            self.pine(cv, x, h - 1 + self.rng.randrange(0, 3), int(h * self.rng.uniform(0.15, 0.22)), 0x0E2A2B, 0x24574C, WHITE)
        self.smoke = []
        self.trail = []

    def house(self, cv, cx, base, w, h, wall):
        x0, top = cx - w // 2, base - h
        roof = int(h * 0.72)
        chx = cx + w // 4
        cv.rect(chx, top - roof, max(2, w // 7), roof, 0x7A3F45)
        cv.rect(chx - 1, top - roof - 1, max(2, w // 7) + 2, 1, WHITE)
        self.chimneys.append((chx + max(2, w // 7) / 2, top - roof - 2))
        for y in range(top, base):
            cv.rect(x0, y, w, 1, mix(wall, 0x141028, 0.18 + 0.16 * (y % 2) + 0.2 * (y - top) / h))
        for i in range(roof):
            half = (w / 2 + 2) * (i + 1) / roof
            y = top - roof + i
            cv.rect(cx - half, y, half * 2, 1, mix(WHITE, 0xA9B9E6, i / roof))
            cv.rect(cx, y, half, 1, mix(0xD5E0FF, 0x8396CF, i / roof))
        for x in range(int(cx - w / 2 - 2), int(cx + w / 2 + 2)):
            cv.rect(x, top, 1, 1 + (x * 5 % 3 == 0), WHITE)
        dw, dh = max(2, w // 6), max(3, int(h * 0.5))
        cv.rect(cx - dw // 2, base - dh, dw, dh, 0x3A1F1C)
        cv.set(cx - dw // 2 + dw - 1, base - dh // 2, 0xFFD257)
        s = max(2, w // 6)
        for wx in (x0 + max(1, w // 9), x0 + w - max(1, w // 9) - s):
            wy = top + max(2, h // 4)
            self.windows.append((wx, wy, s, s))
            cv.glow(wx + s / 2, wy + s / 2, s * 2.6, 0xFFB347, 0.6)
            cv.glow(wx + s / 2, base + 1, s * 2.4, 0xFFC061, 0.5, 0.45)
        return x0 - 1, top, x0 + w, top

    def animate(self, cv, t, dt):
        self.twinkle(cv, t)
        self.sign(cv, int(self.h * 0.08) + 1, 0xFFF1C9, 0x7A2540)
        for i, (x, y, a, b) in enumerate(self.windows):
            k = 0.5 + 0.5 * SIN(t * (1.7 + i % 3) + i * 1.9) * SIN(t * 0.9 + i)
            cv.rect(x, y, a, b, mix(0xFFB03A, 0xFFE08A, k))
            if a > 2:
                cv.rect(x + a // 2, y, 1, b, 0x7A4A22)
        for x, y in self.chimneys:
            if random.random() < dt * 5:
                self.smoke.append([x, y, 0.0])
        for p in self.smoke:
            p[2] += dt
            p[1] -= dt * 4
            p[0] += dt * (1 + 1.6 * SIN(t + p[1] * 0.3))
            a = 0.5 * (1 - p[2] / 3.5)
            cv.blend(p[0], p[1], 0xD8DCF2, a)
            cv.blend(p[0] + 1, p[1], 0xD8DCF2, a * 0.6)
            cv.blend(p[0], p[1] - 1, 0xD8DCF2, a * 0.5 * p[2] / 2)
        self.smoke = [p for p in self.smoke if p[2] < 3.4]
        self.bulbs(cv, self.bulb_pts, t)
        self.sleigh(cv, t, dt)

    def sleigh(self, cv, t, dt):
        deer = 2 if self.w < 110 else 3
        length = SIZE["sleigh"][0] + deer * 20
        lap = (self.w + length + 50) / 24
        x = (t % lap) * 24 - length + 8
        p = (x + length / 2) / self.w

        def height(px):
            return self.h * (0.46 - 0.44 * px / self.w) + 1.2 * SIN(px * 0.09 + t)  # a diagonal climb
        if -0.6 < p < 1.6:
            for _ in range(2):
                self.trail.append([x + random.random() * 6, height(x) + 14 + random.random() * 2, random.random() * 0.4,
                                   random.choice((0xFFE9A8, 0xFFD257, WHITE))])
        for s in self.trail:
            s[2] += dt
            s[1] += dt * 5
            cv.blend(s[0], s[1], s[3], (1 - s[2] / 1.8) * (0.6 + 0.4 * SIN(t * 14 + s[0])))
        self.trail = [s for s in self.trail if s[2] < 1.7]
        sy = height(x)
        hx, hy = x + 21, sy + 9
        for i in range(deer):
            dx = x + 27 + i * 20
            dy = height(dx) + 1
            for k in range(41):
                cv.blend(hx + (dx + 10 - hx) * k / 40, hy + (dy + 7 - hy) * k / 40, 0xE0A63C, 0.9)
            hx, hy = dx + 10, dy + 7
        for i in range(deer):
            dx = x + 27 + i * 20
            cv.sprite("deer_a" if int(t * 6 + i) % 2 else "deer_b", dx, height(dx) + 1)
            if i == deer - 1:
                cv.glow(dx + 15, height(dx) + 5, 5, 0xFF3427, 0.5 + 0.2 * SIN(t * 5))
                cv.set(dx + 15, height(dx) + 5, 0xFF5A48)
        cv.sprite("sleigh", x, sy)


class Tree(Scene):
    id, title = "tree", "Santa and the big tree"

    def build(self, cv):
        w, h = self.w, self.h
        cv.gradient(0, h, [(0, 0x06121F), (0.45, 0x0D3045), (0.78, 0x2C6472), (1, 0x2C6472)])
        self.add_stars(w * h // 160, h * 0.6)
        self.hills(cv, h * 0.70, h * 0.03, 0.045, 0.4, 0x39727F, 0x2B5C6D)
        for i in range(w // 6 + 2):
            self.pine(cv, i * 6 + self.rng.randrange(-2, 3), int(h * 0.76 + 2 * SIN(i * 2)),
                      int(h * self.rng.uniform(0.12, 0.26)), 0x0B2A33, 0x1B4A50, 0x7FB0B8)
        cx, th = w // 2, int(h * 0.80)
        base = int(h * 0.92)
        cv.glow(cx, h * 0.5, h * 0.62, 0xFFC766, 0.38)
        self.hills(cv, h * 0.81, h * 0.012, 0.04, 1.3, 0xEAF3FF, 0x87A6CC, WHITE)
        cv.glow(cx, base, h * 0.62, 0xFFD48A, 0.55, 0.25)
        self.pine(cv, cx, base, th, 0x0C3D25, 0x2F8F4C, WHITE)
        self.cx, self.top = cx, base - th
        self.lights, self.baubles = [], []
        body = th - th // 9
        tiers = max(2, min(5, th // 8 + 1))
        for g in range(tiers * 2 - 1):
            p0 = (g + 1.0) / (tiers * 2) + 0.06
            for k in range(-20, 21):
                q = k / 20
                p = p0 + 0.05 * q + 0.02 * (1 - q * q)
                if p > 0.97:
                    continue
                tier = p * tiers
                half = th * 0.36 * ((int(tier) + 1) / tiers) * (0.42 + 0.58 * (tier - int(tier)))
                x, y = cx + q * half * 0.93, self.top + p * body
                spot = (int(x), int(y))
                if all(abs(spot[0] - a) + abs(spot[1] - b) > 3 for a, b in self.lights):
                    self.lights.append(spot)
        r = self.rng
        for _ in range(th // 3):
            p = r.uniform(0.18, 0.95)
            tier = p * tiers
            half = th * 0.36 * ((int(tier) + 1) / tiers) * (0.42 + 0.58 * (tier - int(tier))) * 0.8
            x, y = cx + r.uniform(-half, half), self.top + p * body
            c = r.choice((0xE23B44, 0xFFC93C, 0x4C9BE8, 0xE9ECF7, 0xC46BEA))
            if all(abs(x - a) + abs(y - b) > 5 for a, b in self.baubles):
                self.baubles.append((x, y))
                big = h > 56
                cv.rect(x, y, 2 + big, 2 + big, c)
                cv.set(x, y, mix(c, WHITE, 0.75))
                cv.set(x + 1 + big, y + 1 + big, mix(c, 0, 0.35))
        gx = cx - int(th * 0.30)
        for i, name in enumerate(("gift_blue", "gift_red", "gift_green", "gift_blue", "gift_red", "gift_green")):
            sw, sh = SIZE[name]
            if gx + sw < cx + th * 0.42:
                if not cx - 4 < gx + sw / 2 < cx + 4:
                    cv.rect(gx, base + 3 + i % 2, sw, 1, 0x7F98C0)
                cv.sprite(name, gx, base + 3 - sh + i % 2)
            gx += sw + 1
        self.base = base

    def animate(self, cv, t, dt):
        self.twinkle(cv, t)
        for i, (x, y) in enumerate(self.lights):
            c = LIGHTS[(i + int(t * 1.2)) % 5]
            on = 0.5 + 0.5 * SIN(t * 3 + i * 1.7)
            cv.set(x, y, mix(mix(c, 0x0C3D25, 0.45), mix(c, WHITE, 0.45), on))
            if on > 0.55:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    cv.blend(x + dx, y + dy, c, 0.4 * on)
        sx, sy = self.cx - 5, self.top - 6
        cv.glow(self.cx, self.top - 1, self.h * 0.2, 0xFFE28A, 0.6 + 0.18 * SIN(t * 2.4))
        cv.sprite("star", sx, sy)
        reach = int(self.h * 0.29)
        sw, sh = SIZE["santa"]
        x = max(1, self.cx - reach - sw - 8)
        y = self.base + 2 - sh
        room = self.cx - reach - 2 - x >= sw
        if room:
            cv.glow(x + 9, y + sh, 11, 0x5B77A8, 0.8, 0.2)
            bob = 1 if SIN(t * 2.6) > 0.6 else 0
            up = SIN(t * 7) > 0
            cv.sprite("santa", x, y - bob)
            cv.sprite("arm_up" if up else "arm_side", x + 14, y + 6 - bob)
        mw, mh = SIZE["snowman"]
        mx = min(self.w - mw - 1, self.cx + reach + 9)
        if mx > self.cx + reach:
            cv.glow(mx + 7, self.base + 2, 10, 0x5B77A8, 0.8, 0.2)
            cv.sprite("snowman", mx, self.base + 2 - mh)
        side = (self.w - self.h * 0.6) / 2
        if side > 66:
            s, n = self.opts["message"], self.opts["name"]
            words = s.split(" ")
            for k, word in enumerate(words):
                cv.words(word, side / 2 - words_width(word) / 2, self.h * 0.14 + k * 8, 0xFFF1C9, 1, 0x7A2540)
            if n and words_width(n) < side - 6:
                cv.words(n, self.w - side / 2 - words_width(n) / 2, self.h * 0.14, 0xFFF1C9, 1, 0x7A2540)


class Fireplace(Scene):
    id, title = "fireplace", "By the fireplace"
    snowy = False

    def build(self, cv):
        w, h, r = self.w, self.h, self.rng
        floor = int(h * 0.86)
        for y in range(floor):
            for x in range(w):
                stripe = 0x5B2230 if x // 6 % 2 else 0x521D2B
                cv.set(x, y, mix(stripe, 0x1C0A14, 0.25 + 0.35 * abs(x / w - 0.5) * 2 + 0.15 * (1 - y / h)))
                if x % 12 == 3 and y % 10 == (4 if x // 12 % 2 else 9):
                    cv.set(x, y, 0x8A4038)
        for y in range(floor, h):
            for x in range(w):
                seam = (x + (y - floor) // 3 * 17) % 34 == 0 or (y - floor) % 3 == 2
                cv.set(x, y, mix(0x5A3520 if not seam else 0x3B2013, 0x20100C, abs(x / w - 0.5) * 1.3))
        bw, bh = int(min(w * 0.66, h * 1.35)), int(h * (0.62 if h > 60 and not self.opts["name"] else 0.56))
        bx, by = (w - bw) // 2, floor - bh
        for y in range(by, floor + 1):
            for x in range(bx, bx + bw):
                ry = (y - by) // 3
                mortar = (y - by) % 3 == 2 or (x + (ry % 2) * 4) % 8 == 0
                shade = ((x + (ry % 2) * 4) // 8 * 37 + ry * 53) % 7 / 7
                cv.set(x, y, 0x6E5A55 if mortar else mix(0xA5483A, 0x7C2F2B, shade))
        self.fw, self.fh = int(bw * 0.58), int(bh * 0.66)
        self.fx, self.fy = (w - self.fw) // 2, floor - self.fh
        for y in range(self.fy - 2, floor):
            for x in range(self.fx - 2, self.fx + self.fw + 2):
                inside = self.fx <= x < self.fx + self.fw and y >= self.fy
                cv.set(x, y, mix(0x160A0A, 0x2A1210, (y - self.fy) / self.fh) if inside else 0x4A2A26)
        cv.rect(bx - 5, by - 4, bw + 10, 4, 0x7B4A2A)
        cv.rect(bx - 5, by - 4, bw + 10, 1, 0xB4773F)
        cv.rect(bx - 5, by, bw + 10, 1, 0x3A2014)
        cv.rect(self.fx - 6, floor, self.fw + 12, 2, 0x77706E)
        self.bulb_pts = []
        for x in range(bx - 5, bx + bw + 5):
            y = by + 1 + 1.6 * abs(SIN((x - bx) * PI / 18))
            for k in range(3):
                cv.set(x, y + k, (0x2F8F4C, 0x1D6E3D, 0x14502C)[(x * 3 + k * 5) % 3])
            if x % 5 == 0:
                self.bulb_pts.append((x, int(y) + 1))
        gap = (bx + bw - 4) - (self.fx + self.fw)
        if gap > 8:
            for x in (self.fx - 2 - (gap + SIZE["stocking"][0]) // 2, self.fx + self.fw + 2 + (gap - SIZE["stocking"][0]) // 2):
                cv.sprite("stocking", x, by + 5)
        self.candles = []
        for q in (0.06, 0.94) if by >= 13 and bw >= 78 else ():
            x = int(bx + bw * q) - 2
            cv.sprite("candle", x, by - 11)
            self.candles.append((x + 2, by - 11))
        self.sign_y = max(2, int((by - 14) * 0.45) - 2)
        self.window(cv, bx, floor)
        room = w - (bx + bw + 5)
        if room > 18:
            tx, th = bx + bw + 5 + room // 2, int(min(h * 0.66, room * 1.25))
            cv.glow(tx, floor - th / 2, th * 0.6, 0xFFB85C, 0.35)
            self.pine(cv, tx, floor + 3, th, 0x0C3D25, 0x2F8F4C, None)
            for i in range(th // 2):
                p = 0.15 + 0.78 * i / (th // 2)
                half = th * 0.30 * p * 0.8
                self.bulb_pts.append((int(tx + half * SIN(i * 2.4)), int(floor + 3 - th + p * th * 0.88)))
            cv.sprite("star", tx - 5, floor - th - 2)
            cv.sprite("gift_red", tx - 11, floor - 4)
            cv.sprite("gift_blue", tx + 2, floor - 2)
        self.floor = floor
        self.heat = [0] * (self.fw * self.fh)
        self.acc = 0.0
        self.sparks = []
        stops = [(0, 0x2A1010), (6, 0x5A1408), (12, 0xA82A0A), (19, 0xE8590C), (26, 0xFFA024), (32, 0xFFDC6A), (36, 0xFFF9D8)]
        self.fire = []
        for i in range(37):
            for (a, ca), (b, cb) in zip(stops, stops[1:]):
                if i <= b:
                    self.fire.append(mix(ca, cb, (i - a) / (b - a)))
                    break
        # firelight: a few pre-lit backgrounds give a cheap, convincing flicker
        self.lit = []
        for k in range(4):
            c = Canvas(cv.cols, cv.rows)
            c.buf = list(cv.buf)
            c.glow(w / 2, floor - self.fh * 0.3, h * 1.05, 0xFF8A2A, 0.42 + 0.06 * k, 0.75)
            self.lit.append(c.buf)
        self.level = 1

    def window(self, cv, bx, floor):
        self.pane = None
        room = bx - 5
        if room > 16:
            pw, ph = int(min(room - 6, self.h * 0.42)), int(self.h * 0.42)
            x, y = (room - pw) // 2, int(self.h * 0.18)
            cv.rect(x - 2, y - 2, pw + 4, ph + 4, 0x8A5A34)
            for yy in range(ph):
                cv.rect(x, y + yy, pw, 1, mix(0x0C1738, 0x3F538F, yy / ph))
            cv.rect(x, y + ph - 4, pw, 4, 0xC9D7F7)
            cv.rect(x - 3, y + ph + 2, pw + 6, 2, 0xB4773F)
            self.pane = (x, y, pw, ph)
            self.pane_snow = [[random.random() * pw, random.random() * ph, random.uniform(5, 11)] for _ in range(pw * ph // 40)]

    def animate(self, cv, t, dt):
        if random.random() < dt * 9:
            self.level = max(0, min(3, self.level + random.choice((-1, 1))))
        cv.buf[:] = self.lit[self.level]
        if self.pane:
            x, y, pw, ph = self.pane
            for f in self.pane_snow:
                f[1] = (f[1] + dt * f[2]) % ph
                cv.blend(x + (f[0] + 1.5 * SIN(t + f[2])) % pw, y + f[1], WHITE, 0.8)
            cv.rect(x + pw // 2, y, 1, ph, 0x8A5A34)
            cv.rect(x, y + ph // 2, pw, 1, 0x8A5A34)
        self.sign(cv, self.sign_y, 0xFFE3A3, 0x3A0F18)
        self.burn(dt)
        fw, w = self.fw, self.w
        for y in range(self.fh):
            row, i = self.heat[y * fw:(y + 1) * fw], (self.fy + y) * w + self.fx
            if any(v > 2 for v in row):
                cv.buf[i:i + fw] = [self.fire[v] if v > 2 else c for v, c in zip(row, cv.buf[i:i + fw])]
        lw = int(fw * 0.7)
        for k, (dx, dy, c) in enumerate(((0, 2, 0x5B3420), (3, 4, 0x6F4227))):
            lx = self.fx + (fw - lw) // 2 + dx - 1
            cv.rect(lx, self.floor - dy, lw, 2, c)
            for q in range(0, lw, 3):
                cv.blend(lx + q, self.floor - dy + (q + k) % 2, 0xFF7A1E, 0.4 + 0.3 * SIN(t * 3 + q))
            cv.rect(lx, self.floor - dy, 1, 2, 0xD9A36A)
            cv.rect(lx + lw - 1, self.floor - dy, 1, 2, 0xD9A36A)
        if random.random() < dt * 6:
            self.sparks.append([self.fx + fw * random.uniform(0.2, 0.8), self.floor - self.fh * 0.4, 0.0])
        for s in self.sparks:
            s[2] += dt
            s[1] -= dt * 11
            s[0] += SIN(t * 5 + s[1]) * 0.3
            if s[1] > self.fy:
                cv.blend(s[0], s[1], 0xFFC45A, 1 - s[2] / 1.6)
        self.sparks = [s for s in self.sparks if s[2] < 1.5]
        for x, y in self.candles:
            k = 0.5 + 0.12 * SIN(t * 9 + x)
            cv.glow(x, y + 1, 7, 0xFFB347, k)
            cv.set(x, y + (SIN(t * 6 + x) > 0.8), 0xFFF2B8)
            cv.set(x, y + 1, 0xFFA63A)
        self.bulbs(cv, self.bulb_pts, t)

    def burn(self, dt):
        self.acc = min(self.acc + dt, 0.15)
        fw, fh, heat, rnd = self.fw, self.fh, self.heat, random.random
        cool = 36 / (fh * 1.05)
        while self.acc > 0.05:
            self.acc -= 0.05
            for x in range(fw):
                edge = min(x, fw - 1 - x) / (fw * 0.24)
                heat[(fh - 1) * fw + x] = int(36 * min(1, edge) * (0.72 + 0.28 * rnd()))
            for i in range(fw, fw * fh):
                v = heat[i]
                r = rnd()
                j = i - fw + int(rnd() * 3) - 1
                x = i % fw
                if x == 0 or x == fw - 1:
                    j = i - fw
                heat[j] = max(0, v - int(r * 2 * cool + rnd()))


class Aurora(Scene):
    id, title = "aurora", "Northern lights"

    def build(self, cv):
        w, h = self.w, self.h
        self.horizon = int(h * 0.66)
        cv.gradient(0, self.horizon + 1, [(0, 0x04081C), (0.6, 0x0A1C3C), (1, 0x1D4460)])
        self.add_stars(w * h // 90, self.horizon * 0.85)
        for x in range(w):
            a = abs((x * 0.017 + 0.1) % 1 - 0.5) * 2
            b = abs((x * 0.053) % 1 - 0.5) * 2
            top = self.horizon - h * (0.03 + 0.15 * a + 0.04 * b)
            for y in range(int(top), self.horizon):
                d = y - top
                cv.set(x, y, mix(0x9CC4D8 if d < 2 + 3 * a else 0x1F3F5E, 0x17324E, min(1, d / (h * 0.12))))
        for i in range(w // 4 + 2):
            cv_x = i * 4 + self.rng.randrange(-1, 2)
            if not 0.40 < cv_x / w < 0.60:
                self.pine(cv, cv_x, self.horizon - 1, int(h * self.rng.uniform(0.07, 0.17)), 0x061A24, 0x0F3540, 0x5F98A8)
        self.mask = [y for y in range(self.horizon)]
        base = Canvas(cv.cols, cv.rows)  # sky without land, to know where the aurora may shine
        base.gradient(0, self.horizon + 1, [(0, 0x04081C), (0.6, 0x0A1C3C), (1, 0x1D4460)])
        self.sky = []
        for x in range(w):
            y = 0
            while y < self.horizon and cv.buf[y * w + x] == base.buf[y * w + x]:
                y += 1
            self.sky.append(y)
        self.shore = [int(h * 0.90 + h * 0.03 * SIN(x * 0.05 + 1) + h * 0.10 * (abs(x / w - 0.5) * 2) ** 3 * -1) for x in range(w)]
        self.acc, self.curtain = 1.0, []
        self.top = Canvas(cv.cols, cv.rows)

    def animate(self, cv, t, dt):
        w, h, hz = self.w, self.h, self.horizon
        self.acc += dt
        if self.acc > 0.09:  # the slow sky is repainted at about 11 fps
            self.acc = 0.0
            self.paint_sky(self.top, t)
        cv.buf[:hz * w] = self.top.buf[:hz * w]
        self.twinkle(cv, t)
        self.sign(cv, int(h * 0.07) + 1, 0xEFFFF6, 0x0B3B4A)
        for y in range(hz, h):  # frozen lake: a dim, rippled mirror of the sky
            src = max(0, int(hz - 1 - (y - hz) * 1.7))
            row = cv.buf[src * w:(src + 1) * w]
            k = int(1.6 * SIN(y * 1.3 + t * 1.5) * (y - hz) / (h - hz) + 0.5)
            if k:
                row = row[k:] + row[:k]
            cv.buf[y * w:(y + 1) * w] = [((v >> 1) & 0x7F7F7F) + 0x0A1826 for v in row]
        cv.rect(0, hz, w, 1, 0xBFE0EA)
        for x, sy in enumerate(self.shore):
            for y in range(sy, h):
                cv.set(x, y, mix(0xD4ECF4, 0x6D9DB8, (y - sy) / max(1, h - sy)))
        y = self.shore[int(w * 0.22)] - 11
        cv.sprite("deer_stand", w * 0.22 - 8, y)
        if w > 90:
            x = int(w * 0.76)
            cv.sprite("deer_stand", x, self.shore[x] - 11, flip=True)

    def paint_sky(self, cv, t):
        w, h = self.w, self.h
        buf = cv.buf
        buf[:self.horizon * w] = self.bg.buf[:self.horizon * w]
        for n, (y0, amp, tall, cols) in enumerate((
                (0.42, 0.08, 0.36, (0x3CFFA0, 0x2FD8C0, 0x8A5BFF)), (0.30, 0.06, 0.24, (0x58F0FF, 0x6A7BFF, 0xE05BD8)))):
            step = 1 if w < 160 else 2
            for x in range(0, w, step):
                f = x / 100
                base = h * (y0 + amp * SIN(f * 3.1 + t * 0.25 + n * 2) + amp * 0.5 * SIN(f * 7.3 - t * 0.33))
                ray = 0.55 + 0.25 * SIN(f * 29 + t * 0.9 + 3 * SIN(f * 5)) + 0.2 * SIN(f * 61 - t * 1.4)
                power = max(0, ray) * (0.62 + 0.38 * SIN(f * 2.2 + t * 0.4 + n * 3)) * (0.8 if n else 1)
                tallness = h * tall * (0.7 + 0.3 * ray)
                y1 = min(self.sky[x], int(base) + 3)
                for y in range(max(0, int(base - tallness)), y1):
                    q = min(1, (base - y) / tallness)
                    a = power * (1 - q) ** 1.4 if q >= 0 else power * (1 + (y - base) / -3)
                    c = mix(cols[0], cols[1], q * 2) if q < 0.5 else mix(cols[1], cols[2], q * 2 - 1)
                    i = y * w + x
                    for j in range(step):
                        if x + j < w:
                            buf[i + j] = mix(buf[i + j], c, a * 0.85)


SCENES = (Village, Tree, Fireplace, Aurora)
