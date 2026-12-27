"""Download and convert FirstRate Data's public MNQ minute sample for private use."""
import argparse
import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
from zoneinfo import ZoneInfo

URL = "https://x01.frd-data.com/frd_sample_futures_MNQ.zip"
EASTERN = ZoneInfo("America/New_York")


def convert(archive, output):
    with ZipFile(archive) as z:
        with z.open("MNQ_1min_sample.csv") as stream:
            reader = csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
            if not {"timestamp", "open", "high", "low", "close"}.issubset(reader.fieldnames or []):
                raise ValueError("Unexpected sample columns")
            rows = []
            previous = None
            for row in reader:
                local = datetime.strptime(row["timestamp"], "%Y-%m-%d %H:%M:%S")
                stamp = local.replace(tzinfo=EASTERN)
                if stamp.utcoffset() != local.replace(tzinfo=EASTERN, fold=1).utcoffset():
                    raise ValueError("Ambiguous Eastern timestamp")
                stamp = stamp.astimezone(timezone.utc)
                if stamp.astimezone(EASTERN).replace(tzinfo=None) != local:
                    raise ValueError("Invalid Eastern timestamp")
                if previous is not None and stamp <= previous:
                    raise ValueError("Timestamps must increase")
                previous = stamp
                o, h, l, c = (float(row[k]) for k in ("open", "high", "low", "close"))
                if not (0 < l <= min(o, c) <= max(o, c) <= h < float("inf")):
                    raise ValueError("Invalid OHLC")
                rows.append((stamp.isoformat().replace("+00:00", "Z"), o, h, l, c))
    if not rows:
        raise ValueError("Empty sample")
    with Path(output).open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "open", "high", "low", "close"])
        writer.writerows(rows)
    return len(rows), rows[0][0], rows[-1][0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Existing FirstRate sample ZIP")
    parser.add_argument("--output", type=Path, default=Path("mnq-firstrate-historical.csv"))
    args = parser.parse_args()
    try:
        if args.input:
            result = convert(args.input, args.output)
        else:
            with urlopen(URL, timeout=60) as response:
                data = response.read(16 * 1024 * 1024 + 1)
            if len(data) > 16 * 1024 * 1024:
                raise ValueError("Sample exceeds expected size")
            result = convert(io.BytesIO(data), args.output)
        print(f"Saved {result[0]} historical MNQ bars, {result[1]} to {result[2]}")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Import failed: {exc}\n")


if __name__ == "__main__":
    main()
