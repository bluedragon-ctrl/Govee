"""Animation model + built-in procedural generators.

An animation is JSON:
  {"name", "cols", "rows", "fps", "loop",
   "frames": [["#rrggbb", ...cols*rows, row-major], ...]}          # hand-made
or
  {"name", "cols", "rows", "fps", "generator": "rainbow", "params": {...}}  # procedural
"""
import colorsys
import json
import math
import random
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "animations"


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hsv(h, s=1, v=1):
    return tuple(int(c * 255) for c in colorsys.hsv_to_rgb(h % 1, s, v))


def _rainbow(cols, rows, t, p):
    return [hsv((x / cols) + t * p.get("speed", .2)) for y in range(rows) for x in range(cols)]


def _wave(cols, rows, t, p):
    base = hex2rgb(p.get("color", "#00aaff"))
    out = []
    for y in range(rows):
        for x in range(cols):
            k = (math.sin(x / cols * 6.28 + y * .5 - t * 3) + 1) / 2
            out.append(tuple(int(c * k) for c in base))
    return out


def _rain(cols, rows, t, p):
    base = hex2rgb(p.get("color", "#3366ff"))
    out = []
    for y in range(rows):
        for x in range(cols):
            phase = (hash((x * 7919)) % 1000) / 1000
            head = (t * p.get("speed", 1.5) + phase) % 1.0 * (rows + 4) - 2
            d = head - y
            k = max(0.0, 1 - d / 3) if 0 <= d < 3 else 0
            out.append(tuple(int(c * k) for c in base))
    return out


def _fire(cols, rows, t, p):
    out = []
    for y in range(rows):
        for x in range(cols):
            h = (rows - y) / rows
            k = max(0, min(1, (1 - h) * 1.4 - random.random() * .4 + .1))
            out.append(hsv(.02 + .1 * k, 1, k))
    return out


def _twinkle(cols, rows, t, p):
    base = hex2rgb(p.get("color", "#ffffff"))
    return [base if random.random() < p.get("density", .06) else (0, 0, 0)
            for _ in range(cols * rows)]


def _scan(cols, rows, t, p):
    """Test pattern: one white pixel walks through the grid in UI (row-major) order."""
    i = int(t * 10) % (cols * rows)
    return [(255, 255, 255) if k == i else (0, 0, 0) for k in range(cols * rows)]


# Christmas tree, designed for the 20x26 H70B3 and centred on other grids.
# S star, G needles, T trunk, R/Y/B ornaments.
TREE = [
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
TREE_COLORS = {"G": (0, 140, 0), "T": (110, 50, 10), "S": (255, 200, 0),
               "R": (255, 0, 0), "Y": (255, 200, 0), "B": (0, 80, 255)}


def tree_picture(cols, rows):
    """The still tree: dict {index: (code, rgb)} for every lit pixel."""
    ox = (cols - 20) // 2
    out = {}
    for y, row in enumerate(TREE[:rows]):
        for x, c in enumerate(row):
            if c in TREE_COLORS and 0 <= x + ox < cols:
                out[y * cols + x + ox] = (c, TREE_COLORS[c])
    return out


def _christmas_tree(cols, rows, t, p):
    """Tree with twinkling ornaments, a pulsing star and sparse snow falling behind it.
    Every pixel is a function of t, so it plays the same at any frame rate.
    params: snow (chance of a new flake per step, 0.35), snow_speed (rows/s, 2.5)."""
    tree = tree_picture(cols, rows)
    out = [(0, 0, 0)] * (cols * rows)
    floor = min(rows, len(TREE))
    step = int(t * p.get("snow_speed", 2.5))
    chance = p.get("snow", 0.35)
    for s in range(step - floor + 1, step + 1):  # flakes born in the last `floor` steps
        rng = random.Random(s)
        if rng.random() < chance:
            i = (step - s) * cols + rng.randrange(cols)
            if i not in tree:  # snow falls behind the tree
                out[i] = (180, 180, 180)
    pulse = 0.6 + 0.4 * abs((t % 2) - 1)
    for i, (c, rgb) in tree.items():
        if c == "S":
            rgb = (255, int(200 * pulse), int(60 * (1 - pulse)))
        elif c in "RYB":
            k = random.Random(i * 1000 + int(t * 1.25 + (i % 7) / 7)).choice([0.1, 0.4, 1.0, 1.0])
            rgb = tuple(int(v * k) for v in rgb)
        out[i] = rgb
    return out


SNOW_COLORS = [(255, 255, 255), (130, 190, 255)]  # white, light blue


def _snow(cols, rows, t, p):
    """Sparse snow: single dots, never more than `flakes` (5) lit at once.
    Each flake falls, pauses out of sight, then restarts in a new column.
    params: flakes (5), speed (rows/s, 2.5)."""
    out = [(0, 0, 0)] * (cols * rows)
    n = p.get("flakes", 5)
    cycle = rows + 6  # rows fallen per lap, including the pause
    for k in range(n):
        speed = p.get("speed", 2.5) * (0.8 + 0.4 * k / n)  # so they don't fall in step
        lap, y = divmod(int(t * speed + k * cycle / n), cycle)
        if y < rows:
            rng = random.Random(lap * 1000 + k)
            out[y * cols + rng.randrange(cols)] = rng.choice(SNOW_COLORS)
    return out


GENERATORS = {"scan": _scan, "rainbow": _rainbow, "wave": _wave, "rain": _rain, "fire": _fire, "twinkle": _twinkle,
              "christmas_tree": _christmas_tree, "snow": _snow}


def frames(anim):
    """Yield (rgb_list, duration_s) forever (loop) or once."""
    cols, rows, fps = anim["cols"], anim["rows"], max(1, min(60, anim.get("fps", 15)))
    dt = 1 / fps
    if "generator" in anim:
        gen, params, t = GENERATORS[anim["generator"]], anim.get("params", {}), 0.0
        while True:
            yield gen(cols, rows, t, params), dt
            t += dt
    else:
        fl = [[hex2rgb(c) for c in f] for f in anim["frames"]]
        while True:
            for f in fl:
                yield f, dt
            if not anim.get("loop", True):
                return


def save(anim):
    DIR.mkdir(exist_ok=True)
    name = "".join(c for c in anim["name"] if c.isalnum() or c in "-_ ").strip() or "untitled"
    (DIR / f"{name}.json").write_text(json.dumps(anim))
    return name


def load(name):
    return json.loads((DIR / f"{Path(name).name}.json").read_text())


def list_all():
    DIR.mkdir(exist_ok=True)
    return sorted(p.stem for p in DIR.glob("*.json"))
