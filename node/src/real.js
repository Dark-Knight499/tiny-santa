"use strict";
// The realistic look: path-traced light baked at build time, brought to life here.
// Every scene ships two light layers, moon and sky ("base") and lamps, fire or aurora ("light").
// Mixing them at different strengths gives real flicker. Depth lets snow fall behind things.
const fs = require("fs"), path = require("path"), zlib = require("zlib");
const { Canvas, mix } = require("./canvas.js");
const { sin, PI, trunc, abs, min, max, floor, random } = Math;
const SNOW = { light: 0.45, normal: 1, blizzard: 3 };
const BULB = [0xff4a3a, 0xffb93e, 0x46e56c, 0x4a9cff, 0xffa048];
const HORIZON = 0.687, ASPECT = 0.5; // a pixel is half as wide as it is tall
const FLICKER = { village: [0.85, 0.95, 1.05, 1.15], tree: [0.8, 0.93, 1.07, 1.2], fireplace: [0.62, 0.8, 1, 1.2], aurora: [0.7, 0.9, 1.1, 1.3] };
const CHIMNEYS = [[0.22, 0.42], [0.85, 0.43]], STAR_Y = 0.10;
const FIREBOX = [0.39, 0.60, 0.61, 0.81], PANE = [0.07, 0.24, 0.20, 0.55];
const AURORA = [[0.36, 0.055, 0.34, 0x36f09a, 0x20b8a8, 0x5a3cc0], [0.24, 0.05, 0.26, 0x4cf0c0, 0x3a78e0, 0xa040b8]];
const mod1 = (a) => a - floor(a);
const rand = (a, b) => a + random() * (b - a);
const pick = (a) => a[trunc(random() * a.length)];

const files = {};
function load(name) {
  if (files[name]) return files[name];
  const raw = zlib.inflateSync(fs.readFileSync(path.join(__dirname, "real", `${name}.bin`)));
  const n = raw.readUInt32LE(0), head = JSON.parse(raw.toString("utf8", 4, 4 + n)), { w, h } = head, planes = [];
  for (let at = 4 + n; at < raw.length; at += w * h) {
    const p = Uint8Array.from(raw.subarray(at, at + w * h));
    for (let y = 0; y < h; y++) for (let x = 1; x < w; x++) p[y * w + x] += p[y * w + x - 1];
    planes.push(p);
  }
  return (files[name] = [head, planes]);
}
const TONE = Array.from({ length: 2300 }, (_, i) => {
  const v = i / 256 * 1.15;
  return trunc(255 * min(1, max(0, v * (2.51 * v + 0.03) / (v * (2.43 * v + 0.59) + 0.14))) ** (1 / 2.2) + 0.5);
});
const SQ = Array.from({ length: 256 }, (_, i) => 4 * (i / 255) ** 2);

/** Screen blend: light added on top of a colour. */
function add(a, b, t) {
  if (!(t > 0)) return a;
  const k = trunc(min(1, t) * 256), r = a >> 16, g = a >> 8 & 255, l = a & 255;
  return (r + ((b >> 16) * k * (255 - r) >> 16)) << 16 | (g + ((b >> 8 & 255) * k * (255 - g) >> 16)) << 8 | (l + ((b & 255) * k * (255 - l) >> 16));
}
function rng(s) {
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const lattice = Float64Array.from({ length: 4096 }, rng(7));
function noise(x, y) {
  const xi = floor(x), yi = floor(y);
  let fx = x - xi, fy = y - yi;
  fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
  const a = xi & 63, b = (xi + 1) & 63, y0 = (yi & 63) * 64, y1 = ((yi + 1) & 63) * 64;
  const top = lattice[y0 + a] + (lattice[y0 + b] - lattice[y0 + a]) * fx;
  return top + (lattice[y1 + a] + (lattice[y1 + b] - lattice[y1 + a]) * fx - top) * fy;
}
const FIRE = [[0, 0x2a0600], [0.18, 0x8a1c02], [0.36, 0xe0500a], [0.58, 0xff9420], [0.8, 0xffd060], [1.01, 0xfff4c8]];
const FIRE_LUT = Array.from({ length: 64 }, (_, i) => {
  const v = i / 63, j = max(1, FIRE.findIndex(([b]) => v <= b)), [a, ca] = FIRE[j - 1], [b, cb] = FIRE[j];
  return mix(ca, cb, (v - a) / (b - a));
});

class Flakes {
  constructor(scene, amount) { this.s = scene; this.list = []; this.resize(amount); }
  resize(amount) {
    const n = trunc(this.s.bg.cols * this.s.bg.rows / 20 * amount);
    while (this.list.length < n) this.list.push([random(), random(), pick([0.12, 0.2, 0.3, 0.45, 0.7, 1]), rand(0, 6.3)]);
    this.list.length = n;
    this.wind = amount > 2 ? 0.05 : 0.012;
  }
  draw(cv, t, dt) {
    const { w, h, buf } = cv, gust = this.wind * (0.7 + 0.5 * sin(t * 0.35));
    for (const f of this.list) {
      const z = f[2];
      f[1] += dt * (0.035 + 0.13 * z);
      f[0] = mod1(f[0] + dt * z * (gust + 0.02 * sin(t * 1.2 + f[3])) * 1.5);
      if (f[1] >= 1) { f[1] = 0; f[0] = random(); }
      const x = min(w - 1, trunc(f[0] * w)), i = trunc(f[1] * h) * w + x;
      if (this.s.depth[i] < 118 - 100 * z) continue; // something stands between us and this flake
      const a = 0.16 + 0.62 * z;
      buf[i] = mix(buf[i], 0xf4f7ff, a);
      if (z > 0.25 && x + 1 < w) buf[i + 1] = mix(buf[i + 1], 0xf4f7ff, a * (z < 0.6 ? 0.55 : 0.95));
    }
  }
}

/** One class for all four pictures; `kind` picks what moves. */
class RealScene {
  constructor(kind, cols, rows, opts) {
    this.kind = kind; this.opts = opts;
    this.bg = new Canvas(cols, rows, 2);
    const { w, h } = this.bg, [head, planes] = load(kind), { w: iw, h: ih } = head;
    this.w = w; this.h = h;
    // cover the terminal, keep the picture's proportions, crop the rest
    const want = cols / (2 * rows), [cw, ch] = want > iw / ih ? [iw, iw / want] : [ih * want, ih];
    Object.assign(this, { x0: (iw - cw) / 2, y0: (ih - ch) * (kind === "tree" ? 0.5 : 0.55), cw, ch, iw, ih });
    const xs = [0.25, 0.75].map((q) => Array.from({ length: w }, (_, x) => min(iw - 1, trunc(this.x0 + (x + q) * cw / w))));
    const ys = [0.25, 0.75].map((q) => Array.from({ length: h }, (_, y) => min(ih - 1, trunc(this.y0 + (y + q) * ch / h)) * iw));
    const s = planes.map((p) => {
      const out = new Uint8Array(w * h);
      for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++)
        out[i] = (p[ys[0][y] + xs[0][x]] + p[ys[0][y] + xs[1][x]] + p[ys[1][y] + xs[0][x]] + p[ys[1][y] + xs[1][x]]) >> 2;
      return out;
    });
    [this.sky, this.ice, this.depth] = s.slice(6);
    this.levels = FLICKER[kind].map((k) => {
      const c = (n, i) => TONE[trunc((SQ[s[n][i]] + k * SQ[s[n + 3][i]]) * 256)];
      return Int32Array.from({ length: w * h }, (_, i) => c(0, i) << 16 | c(1, i) << 8 | c(2, i));
    });
    this.level = 1; this.clock = 0;
    this.bulbs = head.bulbs.map(([x, y, k]) => [this.px(x), this.py(y), k]);
    this.stars = [];
    const r = rng(25);
    if (kind !== "fireplace") for (let i = 0; i < trunc(cols * rows / 14); i++) {
      const at = trunc(r() * trunc(h * 0.6)) * w + trunc(r() * w);
      if (this.sky[at] > 250) this.stars.push([at, r() * 6.3, 0.5 + r() * 1.7, r() ** 3]);
    }
    this.snow = new Flakes(this, SNOW[opts.snow]);
    this.smoke = [];
    this[`init_${kind}`]();
  }
  px(x) { return (x * this.iw - this.x0) / this.cw * this.w; }
  py(y) { return (y * this.ih - this.y0) / this.ch * this.h; }
  draw(cv, t, dt) {
    this.clock += dt;
    if (this.clock > (this.kind === "fireplace" ? 0.16 : 0.45)) {
      this.clock = 0;
      this.level = max(0, min(3, this.level + pick([-1, 1])));
    }
    cv.buf.set(this.levels[this.level]);
    for (const [i, p, s, m] of this.stars) cv.buf[i] = add(cv.buf[i], 0xfff8e8, (0.25 + 0.75 * m) * (0.65 + 0.35 * sin(t * s + p)));
    this[`draw_${this.kind}`](cv, t, dt);
    if (this.kind !== "fireplace") this.snow.draw(cv, t, dt);
    this.sign(cv);
  }
  /** Soft round light, corrected for the pixel shape. r is in pixel heights. */
  blob(cv, x, y, r, c, a) {
    const rx = r / ASPECT, { w, h } = this;
    for (let yy = max(0, trunc(y - r)); yy < min(h, trunc(y + r) + 2); yy++) {
      const dy = ((yy + 0.5 - y) / r) ** 2;
      if (dy >= 1) continue;
      for (let xx = max(0, trunc(x - rx)); xx < min(w, trunc(x + rx) + 2); xx++) {
        const d = dy + ((xx + 0.5 - x) / rx) ** 2, i = yy * w + xx;
        if (d < 1) cv.buf[i] = add(cv.buf[i], c, a * (1 - d) ** 2);
      }
    }
  }
  twinkle(cv, t) {
    const r = max(1.1, this.h / 62);
    this.bulbs.forEach(([x, y, k], i) =>
      this.blob(cv, x, y, r, BULB[k], 0.12 + 0.75 * (0.5 + 0.5 * sin(t * (1.6 + i % 3 * 0.5) + i * 2.4))));
  }
  sign(cv) {
    const s = this.opts.message.toUpperCase(), tree = this.kind === "tree", mid = tree ? trunc(cv.cols * 0.25) : cv.cols >> 1;
    const lines = [2 * s.length < cv.cols * (tree ? 0.42 : 0.9) ? [...s].join(" ") : s];
    if (this.opts.name) lines.push(this.opts.name);
    lines.forEach((ln, i) => cv.label(mid - (ln.length >> 1), 1 + 2 * i, ln, 0xffe6a6, true, -1));
  }

  // village -----------------------------------------------------------------
  init_village() {
    const [head, p] = load("sleigh"), { w: iw, h: ih } = head;
    const sw = this.sw = max(24, trunc(this.w * 0.44)), sh = this.sh = max(5, trunc(sw * ASPECT * ih / iw));
    this.frames = [0, 4].map((f) => {
      const out = [];
      for (let y = 0; y < sh; y++) for (let x = 0; x < sw; x++) {
        const acc = [0, 0, 0, 0], ya = trunc(y * ih / sh), xa = trunc(x * iw / sw);
        let n = 0;
        for (let sy = ya; sy < max(ya + 1, trunc((y + 1) * ih / sh)); sy++) for (let sx = xa; sx < max(xa + 1, trunc((x + 1) * iw / sw)); sx++) {
          const i = sy * iw + sx, a = p[f + 3][i];
          n++;
          for (let c = 0; c < 3; c++) acc[c] += SQ[p[f + c][i]] * a;
          acc[3] += a;
        }
        if (acc[3] > 12 * n) {
          const [r, g, b] = [0, 1, 2].map((c) => TONE[min(2299, trunc(acc[c] / acc[3] * 256))]);
          out.push([x, y, r << 16 | g << 8 | b, acc[3] / n / 255]);
        }
      }
      return out;
    });
    this.chimneys = CHIMNEYS.map(([x, y]) => [this.px(x), this.py(y)]);
    this.dust = [];
  }
  draw_village(cv, t, dt) {
    const { w, h, sw, sh } = this, buf = cv.buf;
    for (const [x, y] of this.chimneys) if (random() < dt * 4) this.smoke.push([x, y, 0, rand(0, 6)]);
    for (const p of this.smoke) {
      p[2] += dt; p[1] -= dt * h * 0.028; p[0] += dt * w * (0.006 + 0.006 * sin(t * 0.7 + p[3]));
      this.blob(cv, p[0], p[1], h * (0.012 + 0.010 * p[2]), 0x8c98bc, 0.20 * (1 - p[2] / 4.5));
    }
    this.smoke = this.smoke.filter((p) => p[2] < 4.4);
    const q = ((t + 3) % 15) / 11, x = trunc(-sw + q * (w + sw));
    const climb = 0.40 * h / w; // rises this many pixels per column, so the whole team flies on a diagonal
    let y = h * 0.40 - climb * x + 0.010 * h * sin(t * 1.7);
    if (q < 1.05) for (let i = 0; i < 2; i++) this.dust.push([x + rand(0, sw * 0.25), y + sh * rand(0.7, 1), rand(0, 0.3)]);
    for (const d of this.dust) {
      d[2] += dt; d[1] += dt * h * 0.035;
      const i = trunc(d[1]) * w + trunc(d[0]);
      if (d[0] >= 0 && d[0] < w && d[1] >= 0 && d[1] < h) buf[i] = add(buf[i], 0xffdf9a, (1 - d[2] / 1.8) * (0.35 + 0.3 * sin(t * 13 + d[0])));
    }
    this.dust = this.dust.filter((d) => d[2] < 1.7);
    y = trunc(y);
    for (const [sx, sy, c, a] of this.frames[trunc(t * 5) % 2]) {
      const xx = x + sx, yy = y + sy - trunc(climb * sx);
      if (xx >= 0 && xx < w && yy >= 0 && yy < h) buf[yy * w + xx] = mix(buf[yy * w + xx], c, a);
    }
    this.blob(cv, x + sw * 0.985, y + sh * 0.41 - climb * sw * 0.985, max(1.5, h * 0.035), 0xff3420, 0.6 + 0.2 * sin(t * 5));
  }

  // tree ----------------------------------------------------------------------
  init_tree() { this.star = [this.px(0.5), this.py(STAR_Y)]; }
  draw_tree(cv, t) {
    this.twinkle(cv, t);
    this.blob(cv, ...this.star, this.h * 0.16, 0xffc45a, 0.42 + 0.10 * sin(t * 2.2));
  }

  // fireplace -------------------------------------------------------------------
  init_fireplace() {
    const at = ([x0, y0, x1, y1]) => [this.px(x0), this.py(y0), this.px(x1), this.py(y1)];
    this.box = at(FIREBOX).map(trunc);
    this.pane = at(PANE);
    this.paneSnow = Array.from({ length: 26 }, () => [random(), random(), rand(0.08, 0.2)]);
    this.sparks = [];
    const [x0, y0, x1, y1] = this.box;
    for (const lv of this.levels) // the flames are the bright part, so let the firebox itself sit darker
      for (let y = max(0, y0); y < min(this.h, y1); y++) for (let x = max(0, x0); x < min(this.w, x1); x++) {
        const i = y * this.w + x;
        lv[i] = mix(lv[i], 0x1a0703, 0.80 - 0.45 * (y - y0) / (y1 - y0));
      }
  }
  draw_fireplace(cv, t, dt) {
    const { w, h } = this, buf = cv.buf;
    {
      const [x0, y0, x1, y1] = this.pane;
      for (const f of this.paneSnow) {
        f[1] = (f[1] + dt * f[2]) % 1;
        const x = trunc(x0 + mod1(f[0] + 0.03 * sin(t + f[2] * 40)) * (x1 - x0)), y = trunc(y0 + f[1] * (y1 - y0));
        if (x >= 0 && x < w && y >= 0 && y < h) buf[y * w + x] = add(buf[y * w + x], 0xdce6ff, 0.55);
      }
    }
    this.twinkle(cv, t);
    const [x0, y0, x1, y1] = this.box, bw = max(1, x1 - x0), bh = max(1, y1 - y0);
    for (let y = max(0, y0); y < min(h, y1); y++) {
      const v = (y1 - y) / bh, sway = (noise(v * 1.6 - t * 1.1, 9) - 0.5) * 0.5 * v;
      for (let x = max(0, x0); x < min(w, x1); x++) {
        const u = (x + 0.5 - x0) / bw * 2 - 1, body = 1.12 - abs(u + sway) ** 1.7 * 1.25;
        const n = noise(u * 2.6 + sway * 2, v * 1.9 - t * 1.9) * 0.62 + noise(u * 6.1 + 7, v * 3.8 - t * 3.3) * 0.38;
        const f = body * (1.66 - v * 0.9) - (1 - n) * (0.95 + 0.9 * v), i = y * w + x;
        if (f > 0.02) buf[i] = mix(buf[i], FIRE_LUT[min(63, trunc(f * 62))], min(1, f * 3.2) * min(1, v * 9 + 0.25));
      }
    }
    if (random() < dt * 5) this.sparks.push([x0 + bw * rand(0.3, 0.7), y1 - bh * 0.4, 0]);
    for (const s of this.sparks) {
      s[2] += dt; s[1] -= dt * bh * 0.5; s[0] += sin(t * 5 + s[1]) * 0.4;
      if (s[1] > y0) cv.blend(s[0], s[1], 0xffc45a, 1 - s[2] / 1.4);
    }
    this.sparks = this.sparks.filter((s) => s[2] < 1.3);
  }

  // aurora ------------------------------------------------------------------------
  init_aurora() { this.hz = this.py(HORIZON); this.acc = 1; this.glowing = []; }
  draw_aurora(cv, t, dt) {
    this.acc += dt;
    if (this.acc > 0.12) { this.acc = 0; this.glowing = this.curtains(t); } // the slow sky repaints a few times a second
    for (const [i, c, a] of this.glowing) cv.buf[i] = add(cv.buf[i], c, a);
  }
  curtains(t) {
    const { w, h, hz, sky, ice } = this, out = [];
    AURORA.forEach(([y0, amp, tall, low, high, far], n) => {
      for (let x = 0; x < w; x += 2) {
        const f = x / w * 1.5;
        const foot = h * (y0 + amp * sin(f * 3.4 + t * 0.16 + n * 2.1) + amp * 0.45 * sin(f * 8.3 - t * 0.21 + n));
        const ray = (0.35 + 0.65 * noise(f * 26 + 2 * sin(f * 4 + t * 0.1), t * 0.45 + n * 9)) * (0.55 + 0.45 * noise(f * 7 - t * 0.12, 30 + n * 5));
        const power = ray * max(0, 0.5 + 0.5 * sin(f * 2.3 + t * 0.23 + n * 2.6)) ** 0.7 * 1.5, height = h * tall * (0.55 + 0.6 * ray);
        for (let y = max(0, trunc(foot - height)); y < trunc(foot + h * 0.03); y++) {
          const q = min(1, (foot - y) / height);
          const a = q >= 0 ? power * (1 - q) ** 1.6 : power * max(0, 1 + q * height / (h * 0.03)) ** 2;
          if (a < 0.02) continue;
          const c = q < 0.6 ? mix(low, high, q * 1.7) : mix(high, far, (q - 0.6) * 2.5);
          const m = trunc(2 * hz - y + sin(y * 0.9 + t) * 0.6);
          for (let xx = x; xx < min(w, x + 2); xx++) {
            const i = y * w + xx, j = m * w + xx;
            if (y < h && sky[i] > 20) out.push([i, c, a * sky[i] / 255]);
            if (m > hz && m < h && ice[j] > 20) out.push([j, c, a * 0.6 * ice[j] / 255]);
          }
        }
      }
    });
    return out;
  }
}
module.exports = { RealScene };
