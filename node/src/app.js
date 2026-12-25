"use strict";
// Command line, menu and main loop.
const { version } = require("../package.json");
const { Canvas, wordsWidth } = require("./canvas.js");
const { AsciiScene, INKS } = require("./asciiart.js");
const { RealScene } = require("./real.js");
const { SONGS, Player } = require("./music.js");
const { SCENES, SNOW, greeting } = require("./scenes.js");
const { Renderer, parseKeys, truecolor } = require("./term.js");

const MIN_COLS = 46, MIN_ROWS = 16, TOUR_SECONDS = 30;
const GOLD = 0xffd257, DIM = 0xaeb9dc, WHITE = 0xf8f9ff, BAR = 0x0b1026;
const LEVELS = Object.keys(SNOW), IDS = SCENES.map((s) => s.id), SONG_IDS = SONGS.map((s) => s.id);
const LOOKS = ["pixel", "real", "ascii"], LOOK_NAMES = { pixel: "pixel art", real: "realistic", ascii: "ASCII" }, INK_NAMES = Object.keys(INKS);
const mod = (a, n) => ((a % n) + n) % n;

const HELP = `usage: tinysanta [scene] [options]

Christmas in your terminal: snow, Santa, a fire and carols.

scene:            menu (default), tour, greet, ${IDS.join(", ")}
  --look STYLE    ${LOOKS.join(", ")}
  --ink COLOR     ascii look only: ${INK_NAMES.join(", ")}
  --name TEXT     put a name under the greeting
  --message TEXT  replace the greeting
  --song ID       ${SONG_IDS.join(", ")}
  --mute          start without music
  --snow LEVEL    ${LEVELS.join(", ")}
  --fps N         frames per second (default 20)
  --color MODE    auto, true, 256
  --seconds N     exit after this long
  --version, -h, --help`;

function parseArgs(argv) {
  const a = { scene: "menu", name: "", message: "", song: "jingle", snow: "normal", look: "pixel", ink: "color", color: "auto", mute: false, fps: 20, seconds: 0 };
  const allowed = { song: SONG_IDS, snow: LEVELS, look: LOOKS, ink: INK_NAMES, color: ["auto", "true", "256"] };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "-h" || argv[i] === "--help") return { help: true };
    if (argv[i] === "--version") return { version: true };
    if (argv[i] === "--mute") { a.mute = true; continue; }
    if (!argv[i].startsWith("--")) {
      if (!["menu", "tour", "greet", ...IDS].includes(argv[i])) throw new Error(`unknown scene "${argv[i]}"`);
      a.scene = argv[i];
      continue;
    }
    const eq = argv[i].indexOf("="), key = argv[i].slice(2, eq < 0 ? undefined : eq);
    if (!(key in a) || key === "scene") throw new Error(`unknown option --${key}`);
    const v = eq < 0 ? argv[++i] : argv[i].slice(eq + 1);
    if (v === undefined) throw new Error(`--${key} needs a value`);
    if (allowed[key] && !allowed[key].includes(v)) throw new Error(`--${key} must be one of: ${allowed[key].join(", ")}`);
    a[key] = typeof a[key] === "number" ? Number(v) : v;
    if (Number.isNaN(a[key])) throw new Error(`--${key} needs a number`);
  }
  a.fps = Math.max(5, Math.min(60, a.fps));
  return a;
}
const useTruecolor = (a) => a.color === "true" || (a.color === "auto" && truecolor());

function makeScene(i, cols, rows, opts) {
  if (opts.look === "real") return new RealScene(IDS[i], cols, rows, opts);
  if (opts.look === "ascii") return new AsciiScene(IDS[i], cols, rows, opts);
  return new SCENES[i].make(cols, rows, opts);
}

class App {
  constructor(args) {
    this.opts = { name: args.name, message: args.message || greeting(), snow: args.snow, look: args.look, ink: args.ink };
    this.fps = args.fps; this.limit = args.seconds;
    this.player = new Player(!args.mute, SONG_IDS.indexOf(args.song));
    this.menu = args.scene === "menu"; this.tour = args.scene === "tour";
    this.at = Math.max(0, IDS.indexOf(args.scene));
    this.pick = 0;
    this.items = [...SCENES.map((s) => s.title), "Grand tour", "Look", "Song", "Music", "Snow", "Quit"];
    this.hud = true; this.done = false; this.shown = 0; this.t = 0; this.cache = {};
    this.renderer = new Renderer(useTruecolor(args));
  }
  scene() {
    return this.cache[this.at] || (this.cache[this.at] = makeScene(this.at, this.cv.cols, this.cv.rows, this.opts));
  }
  resize(cols, rows) { this.cv = new Canvas(cols, rows, this.opts.look === "real" ? 2 : 1); this.cache = {}; this.renderer.reset(); }
  setLook(step) {
    this.opts.look = LOOKS[mod(LOOKS.indexOf(this.opts.look) + step, LOOKS.length)];
    this.resize(this.cv.cols, this.cv.rows);
  }
  setSnow(step) {
    this.opts.snow = LEVELS[mod(LEVELS.indexOf(this.opts.snow) + step, 3)];
    for (const s of Object.values(this.cache)) s.snow.resize(SNOW[this.opts.snow]);
  }
  go(i) { this.at = mod(i, SCENES.length); this.shown = 0; this.menu = false; }
  key(k) {
    if (k === "q") this.done = true;
    else if (k === "m") this.player.toggle();
    else if (k === "n") this.player.skip();
    else if (k === "s") this.setSnow(1);
    else if (k === "v") this.setLook(1);
    else if (k === "c" && this.opts.look === "ascii") this.opts.ink = INK_NAMES[(INK_NAMES.indexOf(this.opts.ink) + 1) % INK_NAMES.length];
    else if ("1234".includes(k)) { this.tour = false; this.go(Number(k) - 1); }
    else if (this.menu) this.menuKey(k);
    else if (k === "left" || k === "right") this.go(this.at + (k === "right" ? 1 : -1));
    else if (k === "h") this.hud = !this.hud;
    else if (k === "esc" || k === "enter") { this.menu = true; this.tour = false; this.pick = this.at; }
  }
  menuKey(k) {
    const label = this.items[this.pick];
    if (k === "up" || k === "down") {
      this.pick = mod(this.pick + (k === "down" ? 1 : -1), this.items.length);
      if (this.pick < SCENES.length) this.at = this.pick;
    } else if (k === "esc") this.done = true;
    else if (["enter", "space", "left", "right"].includes(k)) {
      const step = k === "left" ? -1 : 1;
      if (label === "Look") this.setLook(step);
      else if (label === "Song") this.player.skip(step);
      else if (label === "Music") this.player.toggle();
      else if (label === "Snow") this.setSnow(step);
      else if (k === "enter" || k === "space") {
        if (label === "Quit") this.done = true;
        else if (label === "Grand tour") { this.tour = true; this.go(0); } else this.go(this.pick);
      }
    }
  }
  draw(dt) {
    const cv = this.cv;
    cv.clearText();
    if (cv.cols < MIN_COLS || cv.rows < MIN_ROWS) {
      cv.buf.fill(0x0a1030);
      ["Santa needs more room!", `Resize to ${MIN_COLS}x${MIN_ROWS} or more.`].forEach((s, i) =>
        cv.label(Math.max(0, (cv.cols - s.length) >> 1), (cv.rows >> 1) - 1 + i, s, GOLD, false, 0x0a1030));
      return;
    }
    if (this.tour && this.shown > TOUR_SECONDS) this.go(this.at + 1);
    this.shown += dt;
    this.scene().draw(cv, this.t, Math.min(dt, 0.1));
    if (this.menu) this.drawMenu();
    else if (this.hud) this.drawHud();
  }
  musicStatus() {
    const p = this.player;
    if (p.state === "silent") return "no sound player found";
    if (!p.on) return "off";
    return p.state === "tuning" ? "tuning up..." : "on";
  }
  drawHud() {
    const cv = this.cv, p = this.player, line = p.lyric(), last = cv.rows - 1;
    if (line) {
      const [sung, rest] = line, x = (cv.cols - sung.length - rest.length) >> 1;
      cv.label(x - 2, cv.rows - 3, "  " + sung, GOLD, true);
      cv.label(x + sung.length, cv.rows - 3, rest + "  ", WHITE);
    }
    const left = ` ${SCENES[this.at].title}${this.tour ? "  (tour)" : ""}`, st = this.musicStatus();
    const song = st === "on" ? p.song.title : `${p.song.title}: ${st}`;
    const help = cv.cols < 118 ? "arrows  v look  n song  esc menu  q quit"
      : `arrows scene  v look  n song  m mute  ${this.opts.look === "ascii" ? "c ink" : "s snow"}  esc menu  q quit`;
    cv.label(0, last, " ".repeat(cv.cols), WHITE, false, BAR);
    cv.label(0, last, left, GOLD, true, BAR);
    cv.label(cv.cols - help.length - 1, last, help, DIM, false, BAR);
    if (cv.cols - left.length - help.length - 4 >= song.length) cv.label(left.length + 2, last, song, WHITE, false, BAR);
  }
  drawMenu() {
    const cv = this.cv, p = this.player, big = cv.rows >= 24, sx = cv.sx, plain = this.opts.look === "ascii", ink = plain ? 0x05070c : 0x10142e;
    const w = 42, h = this.items.length + (big ? 9 : 4);
    const x = (cv.cols - w) >> 1, y = Math.max(0, (cv.rows - h) >> 1);
    const candy = (i) => ((i >> 1) % 2 ? 0xd8323a : WHITE);
    for (let r = y; r < y + h; r++) { // clear any text the scene put here
      const line = cv.text.get(r);
      if (line) for (let c = x; c < x + w; c++) line.delete(c);
    }
    cv.rect(x * sx, y * 2, w * sx, h * 2, ink);
    const edge = (c, r2, i, ch) => { // candy cane border
      if (plain) cv.label(c, r2 >> 1, ch, candy(i), true, ink);
      else cv.rect(c * sx, r2, sx, 1, candy(i));
    };
    for (let i = 0; i < w; i++) { edge(x + i, y * 2, i, "="); edge(x + i, (y + h) * 2 - 1, i, "="); }
    for (let i = 0; i < h * 2; i++) { edge(x, y * 2 + i, i, "|"); edge(x + w - 1, y * 2 + i, i, "|"); }
    let row = y + 1;
    if (big) {
      if (sx === 2 || plain) cv.label(x + ((w - 17) >> 1), y + 3, "T I N Y S A N T A", GOLD, true, ink);
      else cv.words("TINYSANTA", x + ((w - wordsWidth("TINYSANTA")) >> 1), y * 2 + 4, GOLD, 1, 0x8a2030);
      const s = "Christmas in your terminal";
      cv.label(x + ((w - s.length) >> 1), y + 5, s, DIM, false, ink);
      row = y + 7;
    }
    const extra = { Look: LOOK_NAMES[this.opts.look], Song: p.song.title, Music: this.musicStatus(), Snow: this.opts.snow };
    this.items.forEach((item, i) => {
      const on = i === this.pick;
      let text = `  ${on ? ">" : " "}  ${item}`;
      if (item in extra) text = `${text.padEnd(14)}< ${extra[item]} >`;
      cv.label(x + 2, row + i, text.padEnd(w - 4).slice(0, w - 4), on ? WHITE : DIM, on, on ? 0xa8283a : ink);
    });
    const s = "up/down choose   enter open   q quit";
    cv.label(x + ((w - s.length) >> 1), y + h - 2, s, 0x7f8bb5, false, ink);
  }
  run() {
    const { stdin, stdout } = process;
    let open = true;
    const close = () => {
      if (!open) return;
      open = false;
      this.player.stop();
      try { stdin.setRawMode(false); stdout.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l"); } catch { /* terminal is gone */ }
    };
    process.on("exit", close);
    process.on("SIGTERM", () => process.exit(143));
    process.on("SIGHUP", () => process.exit(129));
    process.on("SIGINT", () => process.exit(130));
    stdin.setRawMode(true);
    stdin.resume();
    stdin.on("data", (d) => parseKeys(d.toString("utf8")).forEach((k) => this.key(k)));
    stdin.on("end", () => process.exit(0));
    stdout.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J");
    this.resize(stdout.columns || 80, stdout.rows || 24);
    const start = performanceNow();
    let last = start;
    const tick = () => {
      const now = performanceNow(), dt = now - last;
      last = now;
      if (this.done || (this.limit && now - start >= this.limit)) return process.exit(0);
      this.t += Math.min(dt, 0.1);
      const cols = stdout.columns || 80, rows = stdout.rows || 24;
      if (cols !== this.cv.cols || rows !== this.cv.rows) { this.resize(cols, rows); stdout.write("\x1b[0m\x1b[2J"); }
      this.player.update(dt);
      this.draw(dt);
      const out = this.renderer.frame(this.cv);
      const next = () => setTimeout(tick, Math.max(1, 1000 / this.fps - (performanceNow() - now) * 1000));
      if (!out || stdout.write("\x1b[?2026h" + out + "\x1b[?2026l")) next();
      else stdout.once("drain", next);
    };
    tick();
  }
}
const performanceNow = () => Number(process.hrtime.bigint()) / 1e9;

/** One still picture, printed inline. Made for shell startup files. */
function greet(args) {
  const message = args.message || greeting();
  if (!process.stdout.isTTY) {
    const nice = message.toLowerCase().replace(/(^|\s)\S/g, (c) => c.toUpperCase());
    console.log(`${nice}${args.name ? `, ${args.name}` : ""}!`);
    return;
  }
  const cols = Math.max(46, Math.min((process.stdout.columns || 80) - 1, 100)), cv = new Canvas(cols, 22, args.look === "real" ? 2 : 1);
  const i = cols > 70 ? Math.trunc(Date.now() / 1000) % 2 : 0;
  makeScene(i, cols, 22, { name: args.name, message, snow: args.snow, look: args.look, ink: args.ink }).draw(cv, 2.4 + Math.random(), 0.05);
  process.stdout.write(new Renderer(useTruecolor(args)).frame(cv, true));
}

function main(argv) {
  let args;
  try { args = parseArgs(argv); } catch (e) { console.error(`tinysanta: ${e.message}\nTry: tinysanta --help`); process.exitCode = 2; return; }
  if (args.help) return console.log(HELP);
  if (args.version) return console.log(`tinysanta ${version}`);
  if (args.scene === "greet") return greet(args);
  if (!process.stdin.isTTY || !process.stdout.isTTY) {
    console.error("tinysanta needs an interactive terminal. For plain output try: tinysanta greet");
    process.exitCode = 1;
    return;
  }
  new App(args).run();
}
module.exports = { main, parseArgs, App, greeting };
