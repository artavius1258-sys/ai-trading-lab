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
    errors = baseline_errors = 0.0
    last_fit = -retrain_every
    for i in range(10, len(bars) - 1):
        if not contiguous(bars, i - 10, i + 1) or bars[i + 1].close == bars[i].close:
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
        if p >= 0.60 or p <= 0.40:
            calls += 1
            correct += int((p >= 0.60) == bool(outcome))
    if not count:
        raise ValueError("not enough contiguous history for walk-forward evaluation")
    return {"observations": count, "directional_calls": calls,
            "directional_accuracy": correct / calls if calls else None,
            "brier": errors / count, "baseline_brier": baseline_errors / count,
            "note": "Prediction metrics only; no fills or profit estimates."}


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
