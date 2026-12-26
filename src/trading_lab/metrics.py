from __future__ import annotations

import math
from collections.abc import Sequence


def performance_metrics(net_returns: Sequence[float], periods_per_year: int = 252) -> dict[str, float]:
    if not net_returns:
        return {"total_return": 0.0, "annualized_sharpe": 0.0, "max_drawdown": 0.0}
    equity = 1.0
    peak = 1.0
    max_drawdown = 0.0
    for value in net_returns:
        equity *= 1.0 + value
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, (peak - equity) / peak)
    mean = sum(net_returns) / len(net_returns)
    variance = sum((value - mean) ** 2 for value in net_returns) / len(net_returns)
    annualized_sharpe = mean / math.sqrt(variance) * math.sqrt(periods_per_year) if variance > 0 else 0.0
    return {
        "total_return": equity - 1.0,
        "annualized_sharpe": annualized_sharpe,
        "max_drawdown": max_drawdown,
    }
