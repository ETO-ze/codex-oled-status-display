"""Single-process entry point used by the portable Windows executable."""

from __future__ import annotations

import ctypes
import os
import sys
import threading

from codex_activity_bridge import run_bridge
from codex_oled_status import main as run_status_window
from runtime_paths import log_path, show_request_path


_mutex_handle = None
_log_stream = None


def acquire_single_instance() -> bool:
    """Keep Startup and manual launches from creating duplicate tray apps."""
    global _mutex_handle
    if os.name != "nt":
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
    kernel32.CloseHandle.restype = ctypes.c_int
    handle = kernel32.CreateMutexW(None, False, "Local\\ETO-ze.CodexOLED")
    if not handle:
        return True
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False
    _mutex_handle = handle
    return True


def configure_output_log() -> None:
    global _log_stream
    _log_stream = log_path().open("a", encoding="utf-8", buffering=1)
    sys.stdout = _log_stream
    sys.stderr = _log_stream


def request_existing_window() -> None:
    try:
        show_request_path().write_text("show", encoding="ascii")
    except OSError as exc:
        print(f"Unable to request the existing window: {exc}")


def main() -> None:
    configure_output_log()
    if not acquire_single_instance():
        request_existing_window()
        print("Codex OLED is already running; requested its control center.")
        return
    print("Codex OLED starting.")
    bridge = threading.Thread(target=run_bridge, name="codex-oled-bridge", daemon=True)
    bridge.start()
    run_status_window(default_hidden="--hidden" in sys.argv and "--show" not in sys.argv)


if __name__ == "__main__":
    main()
