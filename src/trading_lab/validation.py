from __future__ import annotations


def walk_forward_ranges(
    length: int,
    train_size: int,
    test_size: int,
    embargo: int = 0,
) -> list[tuple[slice, slice]]:
    """Create consecutive purged train/test slices for simple walk-forward validation."""
    if length < 2:
        raise ValueError("length must be at least 2")
    if train_size < 1 or test_size < 1 or embargo < 0:
        raise ValueError("sizes must be positive and embargo must be non-negative")

    ranges: list[tuple[slice, slice]] = []
    for test_start in range(train_size + embargo, length - test_size + 1, test_size):
        train_start = test_start - train_size - embargo
        train_end = test_start - embargo
        test_end = test_start + test_size
        if train_start < 0:
            continue
        ranges.append((slice(train_start, train_end), slice(test_start, test_end)))
    return ranges
