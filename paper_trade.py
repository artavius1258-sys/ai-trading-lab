"""Practice trading with pretend money. No real orders are ever sent.

Usage:  python paper_trade.py SPY      (run once a day, after the market closes)

Each run records what the AI model would do and shows how those past choices
have performed. Safety rules force it to stay out when:
  * a file named STOP exists in the project folder
  * the paper account has fallen 10% from its peak (stays stopped)
  * the newest price is more than 7 days old
"""

import argparse
import csv
import datetime as dt
import getpass
import json
import math
import os
import sys
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from market_signal import download, latest_probability  # noqa: E402
from trading_lab.backtest import PaperBacktester  # noqa: E402
from trading_lab.data import Bar  # noqa: E402
from trading_lab.sessions import require_fresh_date  # noqa: E402
from trading_lab.quality import validate_daily_rows  # noqa: E402
from trading_lab.research import evaluate_holdout  # noqa: E402
from trading_lab.signals import previous_position, record_signal, signal_action  # noqa: E402

THRESHOLD = 0.55
MAX_DRAWDOWN = 0.10
MAX_AGE_DAYS = 7


def read_journal(path: Path) -> dict[str, int]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["date"]: int(row["position"]) for row in csv.DictReader(handle)}


def write_journal(path: Path, journal: dict[str, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "position"])
        writer.writerows(sorted(journal.items()))


def performance(bars: list, journal: dict[str, int]):
    """Result of the recorded choices; a choice holds until the next one."""
    if not journal:
        return None
    first = min(journal)
    held, positions, used = 0, [], []
    for bar in bars:
        if bar.date >= first:
            held = journal.get(bar.date, held)
            used.append(bar)
            positions.append(held)
    return PaperBacktester().run(used, positions) if len(used) > 1 else None


def decide(probability: float, result, last_date: str, today: dt.date, stopped: bool):
    """Return (position, reason). Any safety rule overrides the model."""
    if stopped:
        return 0, "STOP file found"
    if result and result.max_drawdown >= MAX_DRAWDOWN:
        return 0, "loss limit reached"
    if (today - dt.date.fromisoformat(last_date)).days > MAX_AGE_DAYS:
        return 0, "price data is out of date"
    return int(probability >= THRESHOLD), f"model score {probability:.0%}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ticker", help="a stock or ETF, for example SPY")
    args = parser.parse_args()
    ticker = args.ticker.upper()
    if not ticker.replace("-", "").isalnum():
        parser.error("ticker may only contain letters, numbers and dashes")

    token = os.environ.get("TIINGO_API_TOKEN") or getpass.getpass("Tiingo API token: ")
    try:
        rows = download(ticker, token.strip(), 2)
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"error: could not get prices: {error}")
        return 2
    if len(rows) < 100:
        print(f"error: only {len(rows)} days of data; need at least 100")
        return 2

    try:
        require_fresh_date(rows[-1]["date"], dt.datetime.now(dt.timezone.utc))
    except ValueError as error:
        print(f"error: {error}; paper journal unchanged")
        return 2

    try:
        validate_daily_rows(rows)
        evaluation = evaluate_holdout([row["close"] for row in rows], THRESHOLD)
    except (ValueError, TypeError) as error:
        print(f"error: research validation failed: {error}; paper journal unchanged")
        return 2

    bars = [Bar(**row) for row in rows]
    path = ROOT / "data" / "paper" / f"{ticker}.csv"
    journal = read_journal(path)
    last = bars[-1]
    probability = latest_probability([bar.close for bar in bars])
    if not math.isfinite(probability) or not 0 <= probability <= 1:
        print("error: invalid model probability; paper journal unchanged")
        return 2
    previous = previous_position(journal, last.date)
    position, reason = decide(
        probability, performance(bars, journal),
        last.date, dt.date.today(), (ROOT / "STOP").exists())
    if position and not evaluation.entry_allowed:
        position, reason = 0, "holdout entry gate did not pass"
    action = signal_action(previous, position)
    report = ROOT / "data" / "research" / f"{ticker}.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"date": last.date, **evaluation.as_dict()}, indent=2) + "\n",
                      encoding="utf-8")
    journal[last.date] = position
    write_journal(path, journal)
    record_signal(ROOT / "data" / "signals" / f"{ticker}.csv", date=last.date,
                  action=action, previous=previous, position=position,
                  probability=probability, close=last.close, reason=reason)

    print(f"Paper signal: {action} {ticker} | {last.date} close {last.close:.2f}")
    print(f"Reason: {reason} | Model score: {probability:.1%}")
    print(f"Holdout: {evaluation.test_examples} days, Brier {evaluation.brier:.4f} "
          f"vs baseline {evaluation.baseline_brier:.4f}, net {evaluation.net_return:+.2%}, "
          f"buy-and-hold {evaluation.buy_hold_return:+.2%}")
    print(f"Paper position: {'LONG' if position else 'FLAT'}. No order was submitted.")
    result = performance(bars, journal)
    if result:
        print(f"Paper result since {min(journal)}: {result.total_return:+.2%}, "
              f"largest drop {result.max_drawdown:.2%}")
    else:
        print("First day recorded. Run it again after the next market close.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
