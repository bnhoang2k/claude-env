#!/usr/bin/env python3
"""Cut a view sheet into one picture per view, and measure whether the views can be the same object.

usage: python3 sheet.py SHEET --out DIR [--grid 2x2] [--views front,left,back,right]

--grid is columns x rows. --views names the cells, left to right, top row first. A 3x2 sheet for Blender is
  --grid 3x2 --views front,right,back,top,corner,detail

With no perspective, the back outline is the front outline mirrored, and the right is the left mirrored. All side
views have one height. The top view is as wide as the front, and as deep as the side is wide. The script measures
those four facts. It reads a cast shadow, a wall behind the object or a glow as part of the object, so a `look` line on such a
sheet can be a false alarm. It cannot see a leg drawn near the camera in both the front and the back: look for that yourself.

Exit 0: no mismatch measured. Exit 1: at least one `look` line. Exit 2: wrong use. Exit 3: Pillow or numpy is missing.
"""
import argparse
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image
except ImportError as e:
    print(f"needs {'numpy' if 'numpy' in str(e) else 'Pillow'}: python3 -m pip install numpy Pillow")
    sys.exit(3)

OUTLINE = 0.75  # share of the two outlines that must overlap: six drawn sheets whose objects were accepted scored 78% to 98%
TWICE = 0.05    # an opposite view that fits this much better without mirroring is the same side drawn twice
SIZE = 0.05     # two lengths that should match may differ by this share
STEP = 40       # how far a pixel's colour (0 to 255) must be from the background to count as the object
LINE = 0.015    # share of a cell cut off at each edge before measuring
FULL = 2000     # px: a sheet narrower than this is most likely a screen copy, not the full-size file


def outline(im):
    """The object's shape in one cell: what differs clearly from the plain background, less specks and corners."""
    lines = round(im.width * LINE), round(im.height * LINE)  # the drawn line between two cells is not the object
    im = im.crop((lines[0], lines[1], im.width - lines[0], im.height - lines[1]))
    a = np.asarray(im.convert("RGB").resize((400, round(400 * im.height / im.width))), int)
    h, w, _ = a.shape
    ring = np.ones((h, w), bool)
    ring[h // 12:-(h // 12), w // 12:-(w // 12)] = False
    far = np.abs(a - np.median(a[ring], axis=0)).max(-1) > STEP
    pieces, left = [], far.copy()
    for start in zip(*np.where(far)):
        if not left[start]:
            continue
        left[start], todo, piece = False, [start], []
        while todo:
            y, x = todo.pop()
            piece.append((y, x))
            for q in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= q[0] < h and 0 <= q[1] < w and left[q]:
                    left[q] = False
                    todo.append(q)
        pieces.append(np.array(piece))
    corner = lambda p: any(abs(p - c).sum(1).min() < 3 for c in ((0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)))
    pieces = [p for p in pieces if not corner(p)]
    if not pieces:
        return None
    big = max(map(len, pieces))
    y, x = np.concatenate([p for p in pieces if len(p) > big * .05]).T
    mask = np.zeros((h, w), bool)
    mask[y, x] = True
    cut = y.min() <= 1 or x.min() <= 1 or y.max() >= h - 2 or x.max() >= w - 2
    return mask[y.min():y.max() + 1, x.min():x.max() + 1], cut


def overlap(a, b):
    """Shared area over joint area, at the same scale, for the best small shift."""
    h, w = max(a.shape[0], b.shape[0]) + 20, max(a.shape[1], b.shape[1]) + 20

    def put(m, dx=0, dy=0):
        o = np.zeros((h, w), bool)
        y, x = (h - m.shape[0]) // 2 + dy, (w - m.shape[1]) // 2 + dx
        o[y:y + m.shape[0], x:x + m.shape[1]] = m
        return o
    base = put(a)
    return max((base & s).sum() / (base | s).sum() for dx in range(-8, 9, 2) for dy in range(-8, 9, 2) for s in [put(b, dx, dy)])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("sheet", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--grid", default="2x2")
    p.add_argument("--views", default="front,left,back,right")
    o = p.parse_args()
    try:
        cols, rows = (int(n) for n in o.grid.split("x"))
    except ValueError:
        p.error("--grid is columns x rows, like 2x2 or 3x2")
    names = o.views.split(",")
    if len(names) != cols * rows or len(set(names)) != len(names):
        p.error(f"--views needs {cols * rows} different names for a {o.grid} grid")
    im = Image.open(o.sheet).convert("RGB")
    o.out.mkdir(parents=True, exist_ok=True)
    w, h = im.width // cols, im.height // rows
    print(f"sheet {im.width} x {im.height}, each view {w} x {h}")
    bad = im.width < FULL
    if bad:
        print(f"look: the sheet is under {FULL} px wide, so it is most likely a screen copy. Download the full-size file")
    shape = {}
    for k, name in enumerate(names):
        cell = im.crop((k % cols * w, k // cols * h, (k % cols + 1) * w, (k // cols + 1) * h))
        cell.save(o.out / f"{name}.png")
        if name in ("front", "left", "back", "right", "top"):
            got = outline(cell)
            if got is None:
                print(f"look: no object found in {name}")
                bad = True
                continue
            shape[name], cut = got
            if cut:
                print(f"look: {name} touches the edge of its cell")
                bad = True

    def say(ok, text):
        nonlocal bad
        bad |= not ok
        print(("ok: " if ok else "look: ") + text)

    for a, b in (("front", "back"), ("left", "right")):
        if a in shape and b in shape:
            v = overlap(shape[a], shape[b][:, ::-1])
            plain = overlap(shape[a], shape[b])
            if plain >= OUTLINE and plain > v + TWICE:
                say(False, f"{b} looks like {a} drawn twice: it fits {plain:.0%} as it is and {v:.0%} mirrored")
            else:
                say(v >= OUTLINE, f"{b} mirrored covers {v:.0%} of {a} (want {OUTLINE:.0%} or more)")
    sides = [n for n in ("front", "left", "back", "right") if n in shape]
    if len(sides) > 1:
        hs = [shape[n].shape[0] for n in sides]
        say(max(hs) / min(hs) - 1 <= SIZE, f"heights of {', '.join(sides)} differ by {max(hs) / min(hs) - 1:.0%} (want {SIZE:.0%} or less)")
    side = next((n for n in ("left", "right") if n in shape), None)
    if "top" in shape:
        pairs = [("front", 1, "width")] + ([(side, 0, "depth")] if side else [])
        for n, axis, what in pairs:
            if n in shape:
                a, b = shape["top"].shape[axis], shape[n].shape[1]
                say(max(a, b) / min(a, b) - 1 <= SIZE, f"{what} in top and in {n} differ by {max(a, b) / min(a, b) - 1:.0%} (want {SIZE:.0%} or less)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
