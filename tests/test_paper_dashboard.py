import datetime as dt
from pathlib import Path
import tempfile
import unittest

from trading_lab.futures_model import Candle
from trading_lab.structure import aggregate, describe, timeframe_view
from normalize_futures_csv import normalize
from paper_dashboard import build_view, render


def candles(n):
    start = dt.datetime(2025, 1, 7, 12, tzinfo=dt.timezone.utc)
    return [Candle(start + dt.timedelta(minutes=i+1), 100+i, 102+i, 99+i, 101+i, 1)
            for i in range(n)]


class DashboardTests(unittest.TestCase):
    def test_only_complete_buckets(self):
        bars = candles(31)
        grouped = aggregate(bars, 15)
        self.assertEqual(len(grouped), 2)
        self.assertEqual(grouped[0].volume, 15)
        self.assertEqual(len(aggregate(bars[1:], 15)), 1)

    def test_gaps_do_not_create_structure(self):
        bars = candles(40)
        view = timeframe_view(bars[:30] + bars[35:])
        self.assertEqual(view["1m"]["bias"], "UNKNOWN")
        self.assertEqual(describe([])["bias"], "UNKNOWN")

    def test_future_bars_excluded_and_stale_abstains(self):
        bars = candles(100)
        view = build_view(bars, bars[10].time)
        self.assertEqual(len(view["closes"]), 11)
        self.assertIsNone(view["latest"])
        view = build_view(bars, bars[-1].time + dt.timedelta(seconds=91))
        self.assertFalse(view["fresh"])
        self.assertIn("NO_TRADE", render(view))

    def test_normalize_requires_explicit_timezone_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d)/"in.csv", Path(d)/"out.csv"
            src.write_text("datetime,open,high,low,close,volume\n2025-01-07 12:00:00,100,102,99,101,1\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                normalize(src, dst, "open", False)
            self.assertEqual(normalize(src, dst, "open", True), 1)
            self.assertIn("12:01:00+00:00", dst.read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                normalize(src, dst, "open", True)
