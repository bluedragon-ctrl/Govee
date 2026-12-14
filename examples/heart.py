"""A red heart that stays on the curtain."""
import time

from _common import connect, render

ART = [""] * 6 + [
    "....RRRR....RRRR....",
    "...RRRRRR..RRRRRR...",
    "..RRPPRRRRRRRRRRRR..",
    "..RPPRRRRRRRRRRRRR..",
    "..RRRRRRRRRRRRRRRR..",
    "..RRRRRRRRRRRRRRRR..",
    "...RRRRRRRRRRRRRR...",
    "....RRRRRRRRRRRR....",
    ".....RRRRRRRRRR.....",
    "......RRRRRRRR......",
    ".......RRRRRR.......",
    "........RRRR........",
    ".........RR.........",
]
PALETTE = {".": (0, 0, 0), "R": (230, 0, 30), "P": (255, 140, 160)}

if __name__ == "__main__":
    d = connect()
    frame = render(ART, PALETTE)
    d.frame(frame)
    time.sleep(0.5)
    d.frame(frame)  # again, in case a datagram was dropped
    print("heart sent")
