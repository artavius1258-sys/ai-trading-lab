"""Explicit session and news coverage for historical simulation."""
import datetime as dt


def timestamp(value: str) -> dt.datetime:
    result = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("timestamps must include a timezone")
    return result.astimezone(dt.timezone.utc)


def calendar_check(calendar: dict, at: dt.datetime, buffer_minutes: int = 5):
    """Require explicit coverage; unknown calendar data blocks entries."""
    if at.tzinfo is None or buffer_minutes < 0:
        raise ValueError("aware timestamp and nonnegative buffer required")
    buffer = dt.timedelta(minutes=buffer_minutes)
    try:
        start, end = timestamp(calendar["coverage_start"]), timestamp(calendar["coverage_end"])
        if at - buffer < start or at + buffer > end:
            return None, True
        session = next((s["id"] for s in calendar["sessions"]
                        if timestamp(s["open"]) <= at < timestamp(s["close"]) - buffer), None)
        blocked = any(e["currency"] == "USD" and e["impact"] == "high"
                      and abs(timestamp(e["time"]) - at) <= buffer
                      for e in calendar["events"])
        return session, blocked
    except (KeyError, TypeError, ValueError):
        return None, True
