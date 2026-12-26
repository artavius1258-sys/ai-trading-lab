"""Causal, intraday logistic research model for MNQ candle data."""
from dataclasses import dataclass
import csv
import datetime as dt
import math
from pathlib import Path


@dataclass(frozen=True)
class Candle:
    time: dt.datetime  # bar close, timezone aware
    open: float
    high: float
    low: float
    close: float
    volume: float


def load_candles(path: Path) -> list[Candle]:
    result = []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            try:
                timestamp = dt.datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
                if timestamp.tzinfo is None:
                    raise ValueError("timestamp needs a timezone offset")
                timestamp = timestamp.astimezone(dt.timezone.utc)
                o, h, l, c, v = (float(row[k]) for k in ("open", "high", "low", "close", "volume"))
                if not all(math.isfinite(x) for x in (o, h, l, c, v)):
                    raise ValueError("non-finite candle")
                if min(o, h, l, c) <= 0 or v < 0 or h < max(o, c) or l > min(o, c):
                    raise ValueError("invalid OHLCV")
                if result and timestamp <= result[-1].time:
                    raise ValueError("timestamps must be strictly increasing")
                result.append(Candle(timestamp, o, h, l, c, v))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"invalid candle: {exc}") from exc
    return result


def contiguous(bars: list[Candle], start: int, end: int) -> bool:
    return start >= 0 and all(
        bars[i].time - bars[i - 1].time == dt.timedelta(minutes=1)
        for i in range(start + 1, end + 1))


def features(bars: list[Candle], i: int) -> list[float]:
    if not contiguous(bars, i - 10, i):
        raise ValueError("need 11 contiguous one-minute candles")
    c = bars[i].close
    changes = [bars[k].close - bars[k - 1].close for k in range(i - 9, i + 1)]
    return [c - bars[i - 1].close, c - bars[i - 3].close, c - bars[i - 10].close,
            sum(abs(x) for x in changes) / 10, bars[i].high - bars[i].low]


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-max(-35, min(35, x))))


class LogisticFuturesModel:
    def fit(self, samples):
        if len(samples) < 80:
            raise ValueError("need at least 80 historical labeled examples")
        self.means = [sum(x[j] for x, _ in samples) / len(samples) for j in range(5)]
        self.scales = [max(1e-8, math.sqrt(sum((x[j] - self.means[j]) ** 2
                        for x, _ in samples) / len(samples))) for j in range(5)]
        data = [(self.transform(x), y) for x, y in samples]
        self.weights, self.bias = [0.0] * 5, 0.0
        for _ in range(250):
            grad, bias = [0.0] * 5, 0.0
            for x, y in data:
                error = sigmoid(sum(a * b for a, b in zip(self.weights, x)) + self.bias) - y
                for j in range(5):
                    grad[j] += error * x[j]
                bias += error
            self.weights = [w - 0.05 * (g / len(data) + 0.01 * w)
                            for w, g in zip(self.weights, grad)]
            self.bias -= 0.05 * bias / len(data)

    def transform(self, x):
        return [(v - m) / s for v, m, s in zip(x, self.means, self.scales)]

    def predict(self, x):
        return sigmoid(sum(a * b for a, b in zip(self.weights, self.transform(x))) + self.bias)


def training_samples(bars: list[Candle], end: int, window: int = 300):
    """Labels end at or before end; end itself is the current closed bar."""
    return [(features(bars, i), int(bars[i + 1].close > bars[i].close))
            for i in range(max(10, end - window), end)
            if contiguous(bars, i - 10, i + 1) and bars[i + 1].close != bars[i].close]


def signal(bars: list[Candle], end: int | None = None) -> dict:
    if not bars:
        raise ValueError("no candles")
    end = len(bars) - 1 if end is None else end
    if not 0 <= end < len(bars):
        raise ValueError("invalid bar index")
    x = features(bars, end)
    model = LogisticFuturesModel()
    samples = training_samples(bars, end)
    model.fit(samples)
    p = model.predict(x)
    side = "LONG" if p >= 0.60 else "SHORT" if p <= 0.40 else "NO_TRADE"
    stop_points, target_points, atr = levels(bars, end)
    return {"timestamp": bars[end].time.isoformat(), "side": side, "up_score": p,
            "close": bars[end].close, "atr": atr, "stop_points": stop_points,
            "target_points": target_points, "training_examples": len(samples)}


def levels(bars: list[Candle], end: int):
    start = end - 14
    if not contiguous(bars, start - 1, end):
        raise ValueError("need 15 contiguous candles for volatility")
    true_ranges = [max(bars[i].high - bars[i].low,
                       abs(bars[i].high - bars[i - 1].close),
                       abs(bars[i].low - bars[i - 1].close)) for i in range(start + 1, end + 1)]
    atr = sum(true_ranges) / len(true_ranges)
    stop_points = max(0.25, math.ceil(1.5 * atr / 0.25) * 0.25)
    return stop_points, 2 * stop_points, atr
