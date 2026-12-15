"""Which tests lie, and how sure we are that they lie.

A test that fails every time is broken and everybody knows it. A test that fails one
run in five is worse: it trains the team to re-run the pipeline, it hides the real
failure that eventually arrives behind it, and it never appears in any report
because each individual run looks fine.

The measure here is the *transition* count, not the failure rate. A test that failed
the first four runs and has passed since, and a test that alternates, have the same
failure rate and nothing else in common: the first one was fixed, the second one is
flaky. Only the transitions tell them apart.

Confidence comes from a Wilson lower bound on the failure rate, because five runs
with one failure is not a five-run statement about anything.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .junit import FAILED, PASSED, Run

STABLE = "stable"
FLAKY = "flaky"
BROKEN = "broken"
NEW = "newly failing"
RECOVERED = "recovered"

POOR_MAN = "poor man's"


def wilson_interval(failures: int, trials: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion. Better than normal at small n."""
    if trials <= 0:
        return (0.0, 1.0)
    p = failures / trials
    denominator = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denominator
    margin = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


@dataclass(frozen=True)
class Verdict:
    """One test's history, judged."""

    key: str
    outcomes: tuple[str, ...]
    failures: int
    passes: int
    flips: int
    median_seconds: float
    last_outcome: str
    message: str = ""
    first_failure_run: int | None = None

    @property
    def informative(self) -> int:
        return self.failures + self.passes

    @property
    def flip_rate(self) -> float:
        return self.flips / (self.informative - 1) if self.informative > 1 else 0.0

    @property
    def failure_rate(self) -> float:
        return self.failures / self.informative if self.informative else 0.0

    @property
    def failure_lower_bound(self) -> float:
        return wilson_interval(self.failures, self.informative)[0]

    @property
    def status(self) -> str:
        if self.informative == 0:
            return STABLE
        if self.failures == 0:
            return STABLE
        if self.failures == self.informative:
            return BROKEN
        if self.flips >= 2:
            return FLAKY
        if self.last_outcome != FAILED and self.outcomes[-1] != FAILED:
            return RECOVERED
        return NEW

    @property
    def flake_score(self) -> float:
        """Flips first, then how often it fails, then how sure we are of the rate."""
        if self.status != FLAKY:
            return 0.0
        return self.flip_rate * (0.5 + self.failure_rate) * math.sqrt(min(self.informative, 20) / 20)

    @property
    def quarantine(self) -> bool:
        """Flaky enough to be worth taking out of the gate - and observed enough to know."""
        return self.status == FLAKY and self.informative >= 4 and self.flips >= 2

    def as_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "status": self.status,
            "runs": self.informative,
            "failures": self.failures,
            "flips": self.flips,
            "failure_rate": round(self.failure_rate, 3),
            "failure_lower_bound": round(self.failure_lower_bound, 3),
            "median_seconds": round(self.median_seconds, 3),
            "flake_score": round(self.flake_score, 3),
            "quarantine": self.quarantine,
            "last": self.last_outcome,
            "message": self.message,
            "first_failure_run": self.first_failure_run,
        }


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return 0.5 * (ordered[middle - 1] + ordered[middle])


def judge(runs: list[Run]) -> list[Verdict]:
    """Judge every test that appears in the history."""
    if not runs:
        return []
    keys: list[str] = []
    seen: set[str] = set()
    for run in runs:
        for case in run.cases:
            if case.key not in seen:
                seen.add(case.key)
                keys.append(case.key)

    verdicts: list[Verdict] = []
    for key in keys:
        outcomes: list[str] = []
        durations: list[float] = []
        message = ""
        for run in runs:
            case = run.by_key().get(key)
            if case is None:
                continue
            durations.append(case.seconds)
            if case.informative:
                outcomes.append(case.outcome)
                if case.failed and case.message:
                    message = case.message
        flips = sum(1 for left, right in zip(outcomes, outcomes[1:]) if left != right)
        first_failure = next((index for index, outcome in enumerate(outcomes, start=1) if outcome == FAILED), None)
        verdicts.append(
            Verdict(
                key=key,
                outcomes=tuple(outcomes),
                failures=sum(1 for outcome in outcomes if outcome == FAILED),
                passes=sum(1 for outcome in outcomes if outcome == PASSED),
                flips=flips,
                median_seconds=_median(durations),
                last_outcome=outcomes[-1] if outcomes else "",
                message=message,
                first_failure_run=first_failure,
            )
        )
    return verdicts


def ranked(verdicts: list[Verdict]) -> list[Verdict]:
    return sorted(verdicts, key=lambda verdict: (-verdict.flake_score, verdict.key))


def quarantine_list(verdicts: list[Verdict]) -> list[Verdict]:
    return [verdict for verdict in ranked(verdicts) if verdict.quarantine]


def broken_list(verdicts: list[Verdict]) -> list[Verdict]:
    return sorted((verdict for verdict in verdicts if verdict.status == BROKEN), key=lambda verdict: verdict.key)


def rerun_cost(verdicts: list[Verdict], runs_per_week: int = 200) -> dict[str, float]:
    """What the flaky tests cost the pipeline, in runner minutes per week.

    Every flip is a run that had to be re-run because of a test that was not telling
    the truth, and a re-run costs the whole suite, not the one test - so the number is
    the suite duration multiplied by the flips, scaled to the pipeline's real volume.
    """
    if runs_per_week < 0:
        raise ValueError("runs_per_week cannot be negative")
    flips = sum(verdict.flips for verdict in verdicts if verdict.status == FLAKY)
    suite_seconds = sum(verdict.median_seconds for verdict in verdicts)
    observed_runs = max((verdict.informative for verdict in verdicts), default=1) or 1
    flips_per_run = flips / observed_runs
    wasted_minutes = flips_per_run * runs_per_week * suite_seconds / 60.0
    return {
        "flips_observed": float(flips),
        "suite_seconds": suite_seconds,
        "flips_per_run": flips_per_run,
        "wasted_minutes_per_week": wasted_minutes,
    }
