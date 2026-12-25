"use strict";
const test = require("node:test"), assert = require("node:assert");
const { Canvas, mix } = require("../src/canvas.js");
const { SONGS, synth, duration, timeline } = require("../src/music.js");
const { AsciiScene } = require("../src/asciiart.js");
const { RealScene } = require("../src/real.js");
const { SCENES, greeting } = require("../src/scenes.js");
const { Renderer, parseKeys, to256 } = require("../src/term.js");
const { parseArgs } = require("../src/app.js");

test("scenes draw at many sizes", () => {
  for (const [c, r] of [[46, 16], [80, 24], [57, 60], [200, 20], [211, 57]])
    for (const s of SCENES) for (const name of ["", "A VERY LONG NAME INDEED"]) {
      const cv = new Canvas(c, r), out = new Renderer();
      const scene = new s.make(c, r, { name, message: "MERRY CHRISTMAS", snow: "blizzard" });
      for (let i = 0; i < 6; i++) { scene.draw(cv, i * 7.3, 0.05); assert.doesNotMatch(out.frame(cv), /NaN|undefined|-/); }
      assert.ok(cv.buf.every((v) => v >= 0 && v <= 0xffffff), s.id);
    }
});
test("realistic and ASCII looks", () => {
  for (const [c, r] of [[46, 16], [80, 24], [57, 60], [200, 20]])
    for (const { id } of SCENES) for (const [Make, sx] of [[RealScene, 2], [AsciiScene, 1]]) {
      const cv = new Canvas(c, r, sx), out = new Renderer();
      const s = new Make(id, c, r, { name: "ASHA", message: "MERRY CHRISTMAS", snow: "blizzard", ink: "green" });
      for (let i = 0; i < 8; i++) {
        cv.clearText();
        s.draw(cv, i * 3.7, 0.09);
        const text = out.frame(cv);
        assert.doesNotMatch(text, /NaN|undefined|;-/);
        if (sx === 1) assert.match(text, /^[\x00-\x7f]*$/);
      }
      assert.ok(cv.buf.every((v) => v >= 0 && v <= 0xffffff), id);
    }
});
test("renderer sends only changes", () => {
  const cv = new Canvas(10, 3), r = new Renderer();
  assert.ok(r.frame(cv));
  assert.equal(r.frame(cv), "");
  cv.set(4, 3, 0xff0000);
  assert.equal(r.frame(cv), "\x1b[2;5H\x1b[48;2;255;0;0m\x1b[38;2;0;0;0m\u2580");
});
test("keys, colours and greeting", () => {
  assert.deepEqual(parseKeys("\x1b[A\x1bOBq\x1b[1;5C\r"), ["up", "down", "q", "right", "enter"]);
  assert.deepEqual(parseKeys("\x1b"), ["esc"]);
  assert.equal(mix(0, 0xffffff, 0.5), 0x7f7f7f);
  assert.deepEqual([to256(0xff0000), to256(0xffffff)], [196, 231]);
  assert.equal(greeting(new Date(2026, 11, 24)), "1 SLEEP TO GO");
  assert.equal(greeting(new Date(2026, 11, 25)), "MERRY CHRISTMAS");
});
test("music", () => {
  assert.ok(Math.abs((synth(SONGS[1]).length - 44) / 2 / 22050 - duration(SONGS[1])) < 0.01);
  for (const s of SONGS) assert.equal(timeline(s).length, s.lines.length);
});
test("arguments", () => {
  assert.equal(parseArgs(["tree", "--name=Asha", "--fps", "99"]).fps, 60);
  assert.throws(() => parseArgs(["--song", "nope"]));
  assert.throws(() => parseArgs(["nope"]));
});
