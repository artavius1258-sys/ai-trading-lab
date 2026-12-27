"""Preview a simulated MNQ signal from one-minute CSV candles. Never submits orders."""
import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.futures_calendar import calendar_check, timestamp
from trading_lab.futures_model import load_candles, signal
from trading_lab.lucid_risk import LucidRisk


def restore_risk(snapshot: dict) -> LucidRisk:
    """Restore a paper snapshot; missing state must never imply a clean account."""
    risk = LucidRisk()
    session = snapshot["session"]
    equity, peak, start = (float(snapshot[k]) for k in ("equity", "peak_equity", "session_start"))
    if (not isinstance(session, str) or not session
            or not all(math.isfinite(x) and x > 0 for x in (equity, peak, start))
            or peak < max(risk.rules.starting_balance, equity, start)
            or type(snapshot["breached"]) is not bool or type(snapshot["daily_locked"]) is not bool):
        raise ValueError("invalid account snapshot")
    risk.start_session(session)
    risk.session_start, risk.peak_equity = start, peak
    risk.breached, risk.daily_locked = snapshot["breached"], snapshot["daily_locked"]
    risk.mark_equity(equity)
    for day, pnl in snapshot["realized_days"].items():
        if not isinstance(day, str) or not math.isfinite(float(pnl)):
            raise ValueError("invalid realized P&L")
        risk.realized_days[day] = float(pnl)
    return risk


def preview(bars, at: dt.datetime, context: dict | None = None):
    available = [bar for bar in bars if bar.time <= at]
    result = signal(available)
    age = (at - available[-1].time).total_seconds()
    result.update(mode="PAPER_PREVIEW", eligible=False, gate="account and calendar context required")
    if context is None:
        return result
    session, blocked = calendar_check(context["calendar"], at)
    account = context["account"]
    snapshot_age = (at - timestamp(account["as_of"])).total_seconds()
    if not 0 <= snapshot_age <= 90 or account["position"] != 0:
        result["gate"] = "fresh, flat paper account snapshot required"
        return result
    risk = restore_risk(account)
    result.update(equity=risk.equity, trailing_floor=risk.floor,
                  daily_pnl=risk.daily_pnl, consistency=risk.consistency())
    if session != risk.session:
        result["gate"] = "session missing or snapshot mismatch"
    elif result["side"] == "NO_TRADE":
        result["gate"] = "model abstained"
    else:
        allowed, reason = risk.entry_check(1, result["stop_points"], news_blocked=blocked,
                                         session_open=bool(session), data_fresh=0 <= age <= 90)
        result.update(eligible=allowed, gate=reason)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="one-minute OHLCV with timezone-aware closing timestamps")
    parser.add_argument("--at", help="historical ISO timestamp with offset; defaults to now")
    parser.add_argument("--context", type=Path, help="paper account and calendar JSON snapshot")
    args = parser.parse_args()
    try:
        at = timestamp(args.at) if args.at else dt.datetime.now(dt.timezone.utc)
        context = json.loads(args.context.read_text(encoding="utf-8")) if args.context else None
        result = preview(load_candles(args.csv), at, context)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
