"""Single-process entry point used by the portable Windows executable."""

from __future__ import annotations

import threading

from codex_activity_bridge import run_bridge
from codex_oled_status import main as run_status_window


def main() -> None:
    bridge = threading.Thread(target=run_bridge, name="codex-oled-bridge", daemon=True)
    bridge.start()
    run_status_window(default_hidden=True)


if __name__ == "__main__":
    main()
