"""Chronological holdout checks for the project's logistic model."""
from dataclasses import asdict, dataclass
import math

from legacy_trading_lab import FEATURE_START, LogisticModel, features
from trading_lab.metrics import performance_metrics


@dataclass(frozen=True)
class HoldoutResult:
    training_examples: int
    test_examples: int
    brier: float
    baseline_brier: float
    net_return: float
    buy_hold_return: float
    max_drawdown: float
    entry_allowed: bool

    def as_dict(self):
        return asdict(self)


def evaluate_holdout(closes: list[float], threshold: float = 0.55,
                     cost_bps: float = 10.0, model_factory=LogisticModel) -> HoldoutResult:
    """Fit once on the first 80%; score subsequent next-day outcomes without refitting."""
    if not 0 < threshold < 1 or not math.isfinite(cost_bps) or cost_bps < 0:
        raise ValueError("invalid threshold or transaction cost")
    if any(not math.isfinite(c) or c <= 0 for c in closes):
        raise ValueError("closes must be positive and finite")
    split = int(len(closes) * 0.8)
    if split - FEATURE_START - 1 < 30 or len(closes) - 1 - split < 30:
        raise ValueError("need at least 155 closes for a 30-day holdout")
    samples = [(features(closes, i), int(closes[i + 1] > closes[i]))
               for i in range(FEATURE_START, split - 1)]
    base_rate = sum(y for _, y in samples) / len(samples)
    model = model_factory()
    model.fit(samples)
    errors, baseline_errors, returns, benchmark = [], [], [], []
    previous = 0
    for i in range(split, len(closes) - 1):
        probability = model.predict_probability(features(closes, i))
        if not math.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("model produced an invalid probability")
        outcome = int(closes[i + 1] > closes[i])
        errors.append((probability - outcome) ** 2)
        baseline_errors.append((base_rate - outcome) ** 2)
        position = int(probability >= threshold)
        market_return = closes[i + 1] / closes[i] - 1
        cost = cost_bps / 10000
        returns.append(position * market_return - abs(position - previous) * cost)
        benchmark.append(market_return - (cost if i == split else 0))
        previous = position
    metrics = performance_metrics(returns)
    brier = sum(errors) / len(errors)
    baseline = sum(baseline_errors) / len(baseline_errors)
    return HoldoutResult(len(samples), len(errors), brier, baseline,
                         metrics["total_return"], performance_metrics(benchmark)["total_return"],
                         metrics["max_drawdown"], brier < baseline and metrics["total_return"] > 0)
