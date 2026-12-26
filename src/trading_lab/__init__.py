"""Offline trading research framework."""

from .backtest import BacktestConfig, BacktestResult, PaperBacktester
from .data import load_ohlcv
from .metrics import performance_metrics
from .strategy import MovingAverageCrossStrategy
from .validation import walk_forward_ranges

__all__ = [
    "BacktestConfig",
    "BacktestResult",
    "MovingAverageCrossStrategy",
    "PaperBacktester",
    "load_ohlcv",
    "performance_metrics",
    "walk_forward_ranges",
]
