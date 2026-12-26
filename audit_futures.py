"""Inspect normalized MNQ bar coverage without filling missing data."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.data_audit import audit
from trading_lab.futures_model import load_candles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--calendar", type=Path)
    args = parser.parse_args()
    try:
        calendar = None
        if args.calendar:
            data = json.loads(args.calendar.read_text(encoding="utf-8"))
            calendar = data.get("calendar", data)
        print(json.dumps(audit(load_candles(args.csv), calendar), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
