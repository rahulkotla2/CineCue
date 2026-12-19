from cinecue.seat_change_detector import diff_new_available_seats


def test_first_run_empty_no_baseline():
    added, baseline = diff_new_available_seats(set(), None)
    assert added == set()
    assert baseline is False


def test_first_run_with_seats_baselines_silently():
    current = {"a:A:1", "a:A:2"}
    added, baseline = diff_new_available_seats(current, None)
    assert added == set()
    assert baseline is True


def test_subsequent_run_reports_new_keys_only():
    previous = {"a:A:1"}
    current = {"a:A:1", "a:B:3"}
    added, baseline = diff_new_available_seats(current, previous)
    assert added == {"a:B:3"}
    assert baseline is False
