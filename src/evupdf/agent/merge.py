"""Merge structured values from several document chunks."""

from __future__ import annotations

from typing import Any


def merge_values(values: list[Any]) -> tuple[Any, list[dict[str, Any]]]:
    """Merge chunk results.

    A missing or null value does not replace a present value. Two different
    present values are recorded and the first one is kept only so the caller
    can still see a candidate. Callers must reject the result when the
    conflict list is not empty.
    """

    if not values:
        return None, []
    merged = values[0]
    conflicts: list[dict[str, Any]] = []
    for item in values[1:]:
        merged = _merge(merged, item, [], conflicts)
    return merged, conflicts


def _merge(
    left: Any,
    right: Any,
    path: list[str],
    conflicts: list[dict[str, Any]],
) -> Any:
    if left is None:
        return right
    if right is None:
        return left
    if isinstance(left, dict) and isinstance(right, dict):
        combined: dict[str, Any] = dict(left)
        for key, value in right.items():
            if key not in combined:
                combined[key] = value
                continue
            combined[key] = _merge(combined[key], value, [*path, key], conflicts)
        return combined
    if left == right:
        return left
    conflicts.append(
        {
            "path": ".".join(path) or "<root>",
            "values": [left, right],
        }
    )
    return left
