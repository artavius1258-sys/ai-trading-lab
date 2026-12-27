"""Create clearly synthetic MNQ research data and a matching paper context."""
import argparse
import csv
import datetime as dt
import json
import random
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    prices, context = args.directory / "synthetic_mnq.csv", args.directory / "synthetic_context.json"
    if prices.exists() or context.exists():
        parser.error("sample files already exist; choose another directory")
    rng = random.Random(42)
    start = dt.datetime(2025, 1, 7, 14, tzinfo=dt.timezone.utc)
    price = 20000.0
    with prices.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
        for i in range(240):
            close = price + rng.choice([-1, -0.5, -0.25, 0, 0.25, 0.5, 1])
            high = max(price, close) + rng.choice([0.25, 0.5, 1])
            low = min(price, close) - rng.choice([0.25, 0.5, 1])
            writer.writerow([(start + dt.timedelta(minutes=i + 1)).isoformat(),
                             price, high, low, close, rng.randint(50, 500)])
            price = close
    context.write_text(json.dumps({
        "account": {"as_of": "2025-01-07T18:00:00Z", "session": "2025-01-07",
                    "position": 0, "equity": 50000, "peak_equity": 50000,
                    "session_start": 50000, "breached": False, "daily_locked": False,
                    "realized_days": {}},
        "calendar": {"coverage_start": "2025-01-07T13:00:00Z",
                     "coverage_end": "2025-01-07T21:00:00Z",
                     "sessions": [{"id": "2025-01-07", "open": "2025-01-07T14:00:00Z",
                                   "close": "2025-01-07T21:00:00Z"}],
                     "events": []}
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Created synthetic files in {args.directory}")


if __name__ == "__main__":
    main()
