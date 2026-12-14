"""Shared helpers for the example scripts: find the curtain, turn pixel art into a frame."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from govee_studio.lan import Device, discover  # noqa: E402

W, H = 20, 26  # H70B3


def connect(sku="H70B3"):
    """Device at the IP given as the first argument, or the first `sku` found on the LAN."""
    ip = sys.argv[1] if len(sys.argv) > 1 else None
    if not ip:
        found = discover(timeout=5.0)
        dev = next((d for d in found if d.get("sku") == sku), found[0] if found else None)
        if not dev:
            sys.exit("No curtain found. Pass its IP: python examples/<script>.py 192.168.x.y")
        ip = dev["ip"]
    d = Device(ip, W, H)
    d.power(True)
    time.sleep(0.3)
    print("curtain at", ip)
    return d


def render(art, palette):
    """Row strings -> row-major list of W*H (r,g,b). Rows are padded or cut to the grid."""
    rows = [r.ljust(W, ".")[:W] for r in art[:H]]
    rows += ["." * W] * (H - len(rows))
    return [palette[c] for row in rows for c in row]
