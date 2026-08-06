"""
Animation helpers for SH1106 128x64 monochrome frames.

All frame modules use framebuf.MONO_VLSB, the same format as oled.buffer.
"""

import framebuf
from time import sleep_ms

WIDTH = 128
HEIGHT = 64
FRAME_BYTES = WIDTH * HEIGHT // 8


def validate_bitmap(bitmap):
    if len(bitmap) != FRAME_BYTES:
        raise ValueError(
            "Invalid bitmap length: expected %d, got %d"
            % (FRAME_BYTES, len(bitmap))
        )


def make_frame(bitmap):
    validate_bitmap(bitmap)
    return framebuf.FrameBuffer(
        bytearray(bitmap),
        WIDTH,
        HEIGHT,
        framebuf.MONO_VLSB,
    )


def show_frame(oled, bitmap, hold_ms=0):
    """Copy one complete native-format frame directly to the OLED buffer."""
    validate_bitmap(bitmap)
    oled.buffer[:] = bitmap
    oled.show()

    if hold_ms > 0:
        sleep_ms(hold_ms)


def reveal_difference(
    oled,
    background_bitmap,
    foreground_bitmap,
    x1=36,
    y1=14,
    x2=91,
    y2=55,
    rows_per_step=5,
    delay_ms=65,
):
    """
    Reveal the cat progressively while preserving the existing night scene.
    """
    background = make_frame(background_bitmap)
    foreground = make_frame(foreground_bitmap)

    oled.buffer[:] = background_bitmap
    oled.show()

    current_y = y1

    while current_y < y2:
        end_y = min(current_y + rows_per_step, y2)

        for y in range(current_y, end_y):
            for x in range(x1, x2):
                foreground_pixel = foreground.pixel(x, y)

                if foreground_pixel != background.pixel(x, y):
                    oled.pixel(x, y, foreground_pixel)

        oled.show()
        sleep_ms(delay_ms)
        current_y = end_y


def blink(oled, times=1, delay_ms=70):
    for _ in range(times):
        oled.invert(True)
        sleep_ms(delay_ms)
        oled.invert(False)
        sleep_ms(delay_ms)
