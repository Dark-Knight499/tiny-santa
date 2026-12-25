"use strict";
// Terminal plumbing: colour detection, key parsing and a diffing renderer.
function truecolor(env = process.env, platform = process.platform) {
  if (["truecolor", "24bit"].includes((env.COLORTERM || "").toLowerCase())) return true;
  if (platform === "win32" || env.WT_SESSION) return true;
  if (["iTerm.app", "WezTerm", "vscode", "ghostty", "Hyper"].includes(env.TERM_PROGRAM)) return true;
  return ["direct", "kitty", "alacritty", "ghostty"].some((k) => (env.TERM || "").includes(k));
}

const cache = new Map();
const STEPS = [0, 95, 135, 175, 215, 255];
function to256(c) {
  let n = cache.get(c);
  if (n !== undefined) return n;
  const rgb = [c >> 16, c >> 8 & 255, c & 255];
  const q = rgb.map((v) => STEPS.reduce((best, s, i) => (Math.abs(s - v) < Math.abs(STEPS[best] - v) ? i : best), 0));
  const g = Math.max(0, Math.min(23, Math.round(((rgb[0] + rgb[1] + rgb[2]) / 3 - 8) / 10)));
  const cube = rgb.reduce((a, v, i) => a + (STEPS[q[i]] - v) ** 2, 0);
  const grey = rgb.reduce((a, v) => a + (8 + 10 * g - v) ** 2, 0);
  n = grey < cube ? 232 + g : 16 + 36 * q[0] + 6 * q[1] + q[2];
  if (cache.size > 60000) cache.clear();
  cache.set(c, n);
  return n;
}

const QUADS = " \u2598\u259d\u2580\u2596\u258c\u259e\u259b\u2597\u259a\u2590\u259c\u2584\u2599\u259f\u2588";
function mean(px) {
  let r = 0, g = 0, b = 0;
  for (const c of px) { r += c >> 16; g += c >> 8 & 255; b += c & 255; }
  const n = px.length;
  return Math.trunc(r / n) << 16 | Math.trunc(g / n) << 8 | Math.trunc(b / n);
}
/** Four pixels in one cell: split them into a light and a dark group. Returns [bg, fg, glyph]. */
function quad(px) {
  const [a, b, c, d] = px;
  if (a === b && b === c && c === d) return [a, a, " "];
  const lum = px.map((v) => 2 * (v >> 16) + 5 * (v >> 8 & 255) + (v & 255)), lo = Math.min(...lum), hi = Math.max(...lum);
  if (hi - lo < 40) return [mean([c, d]), mean([a, b]), "\u2580"];
  const mid = (lo + hi) / 2, on = [], off = [];
  let mask = 0;
  px.forEach((v, i) => { if (lum[i] > mid) { mask |= 1 << i; on.push(v); } else off.push(v); });
  return [mean(off), mean(on), QUADS[mask]];
}

/** Turns a Canvas into the smallest escape sequence that updates the screen. */
class Renderer {
  constructor(full = true) { this.full = full; this.reset(); }
  reset() { this.size = 0; }
  sgr(base, c) {
    return this.full ? `\x1b[${base};2;${c >> 16};${c >> 8 & 255};${c & 255}m` : `\x1b[${base};5;${to256(c)}m`;
  }
  frame(cv, newline = false) {
    const { cols: w, w: pw, sx, rows, buf } = cv, n = w * rows;
    const first = newline || this.size !== n || this.w !== w || this.sx !== sx;
    if (first) {
      this.size = n; this.w = w; this.sx = sx;
      this.a = new Int32Array(n); this.b = new Int32Array(n); this.c = new Array(n).fill("");
    }
    const out = [];
    let fg = -1, bg = -1, bold = false;
    for (let r = 0; r < rows; r++) {
      const line = cv.text.get(r);
      let at = -1;
      for (let x = 0; x < w; x++) {
        const i = r * w + x, p = 2 * r * pw + x * sx;
        let top = buf[p], bot = buf[p + pw], glyph = null;
        const cell = line && line.get(x);
        if (sx === 2) {
          const px = [top, buf[p + 1], bot, buf[p + pw + 1]];
          if (cell) top = bot = mean(px);
          else [bot, top, glyph] = quad(px);
        }
        let a = top, b = bot, key = glyph || "";
        if (cell) {
          a = cell[3];
          if (a === null) a = (mean([top, bot]) >> 1) & 0x7f7f7f;
          else if (a === -1) a = mean([top, bot]);
          b = cell[1];
          key = (cell[2] ? "b" : "n") + cell[0];
        }
        if (!first && this.a[i] === a && this.b[i] === b && this.c[i] === key) continue;
        this.a[i] = a; this.b[i] = b; this.c[i] = key;
        if (at !== x && !newline) out.push(`\x1b[${r + 1};${x + 1}H`);
        at = x + 1;
        if (!cell) {
          if (bold) { out.push("\x1b[22m"); bold = false; }
          if (bot !== bg) { out.push(this.sgr(48, bot)); bg = bot; }
          if (top === bot) { out.push(" "); continue; }
          if (top !== fg) { out.push(this.sgr(38, top)); fg = top; }
          out.push(glyph || "\u2580");
        } else {
          if (cell[2] !== bold) { bold = cell[2]; out.push(bold ? "\x1b[1m" : "\x1b[22m"); }
          if (a !== bg) { out.push(this.sgr(48, a)); bg = a; }
          if (b !== fg) { out.push(this.sgr(38, b)); fg = b; }
          out.push(cell[0]);
        }
      }
      if (newline) { out.push("\x1b[0m\n"); fg = bg = -1; bold = false; }
    }
    return out.join("");
  }
}

const NAMES = { "\r": "enter", "\n": "enter", "\x1b": "esc", "\x03": "q", " ": "space" };
function parseKeys(s) {
  const got = [];
  for (let i = 0; i < s.length;) {
    if (s[i] === "\x1b" && (s[i + 1] === "[" || s[i + 1] === "O")) {
      let j = i + 2;
      while (j < s.length && !(s[j] >= "@" && s[j] <= "~")) j++;
      const name = { A: "up", B: "down", C: "right", D: "left" }[s[j]];
      if (name) got.push(name);
      i = j + 1;
    } else {
      got.push(NAMES[s[i]] || s[i].toLowerCase());
      i++;
    }
  }
  return got;
}

module.exports = { Renderer, parseKeys, to256, truecolor };
