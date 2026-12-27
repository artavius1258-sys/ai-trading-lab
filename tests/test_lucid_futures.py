import datetime as dt
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from trading_lab.futures_calendar import calendar_check, timestamp
from trading_lab.futures_model import Candle, features, signal, training_samples
from trading_lab.lucid_risk import LucidRisk
from futures_preview import preview, restore_risk
from evaluate_futures import evaluate


class LucidRiskTests(unittest.TestCase):
    def test_intraday_peak_and_lock(self):
        risk = LucidRisk()
        risk.start_session("2025-01-07")
        self.assertEqual(risk.floor, 48000)
        risk.mark_equity(51000)
        self.assertEqual(risk.floor, 49000)
        risk.mark_equity(49500)
        self.assertFalse(risk.breached)
        risk.mark_equity(49000)
        self.assertTrue(risk.breached)
        risk.start_session("2025-01-08")
        self.assertTrue(risk.breached)
        risk.mark_equity(53000)
        self.assertEqual(risk.floor, 50100)

    def test_daily_pause_and_entry_buffers(self):
        risk = LucidRisk()
        risk.start_session("2025-01-07")
        args = dict(news_blocked=False, session_open=True, data_fresh=True)
        self.assertTrue(risk.entry_check(1, 10, **args)[0])
        self.assertFalse(risk.entry_check(40, 10, **args)[0])
        self.assertFalse(risk.entry_check(1, 100, **args)[0])
        self.assertFalse(risk.entry_check(1, 10, **{**args, "news_blocked": True})[0])
        risk.mark_equity(49850)
        risk.mark_equity(49990)
        self.assertFalse(risk.entry_check(1, 10, **args)[0])
        risk.start_session("2025-01-08")
        self.assertTrue(risk.entry_check(1, 10, **args)[0])

    def test_consistency_uses_net_days(self):
        risk = LucidRisk()
        for day, pnl in (("1", 2500), ("2", 2200), ("3", 1550)):
            risk.start_session(day)
            risk.record_realized(day, pnl)
        self.assertEqual(risk.consistency()["required_profit"], 6250)
        self.assertEqual(risk.consistency()["ratio"], 0.4)
        risk.record_realized("3", -100)
        self.assertEqual(risk.consistency()["remaining"], 100)


class FuturesModelTests(unittest.TestCase):
    def bars(self, count=125):
        start = timestamp("2025-01-07T14:00:00Z")
        return [Candle(start + dt.timedelta(minutes=i), 20000 + i * 0.25,
                       20000 + i * 0.25 + 1, 20000 + i * 0.25 - 1,
                       20000 + i * 0.25, 100) for i in range(count)]

    def test_causal_training_and_signal(self):
        bars = self.bars()
        before = training_samples(bars, 110)
        bars[111] = Candle(bars[111].time, 1, 2, 1, 1, 100)
        self.assertEqual(before, training_samples(bars, 110))
        result = signal(bars, 110)
        self.assertIn(result["side"], ("LONG", "SHORT", "NO_TRADE"))
        self.assertTrue(0 <= result["up_score"] <= 1)
        self.assertTrue(math.isfinite(result["stop_points"]))

    def test_gap_rejected(self):
        bars = self.bars()
        bars[120] = Candle(bars[120].time + dt.timedelta(seconds=1), 1, 2, 1, 1, 100)
        with self.assertRaises(ValueError):
            features(bars, 120)

    def test_calendar_coverage_and_news(self):
        cal = {"coverage_start": "2025-01-07T13:00:00Z", "coverage_end": "2025-01-07T21:00:00Z",
               "sessions": [{"id": "2025-01-07", "open": "2025-01-07T13:00:00Z",
                             "close": "2025-01-07T21:00:00Z"}],
               "events": [{"time": "2025-01-07T15:00:00Z", "currency": "USD", "impact": "high"}]}
        self.assertTrue(calendar_check(cal, timestamp("2025-01-07T15:03:00Z"))[1])
        self.assertFalse(calendar_check(cal, timestamp("2025-01-07T16:00:00Z"))[1])
        self.assertTrue(calendar_check(cal, timestamp("2025-01-08T16:00:00Z"))[1])
        self.assertTrue(calendar_check({}, timestamp("2025-01-07T16:00:00Z"))[1])

    def test_preview_without_context_is_blocked(self):
        bars = self.bars()
        result = preview(bars, bars[-1].time)
        self.assertFalse(result["eligible"])

    def test_snapshot_requires_full_state(self):
        with self.assertRaises(KeyError):
            restore_risk({"session": "2025-01-07"})

    def test_preview_requires_fresh_flat_snapshot_and_news_coverage(self):
        bars = self.bars()
        at = bars[-1].time
        context = {
            "account": {"as_of": at.isoformat(), "session": "2025-01-07", "position": 0,
                        "equity": 50000, "peak_equity": 50000, "session_start": 50000,
                        "breached": False, "daily_locked": False, "realized_days": {}},
            "calendar": {"coverage_start": "2025-01-07T13:00:00Z",
                         "coverage_end": "2025-01-07T21:00:00Z",
                         "sessions": [{"id": "2025-01-07", "open": "2025-01-07T14:00:00Z",
                                       "close": "2025-01-07T21:00:00Z"}], "events": []}}
        self.assertTrue(preview(bars, at, context)["eligible"])
        context["account"]["position"] = 1
        self.assertFalse(preview(bars, at, context)["eligible"])
        context["account"]["position"] = 0
        context["calendar"]["events"] = [{"time": at.isoformat(), "currency": "USD", "impact": "high"}]
        self.assertFalse(preview(bars, at, context)["eligible"])

    def test_walk_forward_evaluation(self):
        result = evaluate(self.bars(), retrain_every=40)
        self.assertGreater(result["observations"], 0)
        self.assertTrue(0 <= result["brier"] <= 1)
        self.assertEqual(result["long_calls"] + result["short_calls"], result["directional_calls"])
        self.assertEqual(sum(b["count"] for b in result["calibration"]), result["observations"])
        self.assertTrue(0 <= result["call_coverage"] <= 1)
        self.assertTrue(0 <= result["last_move_baseline_accuracy"] <= 1)


if __name__ == "__main__":
    unittest.main()
