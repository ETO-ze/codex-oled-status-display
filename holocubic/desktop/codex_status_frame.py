from __future__ import annotations

from io import BytesIO
import json
import math
import os
from pathlib import Path
import time

from PIL import Image, ImageDraw, ImageFont


STATUS = {
    "IDLE": {"accent": "#42E8FF", "ink": "#D7FBFF"},
    "THINK": {"accent": "#FFCC4D", "ink": "#FFF1B8"},
    "TOOL": {"accent": "#B9FF57", "ink": "#E8FFD0"},
    "DONE": {"accent": "#63FFA7", "ink": "#D7FFE8"},
    "ERROR": {"accent": "#FF548B", "ink": "#FFD6E4"},
}
BG, PANEL, GRID, MUTED = "#070C17", "#0D1727", "#16243A", "#8298B5"


class CodexStatusFrame:
    """High-contrast 240×240 Codex screen with a classic animated pixel cat."""

    def __init__(self) -> None:
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        self.status_path = root / "CodexOLED" / "status.json"
        self.font_header = self._font("consolab.ttf", 14)
        self.font_task = self._font("consolab.ttf", 17)
        self.font_detail = self._font("consola.ttf", 14)
        self.font_title = self._font("consolab.ttf", 39)
        self.started_at = time.monotonic()
        self.state = "IDLE"

    @staticmethod
    def _font(name: str, size: int):
        path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            return ImageFont.load_default()

    def _status(self) -> tuple[str, str, int]:
        try:
            raw = json.loads(self.status_path.read_text(encoding="utf-8"))
            frame = str(raw.get("frame", "IDLE")).upper()
            return frame if frame in STATUS else "ERROR", str(raw.get("detail", "WAITING FOR CODEX"))[:30], max(0, int(raw.get("active_count", 0)))
        except (OSError, ValueError, json.JSONDecodeError, TypeError):
            return "IDLE", "WAITING FOR CODEX", 0

    def read_state(self) -> tuple[str, int]:
        """Return only safe state metadata for the automatic screen switcher."""
        frame, _detail, count = self._status()
        return frame, count

    @staticmethod
    def _one_line(detail: str, width: int = 25) -> str:
        words, line = detail.replace("_", " ").split(), ""
        for word in words:
            candidate = (line + " " + word).strip()
            if len(candidate) > width:
                return (line or word)[:width]
            line = candidate
        return line or "WAITING FOR CODEX"

    def _pixel_cat(self, draw: ImageDraw.ImageDraw, x: int, y: int, color: str, phase: int, unit: int = 4) -> None:
        # A deliberately classic 8-bit cat: ears, face, paws and blinking eyes.
        blocks = ((1, 1), (2, 0), (4, 0), (5, 1), (0, 2), (1, 2), (2, 2), (3, 2), (4, 2), (5, 2), (6, 2),
                  (0, 3), (1, 3), (2, 3), (3, 3), (4, 3), (5, 3), (6, 3), (1, 4), (2, 4), (3, 4), (4, 4), (5, 4))
        for bx, by in blocks:
            draw.rectangle((x + bx * unit, y + by * unit, x + bx * unit + unit - 1, y + by * unit + unit - 1), fill=color)
        eye = BG if phase % 10 < 8 else color
        draw.rectangle((x + 2 * unit, y + 3 * unit, x + 3 * unit - 1, y + 4 * unit - 1), fill=eye)
        draw.rectangle((x + 5 * unit, y + 3 * unit, x + 6 * unit - 1, y + 4 * unit - 1), fill=eye)

    # The lower panel deliberately stays information-first. The cat remains a
    # small identity mark in the header, while these are the original compact
    # state glyphs rather than a second mascot scene.
    def _idle_scene(self, draw: ImageDraw.ImageDraw, color: str, phase: int) -> None:
        bob = 1 if phase % 12 < 6 else 0
        draw.arc((72, 165 + bob, 168, 213 + bob), 10, 170, fill=color, width=4)
        draw.arc((95, 183 + bob, 121, 201 + bob), 180, 355, fill=color, width=2)
        for idx, (x, y) in enumerate(((172, 172), (189, 161), (204, 149))):
            draw.text((x, y - ((phase + idx * 3) % 12) // 3), "z", font=self.font_detail, fill="#73B7CF")

    def _think_scene(self, draw: ImageDraw.ImageDraw, color: str, phase: int) -> None:
        cx, cy = 120, 186
        for radius, start in ((48, 0), (34, 100), (19, 205)):
            draw.arc((cx - radius, cy - radius, cx + radius, cy + radius), start + phase * 7, start + phase * 7 + 240, fill="#35506B", width=2)
            angle = math.radians(start + phase * 7)
            px, py = int(cx + radius * math.cos(angle)), int(cy + radius * math.sin(angle))
            draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=color)
        draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill="#F86BFF")

    def _tool_scene(self, draw: ImageDraw.ImageDraw, color: str, phase: int) -> None:
        draw.rounded_rectangle((30, 170, 210, 216), radius=10, fill="#0B2130", outline="#24566A", width=2)
        for index in range(5):
            x = 40 + ((index * 38 - phase * 3) % 152)
            draw.rounded_rectangle((x, 181, x + 24, 205), radius=4, fill=color if index % 2 else "#45A6FF")
            draw.line((x + 5, 188, x + 18, 188), fill=BG, width=2)
            draw.line((x + 5, 195, x + 14, 195), fill=BG, width=2)

    def _done_scene(self, draw: ImageDraw.ImageDraw, color: str, phase: int) -> None:
        bounce = 2 if phase % 14 < 7 else 0
        draw.ellipse((72, 151 - bounce, 168, 222 - bounce), fill="#102D28", outline=color, width=2)
        draw.line((88, 188 - bounce, 111, 207 - bounce), fill=color, width=7)
        draw.line((111, 207 - bounce, 153, 163 - bounce), fill=color, width=7)
        for x, y, shade in ((53, 164, "#45A6FF"), (181, 159, "#F86BFF"), (54, 210, "#FFCC4D"), (181, 211, "#FF7B54")):
            draw.rectangle((x, y, x + 6, y + 6), fill=shade)

    def _error_scene(self, draw: ImageDraw.ImageDraw, color: str, phase: int) -> None:
        shift = -3 if phase % 6 == 0 else 3 if phase % 6 == 1 else 0
        for idx, (y, length) in enumerate(((162, 111), (178, 145), (194, 91), (210, 132))):
            x = 47 + ((phase * 5 + idx * 19) % 16) + shift
            draw.rectangle((x, y, x + length, y + 5), fill=color if idx % 2 else "#F86BFF")

    def __call__(self) -> bytes:
        frame, detail, count = self._status()
        self.state = frame
        color, ink = STATUS[frame]["accent"], STATUS[frame]["ink"]
        phase = int((time.monotonic() - self.started_at) * 8)
        image = Image.new("RGB", (240, 240), BG)
        draw = ImageDraw.Draw(image)
        for position in range(16, 240, 16):
            draw.line((position, 11, position, 229), fill=GRID)
        for position in range(20, 231, 16):
            draw.line((10, position, 230, position), fill=GRID)
        draw.rounded_rectangle((8, 8, 231, 231), radius=17, fill=BG, outline="#2B4661", width=2)
        draw.rounded_rectangle((16, 16, 224, 49), radius=10, fill=PANEL, outline="#213B55", width=2)
        self._pixel_cat(draw, 24, 20, color, phase, 4)
        draw.text((58, 24), "CODEX  LIVE", font=self.font_header, fill=ink)
        draw.rounded_rectangle((172, 20, 216, 44), radius=9, fill="#162B40", outline=color, width=2)
        draw.text((181, 22), f"T{count}", font=self.font_task, fill=color)
        draw.text((19, 57), frame, font=self.font_title, fill=color)
        draw.rectangle((20, 104, 220, 107), fill=color)
        draw.text((21, 116), self._one_line(detail), font=self.font_detail, fill=ink)
        {"IDLE": self._idle_scene, "THINK": self._think_scene, "TOOL": self._tool_scene, "DONE": self._done_scene, "ERROR": self._error_scene}[frame](draw, color, phase)
        output = BytesIO()
        # The ESP32 receiver consumes one 10 KB socket chunk at a time.  Keep
        # the 240 px status frame below that boundary for smooth acknowledgments.
        image.save(output, format="JPEG", quality=54, optimize=False, subsampling=2)
        return output.getvalue()
