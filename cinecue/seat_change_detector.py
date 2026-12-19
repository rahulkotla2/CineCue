from __future__ import annotations


def seat_availability_key(*, area_code: str, row: str, seat: str) -> str:
    return f"{area_code}:{row}:{seat}"


def diff_new_available_seats(
    current_keys: set[str],
    previous_keys: set[str] | None,
) -> tuple[set[str], bool]:
    """
    Return (newly_available_keys, baseline_established).
    First successful snapshot establishes baseline with no additions.
    """
    if previous_keys is None:
        if not current_keys:
            return set(), False
        return set(), True
    return current_keys - previous_keys, False
