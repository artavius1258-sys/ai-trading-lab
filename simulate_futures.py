"""Run an offline MNQ paper simulation from one-minute candles and a calendar."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.futures_model import load_candles
from trading_lab.lucid_risk import LucidRules
from trading_lab.paper_simulator import simulate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--calendar", type=Path, required=True,
                        help="JSON calendar or context containing a calendar")
    parser.add_argument("--profile", choices=("sandbox", "lucid"), default="sandbox")
    parser.add_argument("--balance", type=float, help="starting sandbox balance (default 100000)")
    parser.add_argument("--fee", type=float, default=2.50, help="round-trip fee per MNQ")
    parser.add_argument("--slippage-ticks", type=int, default=1, help="per side")
    parser.add_argument("--output", type=Path, help="write full JSON report to a new file")
    args = parser.parse_args()
    if args.profile == "lucid" and args.balance is not None:
        parser.error("--balance is only for the sandbox profile")
    try:
        balance = 50000 if args.profile == "lucid" else (
            args.balance if args.balance is not None else 100000)
        rules = replace(LucidRules(), starting_balance=balance, locked_floor=balance + 100,
                        fee_round_trip=args.fee, slippage_ticks_per_side=args.slippage_ticks)
        calendar = json.loads(args.calendar.read_text(encoding="utf-8"))
        calendar = calendar.get("calendar", calendar)
        result = simulate(load_candles(args.csv), calendar, rules)
        result["profile"] = args.profile
        if args.profile == "sandbox":
            result.pop("consistency")
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as handle:
                json.dump(result, handle, indent=2, allow_nan=False)
                handle.write("\n")
        summary = {k: v for k, v in result.items() if k not in ("trades", "equity_curve")}
        print(json.dumps(summary, indent=2, allow_nan=False))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
