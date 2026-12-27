"""Descriptive, causal market structure for paper-trading dashboards."""
import datetime as dt

from .futures_model import Candle


def aggregate(bars: list[Candle], minutes: int) -> list[Candle]:
    """Return complete UTC-aligned buckets only. Input timestamps are bar closes."""
    if minutes < 1:
        raise ValueError("minutes must be positive")
    buckets = {}
    for bar in bars:
        if bar.time.tzinfo is None:
            raise ValueError("timezone-aware timestamps required")
        close = bar.time.astimezone(dt.timezone.utc)
        start = close - dt.timedelta(minutes=1)
        bucket = int(start.timestamp() // (60 * minutes)) * (60 * minutes)
        buckets.setdefault(bucket, []).append(bar)
    result = []
    for epoch, group in sorted(buckets.items()):
        start = dt.datetime.fromtimestamp(epoch, dt.timezone.utc)
        if len(group) != minutes or any(b.time != start + dt.timedelta(minutes=i + 1)
                                          for i, b in enumerate(group)):
            continue
        result.append(Candle(start + dt.timedelta(minutes=minutes), group[0].open,
                             max(b.high for b in group), min(b.low for b in group),
                             group[-1].close, sum(b.volume for b in group)))
    return result


def describe(bars: list[Candle]) -> dict:
    """Report confirmed pivots and simple price patterns from closed bars."""
    if len(bars) < 12:
        return {"bias": "UNKNOWN", "events": [], "reason": "Insufficient complete bars"}
    recent = bars[-20:]
    highs, lows = [], []
    for i in range(2, len(recent) - 2):
        neighbors = recent[i-2:i] + recent[i+1:i+3]
        if all(recent[i].high > b.high for b in neighbors):
            highs.append(recent[i].high)
        if all(recent[i].low < b.low for b in neighbors):
            lows.append(recent[i].low)
    bias = "NEUTRAL"
    if len(highs) >= 2 and len(lows) >= 2:
        if highs[-1] > highs[-2] and lows[-1] > lows[-2]:
            bias = "BULLISH"
        elif highs[-1] < highs[-2] and lows[-1] < lows[-2]:
            bias = "BEARISH"
    last, prior = recent[-1], recent[-6:-1]
    high, low = max(b.high for b in prior), min(b.low for b in prior)
    events = []
    if last.close > high:
        events.append("Close above prior five-bar high")
    elif last.high > high and last.close < high:
        events.append("Upper range sweep")
    if last.close < low:
        events.append("Close below prior five-bar low")
    elif last.low < low and last.close > low:
        events.append("Lower range sweep")
    if recent[-1].low > recent[-3].high:
        events.append("Upward three-bar price gap")
    elif recent[-1].high < recent[-3].low:
        events.append("Downward three-bar price gap")
    return {"bias": bias, "events": events, "reason": "Confirmed two-sided pivots"}


def timeframe_view(bars: list[Candle]) -> dict:
    result = {}
    for m in (1, 15, 60, 240):
        grouped = aggregate(bars, m)
        start = len(grouped) - 1
        while start > 0 and grouped[start].time - grouped[start - 1].time == dt.timedelta(minutes=m):
            start -= 1
        result[f"{m}m"] = describe(grouped[max(0, start):])
    return result
