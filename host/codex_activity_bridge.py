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


CODEX_SESSIONS = Path.home() / ".codex" / "sessions"
STATUS_PATH = Path(__file__).with_name("status.json")
POLL_SECONDS = 0.25
TAIL_BYTES = 128 * 1024
DONE_TO_IDLE_SECONDS = 12.0


def status_from_record(record: dict[str, Any]) -> tuple[str, str] | None:
    """Map one Codex JSONL record to the compact OLED state protocol."""
    record_type = record.get("type")
    payload = record.get("payload") or {}
    if not isinstance(payload, dict):
        return None

    if record_type == "event_msg":
        event_type = payload.get("type")
        if event_type == "user_message":
            return "THINK", "REQUEST RECEIVED"
        if event_type == "task_started":
            return "THINK", "THINKING"
        if event_type == "agent_reasoning":
            return "THINK", "THINKING"
        if event_type == "task_complete":
            return "DONE", "TASK COMPLETE"
        if event_type == "agent_message":
            return ("DONE", "REPLY READY") if payload.get("phase") in {"final", "final_answer"} else ("THINK", "UPDATING")
        if event_type in {"error", "task_error"}:
            return "ERROR", "CODEX ERROR"

    if record_type == "response_item":
        item_type = payload.get("type")
        if item_type in {"custom_tool_call", "function_call"}:
            name = str(payload.get("name") or "TOOL").upper()
            return "TOOL", ("TOOL " + name)[:24]
        if item_type in {"custom_tool_call_output", "function_call_output"}:
            if payload.get("isError"):
                return "ERROR", "TOOL ERROR"
            return "TOOL", "TOOL RUNNING"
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
        try:
            return max(CODEX_SESSIONS.rglob("*.jsonl"), key=lambda item: item.stat().st_mtime)
        except (FileNotFoundError, ValueError, OSError):
            return None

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Codex Desktop OLED activity bridge")
    parser.add_argument("--once", action="store_true", help="read the current session once and exit")
    args = parser.parse_args()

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
        if args.once:
            return
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
