"""The demo suite. These tests are the subject, not the project.

They are deliberately unhealthy: one flips, one breaks halfway through the history,
one gets slower, one is skipped occasionally. The project's own tests are in
`tests/`, and they are all green - that distinction is the whole point of the tool.
"""

from __future__ import annotations

import os
import time

RUN = int(os.environ.get("FLAKE_RUN", "0"))


def test_login_round_trips():
    assert "user" in {"user": "id"}


def test_cart_total_is_the_sum_of_lines():
    assert sum([1200, 800, 400]) == 2400


def test_timezone_offset_is_applied():
    assert 9 * 60 == 540


def test_retry_budget_flips():
    """The flaky one: fails on every fourth run, for no reason in the code."""
    assert RUN % 4 != 2


def test_export_started_breaking_on_run_six():
    """Not flaky - broken. It passed five times and has failed ever since."""
    assert RUN < 6


def test_report_cache_got_slower_on_run_seven():
    """A regression, not a flake: twice the work on the same machine."""
    time.sleep(0.02 if RUN < 7 else 0.09)
    assert True


def test_optional_network_probe_is_skipped_some_runs():
    if RUN % 3 == 1:
        import pytest

        pytest.skip("no network in this runner")
    assert True
