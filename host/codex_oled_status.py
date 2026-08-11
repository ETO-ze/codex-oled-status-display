"""Always-on-top 1.3-inch OLED preview and optional USB-serial publisher."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
import queue
import subprocess
import time
import tkinter as tk
from pathlib import Path
from typing import Any

try:
    from runtime_paths import log_path, show_request_path, status_path
except ImportError:  # package-style imports used by host-side tests
    from .runtime_paths import log_path, show_request_path, status_path


STATUS_PATH = status_path()
SHOW_REQUEST_PATH = show_request_path()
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


def read_status() -> dict[str, Any]:
    try:
        status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        status = {"frame": "ERROR", "detail": "No status.json"}
    frame = str(status.get("frame", "ERROR")).upper()
    try:
        active_count = max(0, int(status.get("active_count", 0)))
    except (TypeError, ValueError):
        active_count = 0
    return {
        "frame": frame if frame in FRAMES else "ERROR",
        "detail": str(status.get("detail", ""))[:42],
        "updated_at": str(status.get("updated_at", "")),
        "active_count": active_count,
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
        self.root.title("Codex OLED Control Center")
        self.root.geometry("860x500")
        self.root.configure(bg="#0b0f14")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)
        self.ui_actions: queue.Queue[str] = queue.Queue()
        self.build_dashboard()
        self.tray_icon = None
        tray_ready = self.setup_tray()
        if start_hidden and tray_ready:
            self.root.withdraw()
        self.tick()

    def build_dashboard(self) -> None:
        """Build the desktop control center around the live OLED preview."""
        bg = "#0b0f14"
        card = "#111820"
        muted = "#8291a3"
        text = "#e6edf3"

        header = tk.Frame(self.root, bg=bg, height=76)
        header.pack(fill="x", padx=24, pady=(18, 8))
        header.pack_propagate(False)
        logo = tk.Canvas(header, width=48, height=48, bg=bg, highlightthickness=0)
        logo.pack(side="left", pady=6)
        logo.create_polygon(7, 20, 12, 5, 21, 17, 29, 17, 38, 5, 42, 21, fill="#8ab4f8")
        logo.create_oval(7, 14, 43, 48, fill="#8ab4f8", outline="")
        logo.create_oval(17, 27, 21, 31, fill=bg, outline="")
        logo.create_oval(30, 27, 34, 31, fill=bg, outline="")
        titles = tk.Frame(header, bg=bg)
        titles.pack(side="left", padx=(12, 0), pady=5)
        tk.Label(titles, text="CODEX OLED", bg=bg, fg=text,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w")
        tk.Label(titles, text="Control Center  ·  RP2040 live status display", bg=bg,
                 fg=muted, font=("Segoe UI", 9)).pack(anchor="w")
        self.header_connection = tk.Label(
            header, text="●  DEVICE OFFLINE", bg="#24191d", fg="#ff7b72",
            font=("Segoe UI", 9, "bold"), padx=12, pady=7,
        )
        self.header_connection.pack(side="right", pady=14)

        content = tk.Frame(self.root, bg=bg)
        content.pack(fill="both", expand=True, padx=24)

        preview_card = tk.Frame(content, bg=card, highlightthickness=1,
                                highlightbackground="#26313d")
        preview_card.pack(side="left", fill="y")
        preview_title = tk.Frame(preview_card, bg=card)
        preview_title.pack(fill="x", padx=14, pady=(11, 8))
        tk.Label(preview_title, text="OLED LIVE PREVIEW", bg=card, fg=muted,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Label(preview_title, text="128 × 64", bg=card, fg="#526273",
                 font=("Consolas", 9)).pack(side="right")
        self.canvas = tk.Canvas(preview_card, width=OLED_W * SCALE, height=OLED_H * SCALE,
                                highlightthickness=0, bg="#050806")
        self.canvas.pack(padx=12, pady=(0, 12))

        info = tk.Frame(content, bg=card, width=270, highlightthickness=1,
                        highlightbackground="#26313d")
        info.pack(side="right", fill="both", expand=True, padx=(16, 0))
        info.pack_propagate(False)
        tk.Label(info, text="DEVICE", bg=card, fg=muted,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=18, pady=(16, 5))
        self.device_label = tk.Label(info, text="RP2040-Zero", bg=card, fg=text,
                                     font=("Segoe UI", 14, "bold"))
        self.device_label.pack(anchor="w", padx=18)
        self.port_label = tk.Label(info, text="Searching for USB serial…", bg=card,
                                   fg="#ffb454", font=("Segoe UI", 9))
        self.port_label.pack(anchor="w", padx=18, pady=(2, 13))
        tk.Frame(info, bg="#26313d", height=1).pack(fill="x", padx=18)
        tk.Label(info, text="CODEX ACTIVITY", bg=card, fg=muted,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=18, pady=(14, 6))
        self.state_label = tk.Label(info, text="IDLE", bg="#172033", fg="#8ab4f8",
                                    font=("Consolas", 13, "bold"), padx=10, pady=4)
        self.state_label.pack(anchor="w", padx=18)
        self.detail_label = tk.Label(info, text="Waiting for Codex activity", bg=card,
                                     fg=text, font=("Segoe UI", 10), wraplength=220,
                                     justify="left")
        self.detail_label.pack(anchor="w", padx=18, pady=(9, 3))
        self.updated_label = tk.Label(info, text="Local-only activity bridge", bg=card,
                                      fg=muted, font=("Segoe UI", 8))
        self.updated_label.pack(anchor="w", padx=18)

        actions = tk.Frame(info, bg=card)
        actions.pack(side="bottom", fill="x", padx=18, pady=16)
        secondary_actions = tk.Frame(actions, bg=card)
        secondary_actions.pack(fill="x")
        tk.Button(secondary_actions, text="Reconnect", command=self.reconnect_device,
                  bg="#1c2733", fg=text, activebackground="#2a3948",
                  activeforeground=text, relief="flat", bd=0, padx=12, pady=7,
                  font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True)
        tk.Button(secondary_actions, text="Open log", command=self.open_log,
                  bg="#1c2733", fg=text, activebackground="#2a3948",
                  activeforeground=text, relief="flat", bd=0, padx=12, pady=7,
                  font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(7, 0))
        tk.Button(actions, text="Hide to tray", command=self.hide_window,
                  bg="#2f81f7", fg="white", activebackground="#58a6ff",
                  activeforeground="white", relief="flat", bd=0, padx=12, pady=7,
                  font=("Segoe UI", 9, "bold")).pack(fill="x", pady=(7, 0))

        footer = tk.Frame(self.root, bg=bg, height=34)
        footer.pack(fill="x", padx=24, pady=(8, 10))
        tk.Label(footer, text="●  Local privacy mode", bg=bg, fg="#3fb950",
                 font=("Segoe UI", 8, "bold")).pack(side="left")
        tk.Label(footer, text="Close window → stays active in tray", bg=bg, fg=muted,
                 font=("Segoe UI", 8)).pack(side="right")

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

        def schedule(action):
            return lambda _icon, _item: self.ui_actions.put(action)

        menu = pystray.Menu(
            pystray.MenuItem("打开控制中心", schedule("show"), default=True),
            pystray.MenuItem("隐藏到托盘", schedule("hide")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出 Codex OLED", schedule("exit")),
        )
        self.tray_icon = pystray.Icon("CodexOLED", image, "Codex OLED", menu)
        self.tray_icon.run_detached()
        return True

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.root.focus_force()
        self.root.after(400, lambda: self.root.attributes("-topmost", False))

    def hide_window(self) -> None:
        self.root.withdraw()

    def exit_app(self) -> None:
        if self.tray_icon is not None:
            self.tray_icon.stop()
        self.root.destroy()

    def reconnect_device(self) -> None:
        print("Manual RP2040 reconnect requested.")
        self.disconnect_serial()
        self.next_connect_at = 0.0

    def open_log(self) -> None:
        try:
            os.startfile(log_path())
        except OSError as exc:
            print(f"Unable to open log: {exc}")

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

    def publish(self, status: dict[str, Any], online: bool) -> None:
        if not self.ensure_serial():
            return
        wire = json.dumps({
            "frame": status["frame"],
            "detail": status["detail"],
            "online": online,
            "active_count": status["active_count"],
        })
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

    def draw(self, status: dict[str, Any], online: bool) -> None:
        name, accent = FRAMES[status["frame"]]
        c = self.canvas
        c.delete("all")
        c.create_rectangle(0, 0, OLED_W * SCALE, OLED_H * SCALE, fill="#050806", outline="")
        c.create_rectangle(5 * SCALE, 5 * SCALE, 123 * SCALE, 59 * SCALE, outline=accent, width=1 * SCALE)
        dot = "\u25cf" if online else "\u25cb"
        c.create_text(11 * SCALE, 12 * SCALE, anchor="w", text=f"{dot} CODEX", fill=accent,
                      font=("Consolas", 9 * SCALE, "bold"))
        count_text = "--" if not online else f"T{status['active_count']}"
        c.create_text(117 * SCALE, 12 * SCALE, anchor="e", text=count_text, fill=accent,
                      font=("Consolas", 7 * SCALE, "bold"))
        c.create_text(11 * SCALE, 27 * SCALE, anchor="w", text=name, fill="#d8f7cf",
                      font=("Consolas", 14 * SCALE, "bold"))
        c.create_text(11 * SCALE, 44 * SCALE, anchor="w", text=status["detail"][:23], fill="#d8f7cf",
                      font=("Consolas", 6 * SCALE), width=105 * SCALE)
        try:
            age = datetime.fromisoformat(status["updated_at"].replace("Z", "+00:00")).astimezone().strftime("%H:%M:%S")
        except (ValueError, AttributeError):
            age = time.strftime("%H:%M:%S")
        c.create_text(117 * SCALE, 55 * SCALE, anchor="e", text=age, fill="#6e9566",
                      font=("Consolas", 5 * SCALE))
        connected = self.serial is not None
        if connected:
            self.header_connection.configure(text="●  DEVICE CONNECTED", bg="#10261b", fg="#3fb950")
            self.port_label.configure(text=f"{self.port}  ·  USB serial connected", fg="#3fb950")
        else:
            self.header_connection.configure(text="●  SEARCHING FOR DEVICE", bg="#2b2215", fg="#ffb454")
            self.port_label.configure(text="Searching for RP2040 USB serial…", fg="#ffb454")
        self.state_label.configure(text=name, fg=accent, bg="#172033")
        self.detail_label.configure(text=status["detail"] or "Waiting for Codex activity")
        codex_state = "Codex online" if online else "Codex is not running"
        self.updated_label.configure(text=f"{codex_state}  ·  {age}")

    def tick(self) -> None:
        try:
            while True:
                action = self.ui_actions.get_nowait()
                if action == "show":
                    self.show_window()
                elif action == "hide":
                    self.hide_window()
                elif action == "exit":
                    self.exit_app()
                    return
        except queue.Empty:
            pass
        if SHOW_REQUEST_PATH.exists():
            try:
                SHOW_REQUEST_PATH.unlink()
            except OSError:
                pass
            self.show_window()
        status = read_status()
        online = codex_running()
        self.publish(status, online)
        self.draw(status, online)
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
    parser.add_argument(
        "--show",
        action="store_true",
        help="show the control center (used by the desktop shortcut)",
    )
    args = parser.parse_args()
    app = StatusWindow(args.port, start_hidden=default_hidden or args.hidden)
    app.root.mainloop()


if __name__ == "__main__":
    main()
