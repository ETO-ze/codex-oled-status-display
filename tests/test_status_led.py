import unittest

from firmware.micropython.status_led import status_led_values


class StatusLedTests(unittest.TestCase):
    def test_idle_keeps_green_led_on(self):
        self.assertEqual(status_led_values("IDLE"), (1, 1, 0))

    def test_status_color_mapping(self):
        self.assertEqual(status_led_values("THINK"), (1, 0, 1))
        self.assertEqual(status_led_values("TOOL"), (1, 0, 1))
        self.assertEqual(status_led_values("DONE"), (1, 1, 0))
        self.assertEqual(status_led_values("ERROR"), (0, 1, 1))
        self.assertEqual(status_led_values("TEST"), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
