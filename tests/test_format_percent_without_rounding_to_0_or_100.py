import pytest

from flock.story import format_percent_without_rounding_to_0_or_100


@pytest.mark.parametrize('fraction, expected', [
    (0.976, '98%'),
    (0.874, '87%'),
    (0.5, '50%'),
    (0.9993, '99.9%'),
    (0.99996, '99.996%'),
    (0.0004, '0.04%'),
    (0, '0%'),
    (1, '100%'),
])
def test_a_fraction_shows_enough_decimals_not_to_read_as_all_or_nothing(fraction, expected):
    assert format_percent_without_rounding_to_0_or_100(fraction) == expected


def test_min_decimals_is_the_fewest_decimals_shown():
    assert format_percent_without_rounding_to_0_or_100(0.976, min_decimals=1) == '97.6%'
    assert format_percent_without_rounding_to_0_or_100(0.9993, min_decimals=2) == '99.93%'
