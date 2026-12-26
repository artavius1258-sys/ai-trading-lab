from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from .metrics import performance_metrics


@dataclass(frozen=True)
class BacktestConfig:
    fee_bps: float = 5.0
    slippage_bps: float = 5.0
    initial_capital: float = 100_000.0


@dataclass(frozen=True)
class BacktestResult:
    observations: int
    entries: int
    turnover: float
    final_equity: float
    total_return: float
    annualized_sharpe: float
    max_drawdown: float


class PriceSeries(Protocol):
    close: float
    date: str


class PaperBacktester:
    """Long/flat paper backtester with same-close-to-next-close fills."""

    def __init__(self, config: BacktestConfig | None = None) -> None:
        self.config = config or BacktestConfig()
        if self.config.initial_capital <= 0:
            raise ValueError("initial_capital must be positive")
        if self.config.fee_bps < 0 or self.config.slippage_bps < 0:
            raise ValueError("cost parameters must be non-negative")
        if not math.isfinite(self.config.initial_capital):
            raise ValueError("initial_capital must be finite")

    def run(self, bars: list, positions: list[int]) -> BacktestResult:
        if len(bars) != len(positions):
            raise ValueError("bars and positions must have equal length")
        if len(bars) < 2:
            raise ValueError("at least two bars are required")
        if any(position not in (0, 1) for position in positions):
            raise ValueError("positions must be 0 (flat) or 1 (long)")

        rate = (self.config.fee_bps + self.config.slippage_bps) / 10_000
        equity = self.config.initial_capital
        previous_position = 0
        net_returns: list[float] = []
        entries = 0
        turnover = 0.0

        for index in range(len(bars) - 1):
            position = positions[index]
            market_return = bars[index + 1].close / bars[index].close - 1
            trade = abs(position - previous_position)
            cost = trade * rate
            net_return = position * market_return - cost
            net_returns.append(net_return)
            equity *= 1.0 + net_return
            turnover += trade
            entries += int(position == 1 and previous_position == 0)
            previous_position = position

        metrics = performance_metrics(net_returns)
        return BacktestResult(
            observations=len(net_returns),
            entries=entries,
            turnover=turnover,
            final_equity=equity,
            total_return=metrics["total_return"],
            annualized_sharpe=metrics["annualized_sharpe"],
            max_drawdown=metrics["max_drawdown"],
        )
