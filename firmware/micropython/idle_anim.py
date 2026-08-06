"""Low-power DuskRain-style standby loop for the 128x64 SH1106 OLED."""

from cat_scene import BITMAP as CAT_SCENE

IDLE_FRAME_INTERVAL_MS = 700
IDLE_FRAME_COUNT = 4


def _sparkle(oled, x, y, length=1):
    """Draw one tiny star without introducing a different visual style."""
    oled.pixel(x, y, 1)
    if length > 1:
        oled.pixel(x - 1, y, 1)
        oled.pixel(x + 1, y, 1)
        oled.pixel(x, y - 1, 1)
        oled.pixel(x, y + 1, 1)


def draw_idle_standby(oled, phase):
    """Cat naps beneath the moon while stars and Zs drift slowly upward."""
    phase %= IDLE_FRAME_COUNT
    oled.buffer[:] = CAT_SCENE

    # A slow shooting star crosses the quiet upper-left sky.
    star_x = 17 + phase * 7
    star_y = 9 + phase
    oled.pixel(star_x, star_y, 1)
    oled.pixel(star_x - 1, star_y, 1)
    oled.pixel(star_x - 2, star_y, 1)

    # Existing cat scene, with a two-character sleep trail that rises/fades.
    z_positions = ((76, 17), (80, 13), (84, 9), (88, 6))
    z_x, z_y = z_positions[phase]
    oled.text("z", z_x, z_y, 1)
    if phase in (1, 2):
        oled.text("Z", z_x + 6, z_y - 4, 1)

    # One different star twinkles each frame, keeping burn-in and motion low.
    sparkles = ((42, 11), (93, 14), (107, 8), (32, 20))
    sparkle_x, sparkle_y = sparkles[phase]
    _sparkle(oled, sparkle_x, sparkle_y, 2 if phase in (0, 2) else 1)

    # The bottom caption deliberately stays outside the cat illustration.
    oled.fill_rect(1, 53, 126, 10, 0)
    oled.hline(1, 52, 126, 1)
    oled.text("STANDBY", 4, 55, 1)
    for index in range(phase + 1):
        oled.pixel(113 + index * 3, 59, 1)
    oled.show()
