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


GENERATORS = {"scan": _scan, "rainbow": _rainbow, "wave": _wave, "rain": _rain, "fire": _fire, "twinkle": _twinkle}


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
