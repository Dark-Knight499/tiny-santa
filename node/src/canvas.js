"use strict";
// A tiny pixel engine: every character cell holds two pixels, drawn with a half block.
const ASSETS = require("./assets.json");
const PAL = Object.fromEntries(Object.entries(ASSETS.palette).map(([k, v]) => [k, parseInt(v, 16)]));
const SPRITES = {}, SIZE = {};
for (const [name, rows] of Object.entries(ASSETS.sprites)) {
  SIZE[name] = [rows[0].length, rows.length];
  SPRITES[name] = [];
  rows.forEach((row, y) => [...row].forEach((ch, x) => { if (ch !== ".") SPRITES[name].push([x, y, PAL[ch]]); }));
}
const FONT = ASSETS.font;

/** Blend colour a towards b by t (0..1). */
function mix(a, b, t) {
  if (!(t > 0)) return a;
  if (t >= 1) return b;
  const k = (t * 256) | 0, j = 256 - k;
  return ((((a >> 16) * j + (b >> 16) * k) >> 8) << 16)
    | ((((a >> 8 & 255) * j + (b >> 8 & 255) * k) >> 8) << 8)
    | (((a & 255) * j + (b & 255) * k) >> 8);
}

class Canvas {
  /** Two pixels per cell stacked for pixel art, or four (sx = 2) for the realistic look. */
  constructor(cols, rows, sx = 1) {
    this.cols = cols; this.rows = rows; this.sx = sx;
    this.w = cols * sx; this.h = rows * 2;
    this.buf = new Int32Array(this.w * this.h);
    this.text = new Map();
  }
  clearText() { this.text = new Map(); }
  set(x, y, c) {
    x = Math.trunc(x); y = Math.trunc(y);
    if (x >= 0 && x < this.w && y >= 0 && y < this.h) this.buf[y * this.w + x] = c;
  }
  blend(x, y, c, t) {
    x = Math.trunc(x); y = Math.trunc(y);
    if (x >= 0 && x < this.w && y >= 0 && y < this.h) {
      const i = y * this.w + x;
      this.buf[i] = mix(this.buf[i], c, t);
    }
  }
  rect(x, y, w, h, c) {
    const x0 = Math.max(0, Math.trunc(x)), x1 = Math.min(this.w, Math.trunc(x + w));
    if (x1 <= x0) return;
    const y1 = Math.min(this.h, Math.trunc(y + h));
    for (let yy = Math.max(0, Math.trunc(y)); yy < y1; yy++) this.buf.fill(c, yy * this.w + x0, yy * this.w + x1);
  }
  /** Vertical gradient; stops are [position 0..1, colour]. */
  gradient(y0, y1, stops) {
    y0 = Math.trunc(y0); y1 = Math.trunc(y1);
    for (let y = Math.max(0, y0); y < Math.min(this.h, y1); y++) {
      const p = (y - y0) / Math.max(1, y1 - y0 - 1);
      let c = stops[stops.length - 1][1];
      for (let i = 0; i + 1 < stops.length; i++) {
        const [p0, c0] = stops[i], [p1, c1] = stops[i + 1];
        if (p <= p1) { c = mix(c0, c1, (p - p0) / ((p1 - p0) || 1)); break; }
      }
      this.buf.fill(c, y * this.w, (y + 1) * this.w);
    }
  }
  glow(cx, cy, r, c, strength, squash = 1) {
    for (let y = Math.trunc(cy - r * squash); y <= Math.trunc(cy + r * squash); y++)
      for (let x = Math.trunc(cx - r); x <= Math.trunc(cx + r); x++) {
        const d = Math.hypot(x - cx, (y - cy) / squash) / r;
        if (d < 1) this.blend(x, y, c, strength * (1 - d) ** 2);
      }
  }
  disc(cx, cy, r, c) {
    for (let y = Math.trunc(cy - r); y <= Math.trunc(cy + r); y++)
      for (let x = Math.trunc(cx - r); x <= Math.trunc(cx + r); x++)
        if ((x - cx) ** 2 + (y - cy) ** 2 <= r * r) this.set(x, y, c);
  }
  sprite(name, x, y, flip = false) {
    x = Math.trunc(x); y = Math.trunc(y);
    const w = SIZE[name][0];
    for (const [sx, sy, c] of SPRITES[name]) this.set(x + (flip ? w - 1 - sx : sx), y + sy, c);
  }
  /** Draw a string with the pixel font. */
  words(s, x, y, c, scale = 1, shadow = null) {
    x = Math.trunc(x); y = Math.trunc(y);
    if (shadow !== null) this.words(s, x + 1, y + 1, shadow, scale);
    for (const ch of s.toUpperCase()) {
      const glyph = FONT[ch];
      if (!glyph) { x += 3 * scale; continue; }
      glyph.forEach((row, gy) => [...row].forEach((bit, gx) => {
        if (bit === "#") this.rect(x + gx * scale, y + gy * scale, scale, scale, c);
      }));
      x += (glyph[0].length + 1) * scale;
    }
  }
  /** Normal terminal text on top of the picture. bg=null dims the pixels behind it, -1 keeps them. */
  label(col, row, s, fg = 0xf8f9ff, bold = false, bg = null) {
    if (row < 0 || row >= this.rows) return;
    if (!this.text.has(row)) this.text.set(row, new Map());
    const line = this.text.get(row);
    [...s].forEach((ch, i) => { if (col + i >= 0 && col + i < this.cols) line.set(col + i, [ch, fg, bold, bg]); });
  }
}

function wordsWidth(s, scale = 1) {
  let n = 0;
  for (const ch of s.toUpperCase()) n += (FONT[ch] ? FONT[ch][0].length + 1 : 3) * scale;
  return n - scale;
}

module.exports = { ASSETS, FONT, SIZE, Canvas, mix, wordsWidth };
