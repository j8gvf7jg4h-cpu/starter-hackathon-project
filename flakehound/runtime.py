"""Which tests got slower, without a baseline to compare against.

A pipeline has no memory: each run reports its own durations and throws them away.
Given a history, the question "is this slower than it used to be?" has a real answer,
and the honest way to get it is a robust comparison - median of the last few runs
against the median of the earlier ones, with a MAD-based spread so that one noisy
afternoon does not become a regression.

A ratio alone is not enough. Every CI machine measures a 2 ms test badly; a test that
went from 2 ms to 4 ms has doubled and does not matter. So a regression needs both a
ratio and a floor in absolute time.
"""

from __future__ import annotations

from dataclasses import dataclass

from .flaky import Verdict

MIN_RATIO = 1.5
MIN_DELTA_SECONDS = 0.05
MIN_BASELINE_RUNS = 3


@dataclass(frozen=True)
class Regression:
    key: str
    baseline_seconds: float
    recent_seconds: float
    ratio: float
    z_score: float

    @property
    def delta_seconds(self) -> float:
        return self.recent_seconds - self.baseline_seconds

    def as_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "baseline_seconds": round(self.baseline_seconds, 3),
            "recent_seconds": round(self.recent_seconds, 3),
            "ratio": round(self.ratio, 2),
            "delta_seconds": round(self.delta_seconds, 3),
            "z_score": round(self.z_score, 2),
        }


def median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else 0.5 * (ordered[middle - 1] + ordered[middle])


def mad(values: list[float]) -> float:
    """Median absolute deviation, scaled to compare with a standard deviation."""
    if not values:
        return 0.0
    centre = median(values)
    return 1.4826 * median([abs(value - centre) for value in values])


def compare_series(series: list[float], recent_runs: int = 3) -> Regression | None:
    """Compare the last few durations against the rest, or say nothing.

    Returns None when there is not enough history, when the ratio is small, or when
    the absolute move is too small to care about.
    """
    usable = [value for value in series if value > 0]
    if len(usable) < MIN_BASELINE_RUNS + recent_runs:
        return None
    baseline = usable[:-recent_runs]
    recent = usable[-recent_runs:]
    baseline_median = median(baseline)
    recent_median = median(recent)
    if baseline_median <= 0:
        return None
    ratio = recent_median / baseline_median
    spread = mad(baseline) or (baseline_median * 0.10)
    z = (recent_median - baseline_median) / spread if spread else 0.0
    if ratio < MIN_RATIO or (recent_median - baseline_median) < MIN_DELTA_SECONDS:
        return None
    if z < 3.0:
        return None
    return Regression(
        key="",
        baseline_seconds=baseline_median,
        recent_seconds=recent_median,
        ratio=ratio,
        z_score=z,
    )


def find_regressions(runs, verdicts: list[Verdict], recent_runs: int = 3) -> list[Regression]:
    """Every test whose recent runs are slower, worst ratio first."""
    series_by_key: dict[str, list[float]] = {}
    for run in runs:
        for case in run.cases:
            series_by_key.setdefault(case.key, []).append(case.seconds)
    found: list[Regression] = []
    for verdict in verdicts:
        series = series_by_key.get(verdict.key, [])
        regression = compare_series(series, recent_runs=recent_runs)
        if regression is not None:
            found.append(
                Regression(
                    key=verdict.key,
                    baseline_seconds=regression.baseline_seconds,
                    recent_seconds=regression.recent_seconds,
                    ratio=regression.ratio,
                    z_score=regression.z_score,
                )
            )
    return sorted(found, key=lambda regression: (-regression.ratio, regression.key))


def slowest(verdicts: list[Verdict], limit: int = 5) -> list[Verdict]:
    return sorted(verdicts, key=lambda verdict: -verdict.median_seconds)[:limit]
