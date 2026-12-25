"""Turn path-traced floats (scripts/render_real.cpp) into the small files the packages ship.

python scripts/build_real.py <folder with s0.f .. s5.f> <width> <height>
Needs numpy and Pillow. Players need neither: files are zlib + row deltas.
"""
import json, struct, sys, zlib
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IDS = {0: "village", 1: "tree", 2: "fireplace", 3: "aurora"}
OUT_W, OUT_H = 320, 180


def denoise(c, n, z, sigma):
    """Edge-aware blur guided by normals and depth, after removing fireflies."""
    pad = np.pad(c, ((1, 1), (1, 1), (0, 0)), "edge")
    near = np.stack([pad[1 + dy:pad.shape[0] - 1 + dy, 1 + dx:pad.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
    c = np.minimum(c, np.median(near, 0) * 2.5 + 0.03)
    for step in (1, 2, 4):
        tot, wsum = np.zeros_like(c), np.zeros(c.shape[:2] + (1,))
        lum = np.sqrt(c.mean(-1, keepdims=True))
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                r = lambda a: np.roll(a, (dy * step, dx * step), (0, 1))
                w = np.exp(-(dx * dx + dy * dy) / 3 - ((n - r(n)) ** 2).sum(-1, keepdims=True) / 0.05
                           - ((z - r(z)) / (0.02 * z + 0.05)) ** 2 - ((lum - r(lum)) / (sigma / step)) ** 2)
                tot += w * r(c); wsum += w
        c = tot / wsum
    return c


def shrink(a, w, h):
    return np.stack([np.asarray(Image.fromarray(a[..., i].astype("f4")).resize((w, h), Image.BOX)) for i in range(a.shape[-1])], -1)


def enc(lin):
    return np.round(255 * np.sqrt(np.clip(lin, 0, 4) / 4)).astype("u1")


def pack(path, head, planes):
    body = b""
    for p in planes:
        d = p.astype("i2").copy()
        d[:, 1:] -= p[:, :-1].astype("i2")
        body += (d & 255).astype("u1").tobytes()
    j = json.dumps(head, separators=(",", ":")).encode()
    data = zlib.compress(struct.pack("<I", len(j)) + j + body, 9)
    for root in ("python/src/tinysanta", "node/src"):
        (ROOT / root / "real").mkdir(exist_ok=True)
        (ROOT / root / "real" / path).write_bytes(data)
    print(path, len(data) // 1024, "KB")


def main(folder, w, h):
    for i, name in IDS.items():
        a = np.fromfile(f"{folder}/s{i}.f", "<f4").reshape(h, w, 11).astype("f8")
        z, n = a[..., 8:9], a[..., 9:11]
        base, light = (denoise(a[..., k:k + 3], n, z, s) for k, s in ((0, 0.10), (3, 0.16)))
        base, light = enc(shrink(base, OUT_W, OUT_H)), enc(shrink(light, OUT_W, OUT_H))
        extra = np.round(255 * shrink(a[..., 6:8], OUT_W, OUT_H)).astype("u1")
        depth = np.round(np.clip(np.log2(1 + shrink(z, OUT_W, OUT_H)) * 30, 0, 255)).astype("u1") // 4 * 4
        bulbs = []
        try:
            for ln in open(f"{folder}/s{i}.f.bulbs"):
                x, y, k = ln.split()
                if 0 < float(x) < 1 and 0 < float(y) < 1:
                    bulbs.append([round(float(x), 4), round(float(y), 4), int(k)])
        except FileNotFoundError:
            pass
        pack(name + ".bin", {"w": OUT_W, "h": OUT_H, "bulbs": bulbs},
             [base[..., c] for c in range(3)] + [light[..., c] for c in range(3)] + [extra[..., 0], extra[..., 1], depth[..., 0]])
    planes, box = [], None
    for i in (4, 5):
        a = np.fromfile(f"{folder}/s{i}.f", "<f4").reshape(65, 260, 11)
        rgb, alpha = enc((a[..., :3] + a[..., 3:6]) * 0.75), np.round(255 * (1 - a[..., 6])).astype("u1")
        planes += [rgb[..., 0], rgb[..., 1], rgb[..., 2], alpha]
    m = np.maximum(planes[3], planes[7]) > 20
    ys, xs = np.where(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    planes = [p[y0:y1, x0:x1] for p in planes]
    pack("sleigh.bin", {"w": int(x1 - x0), "h": int(y1 - y0)}, planes)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
