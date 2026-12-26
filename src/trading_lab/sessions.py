"""Scheduled US equity sessions. Exceptional exchange closures require a calendar update."""
import datetime as dt
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")


def nth_weekday(year: int, month: int, weekday: int, n: int) -> dt.date:
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def observed(day: dt.date) -> dt.date:
    return day + dt.timedelta(days={5: -1, 6: 1}.get(day.weekday(), 0))


def easter(year: int) -> dt.date:
    # Gregorian computus.
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def holidays(year: int) -> set[dt.date]:
    # NYSE does not observe a Saturday New Year's Day on the prior Friday.
    new_year = dt.date(year, 1, 1)
    may_end = dt.date(year, 5, 31)
    days = {
        new_year + dt.timedelta(days=1) if new_year.weekday() == 6 else new_year,
        nth_weekday(year, 1, 0, 3),
        nth_weekday(year, 2, 0, 3),
        easter(year) - dt.timedelta(days=2),
        may_end - dt.timedelta(days=may_end.weekday()),
        observed(dt.date(year, 7, 4)),
        nth_weekday(year, 9, 0, 1),
        nth_weekday(year, 11, 3, 4),
        observed(dt.date(year, 12, 25)),
    }
    if year >= 2022:
        days.add(observed(dt.date(year, 6, 19)))
    return days


def is_session(day: dt.date) -> bool:
    return day.weekday() < 5 and day not in holidays(day.year)


def market_date(now: dt.datetime) -> dt.date:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(NEW_YORK).date()


def latest_completed_session(now: dt.datetime) -> dt.date:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(NEW_YORK)
    day = local.date()
    # Wait until the regular close even on early-close days.
    if local.time() < dt.time(16):
        day -= dt.timedelta(days=1)
    while not is_session(day):
        day -= dt.timedelta(days=1)
    return day


def require_fresh_date(value: str, now: dt.datetime) -> None:
    actual = dt.date.fromisoformat(value)
    expected = latest_completed_session(now)
    if actual != expected:
        raise ValueError(f"latest price date {actual} does not match completed session {expected}")
