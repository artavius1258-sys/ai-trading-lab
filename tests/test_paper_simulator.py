import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from trading_lab.futures_calendar import timestamp
from trading_lab.futures_model import Candle
from trading_lab.lucid_risk import LucidRules
from trading_lab.paper_simulator import simulate


class SimulatorTests(unittest.TestCase):
    def setUp(self):
        self.start = timestamp("2025-01-07T14:01:00Z")
        self.calendar = {
            "coverage_start": "2025-01-07T13:00:00Z",
            "coverage_end": "2025-01-07T21:00:00Z",
            "sessions": [{"id": "2025-01-07", "open": "2025-01-07T14:00:00Z",
                          "close": "2025-01-07T21:00:00Z"}], "events": []}

    def bar(self, i, o=100, h=101, l=99, c=100):
        return Candle(self.start + dt.timedelta(minutes=i), o, h, l, c, 10)

    def test_next_open_and_stop_first_with_costs(self):
        bars = [self.bar(0), self.bar(1, h=112, l=94)]
        strategy = lambda bars, i: {"side": 1, "stop": 5, "target": 10} if i == 0 else None
        result = simulate(bars, self.calendar, LucidRules(), strategy)
        self.assertEqual(result["trade_count"], 1)
        trade = result["trades"][0]
        self.assertEqual(trade["reason"], "stop")
        self.assertEqual(trade["entry"], 100.25)
        self.assertEqual(trade["exit"], 95)
        self.assertEqual(trade["net_pnl"], -13)
        self.assertEqual(result["net_pnl"], -13)

    def test_news_blocks_entry(self):
        self.calendar["events"] = [{"time": "2025-01-07T14:02:00Z",
                                    "currency": "USD", "impact": "high"}]
        strategy = lambda bars, i: {"side": 1, "stop": 5, "target": 10}
        result = simulate([self.bar(0), self.bar(1)], self.calendar, strategy=strategy)
        self.assertEqual(result["trade_count"], 0)

    def test_no_signal_generated_during_blocked_or_closed_interval(self):
        seen = []
        def strategy(bars, i):
            seen.append(i)
            return {"side": 1, "stop": 5, "target": 10}
        self.calendar["events"] = [{"time": "2025-01-07T14:02:00Z",
                                    "currency": "USD", "impact": "high"}]
        result = simulate([self.bar(0), self.bar(1)], self.calendar, strategy=strategy)
        self.assertEqual(seen, [])
        self.assertEqual(result["trade_count"], 0)

    def test_gap_while_open_is_rejected(self):
        strategy = lambda bars, i: {"side": 1, "stop": 5, "target": 10} if i == 0 else None
        with self.assertRaisesRegex(ValueError, "data gap"):
            simulate([self.bar(0), self.bar(1), self.bar(3)], self.calendar, strategy=strategy)

    def test_short_target(self):
        strategy = lambda bars, i: {"side": -1, "stop": 5, "target": 10} if i == 0 else None
        result = simulate([self.bar(0), self.bar(1, h=101, l=89)], self.calendar, strategy=strategy)
        self.assertEqual(result["trades"][0]["reason"], "target")
        self.assertGreater(result["net_pnl"], 0)

    def test_synthetic_cli_end_to_end(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            subprocess.run([sys.executable, "make_futures_sample.py", directory],
                           cwd=root, check=True, capture_output=True, text=True)
            run = subprocess.run([
                sys.executable, "simulate_futures.py", str(path / "synthetic_mnq.csv"),
                "--calendar", str(path / "synthetic_context.json"),
                "--profile", "sandbox", "--output", str(path / "report.json")
            ], cwd=root, check=True, capture_output=True, text=True)
            summary = json.loads(run.stdout)
            report = json.loads((path / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["mode"], "LOCAL_PAPER_ONLY")
            self.assertEqual(summary["starting_balance"], 100000)
            self.assertEqual(summary["net_pnl"], report["final_equity"] - 100000)
            self.assertNotIn("consistency", summary)


if __name__ == "__main__":
    unittest.main()
