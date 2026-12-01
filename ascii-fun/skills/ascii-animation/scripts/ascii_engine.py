#!/usr/bin/env python3
"""ASCII image engine, built from the processes shown by ASCII Magic and ztryfu.

Pipeline (one still image or one video frame):
  1. Atlas: measure the ink (alpha sum) of each candidate character in the
     actual font, sort by ink, and pick N levels evenly spaced in ink.
     Level 0 is always a space. The ramp comes from the font, not from a guess.
  2. Grid: choose cols and rows so each cell is cell_w x cell_h pixels with
     cell_w / cell_h ~= 0.6 (monospace glyphs are about twice as tall as wide),
     and resample the source to the grid with an area average per cell.
  3. Tone: luminance with perceptual weights (0.299, 0.587, 0.114), then
     contrast and gamma, giving a level value in [0, 1].
  4. Dither: how the level becomes a level index:
       "none"  round to the nearest level
       "bayer" ordered 4x4 threshold (static, no shimmer between frames)
       "hash"  per-cell random jitter that changes with the frame (shimmer)
  5. Edges (optional): Sobel gradient on a blurred grey image; strong edge
     cells are replaced by a directional glyph (/ \\ | _).
  6. Colour: none (mono on dark) or per-cell mean colour, hue kept.

Only Pillow and numpy are needed. Run test_ascii_engine.py to check it.
"""

from __future__ import annotations

import dataclasses
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# The ramp character set recovered from ztryfu's atlas code, light to dark.
RAMP_SET = " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]

BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16.0


def find_font(path: str | None = None) -> str:
    for p in ([path] if path else []) + FONT_CANDIDATES:
        if p and os.path.exists(p):
            return p
    raise FileNotFoundError("No monospace font found; pass font_path.")


@dataclasses.dataclass
class Atlas:
    chars: list[str]          # levels 0..N-1, level 0 is a space
    inks: list[float]         # measured ink per level (0..1 of max)
    cell_w: int
    cell_h: int
    font_size: int


def build_atlas(cell_w: int, cell_h: int, font_path: str | None = None,
                levels: int = 32, charset: str = RAMP_SET) -> Atlas:
    """Measure ink for every character and pick `levels` evenly spaced ink targets."""
    path = find_font(font_path)
    # Largest font size where the widest glyph still fits the cell.
    size = max(6, int(cell_h * 0.9))
    while size > 6:
        font = ImageFont.truetype(path, size)
        bbox = font.getbbox("M", anchor="mm")
        if (bbox[2] - bbox[0]) <= cell_w * 0.95 and (bbox[3] - bbox[1]) <= cell_h * 0.95:
            break
        size -= 1
    font = ImageFont.truetype(path, size)

    def ink(ch: str) -> float:
        im = Image.new("L", (cell_w, cell_h), 0)
        ImageDraw.Draw(im).text((cell_w / 2, cell_h / 2), ch, font=font, fill=255, anchor="mm")
        return float(np.asarray(im, dtype=np.float64).sum()) / 255.0

    measured = sorted(((ch, ink(ch)) for ch in dict.fromkeys(charset)), key=lambda p: p[1])
    max_ink = measured[-1][1]
    chosen: list[tuple[str, float]] = []
    pointer = 0
    for i in range(levels):
        target = i / (levels - 1) * max_ink
        best = pointer
        for j in range(pointer, len(measured)):
            if abs(measured[j][1] - target) <= abs(measured[best][1] - target):
                best = j
            elif measured[j][1] > target:
                break
        chosen.append(measured[best])
        pointer = min(len(measured) - 1, best + 1)
    chosen[0] = (" ", 0.0)  # level 0 is always blank
    inks = [c[1] / max_ink for c in chosen]
    return Atlas(chars=[c[0] for c in chosen], inks=inks, cell_w=cell_w, cell_h=cell_h, font_size=size)


def grid_for(width: int, height: int, cols: int, cell_w: int, cell_h: int) -> tuple[int, int]:
    """Rows that keep the output's aspect ratio equal to the source's."""
    rows = round(cols * cell_w * height / (width * cell_h))
    return cols, max(1, rows)


def _sobel_edges(gray: np.ndarray):
    """Sobel gradient magnitude and angle on a float grey image (0..1)."""
    p = np.pad(gray, 1, mode="edge")
    gx = (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    gy = (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    return np.hypot(gx, gy), np.arctan2(gy, gx)


def _edge_glyph(theta: float) -> str:
    """Map a gradient angle to the glyph that draws the edge line (perpendicular to it)."""
    line = (theta + np.pi / 2) % np.pi  # direction of the edge itself, 0..pi
    if line < np.pi / 8 or line >= 7 * np.pi / 8:
        return "_"
    if line < 3 * np.pi / 8:
        return "\\"
    if line < 5 * np.pi / 8:
        return "|"
    return "/"


def reveal_mask(rows: int, cols: int, cw: int, ch: int, reveal, origin=(0.5, 0.5)) -> np.ndarray:
    """True where a cell is revealed (shows its glyph) for a nearest-first sweep.

    Distance is measured in pixels from `origin`, normalised to the farthest cell,
    so the front is round on screen. A soft band keeps the front from looking like a cut.
    """
    if reveal is None:
        return np.ones((rows, cols), dtype=bool)
    yy, xx = np.mgrid[0:rows, 0:cols]
    dx = (xx + 0.5 - origin[0] * cols) * cw
    dy = (yy + 0.5 - origin[1] * rows) * ch
    dist = np.hypot(dx, dy)
    dist = dist / max(dist.max(), 1e-6)
    return dist <= reveal * 1.08 - 0.04


def render_frame(src: Image.Image, atlas: Atlas, cols: int, *, contrast: float = 1.0,
                 gamma: float = 1.0, dither: str = "none", frame: int = 0,
                 edges: bool = False, edge_threshold: float = 0.35,
                 color: bool = False, bg=(11, 13, 18), fg=(236, 232, 220),
                 scale: float = 1.0, reveal: float | None = None,
                 origin=(0.5, 0.5)) -> Image.Image:
    """Render one image to an ASCII picture. Returns an RGB Pillow image.

    reveal (0..1, optional): transition. Cells nearest `origin` become glyphs
    first; the rest stay as flat colour blocks until the reveal reaches them,
    the nearest-first sweep ztryfu uses for its depth transition.
    """
    w, h = src.size
    _, rows = grid_for(w, h, cols, atlas.cell_w, atlas.cell_h)
    small = src.convert("RGB").resize((cols, rows), Image.BOX)   # area average per cell
    rgb = np.asarray(small, dtype=np.float64) / 255.0
    lum = rgb @ np.array([0.299, 0.587, 0.114])

    lv = np.clip((lum - 0.5) * contrast + 0.5, 0.0, 1.0) ** gamma
    n = len(atlas.chars)
    target = lv * (n - 1)
    yy, xx = np.mgrid[0:rows, 0:cols]
    if dither == "bayer":
        target = target + (BAYER4[yy % 4, xx % 4] - 0.5)
    elif dither == "hash":
        seed = (xx * 374761393 + yy * 668265263 + frame * 982451653) & 0xFFFFFF
        jitter = (seed % 1000) / 1000.0 - 0.5
        target = target + jitter * 1.5
    idx = np.clip(np.floor(target + 0.5), 0, n - 1).astype(int)
    chars = [[atlas.chars[idx[y, x]] for x in range(cols)] for y in range(rows)]

    if edges:
        big = src.convert("L").filter(ImageFilter.GaussianBlur(1.0))
        big = big.resize((cols * 4, rows * 4), Image.BOX)   # 4x4 samples per cell
        mag, ang = _sobel_edges(np.asarray(big, dtype=np.float64) / 255.0)
        mag = mag.reshape(rows, 4, cols, 4).mean(axis=(1, 3))
        strong = mag > edge_threshold
        angle_cells = ang.reshape(rows, 4, cols, 4)[:, 2, :, 2]
        for y in range(rows):
            for x in range(cols):
                if strong[y, x]:
                    chars[y][x] = _edge_glyph(angle_cells[y, x])

    cw, ch = atlas.cell_w, atlas.cell_h
    out = Image.new("RGB", (int(cols * cw * scale), int(rows * ch * scale)), bg)
    draw = ImageDraw.Draw(out)
    font = ImageFont.truetype(find_font(), max(6, int(atlas.font_size * scale)))

    show = reveal_mask(rows, cols, cw, ch, reveal, origin)
    for y in range(rows):
        for x in range(cols):
            if not show[y, x]:
                # Not revealed yet: a flat block of the cell's mean colour.
                col = tuple(int(v * 255) for v in rgb[y, x])
                draw.rectangle([x * cw * scale, y * ch * scale,
                                (x + 1) * cw * scale - 1, (y + 1) * ch * scale - 1], fill=col)
                continue
            c = chars[y][x]
            if c == " ":
                continue
            if color:
                col = tuple(int(v * 255) for v in rgb[y, x] * (0.5 + 0.8 * lv[y, x]))
            else:
                k = 0.25 + 0.75 * lv[y, x]
                col = tuple(int(bg[i] + (fg[i] - bg[i]) * k) for i in range(3))
            draw.text(((x + 0.5) * cw * scale, (y + 0.5) * ch * scale), c, font=font,
                      fill=col, anchor="mm")
    # H.264 with yuv420p needs even width and height, so trim a pixel if needed.
    w_even, h_even = out.size[0] // 2 * 2, out.size[1] // 2 * 2
    if (w_even, h_even) != out.size:
        out = out.crop((0, 0, w_even, h_even))
    return out


def levels_grid(src: Image.Image, atlas: Atlas, cols: int, **kw) -> np.ndarray:
    """Return the chosen level index per cell (used by the tests)."""
    w, h = src.size
    _, rows = grid_for(w, h, cols, atlas.cell_w, atlas.cell_h)
    small = src.convert("RGB").resize((cols, rows), Image.BOX)
    lum = np.asarray(small, dtype=np.float64) / 255.0 @ np.array([0.299, 0.587, 0.114])
    lv = np.clip((lum - 0.5) * kw.get("contrast", 1.0) + 0.5, 0, 1) ** kw.get("gamma", 1.0)
    return np.floor(lv * (len(atlas.chars) - 1) + 0.5).astype(int), lv


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image")
    p.add_argument("out")
    p.add_argument("--cols", type=int, default=120)
    p.add_argument("--cell", default="10x17", help="cell size WxH in pixels")
    p.add_argument("--dither", default="none", choices=["none", "bayer", "hash"])
    p.add_argument("--contrast", type=float, default=1.0)
    p.add_argument("--gamma", type=float, default=1.0)
    p.add_argument("--edges", action="store_true")
    p.add_argument("--color", action="store_true")
    a = p.parse_args()
    cw, ch = (int(v) for v in a.cell.lower().split("x"))
    atlas = build_atlas(cw, ch)
    img = Image.open(a.image)
    render_frame(img, atlas, a.cols, contrast=a.contrast, gamma=a.gamma, dither=a.dither,
                 edges=a.edges, color=a.color).save(a.out)
    print("wrote", a.out, "levels:", len(atlas.chars), "font:", atlas.font_size, file=sys.stderr)
