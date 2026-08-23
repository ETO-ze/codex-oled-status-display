"""Invisible, login-started Codex → HoloCubic status bridge."""
from __future__ import annotations

import json
import os
from pathlib import Path
import threading
import time

from codex_status_frame import CodexStatusFrame
from device_protocol import DeviceClient, available_ports
from screen_share_client import ScreenShareClient


APP_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "DuskRain" / "HoloCubicWorkbench"
DEFAULTS_PATH = APP_ROOT / "defaults.json"
STATE_PATH = APP_ROOT / "codex_bridge.json"
STOP_PATH = APP_ROOT / "codex_bridge.stop"
IDLE_RETURN_SECONDS = 5 * 60
CLOCK_SYNC_INTERVAL_SECONDS = 6 * 60 * 60


class HoloCubicCodexBridge:
    """Keep the HoloCubic clock quiet until local Codex activity needs it."""

    def __init__(self) -> None:
        self.frame = CodexStatusFrame()
        self.share = ScreenShareClient()
        self.stop_event = threading.Event()
        self.stream_thread: threading.Thread | None = None
        self.last_active = time.monotonic()
        self.last_clock_sync = 0.0
        self.next_retry = 0.0
        self.returning = False
        self.led_state = "RESTORE"
        # The bridge has a monitor thread and a streaming thread.  Both can
        # need USB (clock, app changes, RGB state), but pyserial is not safe
        # to use concurrently on a single COM endpoint.
        self.device_lock = threading.RLock()

    @staticmethod
    def _log(message: str) -> None:
        try:
            APP_ROOT.mkdir(parents=True, exist_ok=True)
            with (APP_ROOT / "codex_bridge.log").open("a", encoding="utf-8") as stream:
                stream.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
        except OSError:
            pass

    def _port(self) -> str:
        saved = ""
        try:
            saved = str(json.loads(DEFAULTS_PATH.read_text(encoding="utf-8")).get("values", {}).get("port", "")).split()[0]
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass
        ports = available_ports()
        if saved and any(item.device == saved for item in ports):
            return saved
        preferred = next((item.device for item in ports if item.preferred), "")
        if preferred:
            return preferred
        raise RuntimeError("未检测到 HoloCubic 串口")

    def _with_device(self, operation):
        with self.device_lock:
            with DeviceClient(self._port()) as device:
                device.wait_ready(timeout=6)
                return operation(device)

    def _set_led(self, state: str) -> bool:
        # Mark the transition before I/O. A transient serial-busy failure must
        # not cause a new command every second while JPEG frames are decoding.
        self.led_state = state
        try:
            self._with_device(lambda device: device.set_codex_led(state))
            return True
        except Exception as exc:
            self._log(f"LED {state} failed: {exc}")
            return False

    def _sync_status_led(self, frame: str) -> None:
        """Apply each visible Codex state once, without touching user RGB data."""
        desired = frame if frame in ("THINK", "TOOL", "DONE", "ERROR") else "RESTORE"
        if desired != self.led_state:
            self._set_led(desired)

    def _launch_screen_share(self) -> str:
        self._with_device(lambda device: device.launch_app("Screen share"))
        for _ in range(10):
            if self.stop_event.wait(2):
                raise RuntimeError("bridge stopped")
            try:
                wifi = self._with_device(lambda device: device.wifi_info())
                if wifi.get("connected") and wifi.get("ip"):
                    # Let the Screen share app finish creating its TCP listener.
                    if self.stop_event.wait(2):
                        raise RuntimeError("bridge stopped")
                    return str(wifi["ip"])
            except Exception:
                continue
        raise RuntimeError("HoloCubic Wi-Fi is not connected")

    def _show_clock(self) -> None:
        try:
            self._with_device(lambda device: device.launch_app("Weather"))
            self._set_led("RESTORE")
            self._log("returned to Weather clock")
        except Exception as exc:
            self._log(f"return to Weather failed: {exc}")

    def _sync_clock(self) -> None:
        """Keep the offline clock accurate whenever the USB bridge is available."""
        try:
            self._with_device(lambda device: device.set_device_time(int(time.time())))
            self._log("offline clock synchronized over USB")
        except Exception as exc:
            self._log(f"offline clock sync failed: {exc}")
        finally:
            # Never hammer COM while a screen-transfer retry is in progress.
            self.last_clock_sync = time.monotonic()

    def _stream(self) -> None:
        try:
            host = self._launch_screen_share()
            # The Screen share app is now fully initialized, making this the
            # safe point to apply the initial Codex LED colour.
            frame, _count = self.frame.read_state()
            self._sync_status_led(frame)
            self._log(f"streaming Codex status to {host}")
            # The ESP32 JPEG decoder is most reliable at two detailed status
            # frames per second; this still looks fluid for state animations.
            self.share.run(host, fps=2, frame_source=self.frame)
        except Exception as exc:
            self._log(f"status stream stopped: {exc}")
            self.next_retry = time.monotonic() + 30
        finally:
            self._set_led("RESTORE")
            if not self.stop_event.is_set() and not self.returning:
                self._show_clock()

    def _start_stream(self) -> None:
        if self.stream_thread and self.stream_thread.is_alive():
            return
        self.stream_thread = threading.Thread(target=self._stream, name="HoloCubicCodexStream", daemon=True)
        self.stream_thread.start()

    def _write_state(self) -> None:
        APP_ROOT.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps({"pid": os.getpid(), "started_at": int(time.time())}), encoding="utf-8")

    def _claim_instance(self) -> bool:
        try:
            existing = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            pid = int(existing.get("pid", 0))
            if pid and pid != os.getpid():
                os.kill(pid, 0)
                self._log(f"bridge already running as pid {pid}")
                return False
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass
        return True

    def _watch_stop_request(self) -> None:
        while not self.stop_event.wait(0.5):
            if STOP_PATH.exists():
                STOP_PATH.unlink(missing_ok=True)
                self._log("stop requested by Workbench")
                self.stop_event.set()
                self.share.stop()
                return

    def run(self) -> None:
        try:
            if not self._claim_instance():
                return
            STOP_PATH.unlink(missing_ok=True)
            self._write_state()
            self._log("bridge started")
            threading.Thread(target=self._watch_stop_request, name="HoloCubicBridgeStop", daemon=True).start()
            # A powered-up device should always start on the quiet clock page.
            # This succeeds with no Wi-Fi because both commands use USB.
            self._sync_clock()
            self._show_clock()
            while not self.stop_event.wait(1):
                frame, count = self.frame.read_state()
                active = frame in ("THINK", "TOOL") or count > 0
                now = time.monotonic()
                if now - self.last_clock_sync >= CLOCK_SYNC_INTERVAL_SECONDS:
                    self._sync_clock()
                # The LED follows the same state that is being drawn: yellow
                # while active, green on DONE, red on ERROR.  IDLE is restored
                # only after the screen returns to the desktop clock.
                if self.share.running and frame in ("DONE", "ERROR"):
                    self._sync_status_led(frame)
                if active:
                    self.last_active = now
                    if not self.share.running and now >= self.next_retry:
                        self._start_stream()
                elif self.share.running and not self.returning and now - self.last_active >= IDLE_RETURN_SECONDS:
                    self.returning = True
                    self.share.stop()
                    deadline = time.monotonic() + 8
                    while self.share.running and time.monotonic() < deadline:
                        time.sleep(0.15)
                    self._show_clock()
                    self.returning = False
        finally:
            self.stop_event.set()
            self.share.stop()
            STATE_PATH.unlink(missing_ok=True)
            self._set_led("RESTORE")
            self._log("bridge stopped")


if __name__ == "__main__":
    HoloCubicCodexBridge().run()
