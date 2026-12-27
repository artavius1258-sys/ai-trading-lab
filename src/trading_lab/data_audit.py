"""Coverage diagnostics for normalized, closed one-minute research bars."""
import datetime as dt
from bisect import bisect_right

from .futures_calendar import timestamp

MINUTE = dt.timedelta(minutes=1)


def audit(bars, calendar=None):
    if not bars:
        raise ValueError("no candles")
    times = [bar.time for bar in bars]
    if any(t.tzinfo is None or t.second or t.microsecond for t in times):
        raise ValueError("timestamps must be timezone aware and minute aligned")
    if any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("timestamps must be strictly increasing")
    gaps = [(a, b) for a, b in zip(times, times[1:]) if b - a != MINUTE]
    result = {"mode": "OFFLINE_DATA_AUDIT", "bars": len(times),
              "first_close": times[0].isoformat(), "last_close": times[-1].isoformat(),
              "gap_intervals": len(gaps), "absent_minutes_between_bars": sum(
                  int((b - a) / MINUTE) - 1 for a, b in gaps)}
    if calendar is None:
        return result
    coverage_start = timestamp(calendar["coverage_start"])
    coverage_end = timestamp(calendar["coverage_end"])
    if coverage_end <= coverage_start:
        raise ValueError("invalid calendar coverage")
    sessions, seen, previous_end = [], set(), None
    for session in calendar["sessions"]:
        name = session["id"]
        start, end = timestamp(session["open"]), timestamp(session["close"])
        if name in seen or end <= start or start < coverage_start or end > coverage_end:
            raise ValueError("invalid or duplicate calendar session")
        if any(t.second or t.microsecond for t in (start, end)):
            raise ValueError("session boundaries must be minute aligned")
        if previous_end is not None and start < previous_end:
            raise ValueError("sessions must be ordered and non-overlapping")
        seen.add(name)
        previous_end = end
        # A close at the session open belongs to the preceding minute.
        observed = bisect_right(times, end) - bisect_right(times, start)
        expected = int((end - start) / MINUTE)
        sessions.append({"id": name, "expected": expected, "observed": observed,
                         "missing": expected - observed})
    result["sessions"] = sessions
    result["outside_sessions"] = len(times) - sum(s["observed"] for s in sessions)
    result["note"] = "Expected bars assume one bar per minute in supplied sessions. No-trade minutes may be absent."
    return result
