"""Music with no downloads: songs are synthesised to WAV, cached, and played by the OS."""
import array
import math
import os
import random
import shutil
import subprocess
import sys
import wave

from . import __version__
from .canvas import ASSETS

SONGS = ASSETS["songs"]
RATE = 22050
LEAD = 0.15
SEMI = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def freq(pitch):
    return 440.0 * 2 ** ((SEMI[pitch[:-1]] + 12 * (int(pitch[-1]) + 1) - 69) / 12)


def timeline(song):
    """[(start, end, lyric)] in seconds, for the sing-along line."""
    beat, t, out = 60 / song["bpm"], LEAD, []
    for text, notes in song["lines"]:
        d = sum(n[1] for n in notes) * beat
        out.append((t, t + d, text))
        t += d
    return out


def duration(song):
    return timeline(song)[-1][1] + 1.6


def _bell(f, secs, vol):
    out = [0.0] * int(secs * RATE)
    for ratio, amp, decay in ((1, 1.0, 3.2), (2, 0.45, 5), (3, 0.22, 8), (5.4, 0.10, 16)):
        w, a, k = 2 * math.pi * f * ratio / RATE, amp * vol, math.exp(-decay / RATE)
        for i in range(len(out)):
            out[i] += a * math.sin(w * i)
            a *= k
    for i in range(60):
        out[i] *= i / 60
    return out


def _pad(f, secs, vol):
    n, w = int(secs * RATE), 2 * math.pi * f / RATE
    edge = min(1200, n // 3)
    return [
        vol * (math.sin(w * i) + 0.3 * math.sin(2 * w * i) + 0.12 * math.sin(3 * w * i))
        * min(1, i / edge, (n - i) / edge)
        for i in range(n)
    ]


def _sleighbell(vol):
    rng, out, last = random.Random(24), [], 0.0
    for i in range(int(0.09 * RATE)):
        n = rng.uniform(-1, 1)
        out.append((n - last) * vol * math.exp(-i / (0.02 * RATE)))
        last = n
    return out


def synth(song):
    beat, total = 60 / song["bpm"], int(duration(song) * RATE)
    mixbuf, cache = [0.0] * total, {}

    def add(key, make, start):
        if key not in cache:
            cache[key] = make()
        s = int(start * RATE)
        for i, v in enumerate(cache[key][:max(0, total - s)], s):
            mixbuf[i] += v

    t = LEAD
    for _, notes in song["lines"]:
        for pitch, d in notes:
            ring = 1.5 if d >= 2 else 0.9
            add(("m", pitch, ring), lambda: _bell(freq(pitch), ring, 0.30), t)
            t += d * beat
    t = LEAD
    for name, d in song["chords"]:
        minor = name.endswith("m")
        root = freq(name.rstrip("m") + "3")
        for semis, vol in ((-12, 0.13), (0, 0.055), (3 if minor else 4, 0.045), (7, 0.05)):
            add(("c", name, d, semis), lambda: _pad(root * 2 ** (semis / 12), d * beat, vol), t)
        t += d * beat
    if song["beats"] == 4:
        for b in range(int((t - LEAD) / beat + 0.5)):
            add(("s", b % 2), lambda: _sleighbell(0.05 if b % 2 else 0.09), LEAD + b * beat)
    gap = int(0.21 * RATE)
    for i in range(gap, total):
        mixbuf[i] += 0.24 * mixbuf[i - gap]
    k = 0.85 * 32767 / max(1e-9, max(map(abs, mixbuf)))
    pcm = array.array("h", [int(v * k) for v in mixbuf])
    if sys.byteorder == "big":
        pcm.byteswap()
    return pcm.tobytes()


def write_wav(song, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with wave.open(tmp, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(synth(song))
    os.replace(tmp, path)


def cache_dir():
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_CACHE_HOME")
    return os.path.join(base or os.path.join(os.path.expanduser("~"), ".cache"), "tinysanta", __version__ + "-py")


PLAYERS = (["afplay"], ["pw-play"], ["paplay"], ["aplay", "-q"], ["play", "-q"],
           ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"], ["mpv", "--no-video", "--really-quiet"])
QUIET = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


class Player:
    """States: off, tuning (synthesising), playing, silent (no way to make sound here)."""

    def __init__(self, on=True, song=0):
        self.on, self.index = on, song
        self.state = "off"
        self.elapsed = 0.0
        self.proc = self.maker = None
        self.players = [p for p in PLAYERS if shutil.which(p[0])]
        self.wsl = not self.players and shutil.which("powershell.exe") and shutil.which("wslpath")

    @property
    def song(self):
        return SONGS[self.index]

    def path(self):
        return os.path.join(cache_dir(), self.song["id"] + ".wav")

    def toggle(self):
        self.on = not self.on
        self.stop()

    def skip(self, step=1):
        self.stop()
        self.index = (self.index + step) % len(SONGS)

    def stop(self):
        if self.state == "playing" and os.name == "nt":
            import winsound
            winsound.PlaySound(None, 0)
        for p in (self.proc, self.maker):
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(1)
                except subprocess.TimeoutExpired:
                    p.kill()
        self.proc = self.maker = None
        if self.state != "silent":
            self.state = "off"

    def _start(self):
        self.elapsed = 0.0
        path = self.path()
        if os.name == "nt":
            import winsound
            try:
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                self.state = "playing"
            except RuntimeError:
                self.state = "silent"
            return
        try:
            if self.wsl:
                win = subprocess.check_output(["wslpath", "-w", path], text=True).strip().replace("'", "''")
                cmd = ["powershell.exe", "-NoProfile", "-c", "(New-Object Media.SoundPlayer '%s').PlaySync()" % win]
            elif self.players:
                cmd = self.players[0] + [path]
            else:
                self.state = "silent"
                return
            self.proc = subprocess.Popen(cmd, **QUIET)
            self.state = "playing"
        except (OSError, subprocess.SubprocessError):
            self.state = "silent"

    def update(self, dt):
        if not self.on or self.state == "silent":
            return
        if self.state == "off":
            if os.path.exists(self.path()):
                self._start()
            elif os.name != "nt" and not self.players and not self.wsl:
                self.state = "silent"
            else:  # a separate process keeps the animation smooth
                self.maker = subprocess.Popen(
                    [sys.executable, "-m", "tinysanta.music", self.song["id"], self.path()], **QUIET)
                self.state = "tuning"
        elif self.state == "tuning":
            code = self.maker.poll()
            if code is not None:
                self.maker = None
                if code == 0 and os.path.exists(self.path()):
                    self._start()
                else:
                    self.state = "silent"
        elif self.state == "playing":
            self.elapsed += dt
            if self.proc and self.proc.poll():  # non-zero exit: no device, try the next player
                self.proc = None
                self.players = self.players[1:]
                self.state = "off" if self.players else "silent"
            elif self.elapsed > duration(self.song):
                self.skip()

    def lyric(self):
        """(words already sung, words still to come) or None."""
        if self.state != "playing":
            return None
        for a, b, text in timeline(self.song):
            if a <= self.elapsed < b:
                n = round(len(text) * (self.elapsed - a) / (b - a))
                return text[:n], text[n:]
        return None


if __name__ == "__main__":
    write_wav(next(s for s in SONGS if s["id"] == sys.argv[1]), sys.argv[2])
