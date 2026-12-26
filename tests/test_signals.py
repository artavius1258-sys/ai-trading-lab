import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from trading_lab.signals import previous_position, record_signal, signal_action


class SignalTests(unittest.TestCase):
    def test_transitions(self):
        for previous, target, expected in (
            (0, 1, "BUY"), (1, 0, "SELL"),
            (1, 1, "HOLD_LONG"), (0, 0, "HOLD_FLAT"),
        ):
            with self.subTest(previous=previous, target=target):
                self.assertEqual(signal_action(previous, target), expected)
        with self.assertRaises(ValueError):
            signal_action(2, 0)

    def test_same_day_rerun_uses_prior_session(self):
        journal = {"2025-01-09": 0, "2025-01-10": 1}
        self.assertEqual(previous_position(journal, "2025-01-10"), 0)
        self.assertEqual(previous_position(journal, "2025-01-13"), 1)
        self.assertEqual(previous_position({}, "2025-01-10"), 0)

    def test_history_replaces_same_date(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signals.csv"
            args = dict(date="2025-01-10", action="BUY", previous=0,
                        position=1, probability=0.6, close=100, reason="model score")
            record_signal(path, **args)
            record_signal(path, **{**args, "probability": 0.61})
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["probability"], "0.610000")
            self.assertEqual(rows[0]["action"], "BUY")


if __name__ == "__main__":
    unittest.main()
