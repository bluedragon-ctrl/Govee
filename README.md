# Govee Curtain Studio

Local web app to control a Govee LED curtain light over the LAN, with a pixel/frame
animation editor and built-in procedural effects (rainbow, wave, rain, fire, twinkle).

## Setup
1. In the **Govee Home** app: device → settings → enable **LAN Control**.
2. `python3 -m govee_studio` (Python 3.8+, no dependencies), open http://127.0.0.1:8080
3. *Scan LAN* (or type the IP), set grid size to match your curtain, *Connect*.

Animations are saved as JSON in `animations/`.

## H70B3 (Curtain Lights 2)
520 LEDs = 20 strands x 26 LEDs, so defaults are 20 cols x 26 rows, column-major.
Per-pixel LAN control on this model is unverified (one Home Assistant report says only
on/off works). Run the **scan** effect: if a single white dot walks the curtain, per-pixel
works; if the whole curtain just changes or does nothing, this firmware only supports
on/off/colour/brightness and animations would have to be whole-curtain colour only.

## Notes
- Per-pixel frames use the Govee "razer" packet stream. The packet layout and the
  curtain's segment order/grid size are device-specific: adjust *Segment order* and
  cols/rows if the picture is scrambled.
