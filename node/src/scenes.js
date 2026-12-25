"use strict";
// The four scenes. Each paints a static background once, then animates on top of it.
const { SIZE, Canvas, mix, wordsWidth } = require("./canvas.js");
const { sin, PI, trunc, abs, min, max } = Math;
const WHITE = 0xf8f9ff;
const LIGHTS = [0xff4b4b, 0xffd257, 0x4be07a, 0x55b8ff, 0xe07bff];
const SNOW = { light: 0.45, normal: 1, blizzard: 3.2 };
const mod = (a, n) => ((a % n) + n) % n;
const rand = (a, b) => a + Math.random() * (b - a);
const pick = (a) => a[trunc(Math.random() * a.length)];

function greeting(d = new Date()) {
  const m = d.getMonth() + 1, day = d.getDate();
  if (m === 12 && day < 25) return `${25 - day} SLEEP${day === 24 ? "" : "S"} TO GO`;
  if (m === 1 && day <= 7) return "HAPPY NEW YEAR";
  return "MERRY CHRISTMAS";
}

class Rng { // seeded, so a scene looks the same each time
  constructor(s) { this.s = s; }
  next() {
    this.s = (this.s + 0x6d2b79f5) | 0;
    let t = Math.imul(this.s ^ (this.s >>> 15), 1 | this.s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  uniform(a, b) { return a + this.next() * (b - a); }
  range(a, b) { return a + trunc(this.next() * (b - a)); }
  choice(a) { return a[this.range(0, a.length)]; }
}

class Snow {
  constructor(w, h, amount) { this.w = w; this.h = h; this.flakes = []; this.resize(amount); }
  resize(amount) {
    const n = trunc(this.w * this.h / 75 * amount);
    while (this.flakes.length < n)
      this.flakes.push([rand(0, this.w), rand(0, this.h), pick([0.35, 0.35, 0.6, 0.6, 1]), rand(0, 6.3)]);
    this.flakes.length = n;
    this.wind = amount > 2 ? 7 : 1.5;
  }
  draw(cv, t, dt) {
    const { w, h } = this, gust = this.wind * (0.7 + 0.5 * sin(t * 0.35));
    for (const f of this.flakes) {
      const z = f[2];
      f[1] += dt * (4 + 11 * z);
      f[0] = mod(f[0] + dt * z * (gust + 2.2 * sin(t * 1.3 + f[3])), w);
      if (f[1] >= h) { f[1] = 0; f[0] = rand(0, w); }
      cv.blend(f[0], f[1], WHITE, 0.25 + 0.7 * z);
    }
  }
}

class Scene {
  constructor(cols, rows, opts) {
    this.opts = opts;
    this.bg = new Canvas(cols, rows);
    this.w = this.bg.w; this.h = this.bg.h;
    this.rng = new Rng(25);
    this.stars = [];
    this.snowy = true;
    this.build(this.bg);
    this.snow = new Snow(this.w, this.h, SNOW[opts.snow]);
  }
  draw(cv, t, dt) {
    cv.buf.set(this.bg.buf);
    this.animate(cv, t, dt);
    if (this.snowy) this.snow.draw(cv, t, dt);
  }

  // shared pieces -----------------------------------------------------------
  addStars(n, y1) {
    const r = this.rng;
    for (let i = 0; i < trunc(n); i++)
      this.stars.push([r.range(0, this.w), r.range(0, max(1, trunc(y1))), r.uniform(0, 6.3), r.uniform(0.6, 2.4)]);
  }
  twinkle(cv, t) {
    for (const [x, y, p, s] of this.stars) cv.blend(x, y, 0xfff6dc, 0.45 + 0.45 * sin(t * s + p));
  }
  /** Rolling silhouette; returns the surface height for every column. */
  hills(cv, base, amp, freq, phase, top, bottom, cap = null) {
    const ys = [];
    for (let x = 0; x < this.w; x++) {
      const y = base + amp * (sin(x * freq + phase) + 0.5 * sin(x * freq * 2.3 + phase * 2) + 0.25 * sin(x * freq * 5.1));
      ys.push(trunc(y));
      for (let yy = max(0, trunc(y)); yy < this.h; yy++) cv.set(x, yy, mix(top, bottom, min(1, (yy - y) / max(1, this.h - base))));
      if (cap !== null) cv.set(x, y, cap);
    }
    return ys;
  }
  /** A layered pine tree, lit from the left, with snow on the boughs. */
  pine(cv, cx, base, height, dark, light, snow) {
    const trunk = trunc(height / 9);
    cv.rect(cx - max(1, trunc(height / 14)), base - trunk, max(2, trunc(height / 7)), trunk + 1, 0x3c2618);
    const body = height - trunk, tiers = max(2, min(5, trunc(height / 8) + 1));
    for (let i = 0; i < body; i++) {
      const tier = i / body * tiers, frac = tier - trunc(tier);
      const half = max(0.4, i ? height * 0.36 * ((trunc(tier) + 1) / tiers) * (0.42 + 0.58 * frac) : 0);
      const y = base - height + i;
      for (let x = trunc(cx - half); x <= trunc(cx + half); x++) {
        const side = (x - cx + half) / (2 * half + 0.01);
        let c = mix(light, dark, side * 0.8 + (frac < 0.2 && i > 2 ? 0.35 : 0));
        if (frac > 0.8 && mod(x * 7 + i * 3, 5) < 2) c = mix(c, light, 0.5);
        cv.set(x, y, c);
      }
      if (snow !== null && frac > 0.72) {
        const n = max(1, trunc(half * 0.45));
        for (let k = 0; k < n; k++) {
          cv.blend(cx - half + k, y, snow, 0.85 - 0.5 * k / n);
          if (k < n * 0.6) cv.blend(cx + half - k, y, snow, 0.45 - 0.3 * k / n);
        }
      }
    }
  }
  bulbs(cv, pts, t, speed = 2.2) {
    pts.forEach(([x, y], i) => {
      const on = 0.5 + 0.5 * sin(t * speed + i * 2.1), c = LIGHTS[i % 5];
      cv.set(x, y, mix(mix(c, 0x101018, 0.6), mix(c, WHITE, 0.35), on));
      if (on > 0.6) for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) cv.blend(x + dx, y + dy, c, 0.3 * on);
    });
  }
  sign(cv, y, color, shadow) {
    const s = this.opts.message, name = this.opts.name;
    const scale = wordsWidth(s, 2) < this.w * 0.62 && this.h > 70 ? 2 : 1;
    let lines = [s];
    if (wordsWidth(s) > this.w - 6) {
      const cut = s.lastIndexOf(" ", trunc(s.length / 2) + 2);
      lines = cut > 0 ? [s.slice(0, cut), s.slice(cut + 1)] : [];
    }
    if (name && wordsWidth(name, scale) < this.w - 6) lines.push(name);
    for (const ln of lines) {
      if (wordsWidth(ln, scale) > this.w - 4) continue;
      cv.words(ln, (this.w - wordsWidth(ln, scale)) / 2, y, color, scale, shadow);
      y += 7 * scale;
    }
  }
}

class Village extends Scene {
  build(cv) {
    const { w, h, rng } = this;
    cv.gradient(0, h, [[0, 0x070b22], [0.35, 0x14204f], [0.6, 0x3a3d7c], [0.75, 0x8a6a9c], [1, 0x8a6a9c]]);
    this.addStars(w * h / 130, h * 0.5);
    const r = max(4, trunc(h / 11)), mx = w >= 110 ? trunc(w * 0.84) : w - r - 2, my = trunc(h * 0.19);
    cv.glow(mx, my, r * 4, 0xbfd0ff, 0.55);
    cv.disc(mx, my, r, 0xf6f0d8);
    for (const [dx, dy, q] of [[-0.35, -0.2, 0.25], [0.3, 0.3, 0.2], [0.1, -0.5, 0.15], [-0.2, 0.5, 0.14]])
      cv.disc(mx + dx * r, my + dy * r, max(0.6, q * r), 0xdcd3b4);
    for (let x = 0; x < w; x++) { // mountains with snowy tops
      const a = abs((x * 0.021 + 0.3) % 1 - 0.5) * 2, b = abs((x * 0.047 + 0.8) % 1 - 0.5) * 2;
      const top = h * (0.62 - 0.17 * a - 0.07 * b);
      for (let y = trunc(top); y < h; y++) {
        const d = y - top, snow = d < h * 0.05 * (0.5 + a) + 1.5 * sin(x * 1.7);
        cv.set(x, y, mix(snow ? 0xaeb9e2 : 0x3a4377, 0x6d6aa0, min(1, d / (h * 0.3))));
      }
    }
    this.hills(cv, h * 0.66, h * 0.025, 0.05, 1, 0x7f8cc4, 0x5a68a6);
    for (let i = 0; i < trunc(w / 5) + 2; i++)
      this.pine(cv, i * 5 + rng.range(-1, 3), trunc(h * 0.7 + sin(i) * 2), trunc(h * rng.uniform(0.09, 0.17)), 0x14294a, 0x25466b, 0x9fb4e0);
    const ground = this.hills(cv, h * 0.75, h * 0.018, 0.035, 2.4, 0xd9e4ff, 0x7c90cc, 0xf4f8ff);
    this.windows = []; this.chimneys = []; this.bulbPts = []; this.smoke = []; this.trail = [];
    const u = max(8, trunc(h * 0.17)), n = max(2, min(6, trunc(w / (u * 3)))), eaves = [];
    for (let i = 0; i < n; i++) {
      const cx = trunc(w * (i + 0.5) / n + rng.uniform(-0.12, 0.12) * u);
      const hw = trunc(u * rng.uniform(0.95, 1.2)), hh = trunc(u * rng.uniform(0.8, 1));
      const base = ground[min(w - 1, max(0, cx))] + trunc(h * (i % 2 ? 0.06 : 0.12));
      eaves.push(this.house(cv, cx, base, hw, hh, [0x8c4a3a, 0x6e4b6b, 0x4f6078, 0x94663a][i % 4]));
    }
    for (let i = 0; i + 1 < eaves.length; i++) {
      const [, , x0, y0] = eaves[i], [x1, y1] = eaves[i + 1];
      const wire = (q) => y0 + (y1 - y0) * q + 16 * q * (1 - q);
      for (let x = x0; x < x1; x++) cv.blend(x, wire((x - x0) / max(1, x1 - x0)), 0x10142c, 0.6);
      const m = max(2, trunc((x1 - x0) / 4));
      for (let k = 1; k < m; k++) this.bulbPts.push([x0 + (x1 - x0) * k / m, wire(k / m) + 1]);
    }
    for (let i = 0; i <= n; i++) // foreground trees stand between the houses
      this.pine(cv, trunc(w * i / n) + rng.range(-3, 4), h - 1 + rng.range(0, 3), trunc(h * rng.uniform(0.15, 0.22)), 0x0e2a2b, 0x24574c, WHITE);
  }
  house(cv, cx, base, w, h, wall) {
    const x0 = cx - trunc(w / 2), top = base - h, roof = trunc(h * 0.72), cw = max(2, trunc(w / 7)), chx = cx + trunc(w / 4);
    cv.rect(chx, top - roof, cw, roof, 0x7a3f45);
    cv.rect(chx - 1, top - roof - 1, cw + 2, 1, WHITE);
    this.chimneys.push([chx + cw / 2, top - roof - 2]);
    for (let y = top; y < base; y++) cv.rect(x0, y, w, 1, mix(wall, 0x141028, 0.18 + 0.16 * abs(y % 2) + 0.2 * (y - top) / h));
    for (let i = 0; i < roof; i++) {
      const half = (w / 2 + 2) * (i + 1) / roof, y = top - roof + i;
      cv.rect(cx - half, y, half * 2, 1, mix(WHITE, 0xa9b9e6, i / roof));
      cv.rect(cx, y, half, 1, mix(0xd5e0ff, 0x8396cf, i / roof));
    }
    for (let x = trunc(cx - w / 2 - 2); x < trunc(cx + w / 2 + 2); x++) cv.rect(x, top, 1, mod(x * 5, 3) === 0 ? 2 : 1, WHITE);
    const dw = max(2, trunc(w / 6)), dh = max(3, trunc(h * 0.5));
    cv.rect(cx - trunc(dw / 2), base - dh, dw, dh, 0x3a1f1c);
    cv.set(cx - trunc(dw / 2) + dw - 1, base - trunc(dh / 2), 0xffd257);
    const s = max(2, trunc(w / 6)), side = max(1, trunc(w / 9)), wy = top + max(2, trunc(h / 4));
    for (const wx of [x0 + side, x0 + w - side - s]) {
      this.windows.push([wx, wy, s, s]);
      cv.glow(wx + s / 2, wy + s / 2, s * 2.6, 0xffb347, 0.6);
      cv.glow(wx + s / 2, base + 1, s * 2.4, 0xffc061, 0.5, 0.45);
    }
    return [x0 - 1, top, x0 + w, top];
  }
  animate(cv, t, dt) {
    this.twinkle(cv, t);
    this.sign(cv, trunc(this.h * 0.08) + 1, 0xfff1c9, 0x7a2540);
    this.windows.forEach(([x, y, a, b], i) => {
      const k = 0.5 + 0.5 * sin(t * (1.7 + i % 3) + i * 1.9) * sin(t * 0.9 + i);
      cv.rect(x, y, a, b, mix(0xffb03a, 0xffe08a, k));
      if (a > 2) cv.rect(x + trunc(a / 2), y, 1, b, 0x7a4a22);
    });
    for (const [x, y] of this.chimneys) if (Math.random() < dt * 5) this.smoke.push([x, y, 0]);
    for (const p of this.smoke) {
      p[2] += dt; p[1] -= dt * 4; p[0] += dt * (1 + 1.6 * sin(t + p[1] * 0.3));
      const a = 0.5 * (1 - p[2] / 3.5);
      cv.blend(p[0], p[1], 0xd8dcf2, a);
      cv.blend(p[0] + 1, p[1], 0xd8dcf2, a * 0.6);
      cv.blend(p[0], p[1] - 1, 0xd8dcf2, a * 0.5 * p[2] / 2);
    }
    this.smoke = this.smoke.filter((p) => p[2] < 3.4);
    this.bulbs(cv, this.bulbPts, t);
    this.sleigh(cv, t, dt);
  }
  sleigh(cv, t, dt) {
    const deer = this.w < 110 ? 2 : 3, length = SIZE.sleigh[0] + deer * 20;
    const lap = (this.w + length + 50) / 24, x = (t % lap) * 24 - length + 8, p = (x + length / 2) / this.w;
    const height = (px) => this.h * (0.46 - 0.44 * px / this.w) + 1.2 * sin(px * 0.09 + t);
    if (p > -0.6 && p < 1.6) for (let i = 0; i < 2; i++)
      this.trail.push([x + rand(0, 6), height(x) + 14 + rand(0, 2), rand(0, 0.4), pick([0xffe9a8, 0xffd257, WHITE])]);
    for (const s of this.trail) {
      s[2] += dt; s[1] += dt * 5;
      cv.blend(s[0], s[1], s[3], (1 - s[2] / 1.8) * (0.6 + 0.4 * sin(t * 14 + s[0])));
    }
    this.trail = this.trail.filter((s) => s[2] < 1.7);
    const sy = height(x);
    let hx = x + 21, hy = sy + 9;
    for (let i = 0; i < deer; i++) {
      const dx = x + 27 + i * 20, dy = height(dx) + 1;
      for (let k = 0; k <= 40; k++) cv.blend(hx + (dx + 10 - hx) * k / 40, hy + (dy + 7 - hy) * k / 40, 0xe0a63c, 0.9);
      hx = dx + 10; hy = dy + 7;
    }
    for (let i = 0; i < deer; i++) {
      const dx = x + 27 + i * 20;
      cv.sprite(trunc(t * 6 + i) % 2 ? "deer_a" : "deer_b", dx, height(dx) + 1);
      if (i === deer - 1) {
        cv.glow(dx + 15, height(dx) + 5, 5, 0xff3427, 0.5 + 0.2 * sin(t * 5));
        cv.set(dx + 15, height(dx) + 5, 0xff5a48);
      }
    }
    cv.sprite("sleigh", x, sy);
  }
}

class Tree extends Scene {
  build(cv) {
    const { w, h, rng } = this;
    cv.gradient(0, h, [[0, 0x06121f], [0.45, 0x0d3045], [0.78, 0x2c6472], [1, 0x2c6472]]);
    this.addStars(w * h / 160, h * 0.6);
    this.hills(cv, h * 0.7, h * 0.03, 0.045, 0.4, 0x39727f, 0x2b5c6d);
    for (let i = 0; i < trunc(w / 6) + 2; i++)
      this.pine(cv, i * 6 + rng.range(-2, 3), trunc(h * 0.76 + 2 * sin(i * 2)), trunc(h * rng.uniform(0.12, 0.26)), 0x0b2a33, 0x1b4a50, 0x7fb0b8);
    const cx = trunc(w / 2), th = trunc(h * 0.8), base = trunc(h * 0.92);
    cv.glow(cx, h * 0.5, h * 0.62, 0xffc766, 0.38);
    this.hills(cv, h * 0.81, h * 0.012, 0.04, 1.3, 0xeaf3ff, 0x87a6cc, WHITE);
    cv.glow(cx, base, h * 0.62, 0xffd48a, 0.55, 0.25);
    this.pine(cv, cx, base, th, 0x0c3d25, 0x2f8f4c, WHITE);
    this.cx = cx; this.top = base - th; this.base = base;
    this.lights = []; this.baubles = [];
    const body = th - trunc(th / 9), tiers = max(2, min(5, trunc(th / 8) + 1));
    const halfAt = (p) => { const s = p * tiers; return th * 0.36 * ((trunc(s) + 1) / tiers) * (0.42 + 0.58 * (s - trunc(s))); };
    for (let g = 0; g < tiers * 2 - 1; g++) {
      const p0 = (g + 1) / (tiers * 2) + 0.06;
      for (let k = -20; k <= 20; k++) {
        const q = k / 20, p = p0 + 0.05 * q + 0.02 * (1 - q * q);
        if (p > 0.97) continue;
        const x = trunc(cx + q * halfAt(p) * 0.93), y = trunc(this.top + p * body);
        if (this.lights.every(([a, b]) => abs(x - a) + abs(y - b) > 3)) this.lights.push([x, y]);
      }
    }
    for (let i = 0; i < trunc(th / 3); i++) {
      const p = rng.uniform(0.18, 0.95), half = halfAt(p) * 0.8, x = cx + rng.uniform(-half, half), y = this.top + p * body;
      const c = rng.choice([0xe23b44, 0xffc93c, 0x4c9be8, 0xe9ecf7, 0xc46bea]);
      if (this.baubles.every(([a, b]) => abs(x - a) + abs(y - b) > 5)) {
        this.baubles.push([x, y]);
        const big = h > 56 ? 1 : 0;
        cv.rect(x, y, 2 + big, 2 + big, c);
        cv.set(x, y, mix(c, WHITE, 0.75));
        cv.set(x + 1 + big, y + 1 + big, mix(c, 0, 0.35));
      }
    }
    let gx = cx - trunc(th * 0.3);
    ["gift_blue", "gift_red", "gift_green", "gift_blue", "gift_red", "gift_green"].forEach((name, i) => {
      const [sw, sh] = SIZE[name];
      if (gx + sw < cx + th * 0.42) {
        if (abs(gx + sw / 2 - cx) >= 4) cv.rect(gx, base + 3 + i % 2, sw, 1, 0x7f98c0);
        cv.sprite(name, gx, base + 3 - sh + i % 2);
      }
      gx += sw + 1;
    });
  }
  animate(cv, t) {
    const { cx, top, base, w, h } = this;
    this.twinkle(cv, t);
    this.lights.forEach(([x, y], i) => {
      const c = LIGHTS[(i + trunc(t * 1.2)) % 5], on = 0.5 + 0.5 * sin(t * 3 + i * 1.7);
      cv.set(x, y, mix(mix(c, 0x0c3d25, 0.45), mix(c, WHITE, 0.45), on));
      if (on > 0.55) for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) cv.blend(x + dx, y + dy, c, 0.4 * on);
    });
    cv.glow(cx, top - 1, h * 0.2, 0xffe28a, 0.6 + 0.18 * sin(t * 2.4));
    cv.sprite("star", cx - 5, top - 6);
    const reach = trunc(h * 0.29), [sw, sh] = SIZE.santa;
    const x = max(1, cx - reach - sw - 8), y = base + 2 - sh;
    if (cx - reach - 2 - x >= sw) {
      cv.glow(x + 9, y + sh, 11, 0x5b77a8, 0.8, 0.2);
      const bob = sin(t * 2.6) > 0.6 ? 1 : 0;
      cv.sprite("santa", x, y - bob);
      cv.sprite(sin(t * 7) > 0 ? "arm_up" : "arm_side", x + 14, y + 6 - bob);
    }
    const [mw, mh] = SIZE.snowman, mx = min(w - mw - 1, cx + reach + 9);
    if (mx > cx + reach) {
      cv.glow(mx + 7, base + 2, 10, 0x5b77a8, 0.8, 0.2);
      cv.sprite("snowman", mx, base + 2 - mh);
    }
    const side = (w - h * 0.6) / 2;
    if (side > 66) {
      this.opts.message.split(" ").forEach((word, k) =>
        cv.words(word, side / 2 - wordsWidth(word) / 2, h * 0.14 + k * 8, 0xfff1c9, 1, 0x7a2540));
      const n = this.opts.name;
      if (n && wordsWidth(n) < side - 6) cv.words(n, w - side / 2 - wordsWidth(n) / 2, h * 0.14, 0xfff1c9, 1, 0x7a2540);
    }
  }
}

class Fireplace extends Scene {
  build(cv) {
    const { w, h } = this, floor = trunc(h * 0.86);
    this.snowy = false;
    this.floor = floor;
    for (let y = 0; y < floor; y++) for (let x = 0; x < w; x++) {
      cv.set(x, y, mix(trunc(x / 6) % 2 ? 0x5b2230 : 0x521d2b, 0x1c0a14, 0.25 + 0.7 * abs(x / w - 0.5) + 0.15 * (1 - y / h)));
      if (x % 12 === 3 && y % 10 === (trunc(x / 12) % 2 ? 4 : 9)) cv.set(x, y, 0x8a4038);
    }
    for (let y = floor; y < h; y++) for (let x = 0; x < w; x++) {
      const seam = (x + trunc((y - floor) / 3) * 17) % 34 === 0 || (y - floor) % 3 === 2;
      cv.set(x, y, mix(seam ? 0x3b2013 : 0x5a3520, 0x20100c, abs(x / w - 0.5) * 1.3));
    }
    const bw = trunc(min(w * 0.66, h * 1.35)), bh = trunc(h * (h > 60 && !this.opts.name ? 0.62 : 0.56));
    const bx = trunc((w - bw) / 2), by = floor - bh;
    for (let y = by; y <= floor; y++) for (let x = bx; x < bx + bw; x++) {
      const ry = trunc((y - by) / 3), sx = x + (ry % 2) * 4;
      const shade = (trunc(sx / 8) * 37 + ry * 53) % 7 / 7;
      cv.set(x, y, (y - by) % 3 === 2 || sx % 8 === 0 ? 0x6e5a55 : mix(0xa5483a, 0x7c2f2b, shade));
    }
    this.fw = trunc(bw * 0.58); this.fh = trunc(bh * 0.66);
    this.fx = trunc((w - this.fw) / 2); this.fy = floor - this.fh;
    const { fw, fh, fx, fy } = this;
    for (let y = fy - 2; y < floor; y++) for (let x = fx - 2; x < fx + fw + 2; x++)
      cv.set(x, y, x >= fx && x < fx + fw && y >= fy ? mix(0x160a0a, 0x2a1210, (y - fy) / fh) : 0x4a2a26);
    cv.rect(bx - 5, by - 4, bw + 10, 4, 0x7b4a2a);
    cv.rect(bx - 5, by - 4, bw + 10, 1, 0xb4773f);
    cv.rect(bx - 5, by, bw + 10, 1, 0x3a2014);
    cv.rect(fx - 6, floor, fw + 12, 2, 0x77706e);
    this.bulbPts = [];
    for (let x = bx - 5; x < bx + bw + 5; x++) {
      const y = by + 1 + 1.6 * abs(sin((x - bx) * PI / 18));
      for (let k = 0; k < 3; k++) cv.set(x, y + k, [0x2f8f4c, 0x1d6e3d, 0x14502c][mod(x * 3 + k * 5, 3)]);
      if (x % 5 === 0) this.bulbPts.push([x, trunc(y) + 1]);
    }
    const gap = bx + bw - 4 - (fx + fw), sock = SIZE.stocking[0];
    if (gap > 8) for (const x of [fx - 2 - (gap + sock) / 2, fx + fw + 2 + (gap - sock) / 2]) cv.sprite("stocking", x, by + 5);
    this.candles = [];
    if (by >= 13 && bw >= 78) for (const q of [0.06, 0.94]) {
      const x = trunc(bx + bw * q) - 2;
      cv.sprite("candle", x, by - 11);
      this.candles.push([x + 2, by - 11]);
    }
    this.signY = max(2, trunc((by - 14) * 0.45) - 2);
    this.window(cv, bx);
    const room = w - (bx + bw + 5);
    if (room > 18) {
      const tx = bx + bw + 5 + trunc(room / 2), th = trunc(min(h * 0.66, room * 1.25));
      cv.glow(tx, floor - th / 2, th * 0.6, 0xffb85c, 0.35);
      this.pine(cv, tx, floor + 3, th, 0x0c3d25, 0x2f8f4c, null);
      const n = trunc(th / 2);
      for (let i = 0; i < n; i++) {
        const p = 0.15 + 0.78 * i / n;
        this.bulbPts.push([tx + th * 0.24 * p * sin(i * 2.4), floor + 3 - th + p * th * 0.88]);
      }
      cv.sprite("star", tx - 5, floor - th - 2);
      cv.sprite("gift_red", tx - 11, floor - 4);
      cv.sprite("gift_blue", tx + 2, floor - 2);
    }
    this.heat = new Uint8Array(fw * fh);
    this.acc = 0; this.sparks = []; this.level = 1;
    const stops = [[0, 0x2a1010], [6, 0x5a1408], [12, 0xa82a0a], [19, 0xe8590c], [26, 0xffa024], [32, 0xffdc6a], [36, 0xfff9d8]];
    this.fire = Array.from({ length: 37 }, (_, i) => {
      const j = max(1, stops.findIndex(([b]) => i <= b)), [a, ca] = stops[j - 1], [b, cb] = stops[j];
      return mix(ca, cb, (i - a) / (b - a));
    });
    // firelight: a few pre-lit backgrounds give a cheap, convincing flicker
    this.lit = [0, 1, 2, 3].map((k) => {
      const c = new Canvas(cv.cols, cv.rows);
      c.buf.set(cv.buf);
      c.glow(w / 2, floor - fh * 0.3, h * 1.05, 0xff8a2a, 0.42 + 0.06 * k, 0.75);
      return c.buf;
    });
  }
  window(cv, bx) {
    this.pane = null;
    const room = bx - 5;
    if (room <= 16) return;
    const pw = trunc(min(room - 6, this.h * 0.42)), ph = trunc(this.h * 0.42), x = trunc((room - pw) / 2), y = trunc(this.h * 0.18);
    cv.rect(x - 2, y - 2, pw + 4, ph + 4, 0x8a5a34);
    for (let yy = 0; yy < ph; yy++) cv.rect(x, y + yy, pw, 1, mix(0x0c1738, 0x3f538f, yy / ph));
    cv.rect(x, y + ph - 4, pw, 4, 0xc9d7f7);
    cv.rect(x - 3, y + ph + 2, pw + 6, 2, 0xb4773f);
    this.pane = [x, y, pw, ph];
    this.paneSnow = Array.from({ length: trunc(pw * ph / 40) }, () => [rand(0, pw), rand(0, ph), rand(5, 11)]);
  }
  animate(cv, t, dt) {
    const { fw, fh, fx, fy, w, floor } = this;
    if (Math.random() < dt * 9) this.level = max(0, min(3, this.level + pick([-1, 1])));
    cv.buf.set(this.lit[this.level]);
    if (this.pane) {
      const [x, y, pw, ph] = this.pane;
      for (const f of this.paneSnow) {
        f[1] = (f[1] + dt * f[2]) % ph;
        cv.blend(x + mod(f[0] + 1.5 * sin(t + f[2]), pw), y + f[1], WHITE, 0.8);
      }
      cv.rect(x + trunc(pw / 2), y, 1, ph, 0x8a5a34);
      cv.rect(x, y + trunc(ph / 2), pw, 1, 0x8a5a34);
    }
    this.sign(cv, this.signY, 0xffe3a3, 0x3a0f18);
    this.burn(dt);
    for (let y = 0; y < fh; y++) for (let x = 0; x < fw; x++) {
      const v = this.heat[y * fw + x];
      if (v > 2) cv.buf[(fy + y) * w + fx + x] = this.fire[v];
    }
    const lw = trunc(fw * 0.7);
    [[0, 2, 0x5b3420], [3, 4, 0x6f4227]].forEach(([dx, dy, c], k) => {
      const lx = fx + trunc((fw - lw) / 2) + dx - 1;
      cv.rect(lx, floor - dy, lw, 2, c);
      for (let q = 0; q < lw; q += 3) cv.blend(lx + q, floor - dy + (q + k) % 2, 0xff7a1e, 0.4 + 0.3 * sin(t * 3 + q));
      cv.rect(lx, floor - dy, 1, 2, 0xd9a36a);
      cv.rect(lx + lw - 1, floor - dy, 1, 2, 0xd9a36a);
    });
    if (Math.random() < dt * 6) this.sparks.push([fx + fw * rand(0.2, 0.8), floor - fh * 0.4, 0]);
    for (const s of this.sparks) {
      s[2] += dt; s[1] -= dt * 11; s[0] += sin(t * 5 + s[1]) * 0.3;
      if (s[1] > fy) cv.blend(s[0], s[1], 0xffc45a, 1 - s[2] / 1.6);
    }
    this.sparks = this.sparks.filter((s) => s[2] < 1.5);
    for (const [x, y] of this.candles) {
      cv.glow(x, y + 1, 7, 0xffb347, 0.5 + 0.12 * sin(t * 9 + x));
      cv.set(x, y + (sin(t * 6 + x) > 0.8 ? 1 : 0), 0xfff2b8);
      cv.set(x, y + 1, 0xffa63a);
    }
    this.bulbs(cv, this.bulbPts, t);
  }
  burn(dt) {
    const { fw, fh, heat } = this, cool = 36 / (fh * 1.05);
    for (this.acc = min(this.acc + dt, 0.15); this.acc > 0.05; this.acc -= 0.05) {
      for (let x = 0; x < fw; x++)
        heat[(fh - 1) * fw + x] = trunc(36 * min(1, min(x, fw - 1 - x) / (fw * 0.24)) * (0.72 + 0.28 * Math.random()));
      for (let i = fw; i < fw * fh; i++) {
        const x = i % fw, drift = x === 0 || x === fw - 1 ? 0 : trunc(Math.random() * 3) - 1;
        heat[i - fw + drift] = max(0, heat[i] - trunc(Math.random() * 2 * cool + Math.random()));
      }
    }
  }
}

class Aurora extends Scene {
  build(cv) {
    const { w, h, rng } = this, hz = this.horizon = trunc(h * 0.66);
    const sky = [[0, 0x04081c], [0.6, 0x0a1c3c], [1, 0x1d4460]];
    cv.gradient(0, hz + 1, sky);
    this.addStars(w * h / 90, hz * 0.85);
    for (let x = 0; x < w; x++) {
      const a = abs((x * 0.017 + 0.1) % 1 - 0.5) * 2, b = abs((x * 0.053) % 1 - 0.5) * 2;
      const top = hz - h * (0.03 + 0.15 * a + 0.04 * b);
      for (let y = trunc(top); y < hz; y++) {
        const d = y - top;
        cv.set(x, y, mix(d < 2 + 3 * a ? 0x9cc4d8 : 0x1f3f5e, 0x17324e, min(1, d / (h * 0.12))));
      }
    }
    for (let i = 0; i < trunc(w / 4) + 2; i++) {
      const x = i * 4 + rng.range(-1, 2);
      if (x / w <= 0.4 || x / w >= 0.6) this.pine(cv, x, hz - 1, trunc(h * rng.uniform(0.07, 0.17)), 0x061a24, 0x0f3540, 0x5f98a8);
    }
    const base = new Canvas(cv.cols, cv.rows); // sky without land, to know where the aurora may shine
    base.gradient(0, hz + 1, sky);
    this.sky = []; this.shore = [];
    for (let x = 0; x < w; x++) {
      let y = 0;
      while (y < hz && cv.buf[y * w + x] === base.buf[y * w + x]) y++;
      this.sky.push(y);
      this.shore.push(trunc(h * 0.9 + h * 0.03 * sin(x * 0.05 + 1) - h * 0.1 * (abs(x / w - 0.5) * 2) ** 3));
    }
    this.acc = 1;
    this.top = new Canvas(cv.cols, cv.rows);
  }
  animate(cv, t, dt) {
    const { w, h, horizon: hz } = this;
    this.acc += dt;
    if (this.acc > 0.09) { this.acc = 0; this.paintSky(this.top, t); } // the slow sky repaints at about 11 fps
    cv.buf.set(this.top.buf.subarray(0, hz * w));
    this.twinkle(cv, t);
    this.sign(cv, trunc(h * 0.07) + 1, 0xeffff6, 0x0b3b4a);
    for (let y = hz; y < h; y++) { // frozen lake: a dim, rippled mirror of the sky
      const src = max(0, trunc(hz - 1 - (y - hz) * 1.7)) * w;
      const k = trunc(1.6 * sin(y * 1.3 + t * 1.5) * (y - hz) / (h - hz) + 0.5);
      for (let x = 0; x < w; x++) cv.buf[y * w + x] = ((cv.buf[src + mod(x + k, w)] >> 1) & 0x7f7f7f) + 0x0a1826;
    }
    cv.rect(0, hz, w, 1, 0xbfe0ea);
    this.shore.forEach((sy, x) => {
      for (let y = sy; y < h; y++) cv.set(x, y, mix(0xd4ecf4, 0x6d9db8, (y - sy) / max(1, h - sy)));
    });
    cv.sprite("deer_stand", w * 0.22 - 8, this.shore[trunc(w * 0.22)] - 11);
    if (w > 90) { const x = trunc(w * 0.76); cv.sprite("deer_stand", x, this.shore[x] - 11, true); }
  }
  paintSky(cv, t) {
    const { w, h } = this, buf = cv.buf;
    buf.set(this.bg.buf.subarray(0, this.horizon * w));
    [[0.42, 0.08, 0.36, [0x3cffa0, 0x2fd8c0, 0x8a5bff]], [0.3, 0.06, 0.24, [0x58f0ff, 0x6a7bff, 0xe05bd8]]].forEach(([y0, amp, tall, cols], n) => {
      for (let x = 0; x < w; x++) {
        const f = x / 100;
        const base = h * (y0 + amp * sin(f * 3.1 + t * 0.25 + n * 2) + amp * 0.5 * sin(f * 7.3 - t * 0.33));
        const ray = 0.55 + 0.25 * sin(f * 29 + t * 0.9 + 3 * sin(f * 5)) + 0.2 * sin(f * 61 - t * 1.4);
        const power = max(0, ray) * (0.62 + 0.38 * sin(f * 2.2 + t * 0.4 + n * 3)) * (n ? 0.8 : 1);
        const tallness = h * tall * (0.7 + 0.3 * ray), y1 = min(this.sky[x], trunc(base) + 3);
        for (let y = max(0, trunc(base - tallness)); y < y1; y++) {
          const q = min(1, (base - y) / tallness);
          const a = q >= 0 ? power * (1 - q) ** 1.4 : power * (1 - (y - base) / 3);
          const c = q < 0.5 ? mix(cols[0], cols[1], q * 2) : mix(cols[1], cols[2], q * 2 - 1);
          buf[y * w + x] = mix(buf[y * w + x], c, a * 0.85);
        }
      }
    });
  }
}

const SCENES = [
  { id: "village", title: "Santa over the village", make: Village },
  { id: "tree", title: "Santa and the big tree", make: Tree },
  { id: "fireplace", title: "By the fireplace", make: Fireplace },
  { id: "aurora", title: "Northern lights", make: Aurora },
];
module.exports = { SCENES, SNOW, greeting };
