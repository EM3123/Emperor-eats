#!/usr/bin/env python3
"""Tests for ascii_engine.py. Run: python3 test_ascii_engine.py [photo.png]

Each test prints its measured value so the numbers can be read, not just pass/fail.
"""

import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ascii_engine as ae  # noqa: E402

RESULTS = []


def check(name, ok, detail):
    RESULTS.append((name, ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def synthetic_gradient(w=640, h=360):
    """A horizontal grey gradient with a bright disc: tone plus a clear edge."""
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for x in range(w):
        v = int(255 * x / (w - 1))
        d.line([(x, 0), (x, h)], fill=(v, v, v))
    d.ellipse([w * 0.4, h * 0.3, w * 0.6, h * 0.7], fill=(20, 20, 20))
    return im


def load_photo(path):
    if path and os.path.exists(path):
        return Image.open(path).convert("RGB"), os.path.basename(path)
    return synthetic_gradient(), "synthetic gradient"


def main():
    photo_path = sys.argv[1] if len(sys.argv) > 1 else None
    photo, label = load_photo(photo_path)
    print(f"Source: {label}, {photo.size[0]}x{photo.size[1]}")
    cw, ch = 10, 17
    atlas = ae.build_atlas(cw, ch)

    # 1. The ramp is 32 levels, starts with a space, and ink rises with level.
    ink = np.array(atlas.inks)
    check("atlas has 32 levels", len(atlas.chars) == 32, f"{len(atlas.chars)} levels")
    check("level 0 is a space", atlas.chars[0] == " ", repr(atlas.chars[0]))
    check("ink is non-decreasing", bool(np.all(np.diff(ink) >= -1e-9)),
          f"min step {np.diff(ink).min():.4f}")
    check("ink spans 0..1", abs(ink[0]) < 1e-9 and abs(ink[-1] - 1) < 1e-9,
          f"first {ink[0]:.3f}, last {ink[-1]:.3f}")
    distinct = len(set(atlas.chars))
    check("levels use distinct glyphs", distinct >= 24, f"{distinct} distinct of 32")

    # 2. The character set is the recovered ramp: 70 glyphs, all unique.
    #    (Counted from ztryfu's atlas constant; an earlier guess of 92 was wrong.)
    check("ramp set has 70 unique glyphs",
          len(set(ae.RAMP_SET)) == len(ae.RAMP_SET) == 70,
          f"{len(ae.RAMP_SET)} chars, {len(set(ae.RAMP_SET))} unique")

    # 3. Output keeps the source aspect ratio (cell is ~0.6 wide : tall).
    out = ae.render_frame(photo, atlas, 120)
    src_ar = photo.size[0] / photo.size[1]
    out_ar = out.size[0] / out.size[1]
    rel = abs(out_ar - src_ar) / src_ar
    check("output aspect matches source (within 3%)", rel < 0.03,
          f"source {src_ar:.3f}, output {out_ar:.3f}, error {rel * 100:.2f}%")

    # 4. Tone fidelity: the chosen glyph ink tracks the source cell brightness.
    idx, lv = ae.levels_grid(photo, atlas, 120)
    chosen_ink = ink[idx]
    corr = float(np.corrcoef(lv.ravel(), chosen_ink.ravel())[0, 1])
    check("glyph ink tracks cell brightness (r >= 0.97)", corr >= 0.97, f"r = {corr:.4f}")

    # 5. Dither stability: ordered dither is identical frame to frame on a static image.
    a0 = np.asarray(ae.render_frame(photo, atlas, 120, dither="bayer", frame=0), dtype=np.int16)
    a5 = np.asarray(ae.render_frame(photo, atlas, 120, dither="bayer", frame=5), dtype=np.int16)
    check("bayer dither is frame-stable (identical frames)", np.array_equal(a0, a5),
          f"max pixel diff {np.abs(a0 - a5).max()}")

    # 6. Hash jitter shimmers: frames change, but only some cells.
    h0 = ae.levels_grid(photo, atlas, 120)[0]
    hashed = []
    for f in (0, 1):
        im = ae.render_frame(photo, atlas, 120, dither="hash", frame=f)
        hashed.append(np.asarray(im, dtype=np.int16))
    changed = float(np.mean(np.any(hashed[0] != hashed[1], axis=2)))
    check("hash dither shimmers (some pixels change, not all)", 0.02 < changed < 0.95,
          f"{changed * 100:.1f}% of pixels change between frames")

    # 7. Edge mode: a sharp edge produces directional glyphs.
    shape = Image.new("RGB", (400, 240), (250, 250, 250))
    ImageDraw.Draw(shape).rectangle([120, 60, 280, 180], fill=(10, 10, 10))
    im_e = ae.render_frame(shape, atlas, 80, edges=True, edge_threshold=0.2)
    # Re-run the edge pass to read the glyphs it chose.
    w, h = shape.size
    _, rows = ae.grid_for(w, h, 80, cw, ch)
    small = shape.convert("RGB").resize((80, rows), Image.BOX)
    big = shape.convert("L").filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(1.0))
    big = big.resize((80 * 4, rows * 4), Image.BOX)
    mag, ang = ae._sobel_edges(np.asarray(big, dtype=np.float64) / 255.0)
    magc = mag.reshape(rows, 4, 80, 4).mean(axis=(1, 3))
    glyphs = {ae._edge_glyph(ang.reshape(rows, 4, 80, 4)[y, 2, x, 2])
              for y in range(rows) for x in range(80) if magc[y, x] > 0.2}
    check("edge mode yields directional glyphs", len(glyphs) >= 2 and glyphs <= set("/\\|_"),
          f"glyphs found: {''.join(sorted(glyphs))}")

    # 7b. Output dimensions are even, so the frames encode to H.264 (yuv420p).
    check("output size is even (for H.264)", out.size[0] % 2 == 0 and out.size[1] % 2 == 0,
          f"{out.size[0]}x{out.size[1]}")

    # 8. Colour mode keeps the output the same size and changes the colours.
    c_out = ae.render_frame(photo, atlas, 120, color=True)
    check("colour mode renders at the same size", c_out.size == out.size, f"{c_out.size}")

    # 9. Reveal sweep: revealed cells rise from none to all, monotonically.
    rows_r = ae.grid_for(photo.size[0], photo.size[1], 120, cw, ch)[1]
    counts = [int(ae.reveal_mask(rows_r, 120, cw, ch, r).sum()) for r in np.linspace(0, 1, 9)]
    mono = all(b >= a for a, b in zip(counts, counts[1:]))
    check("reveal sweep grows monotonically, none at 0, all at 1",
          mono and counts[0] == 0 and counts[-1] == rows_r * 120,
          f"cells revealed: {counts[0]} -> {counts[-1]} of {rows_r * 120}")

    # 10. The reveal starts at the origin: the centre cell shows before a corner does.
    m = ae.reveal_mask(rows_r, 120, cw, ch, 0.15, origin=(0.5, 0.5))
    check("sweep starts from the origin, not a corner",
          bool(m[rows_r // 2, 60]) and not bool(m[0, 0]),
          f"centre revealed={bool(m[rows_r // 2, 60])}, corner revealed={bool(m[0, 0])}")

    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
