"""Always-on-top 1.3-inch OLED preview and optional USB-serial publisher."""
from __future__ import annotations

import argparse
import json
import subprocess
import time
import tkinter as tk
from pathlib import Path


STATUS_PATH = Path(__file__).with_name("status.json")
OLED_W, OLED_H, SCALE = 128, 64, 4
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
    markers = ("rp2040", "rpi-rp2", "pico", "usb serial")
    for candidate in list_ports.comports():
        description = " ".join(
            str(value or "")
            for value in (candidate.device, candidate.description, candidate.manufacturer)
        ).lower()
        if any(marker in description for marker in markers):
            print(f"Using RP2040 serial port: {candidate.device}")
            return candidate.device
    print("No RP2040 USB CDC port found; preview remains active.")
    return None


class StatusWindow:
    def __init__(self, port: str | None) -> None:
        self.port = resolve_port(port)
        self.last_wire = ""
        self.serial = None
        if self.port:
            try:
                import serial  # type: ignore
                self.serial = serial.Serial(self.port, 115200, timeout=0.1)
            except Exception as exc:
                print(f"Serial disabled ({self.port}): {exc}")

        self.root = tk.Tk()
        self.root.title("Codex OLED · 1.3 in")
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.canvas = tk.Canvas(self.root, width=OLED_W * SCALE, height=OLED_H * SCALE,
                                highlightthickness=0, bg="#050806")
        self.canvas.pack()
        self.tick()

    def publish(self, status: dict[str, str], online: bool) -> None:
        if not self.serial:
            return
        wire = json.dumps({"frame": status["frame"], "detail": status["detail"], "online": online})
        if wire != self.last_wire:
            self.serial.write((wire + "\n").encode("utf-8"))
            self.last_wire = wire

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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--port",
        default="auto",
        help="RP2040-Zero USB CDC COM port, or auto (default)",
    )
    args = parser.parse_args()
    app = StatusWindow(args.port)
    app.root.mainloop()


if __name__ == "__main__":
    main()
