# Govee Curtain Studio

Local web app to control a Govee LED curtain light over the LAN, with a pixel/frame
animation editor and built-in procedural effects (rainbow, wave, rain, fire, twinkle).

## Setup
1. In the **Govee Home** app: device → settings → enable **LAN Control**.
2. `python3 -m govee_studio` (Python 3.8+, no dependencies), open http://127.0.0.1:8080
3. *Scan LAN* (or type the IP), set grid size to match your curtain, *Connect*.

Animations are saved as JSON in `animations/`.

## H70B3 (Curtain Lights 2)
520 LEDs = 20 strands x 26 LEDs: 20 cols x 26 rows, row-major, pixel 0 is the top-left
LED seen from the front. Verified on firmware wifi 1.06.24 / ble 1.01.34 with the
**scan** effect: the dot walks the top row left to right, then the next row.

Per-pixel control works over LAN, up to 10 frames/s, but not with the "razer"
(DreamView) stream: on this model razer frames only blank the curtain. Each frame is
instead sent as a 20x26 PNG picture upload, using the same packets as the Govee app's
Bluetooth protocol, tunnelled through the LAN `ptReal` command. The packet format is
documented at the top of `govee_studio/lan.py`.

The curtain only animates smoothly when a whole picture fits in one small UDP
datagram, so detailed frames (gradients, noise) are sent with fewer colour levels.
Simple pixel art goes through in full colour.

The last frame stays on the curtain after *Stop*. *Solid* or the Govee app switch it
back to normal modes.
