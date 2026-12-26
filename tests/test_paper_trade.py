import datetime as dt
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import paper_trade
from market_signal import download
from trading_lab.data import Bar

TODAY = dt.date(2025, 1, 10)


def bars(*closes):
    return [Bar(f"2025-01-{i + 1:02d}", c, c, c, c, 1) for i, c in enumerate(closes)]


class PaperTradeTests(unittest.TestCase):
    def test_model_score_decides_when_nothing_blocks(self):
        self.assertEqual(paper_trade.decide(0.6, None, "2025-01-09", TODAY, False)[0], 1)
        self.assertEqual(paper_trade.decide(0.5, None, "2025-01-09", TODAY, False)[0], 0)

    def test_safety_rules_override_the_model(self):
        falling = paper_trade.performance(bars(100, 80), {"2025-01-01": 1})
        for args in ((None, "2025-01-09", True), (falling, "2025-01-09", False),
                     (None, "2024-12-01", False)):
            self.assertEqual(paper_trade.decide(0.9, args[0], args[1], TODAY, args[2])[0], 0)

    def test_choice_holds_until_the_next_one(self):
        result = paper_trade.performance(bars(100, 110, 121), {"2025-01-01": 1})
        self.assertGreater(result.total_return, 0.20)

    def test_journal_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a" / "j.csv"
            paper_trade.write_journal(path, {"2025-01-02": 1})
            self.assertEqual(paper_trade.read_journal(path), {"2025-01-02": 1})

    def test_download_uses_adjusted_prices(self):
        row = {"date": "2025-01-02T00:00:00Z", "close": 999,
               **{f"adj{n}": 5 for n in ("Open", "High", "Low", "Close", "Volume")}}
        with mock.patch("urllib.request.urlopen",
                        return_value=io.BytesIO(json.dumps([row]).encode())):
            result = download("SPY", "token", 1)
        self.assertEqual((result[0]["date"], result[0]["close"]), ("2025-01-02", 5))


if __name__ == "__main__":
    unittest.main()
