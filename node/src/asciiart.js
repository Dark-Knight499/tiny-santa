"use strict";
// The ASCII look: nothing but keyboard characters on a black screen, like the terminals of old.
const { ASSETS, FONT, Canvas, mix, wordsWidth } = require("./canvas.js");
const { sin, PI, trunc, abs, min, max, floor, random } = Math;
const hex = (s) => parseInt(s, 16);
const ART = {};
for (const [name, a] of Object.entries(ASSETS.ascii))
  ART[name] = [a.rows, hex(a.c), Object.fromEntries(Object.entries(a.k).map(([k, v]) => [k, hex(v)]))];
const BLACK = 0x05070c, WHITE = 0xeef2ff, GOLD = 0xffd257, GREEN = 0x46c46a;
const LIGHTS = [0xff5548, 0xffd257, 0x5cf08a, 0x5ab4ff, 0xe588ff];
const AMOUNT = { light: 0.45, normal: 1, blizzard: 3 };
const INKS = { color: null, green: 0x4cff7a, amber: 0xffb347 };
const FIRE = " .,:;+*xX$#&@", HEAT = [0x7a1a08, 0xb8300a, 0xe85a10, 0xff8a1e, 0xffb53a, 0xffdc6e, 0xfff6cf];
const mod = (a, n) => ((a % n) + n) % n;
const rand = (a, b) => a + random() * (b - a);
const div = (a, b) => floor(a / b);

class AsciiSnow {
  constructor(cols, rows, amount) { this.cols = cols; this.rows = rows; this.list = []; this.resize(amount); }
  resize(amount) {
    const n = trunc(this.cols * this.rows / 34 * amount);
    while (this.list.length < n) this.list.push([rand(0, this.cols), rand(0, this.rows), random(), rand(0, 6.3)]);
    this.list.length = n;
    this.wind = amount > 2 ? 7 : 0.8;
  }
  draw(s, t, dt) {
    for (const f of this.list) {
      const z = f[2];
      f[1] += dt * (1.5 + 4 * z);
      f[0] = mod(f[0] + dt * (this.wind * (0.6 + z) + 1.8 * sin(t * 1.1 + f[3])), this.cols);
      if (f[1] >= this.rows) { f[1] = 0; f[0] = rand(0, this.cols); }
      const x = trunc(f[0]), y = trunc(f[1]);
      if (z < 0.8 && s.isSolid(x, y)) continue;
      s.put(x, y, z > 0.75 ? "*" : z > 0.55 ? "+" : z > 0.25 ? "." : "'", mix(0x5b6a92, 0xffffff, z), z > 0.75);
    }
  }
}

class AsciiScene {
  constructor(kind, cols, rows, opts) {
    Object.assign(this, { kind, opts, cols, rows });
    let s = 25;
    this.rnd = () => { s = (Math.imul(s, 1103515245) + 12345) & 0x7fffffff; return (s >>> 8) / 0x800000; };
    this.range = (a, b) => a + floor(this.rnd() * (b - a));
    this.bg = new Canvas(cols, rows);
    this.cells = new Array(cols * rows).fill(null);
    this.solid = new Uint8Array(cols * rows);
    this[`build_${kind}`]();
    this.still = this.cells; this.stillSolid = this.solid;
    this.snow = new AsciiSnow(cols, rows, AMOUNT[opts.snow]);
  }

  // drawing -----------------------------------------------------------------
  inside(x, y) { return x >= 0 && x < this.cols && y >= 0 && y < this.rows; }
  isSolid(x, y) { return this.inside(x, y) && this.solid[y * this.cols + x] === 1; }
  mark(x, y) { if (this.inside(x, y)) this.solid[y * this.cols + x] = 1; }
  at(x, y) { const c = this.inside(x, y) && this.cells[y * this.cols + x]; return c ? c[0] : ""; }
  put(x, y, ch, c, bold = false) { if (this.inside(x, y)) this.cells[y * this.cols + x] = [ch, c, bold]; }
  text(x, y, s, c, bold = false) {
    [...s].forEach((ch, i) => { if (ch !== " ") { this.put(x + i, y, ch === "%" ? " " : ch, c, bold); this.mark(x + i, y); } });
  }
  art(name, x, y, dim = 0) {
    const [rows, base, colours] = ART[name];
    rows.forEach((row, dy) => [...row].forEach((ch, dx) => {
      if (ch === " ") return;
      this.put(x + dx, y + dy, ch === "%" ? " " : ch, mix(colours[ch] ?? base, BLACK, dim));
      this.mark(x + dx, y + dy);
    }));
  }
  /** Place a piece by its feet; returns its top left corner. */
  standing(name, x, floorY, dim = 0) {
    const y = floorY - ART[name][0].length + 1;
    this.art(name, x, y, dim);
    return [x, y];
  }
  draw(cv, t, dt) {
    cv.buf.fill(BLACK);
    this.cells = this.still.slice(); this.solid = this.stillSolid.slice();
    this[`draw_${this.kind}`](t, dt);
    this.banner();
    if (this.kind !== "fireplace") this.snow.draw(this, t, dt);
    const ink = INKS[this.opts.ink];
    this.cells.forEach((cell, i) => {
      if (!cell || cell[0] === " ") return;
      let c = cell[1];
      if (ink !== null) c = mix(BLACK, ink, 0.25 + 0.75 * max(c >> 16, c >> 8 & 255, c & 255) / 255);
      cv.label(i % this.cols, div(i, this.cols), cell[0], c, cell[2], BLACK);
    });
  }
  /** The greeting in big letters, each built from its own character. */
  banner() {
    const s = this.opts.message.toUpperCase(), { name } = this.opts, { cols, rows, kind } = this;
    const centre = (str, mid) => mid - (str.length >> 1);
    if (kind === "tree") {
      const mid = this.left >> 1, words = s.split(" ");
      if (max(...words.map((w) => wordsWidth(w))) < this.left - 2 && rows >= 34) {
        words.slice(0, 2).forEach((w, k) => this.big(w, mid - (wordsWidth(w) >> 1), 2 + 6 * k));
        this.text(centre(name, mid), 14, name, WHITE, true);
      } else if (rows >= 30) {
        this.text(max(1, centre(s, mid)), 2, s, GOLD, true);
        this.text(max(1, centre(name, mid)), 4, name, WHITE, true);
      }
      return;
    }
    const mid = cols >> 1, big = wordsWidth(s) < cols - 4 && rows >= (kind === "fireplace" ? 24 : 30);
    if (big) this.big(s, mid - (wordsWidth(s) >> 1), 1); else this.text(centre(s, mid), 1, s, GOLD, true);
    this.text(centre(name, mid), big ? 7 : 2, name, WHITE, true);
  }
  big(s, x, y) {
    for (let yy = y; yy < y + 5; yy++) this.text(x - 1, yy, "%".repeat(max(0, wordsWidth(s) + 2)), GOLD);
    for (const ch of s) {
      const g = FONT[ch];
      if (g) g.forEach((row, gy) => [...row].forEach((bit, gx) => { if (bit === "#") this.text(x + gx, y + gy, ch, GOLD, true); }));
      x += g ? g[0].length + 1 : 3;
    }
  }
  starField(n, bottom) {
    this.stars = Array.from({ length: trunc(n) }, () =>
      [this.range(0, this.cols), this.range(0, max(1, bottom)), this.rnd() * 6.3, "..'`+"[this.range(0, 5)]]);
  }
  twinkle(t) {
    for (const [x, y, p, ch] of this.stars) {
      if (this.isSolid(x, y)) continue;
      const on = 0.5 + 0.5 * sin(t * 1.4 + p);
      this.put(x, y, on > 0.96 ? "*" : ch, mix(0x3a4668, 0xfff6dc, on));
    }
  }
  /** Mountains drawn with slashes, solid underneath. */
  ridge(base, height, period, phase, colour, cap) {
    const top = (x) => {
      const a = abs((x / period + phase) % 1 - 0.5) * 2, b = abs((x / (period * 0.37) + phase * 3) % 1 - 0.5) * 2;
      return base - height * (0.72 * a + 0.28 * b);
    };
    for (let x = 0; x < this.cols; x++) {
      const y = trunc(top(x)), n = trunc(top(x + 1));
      for (let yy = y; yy < this.rows; yy++) { this.put(x, yy, " ", 0); this.mark(x, yy); }
      this.put(x, y, n < y ? "/" : n > y ? "\\" : mod(top(x + 1), 1) > 0.5 ? "_" : "-", cap);
      for (let yy = y + 1; yy < base; yy++)
        if ((x * 7 + yy * 13) % 11 === 0) this.put(x, yy, yy - y < height * 0.35 ? "'" : ".", mix(colour, BLACK, 0.45));
    }
  }
  /** Snowy ground; returns the surface row for each column. */
  ground(y0, wave) {
    const out = [];
    for (let x = 0; x < this.cols; x++) {
      const h = y0 + wave * sin(x * 0.07 + 1) + 0.4 * wave * sin(x * 0.19), y = trunc(h);
      out.push(y);
      for (let yy = y; yy < this.rows; yy++) { this.put(x, yy, " ", 0); this.mark(x, yy); }
      this.put(x, y, h % 1 > 0.66 ? "_" : h % 1 > 0.33 ? "-" : "~", WHITE);
      for (let yy = y + 1; yy < this.rows; yy++) {
        const k = (x * 31 + yy * 17 + (x * yy) % 7) % 23;
        if (k === 0 || k === 9) this.put(x, yy, k ? "." : "'", mix(0x9db0dc, BLACK, 0.15 + 0.3 * (yy - y) / (this.rows - y)));
      }
    }
    return out;
  }

  // village -------------------------------------------------------------------
  build_village() {
    const c = this.cols, r = this.rows, near = (x) => max(0, min(c - 1, x));
    this.starField(c * r / 34, trunc(r * 0.55));
    this.art("moon", trunc(c * 0.84) - 8, max(0, trunc(r * 0.08)));
    this.ridge(trunc(r * 0.66), r * 0.24, 46, 0.2, 0x5b6ca8, 0x8fa0d8);
    this.ridge(trunc(r * 0.70), r * 0.12, 27, 0.6, 0x47568c, 0x6b7dba);
    const g = this.ground(trunc(r * 0.70), 1.2);
    for (let i = -2; i < c; i += 7) { const x = i + this.range(-1, 3); this.standing("pine_s", x, g[near(x + 2)] + 1, 0.3); }
    this.lamps = []; this.pipes = []; this.puffs = []; this.dust = [];
    const n = max(1, min(5, div(c, 34)));
    for (let i = 0; i < n; i++) {
      const hx = trunc(c * (i + 0.5) / n) - 11 + this.range(-2, 3);
      const [x, y] = this.standing("house", hx, min(r - 3, g[near(hx + 11)] + (i % 2 ? 3 : 5)));
      this.pipes.push([x + 16, y - 1]);
      for (const dx of [0, 2, 11, 13]) for (const dy of [7, 8]) this.lamps.push([x + dx + 5, y + dy]);
    }
    for (let i = 0; i <= n; i++)
      this.standing(r >= 34 && i % 2 === 0 ? "pine_l" : "pine_m", trunc(c * i / n) - 6 + this.range(-2, 3), r - 2 - i % 2);
  }
  draw_village(t, dt) {
    this.twinkle(t);
    this.lamps.forEach(([x, y], i) => {
      const k = i >> 2;
      if (this.at(x, y) === "#") this.put(x, y, "#", mix(0xe08a20, 0xffe58a, 0.5 + 0.5 * sin(t * (2 + k % 3) + k)));
    });
    for (const [x, y] of this.pipes) if (random() < dt * 2.2) this.puffs.push([x + 0.5, y, 0]);
    for (const p of this.puffs) {
      p[2] += dt; p[1] -= dt * 1.5; p[0] += dt * (0.8 + 1.2 * sin(t + p[1]));
      this.put(trunc(p[0]), trunc(p[1]), "oO()o."[min(5, trunc(p[2] * 1.7))], mix(0xb9c2de, BLACK, p[2] / 4));
    }
    this.puffs = this.puffs.filter((p) => p[2] < 3.4);
    const deer = this.cols < 110 ? 2 : 3, length = 26 + deer * 17, lap = (this.cols + length + 30) / 15;
    const x = trunc(((t + 2) % lap) * 15 - length), top = max(this.rows >= 30 ? 6 : 2, trunc(this.rows * 0.2));
    const sky = (px) => trunc(top + this.rows * (0.24 - 0.42 * px / this.cols) + 0.6 * sin(t * 1.3));
    const y = sky(x);
    this.dust.push([x + rand(0, 4), y + 9 + rand(0, 3), 0]);
    for (const d of this.dust) {
      d[2] += dt; d[1] += dt * 1.2;
      this.put(trunc(d[0]), trunc(d[1]), "*.+'"[trunc(random() * 4)], mix(GOLD, BLACK, min(1, d[2] / 2)));
    }
    this.dust = this.dust.filter((d) => d[2] < 1.9);
    this.art("sleigh", x, y);
    let hx = x + 25, hy = y + 6;
    for (let i = 0; i < deer; i++) {
      const dx = x + 28 + i * 17, dy = sky(dx) + 1;
      for (let k = hx; k < dx + 9; k++) this.put(k, Math.round(hy + (dy + 4 - hy) * (k - hx) / max(1, dx + 9 - hx)), "-", 0xe0a63c);
      hx = dx + 9; hy = dy + 4;
    }
    for (let i = 0; i < deer; i++) {
      const dx = x + 28 + i * 17;
      this.art((trunc(t * 5) + i) % 2 ? "deer_a" : "deer_b", dx, sky(dx) + 1);
    }
  }

  // tree ------------------------------------------------------------------------
  build_tree() {
    const c = this.cols, r = this.rows, near = (x) => max(0, min(c - 1, x));
    this.starField(c * r / 34, trunc(r * 0.6));
    const g = this.ground(trunc(r * 0.8), 0.8);
    for (let i = -1; i < c; i += 6) {
      const x = i + this.range(-1, 3);
      this.standing(mod(div(x, 6), 3) ? "pine_s" : "pine_m", x, g[near(x + 2)] + 1, 0.45);
    }
    const top = r >= 24 ? 5 : 1, base = r - 5, cx = c >> 1, n = base - top, tiers = n < 20 ? 3 : 4;
    this.balls = [];
    let widest = 0;
    for (let i = 0; i < n; i++) {
      const p = i / n * tiers, half = trunc((trunc(p) + 1.2 + 1.7 * (p % 1)) * n / tiers * 0.36) + 1, y = top + i;
      const last = i === n - 1 || trunc((i + 1) / n * tiers) > trunc(p), garland = i % 3 === 1;
      widest = max(widest, half);
      for (let k = 0; k <= 2 * half; k++) {
        const q = (k * 5 + i * 7 + k * i % 5) % 13;
        const ch = k === 0 ? "/" : k === 2 * half ? "\\" : last ? "^" : q === 0 || q === 6 ? "," : q === 3 || q === 9 ? "'" : " ";
        this.put(cx - half + k, y, ch, last && k % 3 ? WHITE : mix(0x5cdc82, 0x1e8a48, k / (2 * half)));
        this.mark(cx - half + k, y);
        if (k < 2 || k >= 2 * half - 1) continue;
        if (garland) { if ((k + i) % 4 === 0) this.balls.push([cx - half + k, y, "o"]); }
        else if (!last && (k * 11 + i * 17) % 29 === 0) this.balls.push([cx - half + k, y, "@O&"[(k + i) % 3]]);
      }
    }
    for (let y = base; y < r - 2; y++) this.text(cx - 2, y, "|%%%|", 0xc58a52);
    let x = cx - widest + 1;
    for (const name of ["gift_2", "gift_1", "gift_3", "gift_1", "gift_2", "gift_3"]) {
      const w = ART[name][0][0].length;
      if (x + w < cx + widest + 3) this.standing(name, x, r - 2);
      x += w;
    }
    this.left = cx - widest - 2; this.cx = cx; this.top = top;
    const w = ART.snowman[0][0].length;
    if (cx + widest + 3 + w < c) this.standing("snowman", min(cx + widest + 6, c - w - 1), r - 2);
  }
  draw_tree(t) {
    this.twinkle(t);
    this.balls.forEach(([x, y, ch], i) => {
      const on = 0.5 + 0.5 * sin(t * 3 + i * 1.7);
      if (ch !== "o") this.put(x, y, ch, LIGHTS[i % 5], true);
      else this.put(x, y, on > 0.6 ? "*" : on > 0.25 ? "o" : ".", mix(BLACK, LIGHTS[(i + trunc(t)) % 5], 0.45 + 0.55 * on), on > 0.6);
    });
    if (this.top >= 5) this.art("star", this.cx - 4, this.top - 5, 0.18 + 0.18 * sin(t * 3));
    else this.put(this.cx, this.top - 1, "*", GOLD, true);
    const w = ART.santa_a[0][0].length;
    if (this.left > w) this.standing(sin(t * 6) > 0 ? "santa_a" : "santa_b", max(0, this.left - w - 3), this.rows - 2);
  }

  // fireplace ---------------------------------------------------------------------
  build_fireplace() {
    const c = this.cols, r = this.rows, flr = r - 4, half = min(trunc(c * 0.33), 34), cx = c >> 1;
    const mantel = max(r >= 24 ? 8 : 4, trunc(r * 0.36));
    this.stars = [];
    for (let y = flr + 1; y < r; y++) for (let x = 0; x < c; x++) this.put(x, y, (x + y * 9) % 19 === 0 ? "|" : "_", 0x7a4e2c);
    for (let y = r < 24 ? 2 : 7; y < flr; y++) for (let x = 3; x < c; x += 8)
      if ((y + (x >> 3) * 2) % 5 === 0) this.put(x, y, "'", 0x7a3a44);
    for (let y = mantel; y <= flr; y++) for (let x = cx - half; x <= cx + half; x++) {
      this.put(x, y, (x - cx + half + (y % 2) * 4) % 8 === 0 ? "|" : "_", ((x >> 3) + y) % 3 ? 0xb8553f : 0x96402f);
      this.mark(x, y);
    }
    const fw = this.fw = (trunc(half * 1.15) >> 1) * 2 + 1, fh = this.fh = max(6, trunc((flr - mantel) * 0.68));
    const fx = this.fx = cx - (fw >> 1), fy = this.fy = flr - fh + 1;
    for (let y = fy - 1; y <= flr; y++) for (let x = fx - 1; x <= fx + fw; x++)
      this.put(x, y, y === fy - 1 ? "=" : x === fx - 1 || x === fx + fw ? "|" : " ", 0xd8a070);
    this.text(cx - half - 3, mantel - 2, `.${"=".repeat(2 * half + 5)}.`, 0xe0a060, true);
    this.text(cx - half - 3, mantel - 1, `'${"-".repeat(2 * half + 5)}'`, 0xb07840);
    this.balls = [];
    for (let x = cx - half - 2; x <= cx + half + 2; x++) {
      const y = mantel + trunc(1.7 * abs(sin((x - cx) * PI / 16)));
      this.text(x, y, "&&@#"[mod(x * 3, 4)], x % 2 ? 0x46c46a : 0x2f9950);
      if (x % 4 === 0) this.balls.push([x, y]);
    }
    const gap = fx - 1 - (cx - half), slack = (gap - 7) >> 1;
    if (gap >= 8) for (const x of [cx - half + slack, fx + fw + 1 + slack]) this.art("stocking", x, mantel + 3);
    this.candles = mantel >= 7 ? [[cx - half + 2, mantel - 3], [cx + half - 2, mantel - 3]] : [];
    for (const [x, y] of this.candles) { this.text(x, y, "H", 0xf4e9cc); this.text(x, y - 1, "H", 0xf4e9cc); }
    const room = cx - half - 4;
    if (room >= 23) {
      this.art("window", (room - 21) >> 1, max(7, mantel - 4));
      const x0 = cx + half + 5, mid = x0 + ((c - x0) >> 1), top = max(9, mantel - 3), n = flr + 1 - top;
      for (let i = 0; i < n; i++) {
        const w = trunc(1 + (i % (div(n, 3) + 1)) * 0.75 + i * 0.28);
        this.text(mid - w, top + i, `/${"%".repeat(2 * w - 1)}\\`, GREEN);
        for (let k = 1; k < 2 * w; k++)
          if ((k * 5 + i * 3) % 7 === 0) this.balls.push([mid - w + k, top + i]);
          else if ((k + i) % 5 === 0) this.put(mid - w + k, top + i, ",", 0x2f9950);
      }
      this.text(mid - 1, flr + 1, "|_|", 0xc58a52);
      this.art("star", mid - 4, top - 5);
      this.standing("gift_1", mid - 13, r - 1);
      this.standing("gift_2", mid + 3, r - 1);
    }
    this.heat = new Float64Array(fw * (fh + 1));
    this.acc = 0;
  }
  draw_fireplace(t, dt) {
    this.balls.forEach(([x, y], i) => {
      const on = 0.5 + 0.5 * sin(t * 2.4 + i * 2.1);
      this.put(x, y, on > 0.4 ? "o" : ".", mix(BLACK, LIGHTS[i % 5], 0.45 + 0.55 * on), on > 0.6);
    });
    this.candles.forEach(([x, y], i) => this.put(x, y - 2, sin(t * 7 + i * 2) > 0.5 ? "'" : ",", 0xffd26a, true));
    const { fw, fh, heat } = this;
    for (this.acc = min(this.acc + dt, 0.2); this.acc > 0.06; this.acc -= 0.06) {
      for (let x = 0; x < fw; x++) heat[fh * fw + x] = min(1, min(x, fw - 1 - x) / (fw * 0.25)) * (0.62 + 0.38 * random());
      for (let i = fw; i < fw * (fh + 1); i++) {
        const x = i % fw, drift = x > 0 && x < fw - 1 ? trunc(random() * 3) - 1 : 0;
        heat[i - fw + drift] = max(0, heat[i] - random() * 1.35 / fh);
      }
    }
    for (let y = 0; y < fh; y++) for (let x = 0; x < fw; x++) {
      const v = heat[y * fw + x];
      if (v > 0.08) this.put(this.fx + x, this.fy + y, FIRE[min(12, trunc(v * 13))], HEAT[min(6, trunc(v * 7))], v > 0.6);
    }
    const lw = trunc(fw * 0.7), y = this.fy + fh - 1, x = this.fx + ((fw - lw) >> 1);
    this.text(x, y, `(${"=".repeat(max(0, lw - 2))}@`, 0xc07a40, true);
    this.text(x + 2, y - 1, `(${"=".repeat(max(0, lw - 6))}@`, 0xa8652f, true);
  }

  // aurora ----------------------------------------------------------------------
  build_aurora() {
    const c = this.cols, r = this.rows, hz = this.hz = trunc(r * 0.66);
    this.starField(c * r / 26, trunc(r * 0.5));
    this.ridge(hz, r * 0.22, 52, 0.35, 0x4f7fa8, 0x9cc8e4);
    for (let y = hz; y < r; y++) for (let x = 0; x < c; x++) { this.put(x, y, " ", 0); this.mark(x, y); }
    for (let i = -1; i < c; i += 6) {
      const x = i + this.range(-1, 3);
      if (x / c <= 0.62 || x / c >= 0.76) this.standing("pine_s", x, hz, 0.25);
    }
    this.standing("hut", trunc(c * 0.64), hz);
    for (let x = 0; x < c; x++) this.put(x, hz + 1, x % 9 ? "=" : "-", 0xbfe0ea);
    const shore = Array.from({ length: c }, (_, x) => trunc(r - 2.5 - 3.5 * (abs(x / c - 0.5) * 2) ** 2));
    shore.forEach((y, x) => {
      for (let yy = y; yy < r; yy++) this.put(x, yy, yy === y ? "~" : (x * 7 + yy * 5) % 17 === 0 ? "." : " ", yy === y ? WHITE : 0x9db0dc);
    });
    if (r >= 24) this.standing("deer_stand", trunc(c * 0.08), shore[trunc(c * 0.12)] + 1);
    this.wet = [];
    for (let x = 0; x < c; x++) for (let y = hz + 2; y < shore[x]; y++) if (this.at(x, y) === " ") this.wet.push([x, y]);
  }
  draw_aurora(t) {
    const c = this.cols, r = this.rows, power = new Float64Array(c * r), tint = new Int32Array(c * r);
    this.twinkle(t);
    [[0.44, 0.40, 0x3cffa0, 0x7a6bff], [0.30, 0.28, 0x52f0e0, 0xe070e8]].forEach(([y0, tall, low, high], n) => {
      for (let x = 0; x < c; x++) {
        const f = x / 100, foot = r * (y0 + 0.07 * sin(f * 3.4 + t * 0.22 + n * 2) + 0.03 * sin(f * 8 - t * 0.3));
        const ray = (0.55 + 0.28 * sin(f * 23 + t * 0.7 + 3 * sin(f * 5)) + 0.17 * sin(f * 57 - t * 1.1)) * (0.55 + 0.45 * sin(f * 2.6 + t * 0.3 + n * 3));
        const height = r * tall * (0.5 + 0.6 * max(0, ray));
        for (let y = max(0, trunc(foot - height)); y <= trunc(foot); y++) {
          const q = max(0, min(1, (foot - y) / height)), a = ray * (1 - q) ** 1.1 * 1.35, i = y * c + x;
          if (a > max(0.07, power[i])) { power[i] = a; tint[i] = mix(low, high, q); }
        }
      }
    });
    for (let i = 0; i < c * r; i++) if (power[i] && !this.solid[i])
      this.cells[i] = [".:;|!IH#"[min(7, trunc(power[i] * 9))], mix(BLACK, tint[i], min(1, 0.32 + power[i] * 0.9)), false];
    for (const [x, y] of this.wet) { // the lake mirrors the sky
      const up = trunc(this.hz - (y - this.hz) * 2.4), xx = x + trunc(1.5 * sin(y * 2 + t));
      const a = this.inside(xx, up) ? power[up * c + xx] : 0;
      if (a > 0.1) this.put(x, y, (x + y + trunc(t * 2)) % 3 ? "~" : "-", mix(BLACK, tint[up * c + xx], min(0.7, 0.2 + a * 0.6)));
      else if ((x * 3 + y * 11 + trunc(t * 1.5)) % 29 === 0) this.put(x, y, "~", 0x2f5672);
    }
  }
}
module.exports = { AsciiScene, INKS };
