"""Govee LAN API client (UDP). Docs: https://app-h5.govee.com/user-manual/wlan-guide

Scan:    multicast 239.255.255.250:4001, replies arrive on UDP 4002
Control: unicast to device IP, UDP 4003

Per-pixel pictures (verified on H70B3 Curtain Lights 2, 20x26):
The "razer"/DreamView stream does NOT work on this model (B0 frames only blank the
curtain). What works is the curtain's own picture upload, tunnelled over LAN with the
`ptReal` command, which carries raw (unencrypted) BLE frames, base64-encoded:

  {"msg": {"cmd": "ptReal", "data": {"command": [b64(pkt), ..., b64(ACTIVATE)]}}}

The picture is a 20x26 RGB PNG, row-major, pixel 0 = top-left seen from the front,
wrapped in a 0x5F "graffiti" effect and split into 20-byte A4 packets:
  first: A4 00 00 01 <count lo> <count hi> 58 <12 effect bytes> <xor>
  next:  A4 <idx lo> <idx hi> <16 effect bytes> <xor>
  last:  A4 FF FF <remaining bytes, zero-padded> <xor>
then ACTIVATE = 33 05 0A FE 00.. C2. Limits measured on the real device:
  - a ptReal datagram over ~1 KB is dropped (881 bytes ok, 1329 not);
  - a picture of 74 packets never shows, even split over 4 datagrams; 40 split over
    2 does show, but split pictures only update about once a second;
  - one datagram of <= 26 packets (picture + ACTIVATE) animates smoothly at 10 fps.
So colours are quantized just enough for the picture to fit in MAX_PACKETS (25) and
the whole frame goes in one datagram (splitting is kept only as a fallback).
One packet per datagram does not work, and neither do 137-byte packets or an A3 header.
Byte layout from smokkelaar/govee-individual-led-control (BLE implementation).
"""
import base64
import json
import socket
import struct
import time
import zlib

MCAST = "239.255.255.250"
SCAN_PORT, LISTEN_PORT, CTRL_PORT = 4001, 4002, 4003
MAX_FPS = 10  # verified on H70B3
PACKET = 20
CHUNK = 26        # packets per ptReal datagram (verified: 20 and 26 ok, 40 dropped)
CHUNK_GAP = 0.03  # seconds between datagrams of one picture
MAX_PACKETS = 25  # picture + ACTIVATE fit in one datagram, which animates smoothly


def _msg(cmd, data):
    return json.dumps({"msg": {"cmd": cmd, "data": data}}).encode()


def _local_ips():
    ips = set()
    try:
        for r in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(r[4][0])
    except OSError:
        pass
    try:  # default-route address
        t = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        t.connect(("8.8.8.8", 80))
        ips.add(t.getsockname()[0])
        t.close()
    except OSError:
        pass
    return [i for i in ips if not i.startswith("127.")]


def discover(timeout=3.0, ip=None):
    """Return list of dicts: {ip, device, sku, ...}.
    Sends the scan via multicast on every local interface, plus broadcast, plus a
    direct unicast to `ip` if given (works even when multicast is filtered)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.bind(("", LISTEN_PORT))
    msg = _msg("scan", {"account_topic": "reserve"})
    for local in _local_ips() or ["0.0.0.0"]:
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                         socket.inet_aton(MCAST) + socket.inet_aton(local))
        except OSError:
            pass
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(local))
            s.sendto(msg, (MCAST, SCAN_PORT))
            s.sendto(msg, ("255.255.255.255", SCAN_PORT))
        except OSError:
            pass
    if ip:
        s.sendto(msg, (ip, SCAN_PORT))
    found, end = {}, time.time() + timeout
    while time.time() < end:
        s.settimeout(max(0.05, end - time.time()))
        try:
            raw, addr = s.recvfrom(4096)
            d = json.loads(raw)["msg"]["data"]
            if d.get("ip"):
                found[d["ip"]] = d
        except (socket.timeout, ValueError, KeyError):
            pass
    s.close()
    return list(found.values())


def _xor(b):
    x = 0
    for v in b:
        x ^= v
    return b + bytes([x])


def _frame20(*body):
    """Plain 20-byte BLE command frame: body, zero padding, xor checksum."""
    b = bytes(body)
    return _xor(b + bytes(PACKET - 1 - len(b)))


ACTIVATE = _frame20(0x33, 0x05, 0x0A, 0xFE)


def png(colors, w, h):
    """Minimal RGB8 PNG from a row-major list of (r,g,b)."""
    raw = b"".join(b"\x00" + b"".join(bytes(colors[y * w + x]) for x in range(w)) for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def picture_packets(colors, w, h, brightness=100):
    """BLE A4 packets for one picture, followed by ACTIVATE. Colours are quantized
    (steps of 4, 8, ... 64) only as far as needed to fit MAX_PACKETS."""
    for step in (1, 4, 8, 16, 32, 64):
        q = colors if step == 1 else [tuple(min(255, round(c / step) * step) for c in px) for px in colors]
        pk = _picture_packets(q, w, h, brightness)
        if len(pk) - 1 <= MAX_PACKETS:
            break
    return pk


def _picture_packets(colors, w, h, brightness):
    p = png(colors, w, h)
    inner = b"\x00" + struct.pack("<H", len(p)) + p + bytes.fromhex("00006401F4010000")
    effect = (bytes([0x5F, 1, 1, 1, max(1, min(100, brightness)), 0, 0, 1])
              + struct.pack("<H", len(inner)) + inner + b"\x00")
    first, cont = PACKET - 8, PACKET - 4
    chunks = [effect[:first]]
    for i in range(first, len(effect), cont):
        chunks.append(effect[i:i + cont])
    if len(chunks) == 1:
        chunks.append(b"")  # the final A4 FF FF packet is always present
    n = len(chunks)
    out = []
    for i, c in enumerate(chunks):
        if i == 0:
            head, cap = bytes([0xA4, 0, 0, 1, n & 0xFF, n >> 8, 0x58]), first
        else:
            idx = 0xFFFF if i == n - 1 else i
            head, cap = bytes([0xA4, idx & 0xFF, idx >> 8]), cont
        out.append(_xor(head + c + bytes(cap - len(c))))
    return out + [ACTIVATE]


class Device:
    def __init__(self, ip, cols=20, rows=26):
        self.ip, self.cols, self.rows = ip, cols, rows
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def _send(self, cmd, data):
        self.sock.sendto(_msg(cmd, data), (self.ip, CTRL_PORT))

    def power(self, on):
        self._send("turn", {"value": 1 if on else 0})

    def brightness(self, pct):
        self._send("brightness", {"value": max(1, min(100, int(pct)))})

    def color(self, r, g, b):
        self._send("colorwc", {"color": {"r": r, "g": g, "b": b}, "colorTemInKelvin": 0})

    def frame(self, colors):
        """Show one picture: row-major list of cols*rows (r,g,b), pixel 0 top-left."""
        if len(colors) != self.cols * self.rows:
            raise ValueError(f"frame has {len(colors)} pixels, expected {self.cols * self.rows}")
        pk = [base64.b64encode(p).decode() for p in picture_packets(colors, self.cols, self.rows)]
        for i in range(0, len(pk), CHUNK):
            if i:
                time.sleep(CHUNK_GAP)
            self._send("ptReal", {"command": pk[i:i + CHUNK]})

    def status(self, timeout=2.0):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("", LISTEN_PORT))
            s.sendto(_msg("devStatus", {}), (self.ip, CTRL_PORT))
            s.settimeout(timeout)
            raw, _ = s.recvfrom(4096)
            return json.loads(raw)["msg"]["data"]
        except (OSError, ValueError, KeyError):
            return None
        finally:
            s.close()
