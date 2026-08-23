from __future__ import annotations

import json
import base64
from pathlib import Path
import time
import uuid
from dataclasses import dataclass

import serial
from serial.tools import list_ports


PROTOCOL_PREFIX = "DRCFG|"
PROTOCOL_VERSION = 1


@dataclass
class PortInfo:
    device: str
    description: str
    preferred: bool

    @property
    def label(self) -> str:
        return f"{self.device}  —  {self.description}"


def available_ports() -> list[PortInfo]:
    return [
        # CH340 is the board's normal USB-UART.  Never bake a computer-specific
        # COM number into a portable release: Windows assigns it per machine.
        PortInfo(item.device, item.description, item.vid == 0x1A86)
        for item in list_ports.comports()
    ]


class DeviceClient:
    """Generic request/response client; new modules only add small wrapper methods."""

    def __init__(self, port: str, baudrate: int = 115200) -> None:
        self.port = port
        self.baudrate = baudrate
        self.serial: serial.Serial | None = None

    def __enter__(self) -> "DeviceClient":
        self.serial = serial.Serial(self.port, self.baudrate, timeout=0.25, write_timeout=2)
        self.serial.dtr = False
        self.serial.rts = False
        return self

    def __exit__(self, *_args) -> None:
        if self.serial:
            self.serial.close()
            self.serial = None

    def request(self, module: str, action: str, params: dict | None = None, timeout: float = 8) -> dict:
        if not self.serial:
            raise RuntimeError("串口尚未打开")
        request_id = uuid.uuid4().hex[:10]
        payload = {"id": request_id, "module": module, "action": action}
        if params is not None:
            payload["params"] = params
        wire = (PROTOCOL_PREFIX + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        self.serial.write(wire)
        deadline = time.time() + timeout
        while time.time() < deadline:
            line = self.serial.readline().decode("utf-8", "ignore").strip()
            if not line.startswith(PROTOCOL_PREFIX):
                continue
            try:
                response = json.loads(line[len(PROTOCOL_PREFIX) :])
            except json.JSONDecodeError:
                continue
            if response.get("id") == request_id:
                if not response.get("ok"):
                    raise RuntimeError(response.get("error") or "设备拒绝请求")
                return response
        raise TimeoutError(f"设备命令超时：{module}.{action}")

    def wait_ready(self, timeout: float = 16) -> dict:
        deadline = time.time() + timeout
        last_error: Exception | None = None
        while time.time() < deadline:
            try:
                return self.request("system", "ping", timeout=1.2)
            except Exception as exc:
                last_error = exc
        raise RuntimeError("设备没有响应，请确认固件版本并关闭其他串口程序") from last_error

    def capabilities(self) -> list[str]:
        response = self.request("system", "capabilities")
        return response.get("data", {}).get("capabilities", [])

    def launch_app(self, name: str) -> dict:
        return self.request("system", "launch_app", {"name": name})

    def exit_app(self) -> dict:
        return self.request("system", "exit_app")

    def wifi_info(self) -> dict:
        return self.request("system", "wifi_info").get("data", {})

    def wifi_settings(self) -> list[dict]:
        """Read saved SSIDs only; passwords never leave the device."""
        return self.request("system", "wifi_settings").get("data", {}).get("networks", [])

    def set_wifi_settings(self, ssid: str, password: str, slot: int = 0) -> dict:
        return self.request("system", "set_wifi_settings", {"slot": slot, "ssid": ssid, "password": password})

    def set_codex_led(self, state: str) -> dict:
        """Set the temporary Codex status LED animation on the local device."""
        return self.request("system", "codex_led", {"state": state.upper()})

    def set_device_time(self, epoch_utc: int) -> dict:
        """Synchronize the device clock over USB; works without Wi-Fi."""
        return self.request("system", "set_time", {"epoch_utc": int(epoch_utc)})

    def set_weather_location(self, *, city: str, latitude: float, longitude: float,
                             timezone: str, utc_offset_seconds: int) -> dict:
        return self.request(
            "weather",
            "set_location",
            {
                "city": city,
                "latitude": latitude,
                "longitude": longitude,
                "timezone": timezone,
                "utc_offset_seconds": utc_offset_seconds,
            },
        )

    def picture_settings(self) -> dict:
        return self.request("picture", "get_settings").get("data", {})

    def set_picture_settings(self, switch_interval_ms: int) -> dict:
        return self.request("picture", "set_settings", {"switch_interval_ms": switch_interval_ms})

    def list_pictures(self) -> list[str]:
        return self.request("picture", "list").get("data", {}).get("files", [])

    def stock_settings(self) -> dict:
        return self.request("stock", "get_settings").get("data", {})

    def set_stock_settings(self, symbols: str, update_interval_ms: int,
                           switch_interval_ms: int) -> dict:
        return self.request(
            "stock",
            "set_settings",
            {
                "symbols": symbols,
                "update_interval_ms": update_interval_ms,
                "switch_interval_ms": switch_interval_ms,
            },
        )

    def aio_catalog(self) -> dict:
        return self.request("aio", "catalog").get("data", {})

    def aio_settings(self, section: str) -> dict:
        return self.request("aio", "get_settings", {"section": section}).get("data", {})

    def set_aio_settings(self, section: str, **settings) -> dict:
        if section == "rgb":
            keys = ("mode", "min0", "min1", "min2", "max0", "max1", "max2", "step0", "step1", "step2",
                    "min_brightness", "max_brightness", "brightness_step", "time_ms")
            return self.request("aio", "set_settings", {"section": section, "values": [settings[key] for key in keys]})
        return self.request("aio", "set_settings", {"section": section, **settings})

    def upload_picture(self, path: str | Path, filename: str,
                       progress=None, chunk_size: int = 96) -> None:
        content = Path(path).read_bytes()
        self.request("picture", "upload_begin", {"filename": filename, "size": len(content)})
        try:
            for offset in range(0, len(content), chunk_size):
                chunk = content[offset: offset + chunk_size]
                self.request(
                    "picture",
                    "upload_chunk",
                    {"offset": offset, "data": base64.b64encode(chunk).decode("ascii")},
                    timeout=30,
                )
                if progress:
                    progress(min(offset + len(chunk), len(content)), len(content))
            self.request("picture", "upload_end")
        except Exception:
            try:
                self.request("picture", "upload_abort", timeout=2)
            except Exception:
                pass
            raise
