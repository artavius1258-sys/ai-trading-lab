import sys
import unittest
import datetime as dt
import json
import tempfile
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from legacy_trading_lab import FEATURE_START
from trading_lab.quality import validate_daily_rows
from trading_lab.research import HoldoutResult, evaluate_holdout
import paper_trade


class ConstantModel:
    samples = None

    def fit(self, samples):
        type(self).samples = samples

    def predict_probability(self, features):
        return 0.6


class ResearchTests(unittest.TestCase):
    def test_holdout_training_excludes_future_labels(self):
        closes = [100.0 + i % 2 for i in range(160)]
        closes += [closes[-1] * 1.001 ** i for i in range(1, 41)]
        result = evaluate_holdout(closes, model_factory=ConstantModel)
        split = int(len(closes) * 0.8)
        self.assertEqual(len(ConstantModel.samples), split - 1 - FEATURE_START)
        self.assertEqual(result.test_examples, len(closes) - 1 - split)
        self.assertGreater(result.net_return, 0)
        self.assertTrue(result.entry_allowed)

    def test_baseline_win_blocks_entry(self):
        result = evaluate_holdout([100.0] * 200, model_factory=ConstantModel)
        self.assertFalse(result.entry_allowed)

    def test_invalid_inputs_rejected(self):
        for closes in ([100.0] * 100, [float("nan")] * 200, [0.0] * 200):
            with self.assertRaises(ValueError):
                evaluate_holdout(closes, model_factory=ConstantModel)
        with self.assertRaises(ValueError):
            evaluate_holdout([100.0] * 200, cost_bps=-1, model_factory=ConstantModel)

    def test_data_quality(self):
        good = dict(date="2025-01-02", open=100, high=102, low=99, close=101, volume=5)
        validate_daily_rows([good])
        for rows in ([good, good], [{**good, "close": float("nan")}],
                     [{**good, "high": 98}], [{**good, "date": "invalid"}]):
            with self.assertRaises(ValueError):
                validate_daily_rows(rows)

    def test_failed_gate_records_flat_position(self):
        today = dt.date.today()
        rows = [dict(date=(today - dt.timedelta(days=199-i)).isoformat(),
                     open=100, high=101, low=99, close=100, volume=5)
                for i in range(200)]
        failed = HoldoutResult(100, 30, 0.3, 0.25, -0.01, 0.01, 0.02, False)
        with tempfile.TemporaryDirectory() as directory, \
             mock.patch.object(paper_trade, "ROOT", Path(directory)), \
             mock.patch.object(paper_trade, "download", return_value=rows), \
             mock.patch.object(paper_trade, "require_fresh_date"), \
             mock.patch.object(paper_trade, "evaluate_holdout", return_value=failed), \
             mock.patch.object(paper_trade, "latest_probability", return_value=0.9), \
             mock.patch.dict("os.environ", {"TIINGO_API_TOKEN": "test"}), \
             mock.patch("sys.argv", ["paper_trade.py", "SPY"]), \
             mock.patch("builtins.print"):
            self.assertEqual(paper_trade.main(), 0)
            journal = paper_trade.read_journal(Path(directory) / "data/paper/SPY.csv")
            self.assertEqual(journal[today.isoformat()], 0)
            report = json.loads((Path(directory) / "data/research/SPY.json").read_text())
            self.assertFalse(report["entry_allowed"])


if __name__ == "__main__":
    unittest.main()
