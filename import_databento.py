"""Convert one MNQ outright from a Databento OHLCV-1m CSV to paper input."""
import argparse
import csv
import datetime as dt
from decimal import Decimal, InvalidOperation
import gzip
from pathlib import Path
import re
import shutil
import sys
import tempfile

UTC = dt.timezone.utc
EPOCH = dt.datetime(1970, 1, 1, tzinfo=UTC)
CONTRACT = re.compile(r"MNQ[HMUZ][0-9]{1,4}\Z")


def bar_start(value):
    """Databento ts_event is the inclusive start, in ISO UTC or Unix ns."""
    if re.fullmatch(r"[0-9]+", value):
        ns = int(value)
        if ns % 60_000_000_000:
            raise ValueError("ts_event must be aligned to a minute")
        return EPOCH + dt.timedelta(minutes=ns // 60_000_000_000)
    fraction = re.search(r"\.(\d+)", value)
    if fraction and any(c != "0" for c in fraction.group(1)):
        raise ValueError("ts_event must be aligned to a minute")
    stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("ISO ts_event needs a timezone offset")
    stamp = stamp.astimezone(UTC)
    if stamp.second or stamp.microsecond:
        raise ValueError("ts_event must be aligned to a minute")
    return stamp


def convert(source, destination, symbol, price_format="decimal"):
    if not CONTRACT.fullmatch(symbol):
        raise ValueError("select one exact MNQ outright symbol, such as MNQH6")
    if price_format not in ("decimal", "fixed"):
        raise ValueError("price format must be decimal or fixed")
    opener = gzip.open if source.suffix.lower() == ".gz" else open
    count = gaps = 0
    previous = None
    # Validate into a temporary file before creating the destination.
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory) / "normalized.csv"
        with opener(source, "rt", encoding="utf-8-sig", newline="") as inp, \
                temp.open("w", encoding="utf-8", newline="") as out:
            reader = csv.DictReader(inp)
            required = {"ts_event", "symbol", "open", "high", "low", "close", "volume"}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError("expected ts_event, symbol and OHLCV columns")
            writer = csv.writer(out)
            writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
            for line, row in enumerate(reader, 2):
                if row["symbol"] != symbol:
                    continue
                try:
                    if "rtype" in row and row["rtype"] not in ("33", "ohlcv-1m"):
                        raise ValueError("expected OHLCV-1m rtype 33")
                    start = bar_start(row["ts_event"])
                    close_time = start + dt.timedelta(minutes=1)
                    if previous is not None:
                        if close_time <= previous:
                            raise ValueError("timestamps must be strictly increasing")
                        if close_time - previous != dt.timedelta(minutes=1):
                            gaps += 1
                    prices = [Decimal(row[k]) for k in ("open", "high", "low", "close")]
                    if price_format == "fixed":
                        prices = [p / Decimal(1_000_000_000) for p in prices]
                    if any(not p.is_finite() or p <= 0 or p % Decimal("0.25") != 0 for p in prices):
                        raise ValueError("MNQ prices must be positive multiples of 0.25")
                    o, h, l, c = prices
                    if h < max(o, c) or l > min(o, c):
                        raise ValueError("invalid OHLC range")
                    volume = int(row["volume"])
                    if volume < 0:
                        raise ValueError("volume must be nonnegative")
                    writer.writerow([close_time.isoformat(), *prices, volume])
                    previous = close_time
                    count += 1
                except (ValueError, TypeError, InvalidOperation, OverflowError) as exc:
                    raise ValueError(f"invalid row {line}: {exc}") from exc
        if not count:
            raise ValueError("no rows match the selected symbol")
        with temp.open("rb") as inp, destination.open("xb") as out:
            shutil.copyfileobj(inp, out)
    return {"symbol": symbol, "rows": count, "gaps": gaps}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="CSV or CSV.gz, OHLCV-1m")
    parser.add_argument("destination", type=Path, help="new normalized CSV")
    parser.add_argument("--symbol", required=True, help="exact MNQ contract, e.g. MNQH6")
    parser.add_argument("--price-format", choices=("decimal", "fixed"), default="decimal",
                        help="decimal display prices or fixed 1e-9 integer units")
    args = parser.parse_args()
    try:
        print(convert(args.source, args.destination, args.symbol, args.price_format))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
