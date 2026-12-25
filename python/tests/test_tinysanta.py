import datetime
import unittest

from tinysanta.asciiart import AsciiScene
from tinysanta.canvas import Canvas, mix
from tinysanta.music import SONGS, duration, synth, timeline
from tinysanta.real import RealScene
from tinysanta.scenes import SCENES, SNOW, greeting
from tinysanta.term import Renderer, parse_keys, to256


class Tests(unittest.TestCase):
    def test_scenes_at_many_sizes(self):
        for cols, rows in ((46, 16), (80, 24), (57, 60), (200, 20), (211, 57)):
            for scene in SCENES:
                for name in ("", "A VERY LONG NAME INDEED"):
                    with self.subTest(scene=scene.id, size=(cols, rows)):
                        cv, r = Canvas(cols, rows), Renderer()
                        s = scene(cols, rows, {"name": name, "message": "MERRY CHRISTMAS", "snow": "blizzard"})
                        for i in range(6):
                            s.draw(cv, i * 7.3, 0.05)
                            r.frame(cv)
                        self.assertEqual(len(cv.buf), cols * rows * 2)
                        self.assertTrue(all(0 <= c <= 0xFFFFFF for c in cv.buf))

    def test_other_looks(self):
        for cols, rows in ((46, 16), (80, 24), (57, 60), (200, 20)):
            for scene in SCENES:
                for make, sx in ((RealScene, 2), (AsciiScene, 1)):
                    with self.subTest(scene=scene.id, size=(cols, rows), look=make.__name__):
                        opts = {"name": "ASHA", "message": "MERRY CHRISTMAS", "snow": "blizzard", "ink": "green"}
                        cv, r, s = Canvas(cols, rows, sx), Renderer(), make(scene.id, cols, rows, opts)
                        for i in range(8):
                            cv.clear_text()
                            s.draw(cv, i * 3.7, 0.09)
                            out = r.frame(cv)
                            if sx == 1:
                                self.assertTrue(out.isascii())
                        self.assertTrue(all(0 <= c <= 0xFFFFFF for c in cv.buf))

    def test_renderer_sends_only_changes(self):
        cv, r = Canvas(10, 3), Renderer()
        self.assertTrue(r.frame(cv))
        self.assertEqual(r.frame(cv), "")
        cv.set(4, 3, 0xFF0000)
        self.assertEqual(r.frame(cv), "\x1b[2;5H\x1b[48;2;255;0;0m\x1b[38;2;0;0;0m\u2580")

    def test_keys(self):
        self.assertEqual(parse_keys("\x1b[A\x1bOBq\x1b[1;5C\r"), ["up", "down", "q", "right", "enter"])
        self.assertEqual(parse_keys("\x1b"), ["esc"])

    def test_colours(self):
        self.assertEqual(mix(0, 0xFFFFFF, 0.5), 0x7F7F7F)
        self.assertEqual((to256(0xFF0000), to256(0xFFFFFF)), (196, 231))

    def test_greeting(self):
        d = datetime.date
        self.assertEqual(greeting(d(2026, 12, 24)), "1 SLEEP TO GO")
        self.assertEqual(greeting(d(2026, 12, 25)), "MERRY CHRISTMAS")
        self.assertEqual(greeting(d(2027, 1, 1)), "HAPPY NEW YEAR")

    def test_music(self):
        song = SONGS[1]
        self.assertAlmostEqual(len(synth(song)) / 2 / 22050, duration(song), places=2)
        for s in SONGS:
            self.assertEqual(len(timeline(s)), len(s["lines"]))
        self.assertEqual(set(SNOW), {"light", "normal", "blizzard"})


if __name__ == "__main__":
    unittest.main()
