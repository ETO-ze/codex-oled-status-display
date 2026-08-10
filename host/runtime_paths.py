"""Shared runtime paths for source and frozen Codex OLED applications."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def status_path() -> Path:
    """Return a writable shared status path for this runtime mode."""
    if getattr(sys, "frozen", False):
        local_app_data = os.environ.get("LOCALAPPDATA")
        root = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        root = root / "CodexOLED"
        root.mkdir(parents=True, exist_ok=True)
        return root / "status.json"
    return Path(__file__).with_name("status.json")


def codex_session_roots() -> tuple[Path, ...]:
    """Find standard and relocated Codex session directories."""
    homes: list[Path] = []
    configured = os.environ.get("CODEX_HOME")
    if configured:
        homes.append(Path(configured))
    homes.append(Path.home() / ".codex")

    roots: list[Path] = []
    seen: set[str] = set()
    for home in homes:
        session_root = home / "sessions"
        key = os.path.normcase(os.path.abspath(str(session_root)))
        if key not in seen:
            seen.add(key)
            roots.append(session_root)
    return tuple(roots)
