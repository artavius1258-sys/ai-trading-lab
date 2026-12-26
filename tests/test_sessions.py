import datetime as dt
import unittest
from unittest import mock

import paper_trade
from trading_lab.sessions import (
    is_session, latest_completed_session, market_date, require_fresh_date,
)


def utc(value):
    return dt.datetime.fromisoformat(value).replace(tzinfo=dt.timezone.utc)


class SessionTests(unittest.TestCase):
    def test_holidays_and_weekends(self):
        for day in ("2025-01-01", "2025-01-20", "2025-04-18",
                    "2025-06-19", "2026-07-03", "2025-11-27",
                    "2025-12-25", "2025-01-11"):
            with self.subTest(day=day):
                self.assertFalse(is_session(dt.date.fromisoformat(day)))
        self.assertTrue(is_session(dt.date(2021, 12, 31)))
        self.assertTrue(is_session(dt.date(2025, 11, 28)))

    def test_completed_session_uses_new_york_time(self):
        self.assertEqual(market_date(utc("2025-01-11T01:00:00")), dt.date(2025, 1, 10))
        for instant, expected in (
            ("2025-01-10T20:59:00", "2025-01-09"),
            ("2025-01-10T21:00:00", "2025-01-10"),
            ("2025-01-20T23:30:00", "2025-01-17"),
            ("2025-07-07T20:00:00", "2025-07-07"),
        ):
            with self.subTest(instant=instant):
                self.assertEqual(latest_completed_session(utc(instant)).isoformat(), expected)
        with self.assertRaises(ValueError):
            latest_completed_session(dt.datetime(2025, 1, 10))

    def test_stale_and_future_prices_are_rejected(self):
        now = utc("2025-01-10T23:30:00")
        require_fresh_date("2025-01-10", now)
        for value in ("2025-01-09", "2025-01-13", "invalid"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                require_fresh_date(value, now)

    def test_stale_data_does_not_write_journal(self):
        rows = [{"date": "2000-01-03"}] * 100
        with mock.patch.object(paper_trade, "download", return_value=rows), \
             mock.patch.object(paper_trade, "write_journal") as write, \
             mock.patch.dict("os.environ", {"TIINGO_API_TOKEN": "test"}), \
             mock.patch("sys.argv", ["paper_trade.py", "SPY"]):
            self.assertEqual(paper_trade.main(), 2)
            write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
