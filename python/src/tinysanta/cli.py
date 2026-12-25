"""Command line, menu and main loop."""
import argparse
import sys
import time

from . import __version__
from .asciiart import INKS, AsciiScene
from .canvas import Canvas, words_width
from .music import SONGS, Player
from .real import RealScene
from .scenes import SCENES, SNOW, greeting
from .term import Renderer, Terminal, enable_ansi, truecolor, write

MIN_COLS, MIN_ROWS = 46, 16
GOLD, DIM, WHITE = 0xFFD257, 0xAEB9DC, 0xF8F9FF
LEVELS = list(SNOW)
LOOKS = ["pixel", "real", "ascii"]
LOOK_NAMES = {"pixel": "pixel art", "real": "realistic", "ascii": "ASCII"}
INK_NAMES = list(INKS)
TOUR_SECONDS = 30


def make_scene(i, cols, rows, opts):
    if opts["look"] == "real":
        return RealScene(SCENES[i].id, cols, rows, opts)
    if opts["look"] == "ascii":
        return AsciiScene(SCENES[i].id, cols, rows, opts)
    return SCENES[i](cols, rows, opts)


class App:
    def __init__(self, args):
        self.opts = {"name": args.name, "message": args.message or greeting(), "snow": args.snow,
                     "look": args.look, "ink": args.ink}
        self.fps = args.fps
        self.limit = args.seconds
        song = next((i for i, s in enumerate(SONGS) if s["id"] == args.song), 0)
        self.player = Player(not args.mute, song)
        ids = [s.id for s in SCENES]
        self.menu = args.scene in (None, "menu")
        self.tour = args.scene == "tour"
        self.at = ids.index(args.scene) if args.scene in ids else 0
        self.pick = 0
        self.items = [s.title for s in SCENES] + ["Grand tour", "Look", "Song", "Music", "Snow", "Quit"]
        self.hud, self.done, self.shown = True, False, 0.0
        self.cache, self.t = {}, 0.0
        self.renderer = Renderer(args.color == "true" or (args.color == "auto" and truecolor()))

    def scene(self):
        if self.at not in self.cache:
            self.cache[self.at] = make_scene(self.at, self.cv.cols, self.cv.rows, self.opts)
        return self.cache[self.at]

    def resize(self, cols, rows):
        self.cv = Canvas(cols, rows, 2 if self.opts["look"] == "real" else 1)
        self.cache = {}
        self.renderer.prev = None

    def set_look(self, step):
        self.opts["look"] = LOOKS[(LOOKS.index(self.opts["look"]) + step) % len(LOOKS)]
        self.resize(self.cv.cols, self.cv.rows)

    def set_snow(self, step):
        self.opts["snow"] = LEVELS[(LEVELS.index(self.opts["snow"]) + step) % 3]
        for s in self.cache.values():
            s.snow.resize(SNOW[self.opts["snow"]])

    def set_ink(self):
        self.opts["ink"] = INK_NAMES[(INK_NAMES.index(self.opts["ink"]) + 1) % len(INK_NAMES)]

    def go(self, i):
        self.at, self.shown, self.menu = i % len(SCENES), 0.0, False

    def key(self, k):
        if k == "q":
            self.done = True
        elif k == "m":
            self.player.toggle()
        elif k == "n":
            self.player.skip()
        elif k == "s":
            self.set_snow(1)
        elif k == "v":
            self.set_look(1)
        elif k == "c" and self.opts["look"] == "ascii":
            self.set_ink()
        elif k in ("1", "2", "3", "4"):
            self.tour = False
            self.go(int(k) - 1)
        elif self.menu:
            self.menu_key(k)
        elif k in ("left", "right"):
            self.go(self.at + (1 if k == "right" else -1))
        elif k == "h":
            self.hud = not self.hud
        elif k in ("esc", "enter"):
            self.menu, self.tour, self.pick = True, False, self.at

    def menu_key(self, k):
        n, label = len(SCENES), self.items[self.pick]
        if k in ("up", "down"):
            self.pick = (self.pick + (1 if k == "down" else -1)) % len(self.items)
            if self.pick < n:
                self.at = self.pick
        elif k == "esc":
            self.done = True
        elif k in ("enter", "space", "left", "right"):
            step = -1 if k == "left" else 1
            if label == "Look":
                self.set_look(step)
            elif label == "Song":
                self.player.skip(step)
            elif label == "Music":
                self.player.toggle()
            elif label == "Snow":
                self.set_snow(step)
            elif k in ("enter", "space"):
                if label == "Quit":
                    self.done = True
                elif label == "Grand tour":
                    self.tour = True
                    self.go(0)
                else:
                    self.go(self.pick)

    def draw(self, dt):
        cv = self.cv
        cv.clear_text()
        if cv.cols < MIN_COLS or cv.rows < MIN_ROWS:
            cv.buf[:] = [0x0A1030] * len(cv.buf)
            for i, s in enumerate(("Santa needs more room!", "Resize to %dx%d or more." % (MIN_COLS, MIN_ROWS))):
                cv.label(max(0, (cv.cols - len(s)) // 2), cv.rows // 2 - 1 + i, s, GOLD, bg=0x0A1030)
            return
        if self.tour and self.shown > TOUR_SECONDS:
            self.go(self.at + 1)
        self.shown += dt
        self.scene().draw(cv, self.t, min(dt, 0.1))
        if self.menu:
            self.draw_menu()
        elif self.hud:
            self.draw_hud()

    def music_status(self):
        p = self.player
        if p.state == "silent":
            return "no sound player found"
        if not p.on:
            return "off"
        return "tuning up..." if p.state == "tuning" else "on"

    def draw_hud(self):
        cv, p = self.cv, self.player
        line = p.lyric()
        if line:
            sung, rest = line
            x = (cv.cols - len(sung + rest)) // 2
            cv.label(x - 2, cv.rows - 3, "  " + sung, GOLD, True)
            cv.label(x + len(sung), cv.rows - 3, rest + "  ", WHITE)
        left = " %s%s" % (SCENES[self.at].title, "  (tour)" if self.tour else "")
        song = "%s: %s" % (p.song["title"], self.music_status()) if self.music_status() != "on" else p.song["title"]
        help_ = "arrows scene  v look  n song  m mute  s snow  esc menu  q quit"
        if self.opts["look"] == "ascii":
            help_ = help_.replace("s snow", "c ink")
        if cv.cols < 118:
            help_ = "arrows  v look  n song  esc menu  q quit"
        cv.label(0, cv.rows - 1, " " * cv.cols, bg=0x0B1026)
        cv.label(0, cv.rows - 1, left, GOLD, True, 0x0B1026)
        cv.label(cv.cols - len(help_) - 1, cv.rows - 1, help_, DIM, bg=0x0B1026)
        gap = cv.cols - len(left) - len(help_) - 4
        if gap >= len(song):
            cv.label(len(left) + 2, cv.rows - 1, song, WHITE, bg=0x0B1026)

    def draw_menu(self):
        cv, p = self.cv, self.player
        big = cv.rows >= 24
        w, h = 42, len(self.items) + (9 if big else 4)
        x, y = (cv.cols - w) // 2, max(0, (cv.rows - h) // 2)
        ink = 0x10142E
        ascii_ = self.opts["look"] == "ascii"
        if ascii_:
            ink = 0x05070C
        for line in range(y, y + h):  # clear any text the scene put here
            for col in range(x, x + w):
                cv.text.get(line, {}).pop(col, None)
        sx = cv.sx
        cv.rect(x * sx, y * 2, w * sx, h * 2, ink)
        for i in range(w):  # candy cane border
            c = 0xD8323A if (i // 2) % 2 else WHITE
            if ascii_:
                cv.label(x + i, y, "=", c, True, ink)
                cv.label(x + i, y + h - 1, "=", c, True, ink)
            else:
                cv.rect((x + i) * sx, y * 2, sx, 1, c)
                cv.rect((x + i) * sx, (y + h) * 2 - 1, sx, 1, c)
        for i in range(h * 2):
            c = 0xD8323A if (i // 2) % 2 else WHITE
            if ascii_:
                cv.label(x, y + i // 2, "|", c, True, ink)
                cv.label(x + w - 1, y + i // 2, "|", c, True, ink)
            else:
                cv.rect(x * sx, y * 2 + i, sx, 1, c)
                cv.rect((x + w - 1) * sx, y * 2 + i, sx, 1, c)
        row = y + 1
        if big:
            if sx == 1 and not ascii_:
                cv.words("TINYSANTA", x + (w - words_width("TINYSANTA")) // 2, y * 2 + 4, GOLD, 1, 0x8A2030)
            else:
                cv.label(x + (w - 17) // 2, y + 3, "T I N Y S A N T A", GOLD, True, ink)
            s = "Christmas in your terminal"
            cv.label(x + (w - len(s)) // 2, y + 5, s, DIM, bg=ink)
            row = y + 7
        extra = {"Look": LOOK_NAMES[self.opts["look"]], "Song": p.song["title"], "Music": self.music_status(), "Snow": self.opts["snow"]}
        for i, item in enumerate(self.items):
            on = i == self.pick
            text = "  %s  %s" % (">" if on else " ", item)
            if item in extra:
                text = "%-14s< %s >" % (text, extra[item])
            cv.label(x + 2, row + i, text.ljust(w - 4)[:w - 4], WHITE if on else DIM, on, 0xA8283A if on else ink)
        s = "up/down choose   enter open   q quit"
        cv.label(x + (w - len(s)) // 2, y + h - 2, s, 0x7F8BB5, bg=ink)

    def run(self):
        with Terminal() as term:
            try:
                self.resize(*term.size())
                last = start = time.perf_counter()
                while not self.done:
                    now = time.perf_counter()
                    dt, last = now - last, now
                    self.t += min(dt, 0.1)
                    if term.size() != (self.cv.cols, self.cv.rows):
                        self.resize(*term.size())
                        write("\x1b[0m\x1b[2J")
                    self.player.update(dt)
                    self.draw(dt)
                    out = self.renderer.frame(self.cv)
                    if out:
                        write("\x1b[?2026h" + out + "\x1b[?2026l")
                    if self.limit and now - start >= self.limit:
                        break
                    spare = 1 / self.fps - (time.perf_counter() - now)
                    for k in term.keys(max(0.001, spare)):
                        self.key(k)
            except KeyboardInterrupt:
                pass
            finally:
                self.player.stop()


def greet(args):
    """One still picture, printed inline. Made for shell startup files."""
    msg = args.message or greeting()
    if not sys.stdout.isatty():
        print(msg.title() + (", " + args.name if args.name else "") + "!")
        return
    restore = enable_ansi()
    cols, _ = Terminal.size()
    cv = Canvas(max(46, min(cols - 1, 100)), 22)
    if args.look == "real":
        cv = Canvas(cv.cols, cv.rows, 2)
    scene = make_scene(int(time.time()) % 2 if cols > 70 else 0, cv.cols, cv.rows,
                       {"name": args.name, "message": msg, "snow": args.snow, "look": args.look, "ink": args.ink})
    scene.draw(cv, 2.4 + time.time() % 1, 0.05)
    write(Renderer(args.color == "true" or (args.color == "auto" and truecolor())).frame(cv, newline=True))
    restore()


def parser():
    ids = [s.id for s in SCENES]
    p = argparse.ArgumentParser(prog="tinysanta", description="Christmas in your terminal: snow, Santa, a fire and carols.")
    p.add_argument("scene", nargs="?", choices=["menu", "tour", "greet"] + ids, metavar="scene",
                   help="menu (default), tour, greet, " + ", ".join(ids))
    p.add_argument("--look", choices=LOOKS, default="pixel", help="pixel art, realistic, or ASCII characters")
    p.add_argument("--ink", choices=INK_NAMES, default="color", help="ASCII look only: color, green or amber screen")
    p.add_argument("--name", default="", help="put a name under the greeting")
    p.add_argument("--message", default="", help="replace the greeting")
    p.add_argument("--song", choices=[s["id"] for s in SONGS], default="jingle")
    p.add_argument("--mute", action="store_true", help="start without music")
    p.add_argument("--snow", choices=LEVELS, default="normal")
    p.add_argument("--fps", type=int, default=20)
    p.add_argument("--color", choices=["auto", "true", "256"], default="auto")
    p.add_argument("--seconds", type=float, default=0, help="exit after this long")
    p.add_argument("--version", action="version", version="tinysanta " + __version__)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    args.fps = max(5, min(60, args.fps))
    if args.scene == "greet":
        greet(args)
        return 0
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("tinysanta needs an interactive terminal. For plain output try: tinysanta greet", file=sys.stderr)
        return 1
    App(args).run()
    return 0
