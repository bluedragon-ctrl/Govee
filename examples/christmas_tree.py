"""Christmas tree with twinkling ornaments, a pulsing star and sparse falling snow.

    python examples/christmas_tree.py [IP] [--still]

--still sends the tree once and exits; otherwise it animates until Ctrl+C.
The same effect is the "christmas_tree" button in the studio.
"""
import sys
import time

from _common import H, W, connect
from govee_studio import animations

FPS = 5

if __name__ == "__main__":
    still = "--still" in sys.argv
    if still:
        sys.argv.remove("--still")
    d = connect()
    if still:
        tree = animations.tree_picture(W, H)
        d.frame([tree[i][1] if i in tree else (0, 0, 0) for i in range(W * H)])
        print("tree sent")
        sys.exit()
    anim = {"cols": W, "rows": H, "fps": FPS, "generator": "christmas_tree"}
    try:
        for rgb, dt in animations.frames(anim):
            t0 = time.time()
            d.frame(rgb)
            time.sleep(max(0, dt - (time.time() - t0)))
    except KeyboardInterrupt:
        pass
