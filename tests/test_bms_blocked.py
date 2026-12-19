from __future__ import annotations

from cinecue.bms_page import is_bookmyshow_blocked
from cinecue.change_detector import diff_new_shows


def test_is_bookmyshow_blocked_cloudflare_title():
    assert is_bookmyshow_blocked(
        title="Attention Required! | Cloudflare",
        html="<html></html>",
    )


def test_is_bookmyshow_blocked_cf_verification():
    assert is_bookmyshow_blocked(
        title="BookMyShow",
        html='<html><body>cf-browser-verification</body></html>',
    )


def test_is_bookmyshow_blocked_normal_page():
    assert not is_bookmyshow_blocked(
        title="Allu Cinemas Kokapet - BookMyShow",
        html='<html><script>window.__INITIAL_STATE__={}</script></html>',
    )


def test_baseline_not_established_when_empty():
    added, baseline = diff_new_shows([], previous_keys=None)
    assert added == []
    assert baseline is False
