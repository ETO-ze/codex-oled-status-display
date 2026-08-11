"""Shared runtime paths for source and frozen Codex OLED applications."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def app_data_dir() -> Path:
    """Return the writable per-user directory shared by packaged components."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    root = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    root = root / "CodexOLED"
    root.mkdir(parents=True, exist_ok=True)
    return root


def status_path() -> Path:
    """Return a writable shared status path for this runtime mode."""
    if getattr(sys, "frozen", False):
        return app_data_dir() / "status.json"
    return Path(__file__).with_name("status.json")


def log_path() -> Path:
    return app_data_dir() / "CodexOLED.log"


def show_request_path() -> Path:
    """Cross-process signal used by shortcuts to reveal the tray window."""
    return app_data_dir() / "show.request"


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
        key = os.path.normcase(os.path.realpath(str(session_root)))
        if key not in seen:
            seen.add(key)
            roots.append(session_root)
    return tuple(roots)


def codex_state_databases() -> tuple[Path, ...]:
    """Return Codex Desktop thread indexes beside the configured homes."""
    databases: list[Path] = []
    seen: set[str] = set()
    for session_root in codex_session_roots():
        database = session_root.parent / "state_5.sqlite"
        key = os.path.normcase(os.path.realpath(str(database)))
        if key not in seen:
            seen.add(key)
            databases.append(database)
    return tuple(databases)
