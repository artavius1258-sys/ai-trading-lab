"""Compare both strategies with buy-and-hold over the same days and costs.

Usage (Python 3.11+):  python compare.py [prices.csv]
Settings come from configs/default.toml.
"""

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from legacy_trading_lab import load_prices, walk_forward_backtest  # noqa: E402
from trading_lab import (  # noqa: E402
    BacktestConfig, MovingAverageCrossStrategy, PaperBacktester, load_ohlcv,
)


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "sample_prices.csv"
    with (ROOT / "configs" / "default.toml").open("rb") as handle:
        settings = tomllib.load(handle)
    config = BacktestConfig(**settings["backtest"])
    average = settings["strategy"]["moving_average"]

    bars = load_ohlcv(path)
    start = average["slow"] - 1  # first day every strategy can make a decision
    if len(bars) - start < 2:
        print(f"error: need at least {start + 2} rows", file=sys.stderr)
        return 2

    closes = [bar.close for bar in bars]
    _, rows = walk_forward_backtest(load_prices(path), fee_bps=config.fee_bps + config.slippage_bps)
    model = {date: position for date, _, position, _ in rows}
    strategies = {
        "Buy and hold": [1] * len(bars),
        "Moving average": MovingAverageCrossStrategy(**average).positions(closes),
        "AI model": [model.get(bar.date, 0) for bar in bars[1:]] + [0],
    }

    print(f"{'Strategy':<16}{'Return':>10}{'Sharpe':>9}{'Max drop':>10}{'Trades':>8}")
    for name, positions in strategies.items():
        r = PaperBacktester(config).run(bars[start:], positions[start:])
        print(f"{name:<16}{r.total_return:>10.2%}{r.annualized_sharpe:>9.2f}"
              f"{r.max_drawdown:>10.2%}{int(r.turnover):>8}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
