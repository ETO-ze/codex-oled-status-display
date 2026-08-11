import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import host.codex_activity_bridge as activity_bridge
from host.codex_activity_bridge import BridgeState, aggregate_session_statuses, status_from_record, tool_activity


class ActivityBridgeTests(unittest.TestCase):
    def test_tool_input_is_reduced_to_whitelisted_activity(self):
        self.assertEqual(
            tool_activity("exec", "await tools.apply_patch(secret_arguments)"),
            "EDITING PROJECT FILES",
        )

    def test_unknown_tool_does_not_expose_its_name_or_arguments(self):
        self.assertEqual(tool_activity("private_tool", "sensitive text"), "RUNNING LOCAL ACTION")

    def test_successful_tool_output_preserves_previous_action(self):
        record = {"type": "response_item", "payload": {"type": "custom_tool_call_output"}}
        self.assertIsNone(status_from_record(record))

    def test_commentary_is_not_done(self):
        record = {
            "type": "event_msg",
            "payload": {"type": "agent_message", "phase": "commentary"},
        }
        self.assertEqual(status_from_record(record), ("THINK", "UPDATING PROGRESS"))

    def test_active_project_beats_newer_completed_project(self):
        statuses = [
            (("TOOL", "LONG BUILD RUNNING"), 10.0),
            (("DONE", "OTHER TASK COMPLETE"), 20.0),
        ]
        self.assertEqual(aggregate_session_statuses(statuses), ("TOOL", "LONG BUILD RUNNING", 1))

    def test_latest_active_project_supplies_detail(self):
        statuses = [
            (("THINK", "OLDER PROJECT"), 10.0),
            (("TOOL", "NEWER PROJECT"), 20.0),
        ]
        self.assertEqual(aggregate_session_statuses(statuses), ("TOOL", "NEWER PROJECT", 2))

    def test_completed_and_error_sessions_are_not_counted_as_executing(self):
        statuses = [
            (("ERROR", "FAILED PROJECT"), 30.0),
            (("DONE", "FINISHED PROJECT"), 20.0),
            (("THINK", "ACTIVE PROJECT"), 10.0),
        ]
        self.assertEqual(aggregate_session_statuses(statuses), ("ERROR", "FAILED PROJECT", 1))

    def test_done_transitions_to_idle_only_once(self):
        state = BridgeState()
        done = ("DONE", "TASK COMPLETE", 0)
        self.assertEqual(state.update(done, 0.0), done)
        self.assertIsNone(state.update(done, 11.0))
        self.assertEqual(state.update(done, 12.0), ("IDLE", "CAT NAPPING", 0))
        self.assertIsNone(state.update(done, 24.0))

    def test_active_status_interrupts_completed_idle(self):
        state = BridgeState()
        done = ("DONE", "TASK COMPLETE", 0)
        self.assertEqual(state.update(done, 0.0), done)
        self.assertEqual(state.update(done, 12.0), ("IDLE", "CAT NAPPING", 0))
        self.assertEqual(
            state.update(("TOOL", "LONG BUILD", 3), 13.0),
            ("TOOL", "LONG BUILD", 3),
        )

    def test_count_change_is_published_even_when_activity_text_is_unchanged(self):
        state = BridgeState()
        self.assertEqual(
            state.update(("TOOL", "RUNNING PROJECTS", 1), 0.0),
            ("TOOL", "RUNNING PROJECTS", 1),
        )
        self.assertEqual(
            state.update(("TOOL", "RUNNING PROJECTS", 2), 1.0),
            ("TOOL", "RUNNING PROJECTS", 2),
        )

    def test_thread_index_keeps_long_running_session_visible(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sessions = root / "sessions"
            sessions.mkdir()
            rollout = sessions / "long-running.jsonl"
            rollout.write_text("{}\n", encoding="utf-8")
            old = time.time() - activity_bridge.ACTIVE_SESSION_STALE_SECONDS - 60
            os.utime(rollout, (old, old))

            database = root / "state_5.sqlite"
            connection = sqlite3.connect(database)
            connection.execute(
                "CREATE TABLE threads (rollout_path TEXT, updated_at INTEGER, updated_at_ms INTEGER)"
            )
            connection.execute(
                "INSERT INTO threads VALUES (?, ?, ?)",
                (str(rollout), int(time.time()), int(time.time() * 1000)),
            )
            connection.commit()
            connection.close()

            with patch.object(activity_bridge, "CODEX_SESSIONS", (sessions,)), patch.object(
                activity_bridge, "CODEX_STATE_DATABASES", (database,)
            ):
                recent = activity_bridge.CodexSessionFollower.recent_sessions()
            self.assertIn(activity_bridge.CodexSessionFollower.canonical_path(rollout), recent)


if __name__ == "__main__":
    unittest.main()
