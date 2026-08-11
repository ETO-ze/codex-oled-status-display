"""Publish local Codex Desktop activity to the OLED status file.

This is intentionally a local-only adapter.  It watches recent Codex session
JSONL files and writes only a generic aggregate activity label to status.json;
conversation text, tool arguments and tool output never leave the computer.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from runtime_paths import codex_session_roots, codex_state_databases, status_path
except ImportError:  # package-style imports used by host-side tests
    from .runtime_paths import codex_session_roots, codex_state_databases, status_path


CODEX_SESSIONS = codex_session_roots()
CODEX_STATE_DATABASES = codex_state_databases()
STATUS_PATH = status_path()
POLL_SECONDS = 0.25
TAIL_BYTES = 128 * 1024
DONE_TO_IDLE_SECONDS = 12.0
ACTIVE_SESSION_STALE_SECONDS = 30 * 60.0


TOOL_ACTIVITY_MARKERS = (
    ("apply_patch", "EDITING PROJECT FILES"),
    ("shell_command", "RUNNING PROJECT CHECKS"),
    ("web__run", "SEARCHING DOCUMENTATION"),
    ("imagegen", "GENERATING VISUALS"),
    ("view_image", "INSPECTING IMAGE"),
    ("update_plan", "UPDATING WORK PLAN"),
    ("wait", "WAITING FOR PROCESS"),
)


def tool_activity(name: object, tool_input: object = "") -> str:
    """Return a safe label without exposing tool arguments or command text."""
    tool_name = str(name or "tool").lower()
    searchable = tool_name + " " + str(tool_input or "").lower()
    for marker, label in TOOL_ACTIVITY_MARKERS:
        if marker in searchable:
            return label
    if "git" in tool_name or "github" in tool_name:
        return "CHECKING SOURCE CONTROL"
    if "serial" in tool_name:
        return "CHECKING DEVICE LINK"
    return "RUNNING LOCAL ACTION"


def status_from_record(record: dict[str, Any]) -> tuple[str, str] | None:
    """Map one Codex JSONL record to the compact OLED state protocol."""
    record_type = record.get("type")
    payload = record.get("payload") or {}
    if not isinstance(payload, dict):
        return None

    if record_type == "event_msg":
        event_type = payload.get("type")
        if event_type == "user_message":
            return "THINK", "ANALYZING REQUEST"
        if event_type == "task_started":
            return "THINK", "PLANNING NEXT STEPS"
        if event_type == "agent_reasoning":
            return "THINK", "REASONING THROUGH TASK"
        if event_type == "task_complete":
            return "DONE", "TASK COMPLETE"
        if event_type == "agent_message":
            return ("DONE", "REPLY READY") if payload.get("phase") in {"final", "final_answer"} else ("THINK", "UPDATING PROGRESS")
        if event_type in {"error", "task_error"}:
            return "ERROR", "CODEX ERROR"
        if event_type == "patch_apply_end":
            return "TOOL", "PROJECT FILES UPDATED"
        if event_type == "web_search_end":
            return "TOOL", "WEB RESEARCH COMPLETE"
        if event_type == "mcp_tool_call_end":
            return "TOOL", "CONNECTED ACTION COMPLETE"

    if record_type == "response_item":
        item_type = payload.get("type")
        if item_type in {"custom_tool_call", "function_call"}:
            return "TOOL", tool_activity(payload.get("name"), payload.get("input"))
        if item_type in {"custom_tool_call_output", "function_call_output"}:
            if payload.get("isError"):
                return "ERROR", "TOOL ERROR"
            # Keep the preceding action label visible until the next meaningful
            # event instead of replacing it with a generic completion message.
            return None
        # Codex emits assistant ``commentary`` messages while a task is still
        # running.  Only its final response may complete the display state.
        if (item_type == "message" and payload.get("role") == "assistant"
                and payload.get("phase") in {"final", "final_answer"}):
            return "DONE", "REPLY READY"

    return None


def aggregate_session_statuses(
    statuses: list[tuple[tuple[str, str], float]],
) -> tuple[str, str, int] | None:
    """Return the visible state plus the number of executing projects."""
    active = [item for item in statuses if item[0][0] in {"ERROR", "TOOL", "THINK"}]
    active_count = sum(item[0][0] in {"TOOL", "THINK"} for item in statuses)
    if active:
        selected = max(active, key=lambda item: item[1])[0]
        return selected[0], selected[1], active_count
    completed = [item for item in statuses if item[0][0] == "DONE"]
    if completed:
        selected = max(completed, key=lambda item: item[1])[0]
        return selected[0], selected[1], active_count
    idle = [item for item in statuses if item[0][0] == "IDLE"]
    if idle:
        selected = max(idle, key=lambda item: item[1])[0]
        return selected[0], selected[1], active_count
    return None


class CodexSessionFollower:
    def __init__(self) -> None:
        self.offsets: dict[Path, int] = {}
        self.statuses: dict[Path, tuple[str, str]] = {}
        self.modified: dict[Path, float] = {}

    @staticmethod
    def canonical_path(path: Path) -> Path:
        text = str(path)
        if text.startswith("\\\\?\\"):
            text = text[4:]
        return Path(os.path.realpath(os.path.abspath(text)))

    @classmethod
    def indexed_session_activity(cls) -> dict[Path, float]:
        """Read thread activity timestamps that continue during long tool calls."""
        cutoff_ms = int((time.time() - ACTIVE_SESSION_STALE_SECONDS) * 1000)
        indexed: dict[Path, float] = {}
        for database in CODEX_STATE_DATABASES:
            if not database.exists():
                continue
            try:
                connection = sqlite3.connect(
                    "file:%s?mode=ro" % database.as_posix(), uri=True, timeout=0.1
                )
                try:
                    rows = connection.execute(
                        "SELECT rollout_path, COALESCE(updated_at_ms, updated_at * 1000) "
                        "FROM threads "
                        "WHERE rollout_path IS NOT NULL "
                        "AND COALESCE(updated_at_ms, updated_at * 1000) >= ?",
                        (cutoff_ms,),
                    )
                    for rollout_path, activity_ms in rows:
                        path = cls.canonical_path(Path(str(rollout_path)))
                        indexed[path] = max(indexed.get(path, 0.0), float(activity_ms) / 1000.0)
                finally:
                    connection.close()
            except (OSError, sqlite3.Error, TypeError, ValueError):
                continue
        return indexed

    @classmethod
    def recent_sessions(cls) -> dict[Path, float]:
        cutoff = time.time() - ACTIVE_SESSION_STALE_SECONDS
        recent: dict[Path, float] = {}
        for root in CODEX_SESSIONS:
            try:
                for item in root.rglob("*.jsonl"):
                    modified = item.stat().st_mtime
                    if modified >= cutoff:
                        path = cls.canonical_path(item)
                        recent[path] = max(recent.get(path, 0.0), modified)
            except (FileNotFoundError, OSError):
                continue
        # The rollout file can remain unchanged throughout a long-running tool.
        # Codex Desktop's thread index is updated while that work is alive, so
        # use it as a liveness supplement without reading conversation content.
        for path, activity in cls.indexed_session_activity().items():
            if path.exists():
                recent[path] = max(recent.get(path, 0.0), activity)
        return recent

    def read_path_updates(self, path: Path) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        try:
            size = path.stat().st_size
            offset = self.offsets.get(path, max(0, size - TAIL_BYTES))
            if size < offset:
                offset = 0
            with path.open("r", encoding="utf-8", errors="replace") as source:
                source.seek(offset)
                if offset:
                    source.readline()  # omit a possible partial first JSON line
                for line in source:
                    try:
                        decoded = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(decoded, dict):
                        records.append(decoded)
                self.offsets[path] = source.tell()
        except OSError:
            return []
        return records

    def read_status(self) -> tuple[str, str, int] | None:
        recent = self.recent_sessions()
        for path, modified in recent.items():
            mapped = latest_status(self.read_path_updates(path))
            if mapped is not None:
                self.statuses[path] = mapped
            self.modified[path] = modified

        stale = set(self.offsets) - set(recent)
        for path in stale:
            self.offsets.pop(path, None)
            self.statuses.pop(path, None)
            self.modified.pop(path, None)

        return aggregate_session_statuses([
            (status, self.modified.get(path, 0.0))
            for path, status in self.statuses.items()
        ])


def write_status(frame: str, detail: str, active_count: int) -> None:
    payload = {
        "frame": frame,
        "detail": detail[:42],
        "active_count": max(0, int(active_count)),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "local-codex-session",
    }
    temporary = STATUS_PATH.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, STATUS_PATH)
    print("%s [%d active]: %s" % (frame, active_count, detail), flush=True)


def latest_status(records: list[dict[str, Any]]) -> tuple[str, str] | None:
    result: tuple[str, str] | None = None
    for record in records:
        mapped = status_from_record(record)
        if mapped is not None:
            result = mapped
    return result


class BridgeState:
    """Convert raw aggregate status into stable DONE-to-IDLE transitions."""

    def __init__(self) -> None:
        self.observed: tuple[str, str, int] | None = None
        self.published: tuple[str, str, int] | None = None
        self.done_since: float | None = None

    def update(
        self, status: tuple[str, str, int] | None, now: float
    ) -> tuple[str, str, int] | None:
        if status != self.observed:
            self.observed = status
            if status is None:
                return None
            self.published = status
            self.done_since = now if status[0] == "DONE" else None
            return status
        if (
            self.published is not None
            and self.published[0] == "DONE"
            and self.done_since is not None
            and now - self.done_since >= DONE_TO_IDLE_SECONDS
        ):
            self.published = ("IDLE", "CAT NAPPING", status[2])
            self.done_since = None
            return self.published
        return None


def run_bridge(once: bool = False) -> None:
    follower = CodexSessionFollower()
    state = BridgeState()
    while True:
        status = follower.read_status()
        update = state.update(status, time.monotonic())
        if update is not None:
            write_status(*update)
        if once:
            return
        time.sleep(POLL_SECONDS)


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Codex Desktop OLED activity bridge")
    parser.add_argument("--once", action="store_true", help="read the current session once and exit")
    args = parser.parse_args()
    run_bridge(args.once)


if __name__ == "__main__":
    main()
