"""The ASCII look: nothing but keyboard characters on a black screen, like the terminals of old."""
import math
import random

from .canvas import ASSETS, FONT, Canvas, mix, words_width

SIN, PI = math.sin, math.pi
ART = {
    name: (a["rows"], int(a["c"], 16), {k: int(v, 16) for k, v in a["k"].items()}) for name, a in ASSETS["ascii"].items()
}
BLACK = 0x05070C
WHITE, GOLD, RED, GREEN = 0xEEF2FF, 0xFFD257, 0xFF5548, 0x46C46A
LIGHTS = (0xFF5548, 0xFFD257, 0x5CF08A, 0x5AB4FF, 0xE588FF)
AMOUNT = {"light": 0.45, "normal": 1.0, "blizzard": 3.0}
INKS = {"color": None, "green": 0x4CFF7A, "amber": 0xFFB347}
FIRE = " .,:;+*xX$#&@"
HEAT = (0x7A1A08, 0xB8300A, 0xE85A10, 0xFF8A1E, 0xFFB53A, 0xFFDC6E, 0xFFF6CF)


class AsciiSnow:
    def __init__(self, cols, rows, amount):
        self.cols, self.rows, self.list = cols, rows, []
        self.resize(amount)

    def resize(self, amount):
        n = int(self.cols * self.rows / 34 * amount)
        while len(self.list) < n:
            self.list.append([random.random() * self.cols, random.random() * self.rows, random.random(), random.random() * 6.3])
        del self.list[n:]
        self.wind = 7 if amount > 2 else 0.8

    def draw(self, s, t, dt):
        for f in self.list:
            z = f[2]
            f[1] += dt * (1.5 + 4 * z)
            f[0] = (f[0] + dt * (self.wind * (0.6 + z) + 1.8 * SIN(t * 1.1 + f[3]))) % self.cols
            if f[1] >= self.rows:
                f[1], f[0] = 0.0, random.random() * self.cols
            x, y = int(f[0]), int(f[1])
            if (x, y) in s.solid and z < 0.8:
                continue
            s.put(x, y, "*" if z > 0.75 else "+" if z > 0.55 else "." if z > 0.25 else "'", mix(0x5B6A92, 0xFFFFFF, z), z > 0.75)


class AsciiScene:
    def __init__(self, kind, cols, rows, opts):
        self.kind, self.opts, self.cols, self.rows = kind, opts, cols, rows
        self.rng = random.Random(25)
        self.bg = Canvas(cols, rows)
        self.cells, self.solid = {}, set()
        getattr(self, "build_" + kind)()
        self.still, self.still_solid = self.cells, self.solid
        self.snow = AsciiSnow(cols, rows, AMOUNT[opts["snow"]])

    # drawing ---------------------------------------------------------------
    def put(self, x, y, ch, c, bold=False):
        if 0 <= x < self.cols and 0 <= y < self.rows:
            self.cells[x, y] = (ch, c, bold)

    def text(self, x, y, s, c, bold=False):
        for i, ch in enumerate(s):
            if ch != " ":
                self.put(x + i, y, " " if ch == "%" else ch, c, bold)
                self.solid.add((x + i, y))

    def art(self, name, x, y, dim=0.0):
        rows, base, colours = ART[name]
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch != " ":
                    self.put(x + dx, y + dy, " " if ch == "%" else ch, mix(colours.get(ch, base), BLACK, dim))
                    self.solid.add((x + dx, y + dy))

    def standing(self, name, x, floor, dim=0.0):
        """Place a piece by its feet; returns its top left corner."""
        y = floor - len(ART[name][0]) + 1
        self.art(name, x, y, dim)
        return x, y

    def draw(self, cv, t, dt):
        cv.buf[:] = [BLACK] * len(cv.buf)
        self.cells, self.solid = dict(self.still), set(self.still_solid)
        getattr(self, "draw_" + self.kind)(t, dt)
        self.banner()
        if self.kind != "fireplace":
            self.snow.draw(self, t, dt)
        ink = INKS[self.opts["ink"]]
        for (x, y), (ch, c, bold) in self.cells.items():
            if ch != " ":
                if ink is not None:
                    c = mix(BLACK, ink, 0.25 + 0.75 * max(c >> 16, c >> 8 & 255, c & 255) / 255)
                cv.label(x, y, ch, c, bold, BLACK)

    def banner(self):
        """The greeting in big letters, each built from its own character."""
        s, name = self.opts["message"].upper(), self.opts["name"]
        cols, mid = self.cols, self.cols // 2
        if self.kind == "tree":
            mid = self.left // 2
            words = s.split(" ")
            if max(words_width(w) for w in words) < self.left - 2 and self.rows >= 34:
                for k, w in enumerate(words[:2]):
                    self.big(w, mid - words_width(w) // 2, 2 + 6 * k)
                self.text(mid - len(name) // 2, 14, name, WHITE, True)
            elif self.rows >= 30:
                self.text(max(1, mid - len(s) // 2), 2, s, GOLD, True)
                self.text(max(1, mid - len(name) // 2), 4, name, WHITE, True)
            return
        if words_width(s) < cols - 4 and self.rows >= (24 if self.kind == "fireplace" else 30):
            self.big(s, mid - words_width(s) // 2, 1)
            self.text(mid - len(name) // 2, 7, name, WHITE, True)
        else:
            self.text(mid - len(s) // 2, 1, s, GOLD, True)
            self.text(mid - len(name) // 2, 2, name, WHITE, True)

    def big(self, s, x, y):
        for yy in range(y, y + 5):
            self.text(x - 1, yy, "%" * (words_width(s) + 2), GOLD)
        for ch in s:
            g = FONT.get(ch)
            if g:
                for gy, row in enumerate(g):
                    for gx, bit in enumerate(row):
                        if bit == "#":
                            self.text(x + gx, y + gy, ch, GOLD, True)
            x += len(g[0]) + 1 if g else 3

    def star_field(self, n, bottom):
        r = self.rng
        self.stars = [(r.randrange(self.cols), r.randrange(max(1, bottom)), r.random() * 6.3, r.choice("..'`+")) for _ in range(n)]

    def twinkle(self, t):
        for x, y, p, ch in self.stars:
            if (x, y) not in self.solid:
                on = 0.5 + 0.5 * SIN(t * 1.4 + p)
                self.put(x, y, "*" if on > 0.96 else ch, mix(0x3A4668, 0xFFF6DC, on))

    def ridge(self, base, height, period, phase, colour, cap=None):
        """Mountains drawn with slashes, solid underneath."""
        def top(x):
            a = abs((x / period + phase) % 1 - 0.5) * 2
            b = abs((x / (period * 0.37) + phase * 3) % 1 - 0.5) * 2
            return base - height * (0.72 * a + 0.28 * b)
        for x in range(self.cols):
            y, n = int(top(x)), int(top(x + 1))
            ch = "/" if n < y else "\\" if n > y else "_" if top(x + 1) % 1 > 0.5 else "-"
            for yy in range(y, self.rows):
                self.put(x, yy, " ", 0)
                self.solid.add((x, yy))
            self.put(x, y, ch, cap or colour)
            for yy in range(y + 1, base):
                if (x * 7 + yy * 13) % 11 == 0:
                    self.put(x, yy, "'" if yy - y < height * 0.35 else ".", mix(colour, BLACK, 0.45))

    def ground(self, y0, wave=1.0):
        """Snowy ground; returns the surface row for each column."""
        out = []
        for x in range(self.cols):
            h = y0 + wave * SIN(x * 0.07 + 1) + 0.4 * wave * SIN(x * 0.19)
            y = int(h)
            out.append(y)
            for yy in range(y, self.rows):
                self.put(x, yy, " ", 0)
                self.solid.add((x, yy))
            self.put(x, y, "_" if h % 1 > 0.66 else "-" if h % 1 > 0.33 else "~", WHITE)
            for yy in range(y + 1, self.rows):
                k = (x * 31 + yy * 17 + (x * yy) % 7) % 23
                if k in (0, 9):
                    self.put(x, yy, "." if k else "'", mix(0x9DB0DC, BLACK, 0.15 + 0.3 * (yy - y) / (self.rows - y)))
        return out

    # village -----------------------------------------------------------------
    def build_village(self):
        c, r = self.cols, self.rows
        self.star_field(c * r // 34, int(r * 0.55))
        self.art("moon", int(c * 0.84) - 8, max(0, int(r * 0.08)))
        self.ridge(int(r * 0.66), r * 0.24, 46, 0.2, 0x5B6CA8, 0x8FA0D8)
        self.ridge(int(r * 0.70), r * 0.12, 27, 0.6, 0x47568C, 0x6B7DBA)
        g = self.ground(int(r * 0.70), 1.2)
        for x in range(-2, c, 7):
            x += self.rng.randrange(-1, 3)
            self.standing("pine_s", x, g[max(0, min(c - 1, x + 2))] + 1, 0.3)
        self.lamps, self.pipes = [], []
        n = max(1, min(5, c // 34))
        for i in range(n):
            x = int(c * (i + 0.5) / n) - 11 + self.rng.randrange(-2, 3)
            floor = min(r - 3, g[max(0, min(c - 1, x + 11))] + (5 if i % 2 == 0 else 3))
            x, y = self.standing("house", x, floor)
            self.pipes.append((x + 16, y - 1))
            self.lamps += [(x + dx + 5, y + dy) for dx in (0, 2, 11, 13) for dy in (7, 8)]
        for i in range(n + 1):
            name = "pine_l" if r >= 34 and i % 2 == 0 else "pine_m"
            self.standing(name, int(c * i / n) - 6 + self.rng.randrange(-2, 3), r - 2 - i % 2)
        self.puffs, self.dust = [], []

    def draw_village(self, t, dt):
        self.twinkle(t)
        for i, (x, y) in enumerate(self.lamps):
            if self.cells.get((x, y), " ")[0] == "#":
                self.put(x, y, "#", mix(0xE08A20, 0xFFE58A, 0.5 + 0.5 * SIN(t * (2 + i // 4 % 3) + i // 4)))
        for x, y in self.pipes:
            if random.random() < dt * 2.2:
                self.puffs.append([x + 0.5, float(y), 0.0])
        for p in self.puffs:
            p[2] += dt
            p[1] -= dt * 1.5
            p[0] += dt * (0.8 + 1.2 * SIN(t + p[1]))
            self.put(int(p[0]), int(p[1]), "oO()o."[min(5, int(p[2] * 1.7))], mix(0xB9C2DE, BLACK, p[2] / 4))
        self.puffs = [p for p in self.puffs if p[2] < 3.4]
        deer = 2 if self.cols < 110 else 3
        length = 26 + deer * 17
        lap = (self.cols + length + 30) / 15
        x = int(((t + 2) % lap) * 15 - length)
        top = max(6 if self.rows >= 30 else 2, int(self.rows * 0.20))

        def sky(px):
            return int(top + self.rows * (0.24 - 0.42 * px / self.cols) + 0.6 * SIN(t * 1.3))  # a diagonal climb
        y = sky(x)
        self.dust += [[x + random.random() * 4, y + 9 + random.random() * 3, 0.0]]
        for d in self.dust:
            d[2] += dt
            d[1] += dt * 1.2
            self.put(int(d[0]), int(d[1]), random.choice("*.+'"), mix(GOLD, BLACK, min(1, d[2] / 2)))
        self.dust = [d for d in self.dust if d[2] < 1.9]
        self.art("sleigh", x, y)
        hx, hy = x + 25, y + 6
        for i in range(deer):
            dx = x + 28 + i * 17
            dy = sky(dx) + 1
            for k in range(hx, dx + 9):
                q = (k - hx) / max(1, dx + 9 - hx)
                self.put(k, round(hy + (dy + 4 - hy) * q), "-", 0xE0A63C)
            hx, hy = dx + 9, dy + 4
        for i in range(deer):
            dx = x + 28 + i * 17
            self.art("deer_a" if (int(t * 5) + i) % 2 else "deer_b", dx, sky(dx) + 1)

    # tree -----------------------------------------------------------------------
    def build_tree(self):
        c, r = self.cols, self.rows
        self.star_field(c * r // 34, int(r * 0.6))
        g = self.ground(int(r * 0.80), 0.8)
        for x in range(-1, c, 6):
            x += self.rng.randrange(-1, 3)
            self.standing("pine_s" if (x // 6) % 3 else "pine_m", x, g[max(0, min(c - 1, x + 2))] + 1, 0.45)
        top, base, cx = 5 if r >= 24 else 1, r - 5, c // 2
        self.balls = []
        n = base - top
        tiers = 3 if n < 20 else 4
        widest = 0
        for i in range(n):
            p = i / n * tiers
            half = int((int(p) + 1.2 + 1.7 * (p % 1)) * n / tiers * 0.36) + 1
            widest = max(widest, half)
            y = top + i
            last = i == n - 1 or int((i + 1) / n * tiers) > int(p)
            row = ["/"] + [" "] * (2 * half - 1) + ["\\"]
            for k in range(1, 2 * half):
                q = (k * 5 + i * 7 + k * i % 5) % 13
                row[k] = "^" if last else "," if q in (0, 6) else "'" if q in (3, 9) else "%"
            for k, ch in enumerate(row):
                shade = mix(0x5CDC82, 0x1E8A48, k / (2 * half))
                self.put(cx - half + k, y, " " if ch == "%" else ch, WHITE if last and k % 3 else shade)
                self.solid.add((cx - half + k, y))
            garland = i % 3 == 1
            for k in range(2, 2 * half - 1):
                if garland and (k + i) % 4 == 0:
                    self.balls.append((cx - half + k, y, "o"))
                elif not garland and not last and (k * 11 + i * 17) % 29 == 0:
                    self.balls.append((cx - half + k, y, "@O&"[(k + i) % 3]))
        for y in range(base, r - 2):
            self.text(cx - 2, y, "|%%%|"[:5], 0xC58A52)
        self.left = cx - widest - 2
        x = cx - widest + 1
        for i, name in enumerate(("gift_2", "gift_1", "gift_3", "gift_1", "gift_2", "gift_3")):
            w = len(ART[name][0][0])
            if x + w < cx + widest + 3:
                self.standing(name, x, r - 2)
            x += w
        self.widest, self.cx, self.top = widest, cx, top
        w = len(ART["snowman"][0][0])
        if cx + widest + 3 + w < c:
            self.standing("snowman", min(cx + widest + 6, c - w - 1), r - 2)

    def draw_tree(self, t, dt):
        self.twinkle(t)
        for i, (x, y, ch) in enumerate(self.balls):
            on = 0.5 + 0.5 * SIN(t * 3 + i * 1.7)
            if ch != "o":
                self.put(x, y, ch, LIGHTS[i % 5], True)
            else:
                self.put(x, y, "*" if on > 0.6 else "o" if on > 0.25 else ".", mix(BLACK, LIGHTS[(i + int(t)) % 5], 0.45 + 0.55 * on), on > 0.6)
        if self.top >= 5:
            self.art("star", self.cx - 4, self.top - 5, 0.18 + 0.18 * SIN(t * 3))
        else:
            self.put(self.cx, self.top - 1, "*", GOLD, True)
        w = len(ART["santa_a"][0][0])
        if self.left > w:
            self.standing("santa_a" if SIN(t * 6) > 0 else "santa_b", max(0, self.left - w - 3), self.rows - 2)

    # fireplace -------------------------------------------------------------------
    def build_fireplace(self):
        c, r = self.cols, self.rows
        self.stars = []
        floor = r - 4
        half = min(int(c * 0.33), 34)
        cx, mantel = c // 2, max(8 if r >= 24 else 4, int(r * 0.36))
        for y in range(floor + 1, r):
            for x in range(c):
                self.put(x, y, "|" if (x + y * 9) % 19 == 0 else "_", 0x7A4E2C)
        for y in range(2 if r < 24 else 7, floor):
            for x in range(3, c, 8):
                if (y + x // 8 * 2) % 5 == 0:
                    self.put(x, y, "'", 0x7A3A44)
        for y in range(mantel, floor + 1):
            for x in range(cx - half, cx + half + 1):
                k = (x - cx + half + (y % 2) * 4) % 8
                self.put(x, y, "|" if k == 0 else "_", 0xB8553F if (x // 8 + y) % 3 else 0x96402F)
                self.solid.add((x, y))
        fw = self.fw = int(half * 1.15) // 2 * 2 + 1
        fh = self.fh = max(6, int((floor - mantel) * 0.68))
        self.fx, self.fy = cx - fw // 2, floor - fh + 1
        for y in range(self.fy - 1, floor + 1):
            for x in range(self.fx - 1, self.fx + fw + 1):
                edge = "=" if y == self.fy - 1 else "|" if x in (self.fx - 1, self.fx + fw) else " "
                self.put(x, y, edge, 0xD8A070)
        self.text(cx - half - 3, mantel - 2, "." + "=" * (2 * half + 5) + ".", 0xE0A060, True)
        self.text(cx - half - 3, mantel - 1, "'" + "-" * (2 * half + 5) + "'", 0xB07840)
        self.balls = []
        for x in range(cx - half - 2, cx + half + 3):
            y = mantel + int(1.7 * abs(SIN((x - cx) * PI / 16)))
            self.text(x, y, "&%@#"[(x * 3) % 4].replace("%", "&"), 0x46C46A if x % 2 else 0x2F9950)
            if x % 4 == 0:
                self.balls.append((x, y))
        gap = self.fx - 1 - (cx - half)
        if gap >= 8:
            for x in (cx - half + (gap - 7) // 2, self.fx + fw + 1 + (gap - 7) // 2):
                self.art("stocking", x, mantel + 3)
        self.candles = [(cx - half + 2, mantel - 3), (cx + half - 2, mantel - 3)] if mantel >= 7 else []
        for x, y in self.candles:
            self.text(x, y, "H", 0xF4E9CC)
            self.text(x, y - 1, "H", 0xF4E9CC)
        room = cx - half - 4
        if room >= 23:
            self.art("window", (room - 21) // 2, max(7, mantel - 4))
            x0 = cx + half + 5
            mid = x0 + (c - x0) // 2
            top = max(9, mantel - 3)
            n = floor + 1 - top
            for i in range(n):
                w = int(1 + (i % (n // 3 + 1)) * 0.75 + i * 0.28)
                self.text(mid - w, top + i, "/" + "%" * (2 * w - 1) + "\\", GREEN)
                for k in range(1, 2 * w):
                    if (k * 5 + i * 3) % 7 == 0:
                        self.balls.append((mid - w + k, top + i))
                    elif (k + i) % 5 == 0:
                        self.put(mid - w + k, top + i, ",", 0x2F9950)
            self.text(mid - 1, floor + 1, "|_|", 0xC58A52)
            self.art("star", mid - 4, top - 5)
            self.standing("gift_1", mid - 13, r - 1)
            self.standing("gift_2", mid + 3, r - 1)
        self.heat = [0.0] * (fw * (fh + 1))
        self.acc = 0.0

    def draw_fireplace(self, t, dt):
        for i, (x, y) in enumerate(self.balls):
            on = 0.5 + 0.5 * SIN(t * 2.4 + i * 2.1)
            self.put(x, y, "o" if on > 0.4 else ".", mix(BLACK, LIGHTS[i % 5], 0.45 + 0.55 * on), on > 0.6)
        for i, (x, y) in enumerate(self.candles):
            self.put(x, y - 2, "'" if SIN(t * 7 + i * 2) > 0.5 else ",", 0xFFD26A, True)
        fw, fh, heat = self.fw, self.fh, self.heat
        self.acc = min(self.acc + dt, 0.2)
        while self.acc > 0.06:
            self.acc -= 0.06
            for x in range(fw):
                edge = min(x, fw - 1 - x) / (fw * 0.25)
                heat[fh * fw + x] = min(1, edge) * (0.62 + 0.38 * random.random())
            for i in range(fw, fw * (fh + 1)):
                x = i % fw
                j = i - fw + (random.randrange(-1, 2) if 0 < x < fw - 1 else 0)
                heat[j] = max(0.0, heat[i] - random.random() * 1.35 / fh)
        for y in range(fh):
            for x in range(fw):
                v = heat[y * fw + x]
                if v > 0.08:
                    self.put(self.fx + x, self.fy + y, FIRE[min(12, int(v * 13))], HEAT[min(6, int(v * 7))], v > 0.6)
        lw = int(fw * 0.7)
        y, x = self.fy + fh - 1, self.fx + (fw - lw) // 2
        self.text(x, y, "(" + "=" * (lw - 2) + "@", 0xC07A40, True)
        self.text(x + 2, y - 1, "(" + "=" * (lw - 6) + "@", 0xA8652F, True)

    # aurora --------------------------------------------------------------------
    def build_aurora(self):
        c, r = self.cols, self.rows
        self.hz = hz = int(r * 0.66)
        self.star_field(c * r // 26, int(r * 0.5))
        self.ridge(hz, r * 0.22, 52, 0.35, 0x4F7FA8, 0x9CC8E4)
        for y in range(hz, r):
            for x in range(c):
                self.put(x, y, " ", 0)
                self.solid.add((x, y))
        for x in range(-1, c, 6):
            x += self.rng.randrange(-1, 3)
            if not 0.62 < x / c < 0.76:
                self.standing("pine_s", x, hz, 0.25)
        self.standing("hut", int(c * 0.64), hz)
        for x in range(c):
            self.put(x, hz + 1, "=" if x % 9 else "-", 0xBFE0EA)
        self.shore = [int(r - 2.5 - 3.5 * (abs(x / c - 0.5) * 2) ** 2) for x in range(c)]
        for x, y in enumerate(self.shore):
            for yy in range(y, r):
                self.put(x, yy, "~" if yy == y else "." if (x * 7 + yy * 5) % 17 == 0 else " ", WHITE if yy == y else 0x9DB0DC)
        if r >= 24:
            self.standing("deer_stand", int(c * 0.08), self.shore[int(c * 0.12)] + 1)
        self.land = dict(self.cells)
        self.wet = [(x, y) for x in range(c) for y in range(hz + 2, self.shore[x]) if self.cells[x, y][0] == " "
                    and (x, y) in self.solid]

    def draw_aurora(self, t, dt):
        c, r = self.cols, self.rows
        self.twinkle(t)
        glow = {}
        for n, (y0, tall, low, high) in enumerate(((0.44, 0.40, 0x3CFFA0, 0x7A6BFF), (0.30, 0.28, 0x52F0E0, 0xE070E8))):
            for x in range(c):
                f = x / 100
                foot = r * (y0 + 0.07 * SIN(f * 3.4 + t * 0.22 + n * 2) + 0.03 * SIN(f * 8 - t * 0.3))
                ray = 0.55 + 0.28 * SIN(f * 23 + t * 0.7 + 3 * SIN(f * 5)) + 0.17 * SIN(f * 57 - t * 1.1)
                ray *= 0.55 + 0.45 * SIN(f * 2.6 + t * 0.3 + n * 3)
                height = r * tall * (0.5 + 0.6 * max(0, ray))
                for y in range(max(0, int(foot - height)), int(foot) + 1):
                    q = max(0, min(1, (foot - y) / height))
                    a = ray * (1 - q) ** 1.1 * 1.35
                    if a > glow.get((x, y), (0.07,))[0]:
                        glow[x, y] = (a, mix(low, high, q))
        for (x, y), (a, col) in glow.items():
            if (x, y) not in self.solid:
                ch = ".:;|!IH#"[min(7, int(a * 9))]
                self.put(x, y, ch, mix(BLACK, col, min(1, 0.32 + a * 0.9)))
        for x, y in self.wet:  # the lake mirrors the sky
            up = int(self.hz - (y - self.hz) * 2.4)
            a, col = glow.get((x + int(1.5 * SIN(y * 2 + t)), up), (0, 0))
            if a > 0.1:
                self.put(x, y, "~" if (x + y + int(t * 2)) % 3 else "-", mix(BLACK, col, min(0.7, 0.2 + a * 0.6)))
            elif (x * 3 + y * 11 + int(t * 1.5)) % 29 == 0:
                self.put(x, y, "~", 0x2F5672)
