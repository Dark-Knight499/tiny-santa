"""Terminal plumbing for Linux, macOS and Windows: setup, keys, and a diffing renderer."""
import os
import shutil
import signal
import sys
import time

WINDOWS = os.name == "nt"
if WINDOWS:
    import ctypes
    import msvcrt
else:
    import select
    import termios
    import tty


def truecolor():
    if os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit"):
        return True
    if WINDOWS or "WT_SESSION" in os.environ:
        return True
    if os.environ.get("TERM_PROGRAM") in ("iTerm.app", "WezTerm", "vscode", "ghostty", "Hyper"):
        return True
    return any(k in os.environ.get("TERM", "") for k in ("direct", "kitty", "alacritty", "ghostty"))


_cache256 = {}


def to256(c):
    n = _cache256.get(c)
    if n is None:
        rgb = (c >> 16, c >> 8 & 255, c & 255)
        steps = (0, 95, 135, 175, 215, 255)
        q = [min(range(6), key=lambda i: abs(steps[i] - v)) for v in rgb]
        g = max(0, min(23, round((sum(rgb) / 3 - 8) / 10)))
        d_cube = sum((steps[i] - v) ** 2 for i, v in zip(q, rgb))
        d_grey = sum((8 + 10 * g - v) ** 2 for v in rgb)
        n = 232 + g if d_grey < d_cube else 16 + 36 * q[0] + 6 * q[1] + q[2]
        if len(_cache256) > 60000:
            _cache256.clear()
        _cache256[c] = n
    return n


def _mean(px):
    n = len(px)
    return (sum(c >> 16 for c in px) // n) << 16 | (sum(c >> 8 & 255 for c in px) // n) << 8 | sum(c & 255 for c in px) // n


QUADS = " \u2598\u259d\u2580\u2596\u258c\u259e\u259b\u2597\u259a\u2590\u259c\u2584\u2599\u259f\u2588"


def _quad(px):
    """Four pixels in one cell: split them into a light and a dark group."""
    a, b, c, d = px
    if a == b == c == d:
        return a, a, " ", False
    lum = [2 * (v >> 16) + 5 * (v >> 8 & 255) + (v & 255) for v in px]
    lo, hi = min(lum), max(lum)
    if hi - lo < 40:
        return _mean((c, d)), _mean((a, b)), "\u2580", False
    mid, mask, on, off = (lo + hi) / 2, 0, [], []
    for i in range(4):
        if lum[i] > mid:
            mask |= 1 << i
            on.append(px[i])
        else:
            off.append(px[i])
    return _mean(off), _mean(on), QUADS[mask], False


class Renderer:
    """Turns a Canvas into the smallest escape sequence that updates the screen."""

    def __init__(self, full_color=True):
        self.full = full_color
        self.prev = None

    def _sgr(self, base, c):
        if self.full:
            return "\x1b[%d;2;%d;%d;%dm" % (base, c >> 16, c >> 8 & 255, c & 255)
        return "\x1b[%d;5;%dm" % (base, to256(c))

    def frame(self, cv, newline=False):
        w, buf = cv.w, cv.buf
        first = self.prev is None or len(self.prev) != cv.rows or newline
        rows, out = [], []
        fg = bg = None
        bold = False
        convert = _quad if cv.sx == 2 else None
        for r in range(cv.rows):
            i = 2 * r * w
            up, low = buf[i:i + w], buf[i + w:i + 2 * w]
            cells = list(zip(up, low) if cv.sx == 1 else zip(up[::2], up[1::2], low[::2], low[1::2]))
            for col, (ch, tf, tb, tbg) in cv.text.get(r, {}).items():
                if tbg is None or tbg == -1:
                    under = _mean(cells[col])
                    tbg = under if tbg == -1 else under >> 1 & 0x7F7F7F
                cells[col] = (tbg, tf, ch, tb, True)
            rows.append(cells)
            old = None if first else self.prev[r]
            if old == cells:
                continue
            at = -1
            for x, cell in enumerate(cells):
                if old is not None and old[x] == cell:
                    continue
                if at != x and not newline:
                    out.append("\x1b[%d;%dH" % (r + 1, x + 1))
                at = x + 1
                if len(cell) == 2:
                    top, bot = cell
                    if bold:
                        out.append("\x1b[22m")
                        bold = False
                    if bot != bg:
                        out.append(self._sgr(48, bot))
                        bg = bot
                    if top == bot:
                        out.append(" ")
                        continue
                    if top != fg:
                        out.append(self._sgr(38, top))
                        fg = top
                    out.append("\u2580")
                else:
                    under, tf, ch, tb = cell[:4] if len(cell) == 5 else convert(cell)
                    if tb != bold:
                        out.append("\x1b[1m" if tb else "\x1b[22m")
                        bold = tb
                    if under != bg:
                        out.append(self._sgr(48, under))
                        bg = under
                    if tf != fg and ch != " ":
                        out.append(self._sgr(38, tf))
                        fg = tf
                    out.append(ch)
            if newline:
                out.append("\x1b[0m\n")
                fg = bg = None
                bold = False
        self.prev = rows
        return "".join(out)


def enable_ansi():
    """Switch classic Windows consoles to UTF-8 and escape-sequence mode. No-op elsewhere."""
    if not WINDOWS:
        return lambda: None
    k = ctypes.windll.kernel32
    k.GetStdHandle.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(k.GetStdHandle(-11))
    mode, page = ctypes.c_uint32(), k.GetConsoleOutputCP()
    ok = k.GetConsoleMode(handle, ctypes.byref(mode))
    if ok:
        k.SetConsoleMode(handle, mode.value | 0x0001 | 0x0004)
        k.SetConsoleOutputCP(65001)

    def restore():
        if ok:
            k.SetConsoleMode(handle, mode.value)
            k.SetConsoleOutputCP(page)
    return restore


def write(s):
    data = s.encode("utf-8", "replace")
    out = getattr(sys.stdout, "buffer", None)
    if out is None:
        sys.stdout.write(s)
    else:
        sys.stdout.flush()
        out.write(data)
    sys.stdout.flush()


class Terminal:
    """Context manager: alternate screen, hidden cursor, unbuffered keys. Always restores."""

    def __enter__(self):
        self.pending = b""
        self._restore = enable_ansi()
        self._signals = {}
        if not WINDOWS:
            self.fd = sys.stdin.fileno()
            self.saved = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
            attrs = termios.tcgetattr(self.fd)
            attrs[6][termios.VSUSP] = b"\x00"  # Ctrl+Z would strand the screen
            termios.tcsetattr(self.fd, termios.TCSANOW, attrs)
        for name in ("SIGTERM", "SIGHUP"):
            sig = getattr(signal, name, None)
            if sig is not None:
                self._signals[sig] = signal.signal(sig, self._bail)
        write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J")
        return self

    @staticmethod
    def _bail(signum, _frame):
        raise SystemExit(128 + signum)

    def __exit__(self, *_):
        try:
            write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
        except OSError:
            pass
        if not WINDOWS:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)
        for sig, old in self._signals.items():
            signal.signal(sig, old)
        self._restore()

    @staticmethod
    def size():
        s = shutil.get_terminal_size((80, 24))
        return s.columns, s.lines

    def keys(self, wait):
        """Wait up to `wait` seconds and return the keys pressed, by name."""
        if WINDOWS:
            end, got = time.perf_counter() + wait, []
            while True:
                while msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in "\x00\xe0":
                        got.append({"H": "up", "P": "down", "K": "left", "M": "right"}.get(msvcrt.getwch(), ""))
                    else:
                        got.append(_name(ch))
                left = end - time.perf_counter()
                if got or left <= 0:
                    return got
                time.sleep(min(0.01, left))
        if not select.select([self.fd], [], [], max(0, wait))[0]:
            return []
        data = os.read(self.fd, 256)
        if not data:
            return ["q"]
        if data == b"\x1b" and select.select([self.fd], [], [], 0.03)[0]:
            data += os.read(self.fd, 256)
        return parse_keys(data.decode("utf-8", "ignore"))


def _name(ch):
    return {"\r": "enter", "\n": "enter", "\x1b": "esc", "\x03": "q", " ": "space"}.get(ch, ch.lower())


def parse_keys(s):
    got, i = [], 0
    while i < len(s):
        if s[i] == "\x1b" and s[i + 1:i + 2] in ("[", "O") and s[i + 1:i + 2]:
            j = i + 2
            while j < len(s) and not "@" <= s[j] <= "~":
                j += 1
            name = {"A": "up", "B": "down", "C": "right", "D": "left"}.get(s[j:j + 1])
            if name:
                got.append(name)
            i = j + 1
        else:
            got.append(_name(s[i]))
            i += 1
    return got
