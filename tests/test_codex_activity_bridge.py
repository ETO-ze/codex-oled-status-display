import unittest

from host.codex_activity_bridge import aggregate_session_statuses, status_from_record, tool_activity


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
        self.assertEqual(aggregate_session_statuses(statuses), ("TOOL", "LONG BUILD RUNNING"))

    def test_latest_active_project_supplies_detail(self):
        statuses = [
            (("THINK", "OLDER PROJECT"), 10.0),
            (("TOOL", "NEWER PROJECT"), 20.0),
        ]
        self.assertEqual(aggregate_session_statuses(statuses), ("TOOL", "NEWER PROJECT"))


if __name__ == "__main__":
    unittest.main()
