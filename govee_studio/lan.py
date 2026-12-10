"""Govee LAN API client (UDP). Docs: https://app-h5.govee.com/user-manual/wlan-guide

Scan:    multicast 239.255.255.250:4001, replies arrive on UDP 4002
Control: unicast to device IP, UDP 4003
Per-segment colours use the "razer" (DreamView) packet stream, which only some
SKUs (e.g. curtain lights) support.
"""
import base64
import json
import socket
import struct
import time

MCAST = "239.255.255.250"
SCAN_PORT, LISTEN_PORT, CTRL_PORT = 4001, 4002, 4003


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


def razer_packet(colors):
    """colors: list of (r,g,b). Payload layout follows the DreamView/razer protocol:
    BB, len(2), B0, 00, count, rgb..., xor-checksum."""
    body = bytes([0xB0, 0x00, len(colors)]) + b"".join(bytes(c) for c in colors)
    pkt = bytes([0xBB]) + struct.pack(">H", len(body)) + body
    chk = 0
    for b in pkt:
        chk ^= b
    return base64.b64encode(pkt + bytes([chk])).decode()


class Device:
    def __init__(self, ip):
        self.ip = ip
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.razer_on = False

    def _send(self, cmd, data):
        self.sock.sendto(_msg(cmd, data), (self.ip, CTRL_PORT))

    def power(self, on):
        self._send("turn", {"value": 1 if on else 0})

    def brightness(self, pct):
        self._send("brightness", {"value": max(1, min(100, int(pct)))})

    def color(self, r, g, b):
        self._send("colorwc", {"color": {"r": r, "g": g, "b": b}, "colorTemInKelvin": 0})

    def razer(self, enable):
        pt = "uwABsQEK" if enable else "uwABsQAK"
        self._send("razer", {"pt": pt})
        self.razer_on = enable

    def frame(self, colors):
        """Send one frame of per-segment colours."""
        if not self.razer_on:
            self.razer(True)
        self._send("razer", {"pt": razer_packet(colors)})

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
