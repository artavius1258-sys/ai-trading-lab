"""Chronological, cost-aware comparisons for offline MNQ research."""
import math

from .futures_calendar import calendar_check
from .futures_model import contiguous, levels, training_samples
from .lucid_risk import LucidRules
from .paper_simulator import ResearchStrategy, simulate


class MovingAverageBaseline:
    """Fixed 10/30 close averages with the same ATR brackets as the model."""
    def __call__(self, bars, i):
        if not contiguous(bars, i - 30, i):
            return None
        fast = sum(b.close for b in bars[i-9:i+1]) / 10
        slow = sum(b.close for b in bars[i-29:i+1]) / 30
        if fast == slow:
            return None
        stop, target, _ = levels(bars, i)
        return {"side": 1 if fast > slow else -1, "stop": stop, "target": target}


def compare(bars, calendar, holdout_fraction=0.30, rules=None):
    """Evaluate fixed strategies on the last fraction of calendar sessions.

    Historical bars before the split are available for causal model warmup.
    Each strategy starts flat with an independent account at the split.
    """
    if not math.isfinite(holdout_fraction) or not 0 < holdout_fraction < 1:
        raise ValueError("holdout fraction must be between zero and one")
    sessions, first = [], {}
    for i, bar in enumerate(bars):
        session, _ = calendar_check(calendar, bar.time)
        if session and session not in first:
            first[session] = i
            sessions.append(session)
    if len(sessions) < 2:
        raise ValueError("at least two covered sessions are required")
    test_sessions = max(1, math.ceil(len(sessions) * holdout_fraction))
    train_sessions = len(sessions) - test_sessions
    if train_sessions < 1:
        raise ValueError("at least one session must precede the holdout")
    split = first[sessions[train_sessions]]
    if len(training_samples(bars, max(0, split - 1))) < 80:
        raise ValueError("need 80 labeled examples before the holdout")
    rules = rules or LucidRules()
    results = {}
    for name, strategy in (("logistic", ResearchStrategy()), ("ma_10_30", MovingAverageBaseline())):
        def holdout_only(data, i, strategy=strategy):
            return None if i < split else strategy(data, i)
        report = simulate(bars, calendar, rules, holdout_only)
        results[name] = {k: report[k] for k in ("trade_count", "net_pnl", "win_rate",
                         "profit_factor", "close_mark_drawdown", "breached", "consistency")}
    results["flat"] = {"trade_count": 0, "net_pnl": 0.0}
    return {"mode": "OFFLINE_PAPER_HOLDOUT", "holdout_start": bars[split].time.isoformat(),
            "holdout_end": bars[-1].time.isoformat(), "prior_sessions": train_sessions,
            "holdout_sessions": test_sessions, "fee_round_trip": rules.fee_round_trip,
            "slippage_ticks_per_side": rules.slippage_ticks_per_side, "results": results,
            "note": "Fixed strategies, independent simulated accounts. OHLC fills are approximate. "
                    "The logistic model retrains causally during the holdout. Repeated tuning on "
                    "this holdout invalidates it as an unseen test."}
