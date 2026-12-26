import datetime as dt
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from trading_lab.benchmark import MovingAverageBaseline, compare
from trading_lab.futures_model import Candle


def fixture():
    utc = dt.timezone.utc
    bars, sessions = [], []
    for day in (7, 8):
        start = dt.datetime(2025, 1, day, 14, tzinfo=utc)
        sessions.append({"id": start.date().isoformat(), "open": start.isoformat(),
                         "close": (start + dt.timedelta(hours=4)).isoformat()})
        for i in range(120):
            p = 20000 + i * 0.25
            bars.append(Candle(start + dt.timedelta(minutes=i+1), p, p+1, p-1, p+0.25, 100))
    return bars, {"coverage_start": "2025-01-07T13:00:00Z",
                  "coverage_end": "2025-01-08T19:00:00Z", "sessions": sessions, "events": []}


class BenchmarkTests(unittest.TestCase):
    def test_requires_multiple_sessions_and_valid_fraction(self):
        bars, calendar = fixture()
        with self.assertRaisesRegex(ValueError, "two covered sessions"):
            compare(bars[:120], calendar)
        with self.assertRaisesRegex(ValueError, "holdout fraction"):
            compare(bars, calendar, float("nan"))

    def test_baseline_is_causal(self):
        bars, _ = fixture()
        baseline = MovingAverageBaseline()
        self.assertIsNone(baseline(bars, 10))
        self.assertEqual(baseline(bars, 50)["side"], 1)
        expected = baseline(bars, 50)
        bars[51] = Candle(bars[51].time, 1, 2, 1, 1, 1)
        self.assertEqual(baseline(bars, 50), expected)

    def test_holdout_starts_on_later_session(self):
        bars, calendar = fixture()
        report = compare(bars, calendar)
        self.assertEqual(report["prior_sessions"], 1)
        self.assertEqual(report["holdout_sessions"], 1)
        self.assertEqual(report["holdout_start"], bars[120].time.isoformat())
        self.assertEqual(report["results"]["flat"]["net_pnl"], 0)
        self.assertIn("logistic", report["results"])
        self.assertIn("ma_10_30", report["results"])
