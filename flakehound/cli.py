"""Command line entry point: `python -m flakehound.cli ...`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .collect import collect
from .junit import HistoryError
from .report import analyse, write_outputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flakehound",
        description="Find the tests that lie, and the ones that got slower.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("analyse", help="read a directory of JUnit runs and write the report")
    run.add_argument("--runs", default="data/ci_runs", help="directory of JUnit XML files (default: data/ci_runs)")
    run.add_argument("--out", default="out", help="output directory (default: out)")
    run.add_argument("--per-week", type=int, default=200, help="pipeline runs per week, for the cost (default: 200)")
    run.add_argument("--recent", type=int, default=3, help="runs in the recent window (default: 3)")

    demo = sub.add_parser("collect", help="regenerate the demo history by running the demo suite")
    demo.add_argument("--out", default="data/ci_runs")
    demo.add_argument("--runs", type=int, default=12)

    check = sub.add_parser("check", help="read the history and print one line")
    check.add_argument("--runs", default="data/ci_runs")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "collect":
        written = collect(args.out, runs=args.runs)
        print(f"wrote {len(written)} runs to {args.out}")
        return 0

    try:
        analysis = analyse(
            args.runs,
            runs_per_week=getattr(args, "per_week", 200),
            recent_runs=getattr(args, "recent", 3),
        )
    except HistoryError as error:
        print(f"cannot read the history: {error}", file=sys.stderr)
        return 2

    if args.command == "check":
        newly_failing = sum(1 for verdict in analysis.verdicts if verdict.status == "newly failing")
        print(
            f"{args.runs}: {len(analysis.runs)} runs, {analysis.tests} tests, "
            f"{len(analysis.flaky)} flaky, {len(analysis.broken)} broken, {newly_failing} newly failing, "
            f"{len(analysis.quarantine)} quarantined, {len(analysis.regressions)} slower"
        )
        return 0

    written = write_outputs(analysis, args.out)
    print(
        f"{len(analysis.runs)} runs · {analysis.tests} tests · {len(analysis.flaky)} flaky · "
        f"{len(analysis.broken)} broken · "
        f"{sum(1 for v in analysis.verdicts if v.status == 'newly failing')} newly failing · "
        f"{len(analysis.quarantine)} quarantined · {len(analysis.regressions)} slower"
    )
    for verdict in analysis.verdicts:
        if verdict.status in {"broken", "newly failing"}:
            print(f"  failing     {verdict.key}  since run {verdict.first_failure_run} "
                  f"({verdict.failures}/{verdict.informative})")
    for verdict in analysis.quarantine:
        print(f"  quarantine  {verdict.key}  ({verdict.failures}/{verdict.informative} failed, {verdict.flips} flips)")
    for regression in analysis.regressions:
        print(f"  slower      {regression.key}  {regression.baseline_seconds * 1000:.0f} → "
              f"{regression.recent_seconds * 1000:.0f} ms ({regression.ratio:.2f}x)")
    print(f"  cost        {analysis.cost['wasted_minutes_per_week']:.1f} runner-minutes a week at "
          f"{getattr(args, 'per_week', 200)} runs")
    print(f"wrote {', '.join(str(path) for path in written)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
