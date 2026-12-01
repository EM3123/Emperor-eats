#!/usr/bin/env python3
"""Reference renderer: a layered ASCII landscape with wind -> PNG frames -> MP4.

Layers are painted back to front: sky, drifting clouds, three hill ridges
(parallax: far layers move slowest), a wind-driven grass band, a walking
figure drawn on twos, and drifting leaves. A light dapple passes over the
ground. Everything is a pure function of time t, so frames are reproducible.

Examples:
  # quick preview at phone-ish size
  python3 render_scene.py --out build/preview --seconds 4 --cols 60 --rows 80 --size 360x640

  # 12 s, 9:16 for Reels/Shorts, with an MP4 (needs ffmpeg)
  python3 render_scene.py --out build/reel --seconds 12 --cols 72 --rows 128 \
      --size 1080x1920 --mp4 build/afternoon-wind.mp4

  # also write every frame as plain text (for a web preview)
  python3 render_scene.py --out build/txt --seconds 4 --txt build/frames.txt
"""

import argparse
import math
import os
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

# Light -> dark. Reverse it for light backgrounds if needed.
RAMP = " .:-=+*#%@"
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
ADVANCE = 0.602  # DejaVu Sans Mono advance width, in em

# Warm, muted palette: paper ground, soft greens, ochre light.
PAPER = (239, 230, 210)
PALETTE = {
    "sky": (170, 200, 212),
    "cloud": (252, 249, 240),
    "far": (158, 186, 170),
    "mid": (110, 150, 112),
    "near": (74, 114, 78),
    "grass": (96, 142, 84),
    "light": (222, 168, 84),
    "figure": (58, 50, 44),
    "leaf": (200, 126, 66),
}


def hash2(x, y, seed=0.0):
    """Cheap deterministic hash in [0, 1) (the classic shader hash)."""
    v = math.sin(x * 12.9898 + y * 78.233 + seed * 37.719) * 43758.5453
    return v - math.floor(v)


class Grid:
    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.ch = [[" "] * cols for _ in range(rows)]
        self.fg = [[PAPER] * cols for _ in range(rows)]
        self.bg = [PAPER] * rows  # one background colour per row (sky gradient)

    def put(self, x, y, ch, color):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < self.cols and 0 <= y < self.rows and ch != " ":
            self.ch[y][x] = ch
            self.fg[y][x] = color

    def shade(self, value, jitter=0.0, x=0, y=0):
        """Map a 0..1 density to a ramp character, with a little hashed grain."""
        v = value + jitter * (hash2(x, y) - 0.5)
        v = min(max(v, 0.0), 0.999)
        return RAMP[int(v * len(RAMP))]


def paint_sky(g, t):
    """Sky is a background gradient, not characters: blue at the top, paper at the horizon."""
    horizon = int(g.rows * 0.58)
    top = PALETTE["sky"]
    for y in range(horizon):
        k = (y / horizon) ** 1.4
        g.bg[y] = tuple(round(top[i] + (PAPER[i] - top[i]) * k) for i in range(3))


def paint_clouds(g, t):
    # (center row, radius x, radius y, speed in cols/s, phase in cols)
    clouds = [
        (g.rows * 0.14, 9, 2.6, 0.9, 0),
        (g.rows * 0.24, 13, 3.2, 0.55, g.cols * 0.55),
        (g.rows * 0.08, 6, 1.8, 1.3, g.cols * 0.3),
    ]
    span = g.cols + 30
    for cy, rx, ry, speed, phase in clouds:
        cx = (phase + speed * t) % span - 15
        for y in range(int(cy - ry - 1), int(cy + ry + 2)):
            for x in range(int(cx - rx - 1), int(cx + rx + 2)):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if d < 1:
                    # Dense in the middle, thinning at the edges: a soft white mass.
                    g.put(x, y, g.shade(0.9 - d * 0.5, 0.2, x, y), PALETTE["cloud"])


def paint_ridge(g, base, amp, freq, speed, phase, color, t, seed):
    """One hill layer: a sine ridge that scrolls at its own speed (parallax)."""
    for x in range(g.cols):
        u = x + speed * t
        ridge = base + amp * math.sin(freq * u + phase) + amp * 0.4 * math.sin(freq * 2.3 * u + phase * 1.7)
        top = int(round(ridge))
        for y in range(max(top, 0), g.rows):
            # Solid near the ridge line, lighter toward the ground: atmospheric depth.
            depth = (y - top) / max(g.rows - top, 1)
            density = 0.62 + 0.25 * depth
            g.put(x, y, g.shade(density, 0.12, x + seed, y), color)
    return None


def paint_grass(g, t):
    """A band of grass whose blades lean in a wind wave that travels left to right."""
    top = g.rows - 7
    for y in range(top, g.rows):
        for x in range(g.cols):
            wave = 0.5 + 0.5 * math.sin(x * 0.32 - t * 2.4 + y * 0.45)
            if wave > 0.72:
                ch = "\\"
            elif wave < 0.28:
                ch = "/"
            else:
                ch = "|" if hash2(x, y, 3.0) < 0.6 else "'"
            if hash2(x, y, 4.0) < 0.45:
                g.put(x, y, ch, PALETTE["grass"])


# Figure drawn by hand, two frames. Animate on twos: frame changes every 2 drawings.
FIGURE = [
    [" o ", "/|\\", "/ \\"],
    [" o ", "/|\\", " |\\"],
]


def paint_figure(g, t, ground_row):
    frame = FIGURE[int(t * 6) % 2]  # 6 drawings a second, shown at 12 fps
    x0 = (t * 2.6) % (g.cols + 8) - 4
    top = ground_row - len(frame) + 1
    for dy, line in enumerate(frame):
        for dx, ch in enumerate(line):
            g.put(x0 + dx, top + dy, ch, PALETTE["figure"])


def paint_leaves(g, t):
    # Each leaf falls on its own slow arc and wraps around the frame.
    for i in range(6):
        seed = i * 1.7
        x = (g.cols * hash2(i, 1.0, 5.0) + 3.0 * t + 4 * math.sin(t * 0.9 + seed)) % g.cols
        y = (g.rows * 0.30 + g.rows * 0.5 * ((hash2(i, 2.0, 6.0) + 0.12 * t) % 1.0))
        g.put(x, y, "~" if i % 2 else ",", PALETTE["leaf"])


def paint_dapple(g, t):
    """Sunlight dapples sliding over the ground: recolor, never move the marks."""
    for y in range(int(g.rows * 0.6), g.rows):
        for x in range(g.cols):
            if g.ch[y][x] == " ":
                continue
            light = math.sin(x * 0.45 + t * 0.7) * math.sin(y * 0.8 - t * 0.35)
            if light > 0.55:
                g.fg[y][x] = PALETTE["light"]


def build_frame(cols, rows, t):
    g = Grid(cols, rows)
    ground = rows - 8
    paint_sky(g, t)
    paint_clouds(g, t)
    paint_ridge(g, rows * 0.42, 3.0, 0.11, 0.8, 0.0, PALETTE["far"], t, 10)
    paint_ridge(g, rows * 0.56, 2.5, 0.16, 1.9, 2.0, PALETTE["mid"], t, 20)
    paint_ridge(g, ground - 2, 1.5, 0.22, 3.4, 4.0, PALETTE["near"], t, 30)
    paint_leaves(g, t)
    paint_grass(g, t)
    paint_figure(g, t, ground + 1)
    paint_dapple(g, t)
    return g


def render_png(g, size, path, font_cache):
    width, height = size
    cw, ch = width / g.cols, height / g.rows
    fs = int(min(cw / ADVANCE, ch / 1.17))
    if fs not in font_cache:
        font_cache[fs] = ImageFont.truetype(FONT_PATH, fs)
    font = font_cache[fs]
    img = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(img)
    for y in range(g.rows):
        draw.rectangle([0, y * ch, width, (y + 1) * ch], fill=g.bg[y])
        for x in range(g.cols):
            c = g.ch[y][x]
            if c != " ":
                draw.text((x * cw, y * ch), c, font=font, fill=g.fg[y][x])
    img.save(path)


def grid_to_text(g):
    return "\n".join("".join(row).rstrip() for row in g.ch)


def parse_size(text):
    w, h = text.lower().split("x")
    return int(w), int(h)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True, help="folder for PNG frames")
    p.add_argument("--seconds", type=float, default=12)
    p.add_argument("--fps", type=int, default=12)
    p.add_argument("--cols", type=int, default=72)
    p.add_argument("--rows", type=int, default=128)
    p.add_argument("--size", default="1080x1920", help="pixel size, WxH")
    p.add_argument("--mp4", help="write an MP4 here (needs ffmpeg)")
    p.add_argument("--txt", help="also write every frame as text to this file")
    args = p.parse_args()

    os.makedirs(args.out, exist_ok=True)
    size = parse_size(args.size)
    frames = int(args.seconds * args.fps)
    font_cache = {}
    txt_chunks = []

    for i in range(frames):
        t = i / args.fps
        g = build_frame(args.cols, args.rows, t)
        render_png(g, size, os.path.join(args.out, f"frame_{i:04d}.png"), font_cache)
        if args.txt:
            txt_chunks.append(f"=== frame {i} t={t:.2f}s ===\n{grid_to_text(g)}")
        if i % 24 == 0:
            print(f"frame {i + 1}/{frames}")

    if args.txt:
        with open(args.txt, "w", encoding="utf-8") as fh:
            fh.write("\n\n".join(txt_chunks) + "\n")
        print("wrote", args.txt)

    if args.mp4:
        if not shutil.which("ffmpeg"):
            raise SystemExit("ffmpeg not found; frames are in " + args.out)
        cmd = [
            "ffmpeg", "-y", "-framerate", str(args.fps),
            "-i", os.path.join(args.out, "frame_%04d.png"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            "-movflags", "+faststart", args.mp4,
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        print("wrote", args.mp4)


if __name__ == "__main__":
    main()
