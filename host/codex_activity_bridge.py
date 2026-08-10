"""Publish local Codex Desktop activity to the OLED status file.

This is intentionally a local-only adapter.  It watches the newest Codex
session JSONL file and writes only a generic activity label to status.json;
conversation text, tool arguments and tool output never leave the computer.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from runtime_paths import codex_session_roots, status_path
except ImportError:  # package-style imports used by host-side tests
    from .runtime_paths import codex_session_roots, status_path


CODEX_SESSIONS = codex_session_roots()
STATUS_PATH = status_path()
POLL_SECONDS = 0.25
TAIL_BYTES = 128 * 1024
DONE_TO_IDLE_SECONDS = 12.0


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


class CodexSessionFollower:
    def __init__(self) -> None:
        self.path: Path | None = None
        self.offset = 0

    @staticmethod
    def newest_session() -> Path | None:
        newest: Path | None = None
        newest_time = -1.0
        for root in CODEX_SESSIONS:
            try:
                for item in root.rglob("*.jsonl"):
                    modified = item.stat().st_mtime
                    if modified > newest_time:
                        newest = item
                        newest_time = modified
            except (FileNotFoundError, OSError):
                continue
        return newest

    def read_updates(self) -> list[dict[str, Any]]:
        latest = self.newest_session()
        if latest is None:
            return []
        try:
            size = latest.stat().st_size
        except OSError:
            return []

        changed_file = latest != self.path
        if changed_file:
            self.path = latest
            self.offset = max(0, size - TAIL_BYTES)

        if size < self.offset:
            self.offset = 0

        records: list[dict[str, Any]] = []
        try:
            with latest.open("r", encoding="utf-8", errors="replace") as source:
                source.seek(self.offset)
                if self.offset:
                    source.readline()  # omit a possible partial first JSON line
                for line in source:
                    try:
                        decoded = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(decoded, dict):
                        records.append(decoded)
                self.offset = source.tell()
        except OSError:
            return []
        return records


def write_status(frame: str, detail: str) -> None:
    payload = {
        "frame": frame,
        "detail": detail[:42],
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "local-codex-session",
    }
    temporary = STATUS_PATH.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, STATUS_PATH)
    print("%s: %s" % (frame, detail), flush=True)


def latest_status(records: list[dict[str, Any]]) -> tuple[str, str] | None:
    result: tuple[str, str] | None = None
    for record in records:
        mapped = status_from_record(record)
        if mapped is not None:
            result = mapped
    return result


def run_bridge(once: bool = False) -> None:
    follower = CodexSessionFollower()
    current: tuple[str, str] | None = None
    done_since: float | None = None
    while True:
        status = latest_status(follower.read_updates())
        if status is not None and status != current:
            write_status(*status)
            current = status
            done_since = time.monotonic() if status[0] == "DONE" else None
        if (current is not None and current[0] == "DONE" and done_since is not None
                and time.monotonic() - done_since >= DONE_TO_IDLE_SECONDS):
            current = ("IDLE", "CAT NAPPING")
            done_since = None
            write_status(*current)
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
