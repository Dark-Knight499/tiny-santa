"""A tiny pixel engine: every character cell holds two pixels, drawn with a half block."""
import json
import os

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets.json"), encoding="utf-8") as _f:
    ASSETS = json.load(_f)

PAL = {k: int(v, 16) for k, v in ASSETS["palette"].items()}
SPRITES = {
    name: [(x, y, PAL[ch]) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch != "."]
    for name, rows in ASSETS["sprites"].items()
}
SIZE = {name: (len(rows[0]), len(rows)) for name, rows in ASSETS["sprites"].items()}
FONT = ASSETS["font"]


def mix(a, b, t):
    """Blend colour a towards b by t (0..1)."""
    if t <= 0:
        return a
    if t >= 1:
        return b
    k = int(t * 256)
    j = 256 - k
    return (
        ((((a >> 16) * j + (b >> 16) * k) >> 8) << 16)
        | ((((a >> 8 & 255) * j + (b >> 8 & 255) * k) >> 8) << 8)
        | (((a & 255) * j + (b & 255) * k) >> 8)
    )


class Canvas:
    """Two pixels per cell stacked for pixel art, or four (sx=2) for the realistic look."""

    def __init__(self, cols, rows, sx=1):
        self.cols, self.rows, self.sx = cols, rows, sx
        self.w, self.h = cols * sx, rows * 2
        self.buf = [0] * (self.w * self.h)
        self.text = {}

    def clear_text(self):
        self.text = {}

    def set(self, x, y, c):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.buf[y * self.w + x] = c

    def blend(self, x, y, c, t):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            i = y * self.w + x
            self.buf[i] = mix(self.buf[i], c, t)

    def rect(self, x, y, w, h, c):
        x0, x1 = max(0, int(x)), min(self.w, int(x + w))
        if x1 <= x0:
            return
        for yy in range(max(0, int(y)), min(self.h, int(y + h))):
            self.buf[yy * self.w + x0:yy * self.w + x1] = [c] * (x1 - x0)

    def gradient(self, y0, y1, stops):
        """Vertical gradient; stops are (position 0..1, colour)."""
        y0, y1 = int(y0), int(y1)
        for y in range(max(0, y0), min(self.h, y1)):
            p = (y - y0) / max(1, y1 - y0 - 1)
            for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
                if p <= p1:
                    c = mix(c0, c1, (p - p0) / ((p1 - p0) or 1))
                    break
            else:
                c = stops[-1][1]
            self.buf[y * self.w:(y + 1) * self.w] = [c] * self.w

    def glow(self, cx, cy, r, c, strength, squash=1.0):
        for y in range(int(cy - r * squash), int(cy + r * squash) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                d = ((x - cx) ** 2 + ((y - cy) / squash) ** 2) ** 0.5 / r
                if d < 1:
                    self.blend(x, y, c, strength * (1 - d) ** 2)

    def disc(self, cx, cy, r, c):
        for y in range(int(cy - r), int(cy + r) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.set(x, y, c)

    def sprite(self, name, x, y, flip=False, tint=None, amount=0.0):
        x, y = int(x), int(y)
        w = SIZE[name][0]
        for sx, sy, c in SPRITES[name]:
            self.set(x + (w - 1 - sx if flip else sx), y + sy, mix(c, tint, amount) if tint is not None else c)

    def words(self, s, x, y, c, scale=1, shadow=None):
        """Draw a string with the pixel font."""
        x, y = int(x), int(y)
        if shadow is not None:
            self.words(s, x + 1, y + 1, shadow, scale)
        for ch in s.upper():
            glyph = FONT.get(ch)
            if glyph is None:
                x += 3 * scale
                continue
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "#":
                        self.rect(x + gx * scale, y + gy * scale, scale, scale, c)
            x += (len(glyph[0]) + 1) * scale

    def label(self, col, row, s, fg=0xF8F9FF, bold=False, bg=None):
        """Normal terminal text on top of the picture.

        bg=None dims the pixels behind it, bg=-1 keeps them as they are.
        """
        if not 0 <= row < self.rows:
            return
        line = self.text.setdefault(row, {})
        for i, ch in enumerate(s):
            if 0 <= col + i < self.cols:
                line[col + i] = (ch, fg, bold, bg)


def words_width(s, scale=1):
    return sum((len(FONT[ch][0]) + 1 if ch in FONT else 3) * scale for ch in s.upper()) - scale
