import csv
import tempfile
import unittest
from pathlib import Path

from legacy_trading_lab import PriceBar, load_prices, walk_forward_backtest


class TradingLabTests(unittest.TestCase):
    def make_bars(self, count=80):
        bars = []
        close = 100.0
        for i in range(count):
            close *= 1.002 if (i // 6) % 2 == 0 else 0.999
            bars.append(PriceBar(f"2025-{1 + i // 28:02d}-{1 + i % 28:02d}", close))
        return bars

    def test_backtest_is_deterministic_and_returns_valid_metrics(self):
        first, rows = walk_forward_backtest(self.make_bars(), min_train=10)
        second, _ = walk_forward_backtest(self.make_bars(), min_train=10)
        self.assertEqual(first, second)
        self.assertGreater(first.observations, 0)
        self.assertGreaterEqual(first.max_drawdown, 0)
        self.assertTrue(all(0 <= row[1] <= 1 and row[2] in (0, 1) for row in rows))

    def test_backtest_rejects_invalid_parameters(self):
        with self.assertRaisesRegex(ValueError, "threshold"):
            walk_forward_backtest(self.make_bars(), threshold=0.5)
        with self.assertRaisesRegex(ValueError, "fee_bps"):
            walk_forward_backtest(self.make_bars(), fee_bps=-1)

    def test_loader_rejects_non_increasing_dates(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            with path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["date", "close"])
                writer.writerow(["2025-01-02", 100])
                writer.writerow(["2025-01-01", 101])
            with self.assertRaisesRegex(ValueError, "strictly increasing"):
                load_prices(path)


if __name__ == "__main__":
    unittest.main()
