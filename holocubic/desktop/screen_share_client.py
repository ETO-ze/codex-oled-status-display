from __future__ import annotations

from io import BytesIO
import socket
import threading
import time

from PIL import Image, ImageGrab, ImageOps


class ScreenShareClient:
    """Send cropped desktop JPEG frames to HoloCubic's native TCP receiver."""

    def __init__(self) -> None:
        self._stop = threading.Event()
        self.running = False

    @staticmethod
    def _frame() -> bytes:
        image = ImageGrab.grab(all_screens=False).convert("RGB")
        image = ImageOps.fit(image, (240, 240), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        output = BytesIO()
        image.save(output, format="JPEG", quality=58, optimize=False)
        return output.getvalue()

    @staticmethod
    def _wait_for_ok(connection: socket.socket) -> None:
        deadline = time.monotonic() + 6
        received = b""
        while time.monotonic() < deadline:
            block = connection.recv(16)
            if not block:
                raise ConnectionError("小电视已断开投屏连接")
            received += block
            if b"ok" in received:
                return
        raise TimeoutError("小电视没有确认投屏帧")

    def run(self, host: str, port: int = 8081, fps: float = 5.0, on_status=None,
            frame_source=None, on_state_change=None) -> None:
        if not 1 <= fps <= 10:
            raise ValueError("投屏帧率应为 1 到 10 FPS")
        self._stop.clear()
        self.running = True
        last_state = None

        def next_frame() -> bytes:
            nonlocal last_state
            payload = frame_source() if frame_source else self._frame()
            state = getattr(frame_source, "state", None)
            if state and state != last_state:
                last_state = state
                if on_state_change:
                    on_state_change(state)
            return payload

        try:
            if on_status:
                on_status(f"正在连接小电视 {host}:{port}…")
            connection = None
            last_error: OSError | None = None
            # The ESP32 first joins Wi-Fi and then creates its JPEG listener.
            # Cold starts can take longer than the old 14-second desktop path.
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline and not self._stop.is_set():
                try:
                    connection = socket.create_connection((host, port), timeout=2)
                    break
                except OSError as exc:
                    last_error = exc
                    self._stop.wait(0.7)
            if connection is None:
                raise ConnectionError("小电视投屏端口未就绪") from last_error
            with connection:
                connection.settimeout(6)
                # The receiver announces readiness as soon as it accepts TCP.
                # Consume that initial ACK first; otherwise the next JPEG is
                # queued while the ESP32 is still decoding the first frame.
                self._wait_for_ok(connection)
                connection.sendall(next_frame())
                self._wait_for_ok(connection)
                if on_status:
                    on_status("投屏已开始：按“停止投屏”结束")
                interval = 1.0 / fps
                while not self._stop.is_set():
                    started = time.monotonic()
                    connection.sendall(next_frame())
                    self._wait_for_ok(connection)
                    self._stop.wait(max(0, interval - (time.monotonic() - started)))
        finally:
            self.running = False
            if on_status:
                on_status("投屏已停止")

    def stop(self) -> None:
        self._stop.set()
