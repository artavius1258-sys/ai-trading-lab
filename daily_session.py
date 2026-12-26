"""Decide whether the daily US equity paper run should proceed."""
import datetime as dt
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.sessions import is_session, market_date


def main() -> int:
    day = market_date(dt.datetime.now(dt.timezone.utc))
    run = is_session(day)
    print(f"US market date: {day}. {'Run scheduled' if run else 'Skipping non-session day'}.")
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"run={str(run).lower()}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
