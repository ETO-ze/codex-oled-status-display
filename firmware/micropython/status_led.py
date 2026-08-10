"""Active-low carrier LED mapping shared by firmware and host-side tests."""


def status_led_values(frame):
    """Return red, yellow and green output levels for one status frame."""
    red = 0 if frame in ("ERROR", "TEST") else 1
    yellow = 0 if frame in ("THINK", "TOOL", "TEST") else 1
    # Standby is a healthy ready state, so its green LED stays on continuously.
    green = 0 if frame in ("IDLE", "DONE", "TEST") else 1
    return red, yellow, green
