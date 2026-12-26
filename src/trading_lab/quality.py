"""Validate downloaded daily bars before research or paper decisions."""
import datetime as dt
import math


def validate_daily_rows(rows: list[dict]) -> None:
    previous = None
    for row in rows:
        try:
            day = dt.date.fromisoformat(row["date"])
            if day.isoformat() != row["date"] or (previous and day <= previous):
                raise ValueError("dates must be canonical and strictly increasing")
            o, h, l, c, v = (float(row[k]) for k in ("open", "high", "low", "close", "volume"))
            if not all(math.isfinite(x) for x in (o, h, l, c, v)):
                raise ValueError("non-finite OHLCV value")
            if min(o, h, l, c) <= 0 or v < 0 or h < max(o, c) or l > min(o, c):
                raise ValueError("invalid OHLCV values")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid daily bar: {exc}") from exc
        previous = day
