"""Offline, conservative OHLC paper execution for MNQ research."""
from dataclasses import dataclass
import datetime as dt

from trading_lab.futures_calendar import calendar_check
from trading_lab.futures_model import (LogisticFuturesModel, contiguous, features,
                                       levels, training_samples)
from trading_lab.lucid_risk import LucidRisk, LucidRules


class ResearchStrategy:
    def __init__(self):
        self.model = None
        self.last_fit = -20

    def __call__(self, bars, i):
        if not contiguous(bars, i - 15, i):
            return None
        if self.model is None or i - self.last_fit >= 20:
            samples = training_samples(bars, i)
            if len(samples) < 80:
                return None
            self.model = LogisticFuturesModel()
            self.model.fit(samples)
            self.last_fit = i
        p = self.model.predict(features(bars, i))
        side = 1 if p >= 0.60 else -1 if p <= 0.40 else 0
        if not side:
            return None
        stop, target, _ = levels(bars, i)
        return {"side": side, "stop": stop, "target": target}


@dataclass
class Position:
    side: int
    entry: float
    stop: float
    target: float
    session: str
    opened: str


def simulate(bars, calendar, rules=None, strategy=None):
    """Signals on closed bars, entries at the next open, no real orders."""
    rules = rules or LucidRules()
    strategy = strategy or ResearchStrategy()
    risk = LucidRisk(rules)
    cash = rules.starting_balance
    position = None
    pending = None
    trades, equity_curve = [], []
    slip = rules.slippage_ticks_per_side * 0.25
    half_fee = rules.fee_round_trip / 2

    def mark(price):
        unrealized = position.side * (price - position.entry) * 2 if position else 0
        risk.mark_equity(cash + unrealized)

    def close(raw, when, reason):
        nonlocal cash, position
        fill = raw - position.side * slip
        gross = position.side * (fill - position.entry) * 2
        net = gross - 2 * half_fee
        cash += gross - half_fee
        trades.append({"opened": position.opened, "closed": when.isoformat(),
                       "side": "LONG" if position.side == 1 else "SHORT",
                       "entry": position.entry, "exit": fill, "net_pnl": net,
                       "reason": reason})
        risk.record_realized(position.session, net)
        position = None
        mark(fill)

    for i, bar in enumerate(bars):
        opened = bar.time - dt.timedelta(minutes=1)
        session, blocked = calendar_check(calendar, opened)
        end_session, end_blocked = calendar_check(calendar, bar.time)
        gap = i > 0 and bar.time - bars[i - 1].time != dt.timedelta(minutes=1)
        if gap and position:
            raise ValueError("data gap while a paper position is open; results are incomplete")
        if position and (session != position.session or blocked or end_blocked
                         or end_session != position.session):
            close(bar.open, opened, "session or news boundary")
        if session and not position:
            risk.start_session(session)
        if not risk.session:
            pending = None
            continue
        if position:
            mark(bar.open)
            if risk.breached or risk.daily_locked:
                close(bar.open, opened, "risk lock")
            elif position.side * (bar.open - position.stop) <= 0:
                close(bar.open, opened, "stop gap")
            elif position.side * (bar.open - position.target) >= 0:
                close(position.target, opened, "target gap")
        if (not position and pending and not gap and session and session == end_session
                and not blocked and not end_blocked):
            side, stop, target = pending["side"], pending["stop"], pending["target"]
            if side not in (-1, 1) or stop <= 0 or target <= 0:
                raise ValueError("invalid simulated signal")
            allowed, _ = risk.entry_check(1, stop, news_blocked=False,
                                           session_open=True, data_fresh=True)
            if allowed:
                fill = bar.open + side * slip
                cash -= half_fee
                position = Position(side, fill, fill - side * stop,
                                    fill + side * target, session, opened.isoformat())
                mark(bar.open)
                if risk.breached or risk.daily_locked:
                    close(bar.open, opened, "entry risk lock")
        if position:
            side = position.side
            favorable = bar.high if side == 1 else bar.low
            adverse = bar.low if side == 1 else bar.high
            stop_hit = side * (adverse - position.stop) <= 0
            target_hit = side * (favorable - position.target) >= 0
            # Favorable excursion first raises the trailing floor; if both
            # brackets could fill, choose the stop. OHLC cannot resolve order.
            mark(position.target if target_hit else favorable)
            if stop_hit:
                close(position.stop, bar.time, "stop")
            elif target_hit:
                close(position.target, bar.time, "target")
            else:
                if not risk.breached:
                    mark(adverse)
                if risk.breached or risk.daily_locked:
                    close(adverse, bar.time, "risk lock")
                else:
                    mark(bar.close)
        if i == len(bars) - 1 and position:
            close(bar.close, bar.time, "end of data")
        equity_curve.append({"time": bar.time.isoformat(), "equity": risk.equity,
                             "floor": risk.floor})
        # A signal generated during a blocked/closed interval must never be
        # carried into the next tradable bar.
        pending = (None if position or risk.breached or risk.daily_locked
                   or not session or session != end_session or blocked or end_blocked
                   else strategy(bars, i))
    wins = [t["net_pnl"] for t in trades if t["net_pnl"] > 0]
    losses = [t["net_pnl"] for t in trades if t["net_pnl"] < 0]
    peak, drawdown = rules.starting_balance, 0.0
    for row in equity_curve:
        peak = max(peak, row["equity"])
        drawdown = max(drawdown, peak - row["equity"])
    return {"mode": "LOCAL_PAPER_ONLY", "starting_balance": rules.starting_balance,
            "final_equity": cash, "net_pnl": cash - rules.starting_balance,
            "trades": trades, "trade_count": len(trades),
            "win_rate": len(wins) / len(trades) if trades else None,
            "profit_factor": sum(wins) / -sum(losses) if losses else None,
            "close_mark_drawdown": drawdown, "breached": risk.breached,
            "consistency": risk.consistency(), "equity_curve": equity_curve}
