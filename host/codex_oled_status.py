"""Always-on-top 1.3-inch OLED preview and optional USB-serial publisher."""
from __future__ import annotations

import argparse
import json
import subprocess
import time
import tkinter as tk
from pathlib import Path

try:
    from runtime_paths import status_path
except ImportError:  # package-style imports used by host-side tests
    from .runtime_paths import status_path


STATUS_PATH = status_path()
OLED_W, OLED_H, SCALE = 128, 64, 4
STATUS_HEARTBEAT_SECONDS = 1.0
FRAMES = {
    "IDLE": ("IDLE", "#8ab4f8"),
    "THINK": ("THINK", "#f6c945"),
    "TOOL": ("TOOL", "#65d46e"),
    "DONE": ("DONE", "#65d46e"),
    "ERROR": ("ERROR", "#ff6b6b"),
}


def codex_running() -> bool:
    completed = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq codex.exe", "/NH"],
        capture_output=True, text=True, check=False, creationflags=0x08000000,
    )
    return "codex.exe" in completed.stdout.lower()


def read_status() -> dict[str, str]:
    try:
        status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        status = {"frame": "ERROR", "detail": "No status.json"}
    frame = str(status.get("frame", "ERROR")).upper()
    return {
        "frame": frame if frame in FRAMES else "ERROR",
        "detail": str(status.get("detail", ""))[:42],
        "updated_at": str(status.get("updated_at", "")),
    }


def resolve_port(port: str | None) -> str | None:
    """Resolve --port auto to the connected RP2040 USB CDC device."""
    if not port or port.lower() != "auto":
        return port
    try:
        from serial.tools import list_ports  # type: ignore
    except Exception as exc:
        print(f"Automatic serial detection unavailable: {exc}")
        return None
    # Windows can expose MicroPython's CDC interface as either English
    # "USB Serial" or Chinese "USB 串行设备". The Raspberry Pi USB VID is the
    # stable detection signal for the RP2040 family.
    rp2040_vids = {0x2E8A}
    markers = ("rp2040", "rpi-rp2", "pico", "usb serial", "usb 串行设备")
    for candidate in list_ports.comports():
        description = " ".join(
            str(value or "")
            for value in (candidate.device, candidate.description, candidate.manufacturer)
        ).lower()
        if candidate.vid in rp2040_vids or any(marker in description for marker in markers):
            print(f"Using RP2040 serial port: {candidate.device}")
            return candidate.device
    print("No RP2040 USB CDC port found; preview remains active.")
    return None


class StatusWindow:
    def __init__(self, port: str | None, start_hidden: bool = False) -> None:
        self.port_request = port or "auto"
        self.port: str | None = None
        self.last_wire = ""
        self.serial = None
        self.next_connect_at = 0.0
        self.last_sent_at = 0.0

        self.root = tk.Tk()
        self.root.title("Codex OLED · 1.3 in")
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)
        self.canvas = tk.Canvas(self.root, width=OLED_W * SCALE, height=OLED_H * SCALE,
                                highlightthickness=0, bg="#050806")
        self.canvas.pack()
        self.tray_icon = None
        tray_ready = self.setup_tray()
        if start_hidden and tray_ready:
            self.root.withdraw()
        self.tick()

    def setup_tray(self) -> bool:
        """Create a tray icon so the preview can stay completely hidden."""
        try:
            import pystray  # type: ignore
            from PIL import Image, ImageDraw  # type: ignore
        except Exception as exc:
            print(f"System tray unavailable: {exc}")
            return False

        image = Image.new("RGB", (64, 64), "#050806")
        draw = ImageDraw.Draw(image)
        accent = "#8ab4f8"
        # Compact cat silhouette matching the physical display's theme.
        draw.polygon(((12, 24), (18, 8), (28, 21), (36, 21), (47, 8), (52, 25)), fill=accent)
        draw.rounded_rectangle((12, 20, 52, 54), radius=12, fill=accent)
        draw.ellipse((23, 32, 27, 37), fill="#050806")
        draw.ellipse((38, 32, 42, 37), fill="#050806")

        def schedule(callback):
            return lambda _icon, _item: self.root.after(0, callback)

        menu = pystray.Menu(
            pystray.MenuItem("显示预览", schedule(self.show_window), default=True),
            pystray.MenuItem("隐藏预览", schedule(self.hide_window)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出 Codex OLED", schedule(self.exit_app)),
        )
        self.tray_icon = pystray.Icon("CodexOLED", image, "Codex OLED", menu)
        self.tray_icon.run_detached()
        return True

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.root.lift()

    def hide_window(self) -> None:
        self.root.withdraw()

    def exit_app(self) -> None:
        if self.tray_icon is not None:
            self.tray_icon.stop()
        self.root.destroy()

    def disconnect_serial(self) -> None:
        """Release a disappeared USB CDC port and force the next state resend."""
        if self.serial is not None:
            try:
                self.serial.close()
            except Exception:
                pass
        self.serial = None
        self.port = None
        self.last_wire = ""
        self.last_sent_at = 0.0

    def ensure_serial(self) -> bool:
        """Reconnect after an RP2040 unplug/replug, including a changed COM port."""
        if self.serial is not None:
            return True
        now = time.monotonic()
        if now < self.next_connect_at:
            return False
        self.next_connect_at = now + 1.5
        candidate = resolve_port(self.port_request)
        if not candidate:
            return False
        try:
            import serial  # type: ignore
            self.serial = serial.Serial(candidate, 115200, timeout=0.1)
            self.port = candidate
            self.last_wire = ""
            self.last_sent_at = 0.0
            print(f"RP2040 connected: {candidate}")
            return True
        except Exception as exc:
            self.serial = None
            self.port = None
            print(f"RP2040 not ready ({candidate}): {exc}")
            return False

    def publish(self, status: dict[str, str], online: bool) -> None:
        if not self.ensure_serial():
            return
        wire = json.dumps({"frame": status["frame"], "detail": status["detail"], "online": online})
        now = time.monotonic()
        # A USB open can reset the RP2040. Keep a small heartbeat until its
        # startup animation ends, and thereafter to recover from any reset.
        if wire != self.last_wire or now - self.last_sent_at >= STATUS_HEARTBEAT_SECONDS:
            try:
                self.serial.write((wire + "\n").encode("utf-8"))
                self.serial.flush()
                self.last_wire = wire
                self.last_sent_at = now
            except Exception as exc:
                print(f"RP2040 disconnected: {exc}")
                self.disconnect_serial()

    def draw(self, status: dict[str, str], online: bool) -> None:
        name, accent = FRAMES[status["frame"]]
        c = self.canvas
        c.delete("all")
        c.create_rectangle(0, 0, OLED_W * SCALE, OLED_H * SCALE, fill="#050806", outline="")
        c.create_rectangle(5 * SCALE, 5 * SCALE, 123 * SCALE, 59 * SCALE, outline=accent, width=1 * SCALE)
        dot = "●" if online else "○"
        c.create_text(11 * SCALE, 12 * SCALE, anchor="w", text=f"{dot} CODEX", fill=accent,
                      font=("Consolas", 9 * SCALE, "bold"))
        c.create_text(11 * SCALE, 27 * SCALE, anchor="w", text=name, fill="#d8f7cf",
                      font=("Consolas", 14 * SCALE, "bold"))
        c.create_text(11 * SCALE, 44 * SCALE, anchor="w", text=status["detail"][:23], fill="#d8f7cf",
                      font=("Consolas", 6 * SCALE), width=105 * SCALE)
        age = status["updated_at"].replace("T", " ")[-8:] or time.strftime("%H:%M:%S")
        c.create_text(117 * SCALE, 55 * SCALE, anchor="e", text=age, fill="#6e9566",
                      font=("Consolas", 5 * SCALE))

    def tick(self) -> None:
        status = read_status()
        online = codex_running()
        self.draw(status, online)
        self.publish(status, online)
        self.root.after(250, self.tick)


def main(default_hidden: bool = False) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--port",
        default="auto",
        help="RP2040-Zero USB CDC COM port, or auto (default)",
    )
    parser.add_argument(
        "--hidden",
        action="store_true",
        help="start in the Windows notification area without the preview window",
    )
    args = parser.parse_args()
    app = StatusWindow(args.port, start_hidden=default_hidden or args.hidden)
    app.root.mainloop()


if __name__ == "__main__":
    main()
