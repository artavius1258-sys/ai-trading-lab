import io
import unittest
from datetime import datetime, timezone
from zipfile import ZipFile

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
except ModuleNotFoundError:
    pa = pq = None
else:
    from marketparquet_import import mnq_rows, utc_time


@unittest.skipIf(pa is None, 'Optional pyarrow dependency not installed')
class ImportTests(unittest.TestCase):
    def test_zip_filters_and_converts_eastern(self):
        table = pa.table({
            "timestamp": [datetime(2026, 4, 6, 9, 31), datetime(2026, 4, 6, 9, 30)],
            "symbol": ["NQ", "MNQ"], "open": [10., 10.], "high": [12., 12.],
            "low": [9., 9.], "close": [11., 11.]})
        parquet_bytes = io.BytesIO()
        pq.write_table(table, parquet_bytes)
        zipped = io.BytesIO()
        with ZipFile(zipped, "w") as archive:
            archive.writestr("by_date/futures_1min/2026-04-06.parquet", parquet_bytes.getvalue())
        zipped.seek(0)
        rows = mnq_rows(zipped)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], datetime(2026, 4, 6, 13, 30, tzinfo=timezone.utc))

    def test_ambiguous_time_is_rejected(self):
        with self.assertRaises(ValueError):
            utc_time(datetime(2026, 11, 1, 1, 30))


if __name__ == "__main__":
    unittest.main()
