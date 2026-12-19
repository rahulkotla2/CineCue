from __future__ import annotations

from cinecue.models import ShowRecord


def diff_new_shows(
    current: list[ShowRecord],
    previous_keys: set[str] | None,
) -> tuple[list[ShowRecord], bool]:
    """
    Compare current showtimes to previous keys.

    Returns (added_shows, baseline_established).
    If previous_keys is None, establish baseline silently (no additions reported).
    """
    current_keys = {s.show_key for s in current}
    if previous_keys is None:
        if not current_keys:
            return [], False
        return [], True

    added_keys = current_keys - previous_keys
    added = [s for s in current if s.show_key in added_keys]
    return added, False
