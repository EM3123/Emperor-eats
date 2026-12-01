#!/usr/bin/env python3
"""ascii_fun: a tiny playground of ASCII art.

Usage:
    python3 ascii_fun.py banner "HELLO"     # block-letter banner
    python3 ascii_fun.py art cat            # a random or named piece of art
    python3 ascii_fun.py fortune            # a fortune in a speech bubble
    python3 ascii_fun.py list               # list the art pieces
"""

import random
import sys
import textwrap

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
    return "\n".join([top, *body, bottom, "        \\   ^__^", "         \\  (oo)\\_______", "            (__)\\       )\\/\\", "                ||----w |", "                ||     ||"])


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in {"banner", "art", "fortune", "list"}:
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == "banner":
        print(banner(" ".join(argv[2:]) or "HELLO"))
    elif cmd == "art":
        name = argv[2] if len(argv) > 2 else random.choice(list(ART))
        if name not in ART:
            print(f"No art called {name!r}. Try: {', '.join(ART)}")
            return 1
        print(ART[name])
    elif cmd == "fortune":
        print(bubble(random.choice(FORTUNES)))
    elif cmd == "list":
        print("Art:", ", ".join(ART))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
