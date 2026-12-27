"""Walk-forward prediction evaluation for one-minute futures candles."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.futures_model import (LogisticFuturesModel, contiguous, features,
                                       load_candles, training_samples)


def evaluate(bars, retrain_every=20):
    if retrain_every < 1:
        raise ValueError("retrain interval must be positive")
    model = None
    count = calls = correct = 0
    long_calls = short_calls = momentum_correct = momentum_count = flat_skipped = 0
    errors = baseline_errors = 0.0
    bins = [{"count": 0, "score_sum": 0.0, "up_sum": 0} for _ in range(5)]
    last_fit = -retrain_every
    for i in range(10, len(bars) - 1):
        if not contiguous(bars, i - 10, i + 1):
            continue
        if bars[i + 1].close == bars[i].close:
            flat_skipped += 1
            continue
        if model is None or i - last_fit >= retrain_every:
            samples = training_samples(bars, i)
            if len(samples) < 80:
                continue
            model = LogisticFuturesModel()
            model.fit(samples)
            base_rate = sum(y for _, y in samples) / len(samples)
            last_fit = i
        p = model.predict(features(bars, i))
        outcome = int(bars[i + 1].close > bars[i].close)
        errors += (p - outcome) ** 2
        baseline_errors += (base_rate - outcome) ** 2
        count += 1
        if bars[i].close != bars[i - 1].close:
            momentum_count += 1
            momentum_correct += int((bars[i].close > bars[i - 1].close) == bool(outcome))
        bucket = bins[min(4, int(p * 5))]
        bucket["count"] += 1
        bucket["score_sum"] += p
        bucket["up_sum"] += outcome
        if p >= 0.60 or p <= 0.40:
            calls += 1
            long_calls += int(p >= 0.60)
            short_calls += int(p <= 0.40)
            correct += int((p >= 0.60) == bool(outcome))
    if not count:
        raise ValueError("not enough contiguous history for walk-forward evaluation")
    calibration = [{"score_range": [j / 5, (j + 1) / 5], "count": b["count"],
                    "mean_score": b["score_sum"] / b["count"],
                    "observed_up_rate": b["up_sum"] / b["count"]}
                   for j, b in enumerate(bins) if b["count"]]
    return {"observations": count, "directional_calls": calls,
            "long_calls": long_calls, "short_calls": short_calls,
            "call_coverage": calls / count, "flat_outcomes_skipped": flat_skipped,
            "directional_accuracy": correct / calls if calls else None,
            "last_move_baseline_accuracy": momentum_correct / momentum_count if momentum_count else None,
            "last_move_baseline_observations": momentum_count,
            "brier": errors / count, "baseline_brier": baseline_errors / count,
            "brier_skill": 1 - errors / baseline_errors if baseline_errors else None,
            "calibration": calibration,
            "note": "Non-flat next-bar outcomes only. Baselines cover all scored observations; "
                    "directional accuracy covers calls only. No fills or profit estimates."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(evaluate(load_candles(args.csv)), indent=2))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
