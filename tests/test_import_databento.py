import csv
import datetime as dt
import gzip
from pathlib import Path
import tempfile
import unittest

from import_databento import bar_start, convert


class DatabentoImportTests(unittest.TestCase):
    def write(self, path, rows):
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "wt", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["ts_event", "rtype", "symbol", "open", "high", "low", "close", "volume"])
            writer.writerows(rows)

    def test_start_times_and_nanoseconds(self):
        expected = dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc)
        self.assertEqual(bar_start("2025-01-01T00:00:00.000000000Z"), expected)
        self.assertEqual(bar_start("1735689600000000000"), expected)
        for stamp in ("2025-01-01T00:00:00", "2025-01-01T00:00:00.000000001Z", "1735689600000000001"):
            with self.assertRaises(ValueError):
                bar_start(stamp)

    def test_converts_one_contract_and_reports_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            source, output = Path(d)/"bars.csv.gz", Path(d)/"out.csv"
            self.write(source, [
                ["2025-01-01T00:00:00Z", 33, "MNQH6", 100, 101, 99, 100.25, 5],
                ["2025-01-01T00:00:00Z", 33, "MNQM6", 110, 111, 109, 110, 5],
                ["2025-01-01T00:02:00Z", 33, "MNQH6", 100, 101, 99, 100, 6]])
            self.assertEqual(convert(source, output, "MNQH6"), {"symbol": "MNQH6", "rows": 2, "gaps": 1})
            with output.open(newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[0]["timestamp"], "2025-01-01T00:01:00+00:00")
            with self.assertRaises(FileExistsError):
                convert(source, output, "MNQH6")

    def test_fixed_prices_and_invalid_rows(self):
        with tempfile.TemporaryDirectory() as d:
            source, output = Path(d)/"bars.csv", Path(d)/"out.csv"
            self.write(source, [["1735689600000000000", 33, "MNQH6", 100000000000,
                                 101000000000, 99000000000, 100250000000, 5]])
            convert(source, output, "MNQH6", "fixed")
            self.assertIn("100.25", output.read_text(encoding="utf-8"))
            invalid = Path(d)/"invalid.csv"
            self.write(source, [["2025-01-01T00:00:00Z", 33, "MNQH6", 100, 99, 98, 100, 1]])
            with self.assertRaisesRegex(ValueError, "OHLC"):
                convert(source, invalid, "MNQH6")
            self.assertFalse(invalid.exists())

    def test_rejects_duplicates_and_continuous_symbols(self):
        with tempfile.TemporaryDirectory() as d:
            source, output = Path(d)/"bars.csv", Path(d)/"out.csv"
            row = ["2025-01-01T00:00:00Z", 33, "MNQH6", 100, 101, 99, 100, 1]
            self.write(source, [row, row])
            with self.assertRaisesRegex(ValueError, "increasing"):
                convert(source, output, "MNQH6")
            with self.assertRaisesRegex(ValueError, "outright"):
                convert(source, output, "MNQ.c.0")
            self.assertFalse(output.exists())
