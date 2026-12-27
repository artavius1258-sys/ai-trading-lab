import datetime as dt
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from trading_lab.data_audit import audit
from trading_lab.futures_model import Candle


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.start = dt.datetime(2025, 1, 7, 14, tzinfo=dt.timezone.utc)
        self.bars = [Candle(self.start + dt.timedelta(minutes=i), 10, 11, 9, 10, 1)
                     for i in (0, 1, 3, 4)]
        self.calendar = {"coverage_start": self.start.isoformat(),
                         "coverage_end": (self.start + dt.timedelta(hours=1)).isoformat(),
                         "sessions": [{"id": "test", "open": self.start.isoformat(),
                         "close": (self.start + dt.timedelta(minutes=4)).isoformat()}]}

    def test_counts_closed_bar_boundaries_and_gaps(self):
        report = audit(self.bars, self.calendar)
        self.assertEqual(report["absent_minutes_between_bars"], 1)
        self.assertEqual(report["sessions"][0]["missing"], 1)
        self.assertEqual(report["outside_sessions"], 1)

    def test_rejects_overlapping_sessions(self):
        self.calendar["sessions"].append(dict(self.calendar["sessions"][0], id="other"))
        with self.assertRaisesRegex(ValueError, "non-overlapping"):
            audit(self.bars, self.calendar)

    def test_rejects_empty_and_unaligned(self):
        with self.assertRaisesRegex(ValueError, "no candles"):
            audit([])
        self.bars[0] = Candle(self.start + dt.timedelta(seconds=1), 10, 11, 9, 10, 1)
        with self.assertRaisesRegex(ValueError, "minute aligned"):
            audit(self.bars)
