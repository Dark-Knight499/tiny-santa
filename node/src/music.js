"use strict";
// Music with no downloads: songs are synthesised to WAV, cached, and played by the OS.
const fs = require("fs"), os = require("os"), path = require("path");
const { spawn, execFileSync } = require("child_process");
const { version } = require("../package.json");
const SONGS = require("./assets.json").songs;
const RATE = 22050, LEAD = 0.15;
const SEMI = { C: 0, "C#": 1, D: 2, "D#": 3, E: 4, F: 5, "F#": 6, G: 7, "G#": 8, A: 9, "A#": 10, B: 11 };

const freq = (p) => 440 * 2 ** ((SEMI[p.slice(0, -1)] + 12 * (Number(p.slice(-1)) + 1) - 69) / 12);

/** [start, end, lyric] in seconds, for the sing-along line. */
function timeline(song) {
  const beat = 60 / song.bpm, out = [];
  let t = LEAD;
  for (const [text, notes] of song.lines) {
    const d = notes.reduce((a, n) => a + n[1], 0) * beat;
    out.push([t, t + d, text]);
    t += d;
  }
  return out;
}
const duration = (song) => timeline(song).pop()[1] + 1.6;

function bell(f, secs, vol) {
  const out = new Float64Array(Math.trunc(secs * RATE));
  for (const [ratio, amp, decay] of [[1, 1, 3.2], [2, 0.45, 5], [3, 0.22, 8], [5.4, 0.1, 16]]) {
    const w = 2 * Math.PI * f * ratio / RATE, k = Math.exp(-decay / RATE);
    for (let i = 0, a = amp * vol; i < out.length; i++, a *= k) out[i] += a * Math.sin(w * i);
  }
  for (let i = 0; i < 60; i++) out[i] *= i / 60;
  return out;
}
function pad(f, secs, vol) {
  const n = Math.trunc(secs * RATE), w = 2 * Math.PI * f / RATE, edge = Math.min(1200, Math.trunc(n / 3));
  return Float64Array.from({ length: n }, (_, i) =>
    vol * (Math.sin(w * i) + 0.3 * Math.sin(2 * w * i) + 0.12 * Math.sin(3 * w * i)) * Math.min(1, i / edge, (n - i) / edge));
}
function sleighbell(vol) {
  let last = 0;
  return Float64Array.from({ length: Math.trunc(0.09 * RATE) }, (_, i) => {
    const n = Math.random() * 2 - 1, v = (n - last) * vol * Math.exp(-i / (0.02 * RATE));
    last = n;
    return v;
  });
}

function synth(song) {
  const beat = 60 / song.bpm, total = Math.trunc(duration(song) * RATE);
  const buf = new Float64Array(total), cache = new Map();
  const add = (key, make, start) => {
    if (!cache.has(key)) cache.set(key, make());
    const src = cache.get(key), s = Math.trunc(start * RATE), n = Math.min(src.length, total - s);
    for (let i = 0; i < n; i++) buf[s + i] += src[i];
  };
  let t = LEAD;
  for (const [, notes] of song.lines) for (const [pitch, d] of notes) {
    const ring = d >= 2 ? 1.5 : 0.9;
    add(`m${pitch}${ring}`, () => bell(freq(pitch), ring, 0.3), t);
    t += d * beat;
  }
  t = LEAD;
  for (const [name, d] of song.chords) {
    const minor = name.endsWith("m"), root = freq(name.replace("m", "") + "3");
    for (const [semis, vol] of [[-12, 0.13], [0, 0.055], [minor ? 3 : 4, 0.045], [7, 0.05]])
      add(`c${name}${d}/${semis}`, () => pad(root * 2 ** (semis / 12), d * beat, vol), t);
    t += d * beat;
  }
  if (song.beats === 4)
    for (let b = 0; b < Math.round((t - LEAD) / beat); b++)
      add(`s${b % 2}`, () => sleighbell(b % 2 ? 0.05 : 0.09), LEAD + b * beat);
  const gap = Math.trunc(0.21 * RATE);
  let peak = 1e-9;
  for (let i = 0; i < total; i++) {
    if (i >= gap) buf[i] += 0.24 * buf[i - gap];
    peak = Math.max(peak, Math.abs(buf[i]));
  }
  const wav = Buffer.alloc(44 + total * 2);
  wav.write("RIFF", 0); wav.writeUInt32LE(36 + total * 2, 4); wav.write("WAVEfmt ", 8);
  wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(RATE, 24); wav.writeUInt32LE(RATE * 2, 28); wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34);
  wav.write("data", 36); wav.writeUInt32LE(total * 2, 40);
  for (let i = 0; i < total; i++) wav.writeInt16LE(Math.trunc(buf[i] * 0.85 * 32767 / peak), 44 + i * 2);
  return wav;
}

function writeWav(song, file) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  fs.writeFileSync(tmp, synth(song));
  fs.renameSync(tmp, file);
}

function cacheDir() {
  const base = process.platform === "win32" ? process.env.LOCALAPPDATA : process.env.XDG_CACHE_HOME;
  return path.join(base || path.join(os.homedir(), ".cache"), "tinysanta", `${version}-js`);
}

function which(cmd) {
  return (process.env.PATH || "").split(path.delimiter).some((d) => {
    try { fs.accessSync(path.join(d, cmd), fs.constants.X_OK); return true; } catch { return false; }
  });
}

const PLAYERS = [["afplay"], ["pw-play"], ["paplay"], ["aplay", "-q"], ["play", "-q"],
  ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"], ["mpv", "--no-video", "--really-quiet"]];
const powershell = (exe, file) =>
  [exe, "-NoProfile", "-Command", `(New-Object Media.SoundPlayer '${file.replace(/'/g, "''")}').PlaySync()`];

/** States: off, tuning (synthesising), playing, silent (no way to make sound here). */
class Player {
  constructor(on = true, index = 0) {
    this.on = on; this.index = index; this.state = "off"; this.elapsed = 0; this.proc = null;
    const win = process.platform === "win32";
    this.makers = win ? [(f) => powershell("powershell.exe", f)]
      : PLAYERS.filter((p) => which(p[0])).map((p) => (f) => [...p, f]);
    if (!this.makers.length && which("powershell.exe") && which("wslpath"))
      this.makers = [(f) => powershell("powershell.exe", execFileSync("wslpath", ["-w", f], { encoding: "utf8" }).trim())];
  }
  get song() { return SONGS[this.index]; }
  file() { return path.join(cacheDir(), `${this.song.id}.wav`); }
  toggle() { this.on = !this.on; this.stop(); }
  skip(step = 1) { this.stop(); this.index = (this.index + step + SONGS.length) % SONGS.length; }
  stop() {
    const p = this.proc;
    this.proc = null;
    if (p) p.kill();
    if (this.state !== "silent") this.state = "off";
  }
  spawn(cmd, done) {
    const p = spawn(cmd[0], cmd.slice(1), { stdio: "ignore", windowsHide: true });
    let over = false;
    const end = (code) => { if (!over && this.proc === p) { this.proc = null; done(code); } over = true; };
    p.on("error", () => end(1));
    p.on("exit", (code) => end(code === null ? 1 : code));
    this.proc = p;
  }
  update(dt) {
    if (!this.on || this.state === "silent" || this.state === "tuning") return;
    if (this.state === "playing") {
      this.elapsed += dt;
      if (this.elapsed > duration(this.song)) this.skip();
      return;
    }
    if (!this.makers.length) { this.state = "silent"; return; }
    const file = this.file();
    if (!fs.existsSync(file)) { // a separate process keeps the animation smooth
      this.state = "tuning";
      this.spawn([process.execPath, __filename, this.song.id, file], (code) => { this.state = code ? "silent" : "off"; });
      return;
    }
    this.elapsed = 0;
    this.state = "playing";
    try {
      this.spawn(this.makers[0](file), (code) => {
        if (!code) return;
        this.makers.shift(); // no device or broken player: try the next one
        this.state = this.makers.length ? "off" : "silent";
      });
    } catch { this.state = "silent"; }
  }
  /** [words already sung, words still to come] or null. */
  lyric() {
    if (this.state !== "playing") return null;
    for (const [a, b, text] of timeline(this.song))
      if (a <= this.elapsed && this.elapsed < b) {
        const n = Math.round(text.length * (this.elapsed - a) / (b - a));
        return [text.slice(0, n), text.slice(n)];
      }
    return null;
  }
}

module.exports = { SONGS, Player, synth, timeline, duration };
if (require.main === module) writeWav(SONGS.find((s) => s.id === process.argv[2]), process.argv[3]);
