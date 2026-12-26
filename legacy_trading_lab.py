#!/usr/bin/env python3
"""Offline walk-forward AI strategy research; never connects to a broker."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

FEATURE_START = 10


@dataclass(frozen=True)
class PriceBar:
    date: str
    close: float


@dataclass(frozen=True)
class BacktestResult:
    observations: int
    entries: int
    total_return: float
    annualized_sharpe: float
    max_drawdown: float


def load_prices(path: Path) -> list[PriceBar]:
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or not {"date", "close"}.issubset(reader.fieldnames):
            raise ValueError("CSV must contain date and close columns")
        bars: list[PriceBar] = []
        for line_number, row in enumerate(reader, start=2):
            try:
                date = (row["date"] or "").strip()
                close = float(row["close"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid date or close on line {line_number}") from exc
            if not date or not math.isfinite(close) or close <= 0:
                raise ValueError(f"date must be present and close positive on line {line_number}")
            if bars and date <= bars[-1].date:
                raise ValueError(f"dates must be strictly increasing (line {line_number})")
            bars.append(PriceBar(date, close))
    if len(bars) <= FEATURE_START + 1:
        raise ValueError(f"CSV needs at least {FEATURE_START + 2} rows")
    return bars


def features(closes: Sequence[float], index: int) -> tuple[float, float, float, float]:
    """Build scaled features using closes no later than index."""
    if index < FEATURE_START or index >= len(closes):
        raise ValueError("index does not have enough historical prices")
    daily = [closes[k] / closes[k - 1] - 1 for k in range(index - 9, index + 1)]
    r1 = closes[index] / closes[index - 1] - 1
    r5 = closes[index] / closes[index - 5] - 1
    r10 = closes[index] / closes[index - 10] - 1
    mean = sum(daily) / len(daily)
    volatility = math.sqrt(sum((value - mean) ** 2 for value in daily) / len(daily))
    return (r1 * 100, r5 * 100, r10 * 100, volatility * 100)


class LogisticModel:
    """Small batch logistic regression implemented with the Python standard library."""

    def __init__(self, iterations: int = 500, learning_rate: float = 0.05, l2: float = 0.01):
        self.iterations = iterations
        self.learning_rate = learning_rate
        self.l2 = l2
        self.weights = [0.0, 0.0, 0.0, 0.0]
        self.bias = 0.0

    @staticmethod
    def _sigmoid(value: float) -> float:
        value = max(-35.0, min(35.0, value))
        return 1.0 / (1.0 + math.exp(-value))

    def fit(self, samples: Sequence[tuple[Sequence[float], int]]) -> None:
        if not samples:
            raise ValueError("cannot fit model without samples")
        for _ in range(self.iterations):
            grad = [0.0] * len(self.weights)
            bias_grad = 0.0
            for vector, label in samples:
                probability = self._sigmoid(sum(w * x for w, x in zip(self.weights, vector)) + self.bias)
                error = probability - label
                for i, value in enumerate(vector):
                    grad[i] += error * value
                bias_grad += error
            count = len(samples)
            self.weights = [
                weight - self.learning_rate * (gradient / count + self.l2 * weight)
                for weight, gradient in zip(self.weights, grad)
            ]
            self.bias -= self.learning_rate * bias_grad / count

    def predict_probability(self, vector: Sequence[float]) -> float:
        return self._sigmoid(sum(w * x for w, x in zip(self.weights, vector)) + self.bias)


def walk_forward_backtest(
    bars: Sequence[PriceBar], min_train: int = 30, threshold: float = 0.55, fee_bps: float = 5.0
) -> tuple[BacktestResult, list[tuple[str, float, int, float]]]:
    if min_train < 1:
        raise ValueError("min_train must be at least 1")
    if not 0.5 < threshold < 1.0:
        raise ValueError("threshold must be between 0.5 and 1.0")
    if not math.isfinite(fee_bps) or fee_bps < 0:
        raise ValueError("fee_bps must be finite and non-negative")
    closes = [bar.close for bar in bars]
    if len(closes) <= FEATURE_START + 1 or any(not math.isfinite(c) or c <= 0 for c in closes):
        raise ValueError("need at least 12 bars with positive finite closes")
    if any(bars[i].date <= bars[i - 1].date for i in range(1, len(bars))):
        raise ValueError("dates must be strictly increasing")

    history: list[tuple[Sequence[float], int]] = []
    previous_position = 0
    daily_returns: list[float] = []
    entries = 0
    rows: list[tuple[str, float, int, float]] = []
    fee = fee_bps / 10_000

    # At index i, include only labels whose next close is already known at close i.
    for i in range(FEATURE_START, len(bars) - 1):
        if i > FEATURE_START:
            label_index = i - 1
            history.append((features(closes, label_index), int(closes[label_index + 1] > closes[label_index])))
        if len(history) < min_train:
            continue
        model = LogisticModel()
        model.fit(history)
        probability = model.predict_probability(features(closes, i))
        position = int(probability >= threshold)
        if position and not previous_position:
            entries += 1
        market_return = closes[i + 1] / closes[i] - 1
        net_return = position * market_return - abs(position - previous_position) * fee
        daily_returns.append(net_return)
        rows.append((bars[i + 1].date, probability, position, net_return))
        previous_position = position

    if not daily_returns:
        raise ValueError(f"not enough history to backtest; need more than {min_train + FEATURE_START + 1} rows")
    equity = 1.0
    peak = 1.0
    max_drawdown = 0.0
    for value in daily_returns:
        equity *= 1 + value
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, (peak - equity) / peak)
    mean = sum(daily_returns) / len(daily_returns)
    variance = sum((value - mean) ** 2 for value in daily_returns) / len(daily_returns)
    sharpe = (mean / math.sqrt(variance) * math.sqrt(252)) if variance > 0 else 0.0
    return BacktestResult(len(daily_returns), entries, equity - 1, sharpe, max_drawdown), rows


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="CSV with ascending date,close rows")
    parser.add_argument("--min-train", type=int, default=30)
    parser.add_argument("--threshold", type=float, default=0.55)
    parser.add_argument("--fee-bps", type=float, default=5.0)
    args = parser.parse_args(argv)
    try:
        bars = load_prices(args.csv)
        result, _ = walk_forward_backtest(bars, args.min_train, args.threshold, args.fee_bps)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Observations:      {result.observations}")
    print(f"Long entries:      {result.entries}")
    print(f"Total return:      {result.total_return:.2%}")
    print(f"Annualized Sharpe: {result.annualized_sharpe:.2f}")
    print(f"Maximum drawdown:  {result.max_drawdown:.2%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
