# tinysanta

![tinysanta in realistic, pixel and ASCII looks](https://raw.githubusercontent.com/Dark-Knight499/tiny-santa/main/docs/preview.gif)

**Christmas in your terminal.** Falling snow, Santa's sleigh over a village, a big glowing tree,
a crackling fireplace and northern lights, with sing-along carols.

Three looks: **pixel art**, **realistic** (path-traced moonlight, firelight and snow) and pure **ASCII**.

One command, no setup, no dependencies. Works on Linux, macOS and Windows 10/11.

## Run it

| You have | Try it once | Install it |
|---|---|---|
| Python 3.8+ | `uvx tinysanta` or `pipx run tinysanta` | `pip install tinysanta` |
| Node 16+ | `npx tinysanta` | `npm install -g tinysanta` |

Both packages draw the same scenes and play the same songs. If you install both, whichever comes first
on your PATH runs.

## What you can do

```
tinysanta                      the menu (arrow keys, enter)
tinysanta tour                 all four scenes, 30 seconds each
tinysanta village              or: tree, fireplace, aurora
tinysanta --look real          or: ascii, pixel
tinysanta --look ascii --ink green
                               an old green-screen terminal (or amber)
tinysanta --name Priya         put a name under the greeting
tinysanta --message "HO HO HO" your own greeting
tinysanta --song silent        jingle, deck, silent, joy, hark, faithful,
                               noel, merry, tannenbaum, wenceslas
tinysanta --snow blizzard      light, normal, blizzard
tinysanta --mute
```

Inside: `left/right` or `1-4` change scene, `v` change look, `c` change the ASCII screen colour, `n` next song, `m` mute, `s` snow, `h` hide the bar,
`esc` menu, `q` quit.

## A card every time you open a terminal

`tinysanta greet` prints one still picture and exits.

- bash or zsh: add `tinysanta greet` to `~/.bashrc` or `~/.zshrc`
- PowerShell: add `tinysanta greet` to the file that `$PROFILE` names

A program can't paint behind another program in the same terminal, so for a live backdrop
run `tinysanta tour` in a split pane or a second tab next to your work.

## If something looks off

- **Dull or banded colours:** the terminal didn't announce 24-bit colour. Try `--color true`.
- **"no sound player found" on Linux:** install one of `pipewire-bin`, `pulseaudio-utils`, `alsa-utils` or `ffmpeg`.
- **Windows:** Windows Terminal looks best. The old console window works on Windows 10 and later.
- **Laggy over SSH:** try `--fps 10` or `--look ascii`, which sends the least data. Sound plays on the machine that runs tinysanta.

## How it works

Each character cell shows `▀` with its own foreground and background colour, which gives two square
pixels per cell. A small engine blends sprites, glows and particles into a pixel buffer, and the renderer
sends only the cells that changed. The realistic look is rendered
offline by a small path tracer, stored as separate moonlight and lamplight layers, and mixed live so the light
really flickers; quarter blocks give it twice the horizontal detail. The ASCII look is hand-drawn and uses
only keyboard characters. Songs are stored as notes, turned into audio on first play and cached.

```
shared/assets.json        sprites, pixel font and songs, used by both packages
scripts/build_assets.py   edit pixel art and music here, then run it
scripts/ascii_art.py      the ASCII drawings
scripts/render_real.cpp   the path tracer; scripts/build_real.py packs its output
python/                   the PyPI package
node/                     the npm package
```

## Develop and release

```bash
cd python && PYTHONPATH=src python -m unittest discover tests
cd node && npm test
```

To release, raise the version in `python/src/tinysanta/__init__.py` and `node/package.json`, then:

```bash
cd python && python -m pip install build twine && python -m build && python -m twine upload dist/*
cd node && npm login && npm publish
```

MIT licensed. The melodies and words are traditional and in the public domain; the pixel art is original.
