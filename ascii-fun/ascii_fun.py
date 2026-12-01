#!/usr/bin/env python3
"""ascii_fun: a tiny playground of ASCII art.

Usage:
    python3 ascii_fun.py banner "HELLO"            # block-letter banner
    python3 ascii_fun.py art [name]                # static art piece (random if omitted)
    python3 ascii_fun.py animate [name]            # animate a frame-based piece
        --fps 6        frames per second (default 6)
        --loops 3      how many times to play the cycle (default 3)
        --still        reduced motion: print one frame, no animation
    python3 ascii_fun.py fortune                   # a fortune in a speech bubble
    python3 ascii_fun.py list                      # list the pieces
"""

import argparse
import random
import sys
import textwrap
import time

# 3-row block font for a small set of characters (A-Z, 0-9, space, !).
FONT = {
    "A": ["█▀█", "█▀█", "▀ ▀"], "B": ["█▀▄", "█▀▄", "▀▀ "],
    "C": ["█▀▀", "█  ", "▀▀▀"], "D": ["█▀▄", "█ █", "▀▀ "],
    "E": ["█▀▀", "█▀ ", "▀▀▀"], "F": ["█▀▀", "█▀ ", "▀  "],
    "G": ["█▀▀", "█▄█", "▀▀▀"], "H": ["█ █", "█▀█", "▀ ▀"],
    "I": ["▀█▀", " █ ", "▀▀▀"], "J": ["  █", "  █", "▀▀ "],
    "K": ["█▄▀", "█▀▄", "▀ ▀"], "L": ["█  ", "█  ", "▀▀▀"],
    "M": ["█▄█", "█▀█", "▀ ▀"], "N": ["█▀█", "█▀█", "▀ ▀"],
    "O": ["█▀█", "█ █", "▀▀▀"], "P": ["█▀█", "█▀▀", "▀  "],
    "Q": ["█▀█", "█▄█", "▀▀▀"], "R": ["█▀▄", "█▀▄", "▀ ▀"],
    "S": ["█▀▀", "▀▀█", "▀▀▀"], "T": ["▀█▀", " █ ", " ▀ "],
    "U": ["█ █", "█ █", "▀▀▀"], "V": ["█ █", "█ █", " ▀ "],
    "W": ["█ █", "█▀█", "▀▀▀"], "X": ["▀▄▀", "▄▀▄", "▀ ▀"],
    "Y": ["█ █", " █ ", " ▀ "], "Z": ["▀▀█", " █ ", "▀▀▀"],
    "0": ["█▀█", "█ █", "▀▀▀"], "1": [" █ ", " █ ", " ▀ "],
    "2": ["▀▀█", "█▀▀", "▀▀▀"], "3": ["▀▀█", " ▀█", "▀▀▀"],
    "4": ["█ █", "▀▀█", "  ▀"], "5": ["█▀▀", "▀▀█", "▀▀▀"],
    "6": ["█▀▀", "█▀█", "▀▀▀"], "7": ["▀▀█", "  █", "  ▀"],
    "8": ["█▀█", "█▀█", "▀▀▀"], "9": ["█▀█", "▀▀█", "▀▀▀"],
    " ": ["   ", "   ", "   "], "!": [" █ ", " █ ", " ▄ "],
}

ART = {
    "cat": r"""
   /\_/\
  ( o.o )
   > ^ <   meow""",
    "rocket": r"""
        |
       / \
      /_*_\
     |  |  |
     |__|__|
      /   \
     /_____\
        |   """,
    "coffee": r"""
    ( (
     ) )
  .______.
  |      |]
  \      /
   `----'""",
    "crown": r"""
    _^_^_^_
   |  ♛ ♛  |
   |_______|""",
    "ghost": r"""
     .-.
    (o o)
    | O \
     \   \
      `~~~'""",
}

# Hand-made frame animations. Every frame has the same number of lines;
# the renderer pads each line to a shared width so nothing jumps.
ANIM = {
    # A small boat bobbing on waves: the boat rises and falls one row,
    # the waves slide two columns per frame.
    "boat": [
        [
            "    |\\      ",
            "    | \\   ~ ",
            " ___|__\\____",
            "~~~~~~~~~~~~",
        ],
        [
            "    |\\      ",
            "    | \\      ",
            " ___|__\\____",
            "~~~~~~~~~~~~",
        ],
        [
            "    |\\      ",
            "    | \\   ~ ",
            " ___|__\\____",
            "  ~~~~~~~~~~",
        ],
        [
            "    |\\   ~  ",
            "    | \\      ",
            " ___|__\\____",
            "    ~~~~~~~~",
        ],
    ],
}

FORTUNES = [
    "A surprise awaits you where the terminal glows.",
    "Your next commit will compile on the first try. (Probably.)",
    "Good things come to those who press Enter.",
    "A bug you thought was fixed is plotting its return.",
    "Someone will compliment your variable names today.",
]


def banner(text: str) -> str:
    text = text.upper()
    rows = ["", "", ""]
    for ch in text:
        glyph = FONT.get(ch, FONT[" "])
        for i in range(3):
            rows[i] += glyph[i] + " "
    width = max(len(r) for r in rows)
    border = "═" * (width + 2)
    lines = [f"╔{border}╗"]
    lines += [f"║ {r.ljust(width)} ║" for r in rows]
    lines.append(f"╚{border}╝")
    return "\n".join(lines)


def bubble(text: str) -> str:
    wrapped = textwrap.wrap(text, 40)
    width = max(len(w) for w in wrapped)
    top = " " + "_" * (width + 2)
    bottom = " " + "-" * (width + 2)
    body = [f"< {w.ljust(width)} >" for w in wrapped]
    cow = [
        "        \\   ^__^",
        "         \\  (oo)\\_______",
        "            (__)\\       )\\/\\",
        "                ||----w |",
        "                ||     ||",
    ]
    return "\n".join([top, *body, bottom, *cow])


def normalize(frames: list[list[str]]) -> list[list[str]]:
    """Pad every line of every frame to one width and one height."""
    height = max(len(f) for f in frames)
    width = max(len(line) for f in frames for line in f)
    out = []
    for f in frames:
        lines = [line.ljust(width) for line in f]
        lines += [" " * width] * (height - len(lines))
        out.append(lines)
    return out


def animate(name: str, fps: float, loops: int, still: bool, out=sys.stdout) -> None:
    frames = normalize(ANIM[name])
    if still:  # reduced motion: one readable frame, no movement
        out.write("\n".join(frames[0]) + "\n")
        return
    height = len(frames[0])
    delay = 1.0 / fps
    out.write("\x1b[?25l")  # hide cursor while animating
    try:
        for i in range(loops * len(frames)):
            if i:
                out.write(f"\x1b[{height}A")  # move back up to redraw in place
            out.write("\n".join(frames[i % len(frames)]) + "\n")
            out.flush()
            time.sleep(delay)
    finally:
        out.write("\x1b[?25h")  # always restore the cursor
        out.flush()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="A tiny playground of ASCII art.")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("banner", help="block-letter banner")
    b.add_argument("text", nargs="*", default=["HELLO"])

    a = sub.add_parser("art", help="static art piece")
    a.add_argument("name", nargs="?")

    an = sub.add_parser("animate", help="frame-based animation")
    an.add_argument("name", nargs="?", default="boat")
    an.add_argument("--fps", type=float, default=6)
    an.add_argument("--loops", type=int, default=3)
    an.add_argument("--still", action="store_true", help="reduced motion")

    sub.add_parser("fortune", help="fortune in a speech bubble")
    sub.add_parser("list", help="list the pieces")
    return p


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv[1:])
    if args.cmd == "banner":
        print(banner(" ".join(args.text)))
    elif args.cmd == "art":
        name = args.name or random.choice(list(ART))
        if name not in ART:
            print(f"No art called {name!r}. Try: {', '.join(ART)}")
            return 1
        print(ART[name])
    elif args.cmd == "animate":
        if args.name not in ANIM:
            print(f"No animation called {args.name!r}. Try: {', '.join(ANIM)}")
            return 1
        try:
            animate(args.name, args.fps, args.loops, args.still)
        except KeyboardInterrupt:
            sys.stdout.write("\x1b[?25h\n")
    elif args.cmd == "fortune":
        print(bubble(random.choice(FORTUNES)))
    elif args.cmd == "list":
        print("Art:", ", ".join(ART))
        print("Animations:", ", ".join(ANIM))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
