"""Normalize a single-contract, one-minute MNQ CSV for offline research."""
import argparse
import csv
import datetime as dt
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.futures_model import load_candles


def normalize(source: Path, destination: Path, stamp: str, assume_utc: bool):
    with source.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames or []
        time_column = "timestamp" if "timestamp" in columns else "datetime"
        if not {time_column, "open", "high", "low", "close", "volume"}.issubset(columns):
            raise ValueError("expected timestamp or datetime plus OHLCV columns")
        rows = []
        for row in reader:
            time = dt.datetime.fromisoformat(row[time_column].replace("Z", "+00:00"))
            if time.tzinfo is None:
                if not assume_utc:
                    raise ValueError("naive timestamps require explicit --assume-utc")
                time = time.replace(tzinfo=dt.timezone.utc)
            time = time.astimezone(dt.timezone.utc)
            if stamp == "open":
                time += dt.timedelta(minutes=1)
            rows.append([time.isoformat(), *(row[k] for k in ("open", "high", "low", "close", "volume"))])
    if not rows:
        raise ValueError("no candles")
    # Validate the complete file before creating the destination.
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory) / "candles.csv"
        with temp.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
            writer.writerows(rows)
        load_candles(temp)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with temp.open("rb") as src, destination.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--bar-stamp", choices=("open", "close"), required=True)
    parser.add_argument("--assume-utc", action="store_true", help="only for naive UTC timestamps")
    args = parser.parse_args()
    try:
        count = normalize(args.source, args.destination, args.bar_stamp, args.assume_utc)
        print(f"Normalized {count} candles into {args.destination}")
    except (OSError, TypeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
