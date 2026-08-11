"""Active-low carrier LED mapping shared by firmware and host-side tests."""


def status_led_values(frame, online):
    """Return red, yellow and green output levels for one status frame."""
    if frame == "TEST":
        return 0, 0, 0
    if not online:
        return 1, 1, 1
    red = 0 if frame in ("ERROR", "TEST") else 1
    yellow = 0 if frame in ("THINK", "TOOL", "TEST") else 1
    # Green means connected and healthy, never merely a stale IDLE frame.
    green = 0 if frame in ("IDLE", "DONE") else 1
    return red, yellow, green
