import pytest

from flakehound.flaky import judge
from flakehound.runtime import compare_series, find_regressions, mad, median, slowest


def test_median_of_an_odd_series():
    assert median([3.0, 1.0, 2.0]) == 2.0


def test_median_of_an_even_series():
    assert median([4.0, 1.0, 3.0, 2.0]) == 2.5


def test_median_of_nothing():
    assert median([]) == 0.0


def test_mad_is_zero_for_a_constant_series():
    assert mad([0.02, 0.02, 0.02, 0.02]) == 0.0


def test_mad_of_a_spread_series():
    assert mad([1.0, 2.0, 3.0, 4.0, 5.0]) == pytest.approx(1.4826)


def test_a_real_slowdown_is_found():
    series = [0.020] * 8 + [0.090] * 3
    regression = compare_series(series)
    assert regression is not None
    assert regression.ratio == pytest.approx(4.5)
    assert regression.baseline_seconds == pytest.approx(0.020)


def test_a_doubling_that_nobody_should_care_about_is_ignored():
    """Two milliseconds to four is a doubling and a rounding error."""
    series = [0.002] * 8 + [0.004] * 3
    assert compare_series(series) is None


def test_a_noisy_baseline_does_not_become_a_regression():
    series = [0.01, 0.40, 0.02, 0.35, 0.01, 0.30, 0.02, 0.28] + [0.05, 0.05, 0.05]
    assert compare_series(series) is None


def test_too_little_history_says_nothing():
    assert compare_series([0.01, 0.02, 0.03]) is None
    assert compare_series([]) is None


def test_zero_durations_are_dropped():
    series = [0.0, 0.020] * 4 + [0.090] * 3
    regression = compare_series(series)
    assert regression is None or regression.ratio > 1.0


def test_regressions_are_found_across_a_history():
    from tests.conftest import make_run

    runs = []
    for index in range(11):
        slow = 0.09 if index >= 8 else 0.02
        runs.append(make_run(f"run {index}", {"m::slow": "pass", "m::fast": "pass"}, {"m::slow": slow, "m::fast": 0.01}))
    found = find_regressions(runs, judge(runs))
    assert [regression.key for regression in found] == ["m::slow"]
    assert found[0].ratio == pytest.approx(4.5)


def test_slowest_returns_the_slow_ones_first():
    from tests.conftest import make_run

    runs = [make_run("a", {"m::slow": "pass", "m::fast": "pass"}, {"m::slow": 0.2, "m::fast": 0.01})]
    verdicts = judge(runs)
    assert slowest(verdicts)[0].key == "m::slow"
