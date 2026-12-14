"""Christmas tree with twinkling ornaments, a pulsing star and sparse falling snow.

    python examples/christmas_tree.py [IP] [--still]

--still sends the tree once and exits; otherwise it animates until Ctrl+C.
"""
import random
import sys
import time

from _common import W, connect, render

ART = [
    "",
    ".........S..........",
    "........SSS.........",
    ".........S..........",
    ".........G..........",
    "........GGG.........",
    ".......GGRGG........",
    "......GGGGGGG.......",
    "........GGG.........",
    ".......GGGGBG.......",
    "......GYGGGGGG......",
    ".....GGGGGGGRGG.....",
    "........GGGG........",
    ".......GGRGGGG......",
    "......GGGGGGYGG.....",
    ".....GBGGGGGGGGG....",
    "....GGGGGRGGGGGGG...",
    "...GGGGGGGGGGBGGGG..",
    "..GGRGGGGYGGGGGGGRG.",
    ".........TT.........",
    ".........TT.........",
    "........TTTT........",
]
PALETTE = {
    ".": (0, 0, 0), "G": (0, 140, 0), "T": (110, 50, 10), "S": (255, 200, 0),
    "R": (255, 0, 0), "Y": (255, 200, 0), "B": (0, 80, 255),
}
SNOW = (180, 180, 180)
SNOW_CHANCE = 0.35  # chance of a new flake each time the snow moves
SNOW_FLOOR = len(ART)  # flakes vanish below the trunk


def positions(code):
    return [y * W + x for y, row in enumerate(ART) for x, c in enumerate(row) if c == code]


def animate(d):
    base = render(ART, PALETTE)
    ornaments = positions("R") + positions("Y") + positions("B")
    star = positions("S")
    level = {i: random.random() for i in ornaments}
    flakes, t = [], 0
    while True:
        f = list(base)
        if t % 2 == 0:
            for fl in flakes:
                fl[1] += 1
            flakes = [fl for fl in flakes if fl[1] < SNOW_FLOOR]
            if random.random() < SNOW_CHANCE:
                flakes.append([random.randrange(W), 0])
        for x, y in flakes:
            if base[y * W + x] == (0, 0, 0):  # snow falls behind the tree
                f[y * W + x] = SNOW
        for i in ornaments:
            if random.random() < 0.25:
                level[i] = random.choice([0.1, 0.4, 1.0, 1.0])
            r, g, b = base[i]
            k = level[i]
            f[i] = (int(r * k), int(g * k), int(b * k))
        s = 0.6 + 0.4 * abs((t % 10) / 5 - 1)
        for i in star:
            f[i] = (255, int(200 * s), int(60 * (1 - s)))
        d.frame(f)
        t += 1
        time.sleep(0.2)


if __name__ == "__main__":
    still = "--still" in sys.argv
    if still:
        sys.argv.remove("--still")
    d = connect()
    if still:
        d.frame(render(ART, PALETTE))
        print("tree sent")
    else:
        try:
            animate(d)
        except KeyboardInterrupt:
            pass
