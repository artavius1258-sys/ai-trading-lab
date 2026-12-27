"""Convert a private MarketParquet intraday sample to the dashboard's CSV format."""
import argparse
import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from zipfile import ZipFile, is_zipfile
from zoneinfo import ZoneInfo

import pyarrow.parquet as parquet

SAMPLE_URL = "https://marketparquet.com/api/data/sample/intraday_sample.zip"
EASTERN = ZoneInfo("America/New_York")
COLUMNS = ["timestamp", "symbol", "open", "high", "low", "close"]


def utc_time(value):
    if not isinstance(value, datetime):
        raise ValueError("Expected a timestamp column")
    if value.tzinfo is None:
        local = value.replace(tzinfo=EASTERN)
        if local.astimezone(timezone.utc).astimezone(EASTERN).replace(tzinfo=None) != value:
            raise ValueError("Invalid Eastern timestamp")
        if local.utcoffset() != value.replace(tzinfo=EASTERN, fold=1).utcoffset():
            raise ValueError("Ambiguous Eastern timestamp")
        value = local
    return value.astimezone(timezone.utc)


def read_tables(source):
    if is_zipfile(source):
        with ZipFile(source) as archive:
            names = sorted(n for n in archive.namelist()
                           if "futures_1min/" in n and n.endswith(".parquet"))
            if not names:
                raise ValueError("ZIP has no futures_1min Parquet files")
            for name in names:
                yield parquet.ParquetFile(io.BytesIO(archive.read(name))).read(columns=COLUMNS, use_threads=False)
    else:
        yield parquet.ParquetFile(source).read(columns=COLUMNS, use_threads=False)


def mnq_rows(source):
    rows = []
    for table in read_tables(source):
        for row in table.to_pylist():
            if str(row["symbol"]).strip().upper() != "MNQ":
                continue
            stamp = utc_time(row["timestamp"])
            o, h, l, c = (float(row[k]) for k in ("open", "high", "low", "close"))
            if not (0 < l <= min(o, c) <= max(o, c) <= h < float("inf")):
                raise ValueError("Invalid MNQ OHLC values")
            rows.append((stamp, o, h, l, c))
    rows.sort(key=lambda r: r[0])
    if not rows:
        raise ValueError("No MNQ rows found")
    if any(a[0] >= b[0] for a, b in zip(rows, rows[1:])):
        raise ValueError("Duplicate MNQ timestamps")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Local sample ZIP or 1-minute futures Parquet file")
    parser.add_argument("--output", type=Path, default=Path("mnq-marketparquet.csv"))
    args = parser.parse_args()
    try:
        if args.input:
            rows = mnq_rows(args.input)
        else:
            with urlopen(SAMPLE_URL, timeout=60) as response:
                rows = mnq_rows(io.BytesIO(response.read()))
        with args.output.open("x", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(["timestamp", "open", "high", "low", "close"])
            for stamp, *prices in rows:
                writer.writerow([stamp.isoformat().replace("+00:00", "Z"), *prices])
        print(f"Saved {len(rows)} historical MNQ bars to {args.output}")
    except (OSError, ValueError, KeyError, URLError) as exc:
        parser.exit(1, f"Import failed: {exc}\n")


if __name__ == "__main__":
    main()
