import pytest

from flakehound.flaky import (
    BROKEN,
    FLAKY,
    NEW,
    RECOVERED,
    STABLE,
    judge,
    quarantine_list,
    ranked,
    rerun_cost,
    wilson_interval,
)


def verdict_for(runs, key="mod::test_flip"):
    return next(v for v in judge(runs) if v.key == key)


def test_wilson_brackets_the_point_estimate():
    low, high = wilson_interval(3, 12)
    assert low < 0.25 < high
    assert 0.0 <= low and high <= 1.0


def test_wilson_of_no_failures_is_not_zero():
    """Five clean runs do not prove a test cannot fail."""
    low, high = wilson_interval(0, 5)
    assert low == pytest.approx(0.0)
    assert high > 0.4


def test_wilson_of_a_perfect_record():
    assert wilson_interval(5, 5)[0] > 0.5


def test_wilson_of_nothing():
    assert wilson_interval(0, 0) == (0.0, 1.0)


def test_alternating_test_is_flaky(alternating):
    verdict = verdict_for(alternating)
    assert verdict.status == FLAKY
    assert verdict.flips == 5
    assert verdict.failures == 3
    assert verdict.quarantine


def test_always_green_is_stable(alternating):
    verdict = verdict_for(alternating, "mod::test_green")
    assert verdict.status == STABLE
    assert verdict.flips == 0
    assert not verdict.quarantine


def test_a_test_that_broke_once_is_not_called_flaky(alternating):
    """One transition after a clean run of passes is a break, not a flake."""
    verdict = verdict_for(alternating, "mod::test_break")
    assert verdict.flips == 1
    assert verdict.status == NEW


def test_a_permanently_failing_test_is_broken():
    from tests.conftest import make_run

    runs = [make_run(f"run {i}", {"m::t": "fail"}) for i in range(5)]
    assert verdict_for(runs, "m::t").status == BROKEN


def test_a_fixed_test_is_recovered():
    from tests.conftest import make_run

    runs = [make_run(f"run {i}", {"m::t": "fail" if i < 3 else "pass"}) for i in range(6)]
    verdict = verdict_for(runs, "m::t")
    assert verdict.status == RECOVERED
    assert not verdict.quarantine


def test_two_failures_with_two_flips_is_flaky():
    from tests.conftest import make_run

    pattern = ["pass", "fail", "pass", "pass", "fail", "pass"]
    runs = [make_run(f"run {i}", {"m::t": outcome}) for i, outcome in enumerate(pattern)]
    assert verdict_for(runs, "m::t").status == FLAKY


def test_skips_are_not_evidence():
    from tests.conftest import make_run

    pattern = ["skip", "pass", "skip", "pass", "skip"]
    runs = [make_run(f"run {i}", {"m::t": outcome}) for i, outcome in enumerate(pattern)]
    verdict = verdict_for(runs, "m::t")
    assert verdict.informative == 2
    assert verdict.failures == 0
    assert verdict.status == STABLE


def test_a_flaky_test_with_two_runs_is_not_quarantined_yet():
    from tests.conftest import make_run

    runs = [make_run("a", {"m::t": "pass"}), make_run("b", {"m::t": "fail"}), make_run("c", {"m::t": "pass"})]
    verdict = verdict_for(runs, "m::t")
    assert verdict.status == FLAKY
    assert not verdict.quarantine


def test_flake_score_ranks_the_worst_first(alternating):
    score = {v.key: v.flake_score for v in ranked(judge(alternating))}
    assert score["mod::test_flip"] > score["mod::test_break"]
    assert score["mod::test_green"] == 0.0


def test_quarantine_list_contains_only_flaky_tests(alternating):
    keys = {v.key for v in quarantine_list(judge(alternating))}
    assert keys == {"mod::test_flip"}


def test_failure_rate_and_lower_bound_agree(alternating):
    verdict = verdict_for(alternating)
    assert verdict.failure_rate == pytest.approx(0.5)
    assert verdict.failure_lower_bound < verdict.failure_rate


def test_median_duration_is_taken_over_runs():
    from tests.conftest import make_run

    runs = [
        make_run("a", {"m::t": "pass"}, {"m::t": 0.01}),
        make_run("b", {"m::t": "pass"}, {"m::t": 0.03}),
        make_run("c", {"m::t": "pass"}, {"m::t": 0.09}),
    ]
    assert verdict_for(runs, "m::t").median_seconds == pytest.approx(0.03)


def test_rerun_cost_counts_flips_against_the_whole_suite(alternating):
    verdicts = judge(alternating)
    cost = rerun_cost(verdicts, runs_per_week=100)
    assert cost["flips_observed"] == 5.0
    assert cost["flips_per_run"] == pytest.approx(5 / 6)
    assert cost["wasted_minutes_per_week"] > 0


def test_rerun_cost_refuses_a_negative_week(alternating):
    with pytest.raises(ValueError):
        rerun_cost(judge(alternating), runs_per_week=-1)


def test_empty_history_judges_nothing():
    assert judge([]) == []
