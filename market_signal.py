"""Download real daily prices, test the strategies, and show the latest signal.

Research only: this never places a trade.

Setup:  get a free API token at https://www.tiingo.com
Usage:  python market_signal.py SPY        (Python 3.11+)
The token is read from TIINGO_API_TOKEN, or you are asked for it.
"""

import argparse
import csv
import datetime as dt
import getpass
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from legacy_trading_lab import FEATURE_START, LogisticModel, features

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.sessions import require_fresh_date  # noqa: E402
from trading_lab.quality import validate_daily_rows  # noqa: E402

ROOT = Path(__file__).resolve().parent
COLUMNS = ("open", "high", "low", "close", "volume")


def download(ticker: str, token: str, years: int) -> list[dict]:
    start = dt.date.today() - dt.timedelta(days=365 * years)
    url = (f"https://api.tiingo.com/tiingo/daily/{urllib.parse.quote(ticker, safe='')}"
           f"/prices?startDate={start}")
    request = urllib.request.Request(url, headers={"Authorization": f"Token {token}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    # adjusted prices, so splits and dividends do not look like market moves
    return [{"date": row["date"][:10],
             **{name: row["adj" + name.title()] for name in COLUMNS}} for row in data]


def save(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=("date",) + COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def latest_probability(closes: list[float]) -> float:
    """Train on every finished day, then score the most recent close."""
    model = LogisticModel()
    model.fit([(features(closes, i), int(closes[i + 1] > closes[i]))
               for i in range(FEATURE_START, len(closes) - 1)])
    return model.predict_probability(features(closes, len(closes) - 1))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ticker", help="a stock or ETF, for example SPY")
    parser.add_argument("--years", type=int, default=2)
    args = parser.parse_args()
    ticker = args.ticker.upper()
    if not ticker.replace("-", "").isalnum():
        parser.error("ticker may only contain letters, numbers and dashes")

    token = os.environ.get("TIINGO_API_TOKEN") or getpass.getpass("Tiingo API token: ")
    try:
        rows = download(ticker, token.strip(), args.years)
    except urllib.error.HTTPError as error:
        print(f"error: the data service answered {error.code}. Check the token and ticker.")
        return 2
    except urllib.error.URLError as error:
        print(f"error: could not reach the data service: {error.reason}")
        return 2
    if len(rows) < 100:
        print(f"error: only {len(rows)} days of data; need at least 100")
        return 2

    try:
        require_fresh_date(rows[-1]["date"], dt.datetime.now(dt.timezone.utc))
        validate_daily_rows(rows)
    except ValueError as error:
        print(f"error: {error}")
        return 2

    path = ROOT / "data" / "market" / f"{ticker}.csv"
    save(rows, path)
    print(f"{ticker}: {len(rows)} days, {rows[0]['date']} to {rows[-1]['date']}")
    print("Training and testing, this can take a minute...\n", flush=True)
    result = subprocess.run([sys.executable, str(ROOT / "compare.py"), str(path)])
    if result.returncode:
        return result.returncode

    probability = latest_probability([row["close"] for row in rows])
    call = "LONG" if probability >= 0.55 else "STAY OUT"
    print(f"\nAI model after the {rows[-1]['date']} close: {call} "
          f"(model score for an up day: {probability:.0%})")
    print("Not advice. If the AI model does not beat buy-and-hold above, do not rely on it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
