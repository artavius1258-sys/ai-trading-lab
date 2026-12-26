from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class Strategy(Protocol):
    def positions(self, closes: Sequence[float]) -> list[int]:
        """Return 1 for long, 0 for flat, without look-ahead."""
        ...


class MovingAverageCrossStrategy:
    def __init__(self, fast: int = 20, slow: int = 50) -> None:
        if fast < 1 or slow <= fast:
            raise ValueError("fast must be positive and slow must exceed fast")
        self.fast = fast
        self.slow = slow

    def positions(self, closes: Sequence[float]) -> list[int]:
        positions = [0] * len(closes)
        for index in range(self.slow - 1, len(closes)):
            fast = sum(closes[index - self.fast + 1:index + 1]) / self.fast
            slow = sum(closes[index - self.slow + 1:index + 1]) / self.slow
            positions[index] = int(fast > slow)
        return positions
