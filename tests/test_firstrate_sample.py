import csv
import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from firstrate_sample import convert


def sample_zip(rows):
    data = io.BytesIO()
    with ZipFile(data, "w") as z:
        z.writestr("MNQ_1min_sample.csv", "timestamp,open,high,low,close,volume\n" + rows)
    data.seek(0)
    return data


class SampleTests(unittest.TestCase):
    def test_converts_eastern_to_utc(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "bars.csv"
            n, first, last = convert(sample_zip("2026-12-11 09:30:00,10,12,9,11,2\n"), output)
            self.assertEqual((n, first, last), (1, "2026-12-11T14:30:00Z", "2026-12-11T14:30:00Z"))
            with output.open(newline="") as f:
                self.assertEqual(next(csv.DictReader(f))["close"], "11.0")

    def test_rejects_duplicate_bars(self):
        with tempfile.TemporaryDirectory() as tmp:
            row = "2026-12-11 09:30:00,10,12,9,11,2\n"
            with self.assertRaises(ValueError):
                convert(sample_zip(row + row), Path(tmp) / "bars.csv")


if __name__ == "__main__":
    unittest.main()
