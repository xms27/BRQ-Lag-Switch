import unittest
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


class UISettingsTests(unittest.TestCase):
    def test_plain_text_values_allow_large_rates_and_unlimited_duration(self):
        rate, duration = app.parse_run_settings("999999999", "0")
        self.assertEqual(rate, Decimal("999999999"))
        self.assertEqual(duration, 0.0)

    def test_rejects_nonpositive_or_nonfinite_rate(self):
        for value in ("0", "-1", "NaN", "Infinity"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.parse_run_settings(value, "10")

    def test_rejects_negative_or_nonfinite_duration(self):
        for value in ("-1", "NaN", "Infinity", "1e10000"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.parse_run_settings("20", value)

    def test_rejects_non_numeric_text(self):
        with self.assertRaises(InvalidOperation):
            app.parse_run_settings("fast", "10")

    def test_duplicate_start_returns_before_touching_ui_or_worker(self):
        instance = object.__new__(app.ScrollApp)
        instance.running = True
        instance.worker = None
        instance.start()

    def test_app_uses_text_entries_and_no_numeric_spinner(self):
        source = Path(app.__file__).read_text(encoding="utf-8")
        self.assertIn("tk.Entry(row, textvariable=self.rate_text", source)
        self.assertIn("tk.Entry(duration_row, textvariable=self.duration_text", source)
        self.assertNotIn("Spinbox", source)


if __name__ == "__main__":
    unittest.main()
