"""Codex status firmware for RP2040-Zero + 128x64 SH1106 OLED.

The supplied DuskRain startup animation and home screen are preserved. After
boot, the RP2040 accepts one JSON object per USB-CDC serial line, for example:
    {"frame":"TOOL","detail":"Routing PCB","online":true,"active_count":2}
"""

from machine import Pin, I2C
from time import sleep_ms, ticks_ms, ticks_diff
import sys

try:
    import ujson as json
except ImportError:
    import json

try:
    import uselect
except ImportError:
    uselect = None

import sh1106
from oled_anim import show_frame, reveal_difference, blink
from moon_0 import BITMAP as MOON_0
from moon_1 import BITMAP as MOON_1
from moon_2 import BITMAP as MOON_2
from cat_scene import BITMAP as CAT_SCENE
from logo import BITMAP as LOGO
from idle_anim import draw_idle_standby, IDLE_FRAME_INTERVAL_MS
from status_anim import draw_status_animation, STATUS_FRAME_INTERVAL_MS
from status_led import status_led_values

OLED_WIDTH = 128
OLED_HEIGHT = 64
OLED_SDA_PIN = 4
OLED_SCL_PIN = 5
OLED_I2C_ID = 0
OLED_I2C_FREQUENCY = 100_000
OLED_ADDRESS_PRIMARY = 0x3C
OLED_ADDRESS_SECONDARY = 0x3D
OLED_ROTATION = 180

# Carrier LEDs are active-low: red / yellow / green.
LED_RED_PIN = 0
LED_YELLOW_PIN = 1
LED_GREEN_PIN = 2

FRAME_LABELS = {
    "IDLE": "IDLE",
    "THINK": "THINK",
    "TOOL": "WORKING",
    "DONE": "DONE",
    "ERROR": "ERROR",
    "TEST": "LED TEST",
}


def create_oled():
    i2c = I2C(OLED_I2C_ID, sda=Pin(OLED_SDA_PIN), scl=Pin(OLED_SCL_PIN),
              freq=OLED_I2C_FREQUENCY)
    detected = i2c.scan()
    print("I2C devices:", [hex(address) for address in detected])
    if OLED_ADDRESS_PRIMARY in detected:
        address = OLED_ADDRESS_PRIMARY
    elif OLED_ADDRESS_SECONDARY in detected:
        address = OLED_ADDRESS_SECONDARY
    else:
        raise RuntimeError("SH1106 not found. Check 3V3, GND, GPIO4/SDA and GPIO5/SCL.")
    oled = sh1106.SH1106_I2C(OLED_WIDTH, OLED_HEIGHT, i2c, None, address,
                             rotate=OLED_ROTATION)
    oled.sleep(False)
    oled.contrast(190)
    return oled, address


def create_leds():
    leds = (Pin(LED_RED_PIN, Pin.OUT), Pin(LED_YELLOW_PIN, Pin.OUT),
            Pin(LED_GREEN_PIN, Pin.OUT))
    for led in leds:
        led.value(1)
    return leds


def set_status_leds(leds, frame, online):
    red, yellow, green = leds
    red_level, yellow_level, green_level = status_led_values(frame, online)
    red.value(red_level)
    yellow.value(yellow_level)
    green.value(green_level)


def play_startup(oled):
    oled.fill(0)
    oled.show()
    sleep_ms(350)
    show_frame(oled, MOON_0, 260)
    show_frame(oled, MOON_1, 260)
    show_frame(oled, MOON_2, 420)
    reveal_difference(oled, MOON_2, CAT_SCENE, x1=36, y1=14, x2=91, y2=55,
                      rows_per_step=5, delay_ms=70)
    sleep_ms(650)
    show_frame(oled, LOGO)
    blink(oled, times=1, delay_ms=70)
    sleep_ms(1500)


def safe_text(value, limit=42):
    value = str(value).replace("\n", " ").replace("\r", " ")
    # MicroPython's built-in 8x8 font is ASCII. Keep serial input predictable
    # and replace unsupported glyphs instead of risking a render exception.
    return "".join(character if 32 <= ord(character) <= 126 else "?"
                   for character in value)[:limit]


def make_serial_poller():
    if uselect is None:
        return None
    try:
        poller = uselect.poll()
        poller.register(sys.stdin, uselect.POLLIN)
        return poller
    except Exception:
        return None


def receive_status(poller, state):
    """Drain complete USB-CDC JSON lines without blocking the display loop."""
    changed = False
    if poller is None:
        return changed
    while poller.poll(0):
        try:
            message = json.loads(sys.stdin.readline())
            frame = str(message.get("frame", state["frame"])).upper()
            if frame not in FRAME_LABELS:
                frame = "ERROR"
            detail = safe_text(message.get("detail", state["detail"]))
            online = bool(message.get("online", False))
            try:
                active_count = max(0, min(999, int(message.get("active_count", 0))))
            except (TypeError, ValueError):
                active_count = 0
            if (frame != state["frame"] or detail != state["detail"]
                    or online != state["online"]
                    or active_count != state["active_count"]):
                state["frame"] = frame
                state["detail"] = detail
                state["online"] = online
                state["active_count"] = active_count
                state["changed_at"] = ticks_ms()
                # The desktop sender ignores this line; it is useful for a
                # deployment check and for diagnosing the USB serial link.
                print("CODEX ACK", frame, detail, "TASKS", active_count)
                changed = True
        except Exception as exc:
            state["frame"] = "ERROR"
            state["detail"] = "BAD SERIAL"
            state["online"] = False
            state["active_count"] = 0
            print("status parse error:", exc)
            changed = True
    return changed


def main():
    leds = create_leds()
    try:
        oled, address = create_oled()
    except Exception as exc:
        # Allow LED/USB diagnostics even when the display module is unplugged.
        oled, address = None, 0
        print("OLED offline:", exc)
    if oled is not None:
        play_startup(oled)
    state = {"frame": "IDLE", "detail": "SYSTEM READY", "online": False,
             "active_count": 0,
             "changed_at": ticks_ms()}
    poller = make_serial_poller()
    print("CODEX OLED READY %02X" % address)
    last_idle_phase = -1
    last_status_phase = -1
    if oled is not None:
        initial_phase = (ticks_ms() // IDLE_FRAME_INTERVAL_MS) % 4
        draw_idle_standby(oled, initial_phase)
        last_idle_phase = initial_phase
    set_status_leds(leds, state["frame"], state["online"])
    while True:
        changed = receive_status(poller, state)
        if oled is not None and state["frame"] == "IDLE":
            idle_phase = (ticks_ms() // IDLE_FRAME_INTERVAL_MS) % 4
            if idle_phase != last_idle_phase:
                draw_idle_standby(oled, idle_phase)
                last_idle_phase = idle_phase
            last_status_phase = -1
        elif oled is not None:
            now = ticks_ms()
            elapsed = max(0, ticks_diff(now, state["changed_at"]))
            status_phase = elapsed // STATUS_FRAME_INTERVAL_MS
            if changed or status_phase != last_status_phase:
                draw_status_animation(oled, state, elapsed, 0)
                last_status_phase = status_phase
                last_idle_phase = -1
        if changed:
            set_status_leds(leds, state["frame"], state["online"])
        sleep_ms(25)


# MicroPython launches the root main.py with __name__ == "main" on some
# builds, so this must not use CPython's __main__-only guard.
main()
