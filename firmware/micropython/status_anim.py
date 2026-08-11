"""Animated Codex status scenes and horizontal activity ticker."""

from status_cat import BITMAP as CAT_BITMAP, WIDTH as CAT_WIDTH, HEIGHT as CAT_HEIGHT

try:
    import framebuf
    CAT_FRAME = framebuf.FrameBuffer(bytearray(CAT_BITMAP), CAT_WIDTH, CAT_HEIGHT,
                                     framebuf.MONO_VLSB)
except ImportError:
    # CPython render tests use a recording OLED double without framebuf.
    CAT_FRAME = CAT_BITMAP

STATUS_FRAME_INTERVAL_MS = 140
TICKER_STEP_MS = 45
TICKER_GAP_PX = 24


def active_count_label(online, active_count):
    if not online:
        return "--"
    active_count = max(0, int(active_count))
    return "T99+" if active_count > 99 else "T%d" % active_count


def _header(oled, label, online, phase, active_count):
    oled.text(label, 2, 1, 1)
    oled.hline(0, 10, 128, 1)
    count_label = active_count_label(online, active_count)
    oled.text(count_label, 126 - len(count_label) * 8, 1, 1)


def _cat_badge(oled):
    """Blit the original DuskRain cat crop at the middle band's far right."""
    oled.blit(CAT_FRAME, 84, 12, 0)


def _ticker(oled, text, elapsed_ms):
    text = text or "WORKING"
    oled.fill_rect(0, 53, 128, 11, 0)
    oled.hline(0, 52, 128, 1)
    width = len(text) * 8
    if width <= 124:
        oled.text(text, 2, 55, 1)
        return
    span = width + TICKER_GAP_PX
    offset = (elapsed_ms // TICKER_STEP_MS) % span
    oled.text(text, 2 - offset, 55, 1)
    oled.text(text, 2 - offset + span, 55, 1)


def _think(oled, phase):
    # Orbiting particles around a pulsing idea core.
    orbit = ((19, 15), (27, 18), (31, 26), (27, 35),
             (19, 39), (11, 35), (7, 26), (11, 18))
    oled.line(19, 20, 25, 26, 1)
    oled.line(25, 26, 19, 34, 1)
    oled.line(19, 34, 13, 26, 1)
    oled.line(13, 26, 19, 20, 1)
    if phase % 4 in (1, 2):
        oled.fill_rect(17, 24, 5, 5, 1)
    for step in (0, 3, 6):
        x, y = orbit[(phase + step) % len(orbit)]
        oled.fill_rect(x, y, 2, 2, 1)
    oled.text("IDEA", 43, 20, 1)
    dots = "." * ((phase % 3) + 1)
    oled.text(dots, 43, 34, 1)


def _tool(oled, phase):
    # A moving scanner and conveyor communicate active hands-on work.
    oled.rect(5, 17, 31, 26, 1)
    scan_y = 19 + (phase % 6) * 4
    oled.hline(7, scan_y, 27, 1)
    for row, width in enumerate((15, 22, 11)):
        oled.hline(9, 21 + row * 7, width, 1)
    oled.text("BUILD", 43, 20, 1)
    oled.text("RUN", 43, 34, 1)
    oled.hline(5, 48, 115, 1)
    for x in range((phase * 4) % 12 - 8, 120, 12):
        oled.fill_rect(x, 46, 5, 4, 1)


def _done(oled, phase):
    # Check-mark reveal followed by a restrained confetti loop.
    oled.rect(5, 16, 34, 32, 1)
    oled.line(12, 32, 18, 39, 1)
    if phase % 6 >= 1:
        oled.line(18, 39, 32, 22, 1)
    confetti = ((48, 18), (59, 38), (77, 17), (91, 42), (112, 24))
    for index, (x, y) in enumerate(confetti):
        drift = (phase + index) % 4
        oled.pixel(x, y + drift, 1)
        if drift == 0:
            oled.pixel(x + 1, y + drift, 1)
    oled.text("DONE!", 52, 27, 1)


def _error(oled, phase):
    # Warning triangle with a subtle horizontal glitch pulse.
    shift = 1 if phase % 6 == 0 else 0
    oled.line(20 + shift, 15, 4 + shift, 45, 1)
    oled.line(20 + shift, 15, 38 + shift, 45, 1)
    oled.hline(4 + shift, 45, 35, 1)
    if phase % 4 < 3:
        oled.vline(20 + shift, 24, 11, 1)
        oled.fill_rect(19 + shift, 39, 3, 3, 1)
    oled.text("ALERT", 48, 22, 1)
    oled.text("CHECK", 48 + (2 if phase % 6 == 0 else 0), 36, 1)
    if phase % 6 == 0:
        oled.hline(42, 33, 82, 1)


def _test(oled, phase):
    for index in range(6):
        size = 4 + ((phase + index) % 3) * 2
        oled.rect(5 + index * 19, 19, size, size, 1)
    oled.text("LED TEST", 32, 36, 1)


def draw_status_animation(oled, state, now_ms, changed_at_ms):
    elapsed = max(0, now_ms - changed_at_ms)
    phase = elapsed // STATUS_FRAME_INTERVAL_MS
    oled.fill(0)
    frame = state["frame"]
    _header(oled, frame, state["online"], phase, state.get("active_count", 0))
    if frame == "THINK":
        _think(oled, phase)
    elif frame == "TOOL":
        _tool(oled, phase)
    elif frame == "DONE":
        _done(oled, phase)
    elif frame == "ERROR":
        _error(oled, phase)
    else:
        _test(oled, phase)
    _cat_badge(oled)
    _ticker(oled, state["detail"], elapsed)
    oled.show()
