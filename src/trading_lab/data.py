from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Bar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float


def load_ohlcv(path: str | Path) -> list[Bar]:
    """Load and validate an ascending, timezone-neutral daily OHLCV CSV."""
    path = Path(path)
    required = {"date", "open", "high", "low", "close", "volume"}
    bars: list[Bar] = []

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("CSV must contain date,open,high,low,close,volume")

        previous_date = ""
        for line_number, row in enumerate(reader, start=2):
            date = (row["date"] or "").strip()
            try:
                values = {key: float(row[key]) for key in required - {"date"}}
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid numeric value on line {line_number}") from exc
            if not date or date <= previous_date:
                raise ValueError(f"dates must be present and strictly increasing on line {line_number}")
            if not all(math.isfinite(value) for value in values.values()):
                raise ValueError(f"non-finite price or volume on line {line_number}")
            if values["open"] <= 0 or values["high"] <= 0 or values["low"] <= 0 or values["close"] <= 0:
                raise ValueError(f"prices must be positive on line {line_number}")
            if values["high"] < max(values["open"], values["close"]) or values["low"] > min(values["open"], values["close"]):
                raise ValueError(f"invalid OHLC relationship on line {line_number}")
            if values["volume"] < 0:
                raise ValueError(f"volume must be non-negative on line {line_number}")
            bars.append(Bar(date, values["open"], values["high"], values["low"], values["close"], values["volume"]))
            previous_date = date

    if len(bars) < 2:
        raise ValueError("CSV must contain at least two bars")
    return bars
