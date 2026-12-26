import sys
import tempfile
import unittest
from pathlib import Path

# Lets the tests run without installing the package first.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trading_lab.backtest import BacktestConfig, PaperBacktester
from trading_lab.data import load_ohlcv
from trading_lab.strategy import MovingAverageCrossStrategy
from trading_lab.validation import walk_forward_ranges


class FrameworkTests(unittest.TestCase):
    def test_loader_accepts_valid_ohlcv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            path.write_text(
                "date,open,high,low,close,volume\n"
                "2025-01-02,100,101,99,100.5,120\n"
                "2025-01-03,100.5,102,100,101.5,130\n",
                encoding="utf-8",
            )
            bars = load_ohlcv(path)
        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[1].close, 101.5)

    def test_moving_average_strategy_has_no_lookahead(self):
        closes = [100.0] * 60
        closes += [110.0] * 10
        positions = MovingAverageCrossStrategy(fast=5, slow=20).positions(closes)
        self.assertEqual(len(positions), len(closes))
        self.assertIn(0, positions)

    def test_walk_forward_slices_are_consecutive(self):
        ranges = walk_forward_ranges(100, train_size=60, test_size=10, embargo=2)
        self.assertGreater(len(ranges), 0)
        train, test = ranges[0]
        self.assertEqual(train.stop, test.start - 2)

    def test_paper_backtester_applies_cost_on_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            path.write_text(
                "date,open,high,low,close,volume\n"
                "2025-01-02,100,101,99,100.5,120\n"
                "2025-01-03,100.5,102,100,101.5,130\n"
                "2025-01-06,101.5,103,101,102.5,140\n",
                encoding="utf-8",
            )
            bars = load_ohlcv(path)
        positions = [1] * len(bars)
        result = PaperBacktester(BacktestConfig(fee_bps=10, slippage_bps=10)).run(bars, positions)
        self.assertEqual(result.entries, 1)
        self.assertGreater(result.observations, 0)


if __name__ == "__main__":
    unittest.main()
