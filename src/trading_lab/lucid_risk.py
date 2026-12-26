"""Simulation-only LucidDaily rule tracking. No broker or order interfaces."""
from dataclasses import dataclass, field
import math


@dataclass(frozen=True)
class LucidRules:
    starting_balance: float = 50_000
    profit_target: float = 3_000
    max_loss: float = 2_000
    locked_floor: float = 50_100
    daily_loss_limit: float = 1_200
    consistency: float = 0.40
    max_micros: int = 40
    # Internal simulation limits, configurable and deliberately below firm limits.
    internal_daily_loss: float = 150
    internal_daily_profit: float = 300
    max_position: int = 1
    risk_per_trade: float = 50
    reserve: float = 25
    fee_round_trip: float = 2.50
    slippage_ticks_per_side: int = 1

    def __post_init__(self):
        numbers = (self.starting_balance, self.profit_target, self.max_loss,
                   self.locked_floor, self.daily_loss_limit, self.internal_daily_loss,
                   self.internal_daily_profit, self.risk_per_trade, self.reserve,
                   self.fee_round_trip)
        if not all(math.isfinite(x) and x > 0 for x in numbers):
            raise ValueError("rule amounts must be positive and finite")
        if not 0 < self.consistency <= 1 or not 1 <= self.max_position <= self.max_micros:
            raise ValueError("invalid consistency or position limit")
        if self.slippage_ticks_per_side < 0 or self.locked_floor <= self.starting_balance - self.max_loss:
            raise ValueError("invalid slippage or floor")


@dataclass
class LucidRisk:
    rules: LucidRules = field(default_factory=LucidRules)
    peak_equity: float = field(init=False)
    equity: float = field(init=False)
    session: str | None = None
    session_start: float = field(init=False)
    breached: bool = False
    daily_locked: bool = False
    realized_days: dict[str, float] = field(default_factory=dict)

    def __post_init__(self):
        self.peak_equity = self.equity = self.session_start = self.rules.starting_balance

    @property
    def floor(self):
        return min(self.peak_equity - self.rules.max_loss, self.rules.locked_floor)

    @property
    def daily_pnl(self):
        return self.equity - self.session_start

    def start_session(self, session: str):
        """Call only at the actual session boundary, with the account flat."""
        if not session or (self.session and session < self.session):
            raise ValueError("sessions must be nonempty and chronological")
        if session != self.session:
            self.session = session
            self.session_start = self.equity
            self.daily_locked = False

    def mark_equity(self, equity: float):
        """Mark total equity including unrealized P&L and costs on every update."""
        if not self.session or not math.isfinite(equity):
            raise ValueError("active session and finite equity required")
        self.equity = equity
        self.peak_equity = max(self.peak_equity, equity)
        if equity <= self.floor:
            self.breached = True
        if (self.daily_pnl <= -min(self.rules.daily_loss_limit, self.rules.internal_daily_loss)
                or self.daily_pnl >= self.rules.internal_daily_profit):
            self.daily_locked = True

    def record_realized(self, session: str, net_pnl: float):
        if session != self.session or not math.isfinite(net_pnl):
            raise ValueError("realized P&L must belong to the active session")
        self.realized_days[session] = self.realized_days.get(session, 0.0) + net_pnl

    def consistency(self):
        profit = sum(self.realized_days.values())
        best = max([0.0, *self.realized_days.values()])
        required = max(self.rules.profit_target, best / self.rules.consistency)
        return {"net_profit": profit, "best_day": best,
                "ratio": best / profit if profit > 0 else None,
                "required_profit": required, "remaining": max(0.0, required - profit)}

    def entry_check(self, contracts: int, stop_points: float, *, news_blocked: bool,
                    session_open: bool, data_fresh: bool) -> tuple[bool, str]:
        if not self.session or self.breached or self.daily_locked:
            return False, "account or daily lock"
        if not session_open or news_blocked or not data_fresh:
            return False, "session, news or data gate"
        if type(contracts) is not int or not 1 <= contracts <= self.rules.max_position:
            return False, "position limit"
        if not math.isfinite(stop_points) or stop_points <= 0:
            return False, "invalid stop"
        # MNQ is $2 per point and $0.50 per tick.
        risk = contracts * (stop_points * 2 + self.rules.fee_round_trip
                            + 2 * self.rules.slippage_ticks_per_side * 0.50)
        if risk > self.rules.risk_per_trade:
            return False, "per-trade risk limit"
        if self.daily_pnl >= self.rules.internal_daily_profit:
            return False, "internal profit pause"
        if self.daily_pnl <= -self.rules.internal_daily_loss:
            return False, "internal loss pause"
        if self.equity - risk - self.rules.reserve <= self.floor:
            return False, "trailing floor buffer"
        if self.daily_pnl - risk - self.rules.reserve <= -min(
                self.rules.internal_daily_loss, self.rules.daily_loss_limit):
            return False, "daily loss buffer"
        return True, "paper entry permitted"
