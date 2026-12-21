import pytest
from src.bounds import clamp


def test_clamp_within_bounds():
    assert clamp(5, 0, 10) == 5


def test_clamp_low_and_high_bounds():
    assert clamp(-3, 0, 10) == 0
    assert clamp(15, 0, 10) == 10


def test_equal_bounds_are_valid():
    assert clamp(5, 5, 5) == 5


def test_clamp_inverted_bounds_raises():
    with pytest.raises(ValueError, match="low must not exceed high"):
        clamp(5, 10, 0)
