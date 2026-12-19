import pytest

from cinecue.scheduler import (
    DEFAULT_INTERVAL_SECONDS,
    MIN_INTERVAL_SECONDS,
    interval_seconds_from_config,
)


def test_interval_default():
    assert interval_seconds_from_config({}) == DEFAULT_INTERVAL_SECONDS


def test_interval_from_config():
    assert interval_seconds_from_config({"schedule": {"interval_seconds": 120}}) == 120


def test_interval_minimum():
    with pytest.raises(ValueError, match=str(MIN_INTERVAL_SECONDS)):
        interval_seconds_from_config({"schedule": {"interval_seconds": 30}})
