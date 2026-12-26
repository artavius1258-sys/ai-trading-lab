"""Paper-only position transitions and signal history."""
import csv
from pathlib import Path


def previous_position(journal: dict[str, int], date: str) -> int:
    earlier = [day for day in journal if day < date]
    return journal[max(earlier)] if earlier else 0


def signal_action(previous: int, target: int) -> str:
    if previous not in (0, 1) or target not in (0, 1):
        raise ValueError("positions must be 0 or 1")
    if previous == 0 and target == 1:
        return "BUY"
    if previous == 1 and target == 0:
        return "SELL"
    return "HOLD_LONG" if target else "HOLD_FLAT"


def record_signal(path: Path, *, date: str, action: str, previous: int,
                  position: int, probability: float, close: float, reason: str) -> None:
    """Replace a session's signal on reruns, preserving earlier sessions."""
    fields = ["date", "action", "previous_position", "position", "probability", "close", "reason"]
    rows = {}
    if path.exists():
        with path.open(newline="", encoding="utf-8") as handle:
            rows = {row["date"]: row for row in csv.DictReader(handle)}
    rows[date] = dict(date=date, action=action, previous_position=previous,
                      position=position, probability=f"{probability:.6f}",
                      close=f"{close:.4f}", reason=reason)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows[day] for day in sorted(rows))
