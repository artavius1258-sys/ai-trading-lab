"""Compare fixed paper strategies on the last covered MNQ sessions."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.benchmark import compare
from trading_lab.futures_model import load_candles
from trading_lab.lucid_risk import LucidRules


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--calendar", required=True, type=Path)
    parser.add_argument("--holdout", type=float, default=0.30)
    parser.add_argument("--fee", type=float, default=2.50)
    parser.add_argument("--slippage-ticks", type=int, default=1)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        calendar = json.loads(args.calendar.read_text(encoding="utf-8"))
        rules = replace(LucidRules(), fee_round_trip=args.fee,
                        slippage_ticks_per_side=args.slippage_ticks)
        result = compare(load_candles(args.csv), calendar.get("calendar", calendar), args.holdout, rules)
        payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as f:
                f.write(payload)
        print(payload, end="")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
