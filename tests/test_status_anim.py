import importlib.util
import pathlib
import sys
import unittest


MODULE_PATH = pathlib.Path(__file__).parents[1] / "firmware" / "micropython" / "status_anim.py"
sys.path.insert(0, str(MODULE_PATH.parent))
SPEC = importlib.util.spec_from_file_location("status_anim", MODULE_PATH)
status_anim = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(status_anim)


class FakeOled:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def record(*args):
            self.calls.append((name, args))
        return record


class StatusAnimationTests(unittest.TestCase):
    def test_every_status_scene_renders_and_shows(self):
        for frame in ("THINK", "TOOL", "DONE", "ERROR", "TEST"):
            oled = FakeOled()
            state = {"frame": frame, "detail": "CURRENT PROJECT ACTIVITY", "online": True}
            status_anim.draw_status_animation(oled, state, 560, 0)
            self.assertEqual(oled.calls[-1], ("show", ()), frame)

    def test_long_detail_is_drawn_twice_for_seamless_ticker(self):
        oled = FakeOled()
        state = {"frame": "TOOL", "detail": "A VERY LONG CURRENT PROJECT ACTIVITY", "online": True}
        status_anim.draw_status_animation(oled, state, 900, 0)
        text_calls = [args for name, args in oled.calls if name == "text" and args[0] == state["detail"]]
        self.assertEqual(len(text_calls), 2)

    def test_large_cat_badge_is_drawn_in_middle_right(self):
        oled = FakeOled()
        state = {"frame": "THINK", "detail": "REASONING", "online": True}
        status_anim.draw_status_animation(oled, state, 280, 0)
        self.assertIn(("blit", (status_anim.CAT_FRAME, 84, 12, 0)), oled.calls)

    def test_header_replaces_usb_with_active_task_count(self):
        oled = FakeOled()
        state = {
            "frame": "TOOL",
            "detail": "BUILDING",
            "online": True,
            "active_count": 3,
        }
        status_anim.draw_status_animation(oled, state, 280, 0)
        self.assertIn(("text", ("T3", 110, 1, 1)), oled.calls)
        self.assertNotIn(("text", ("USB", 94, 1, 1)), oled.calls)

    def test_header_marks_offline_without_a_task_count(self):
        self.assertEqual(status_anim.active_count_label(False, 7), "--")
        self.assertEqual(status_anim.active_count_label(True, 120), "T99+")


if __name__ == "__main__":
    unittest.main()
