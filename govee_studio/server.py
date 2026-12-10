import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import animations, lan

STATIC = Path(__file__).parent / "static"


class Player:
    def __init__(self):
        self.dev = None
        self.cfg = {"cols": 20, "rows": 26, "order": "col"}
        self.thread = None
        self.stop_evt = threading.Event()
        self.current = None

    def _map(self, rgb):
        """UI is row-major (x,y). Convert to device segment order."""
        if self.cfg["order"] == "col":
            c, r = self.cfg["cols"], self.cfg["rows"]
            return [rgb[y * c + x] for x in range(c) for y in range(r)]
        return rgb

    def stop(self):
        self.stop_evt.set()
        if self.thread:
            self.thread.join(2)
        self.current = None

    def play(self, anim):
        self.stop()
        self.stop_evt = threading.Event()
        self.current = anim.get("name")
        self.thread = threading.Thread(target=self._run, args=(anim, self.stop_evt), daemon=True)
        self.thread.start()

    def _run(self, anim, evt):
        for rgb, dt in animations.frames(anim):
            if evt.is_set() or not self.dev:
                break
            t0 = time.time()
            self.dev.frame(self._map(rgb))
            evt.wait(max(0, dt - (time.time() - t0)))
        self.current = None


P = Player()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = (STATIC / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/state":
            self._json({"ip": P.dev.ip if P.dev else None, "cfg": P.cfg, "playing": P.current,
                        "saved": animations.list_all(), "generators": list(animations.GENERATORS)})
        elif self.path.startswith("/api/animations/"):
            try:
                self._json(animations.load(self.path.split("/")[-1]))
            except OSError:
                self._json({"error": "not found"}, 404)
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        try:
            b, p = self._body(), self.path
            if p == "/api/discover":
                self._json(lan.discover(ip=b.get("ip") or None))
            elif p == "/api/connect":
                P.stop()
                P.dev = lan.Device(b["ip"])
                P.cfg.update({k: b[k] for k in ("cols", "rows", "order") if k in b})
                self._json({"ok": True})
            elif p == "/api/power":
                P.stop(); P.dev.power(b["on"]); self._json({"ok": True})
            elif p == "/api/brightness":
                P.dev.brightness(b["value"]); self._json({"ok": True})
            elif p == "/api/color":
                P.stop(); P.dev.razer(False); P.dev.color(*b["rgb"]); self._json({"ok": True})
            elif p == "/api/play":
                if not P.dev:
                    return self._json({"error": "not connected"}, 400)
                P.play(b); self._json({"ok": True})
            elif p == "/api/stop":
                P.stop()
                if P.dev: P.dev.razer(False)
                self._json({"ok": True})
            elif p == "/api/save":
                self._json({"name": animations.save(b)})
            else:
                self._json({"error": "not found"}, 404)
        except Exception as e:  # surface errors to the UI
            self._json({"error": str(e)}, 500)


def main():
    ap = argparse.ArgumentParser(description="Govee curtain studio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args()
    print(f"Open http://{a.host}:{a.port}")
    ThreadingHTTPServer((a.host, a.port), H).serve_forever()
