"""Putting the judgement together, and writing it out in the forms a pipeline uses."""

from __future__ import annotations

import csv
import html
import json
from dataclasses import dataclass
from pathlib import Path

from . import runtime
from .flaky import Verdict, broken_list, judge, quarantine_list, ranked, rerun_cost
from .junit import Run, HistoryError, load_history


@dataclass(frozen=True)
class Analysis:
    runs: list[Run]
    verdicts: list[Verdict]
    regressions: list[runtime.Regression]
    quarantine: list[Verdict]
    broken: list[Verdict]
    cost: dict[str, float]

    @property
    def tests(self) -> int:
        return len(self.verdicts)

    @property
    def flaky(self) -> list[Verdict]:
        return [verdict for verdict in ranked(self.verdicts) if verdict.status == "flaky"]

    def as_dict(self) -> dict[str, object]:
        return {
            "runs": [run.as_dict() for run in self.runs],
            "tests": self.tests,
            "summary": {
                "stable": sum(1 for v in self.verdicts if v.status == "stable"),
                "flaky": len(self.flaky),
                "broken": len(self.broken),
                "newly_failing": sum(1 for v in self.verdicts if v.status == "newly failing"),
                "regressions": len(self.regressions),
                "quarantined": len(self.quarantine),
            },
            "cost": {key: round(value, 2) for key, value in self.cost.items()},
            "verdicts": [verdict.as_dict() for verdict in ranked(self.verdicts)],
            "regressions": [regression.as_dict() for regression in self.regressions],
        }


def analyse(directory: str | Path, runs_per_week: int = 200, recent_runs: int = 3) -> Analysis:
    runs = load_history(directory)
    if len(runs) < 2:
        raise HistoryError(f"{directory} has {len(runs)} run(s); flakiness needs at least two")
    verdicts = judge(runs)
    return Analysis(
        runs=runs,
        verdicts=verdicts,
        regressions=runtime.find_regressions(runs, verdicts, recent_runs=recent_runs),
        quarantine=quarantine_list(verdicts),
        broken=broken_list(verdicts),
        cost=rerun_cost(verdicts, runs_per_week=runs_per_week),
    )


def deselect_expression(key: str) -> str:
    """Turn `pkg.module::test_name` into the `--deselect` form pytest expects.

    pytest records a testcase's classname as the dotted module path, and appends the
    class name when there is one. There is no flag saying which, so the last segment
    is treated as a class when it starts with a capital - which is the naming
    convention every test runner in this ecosystem follows.
    """
    suite, _, name = key.partition("::")
    parts = suite.split(".")
    class_part = ""
    if parts and parts[-1][:1].isupper():
        class_part = parts[-1]
        parts = parts[:-1]
    path = "/".join(parts) + ".py"
    if class_part:
        return f"{path}::{class_part}::{name}"
    return f"{path}::{name}"


def render_markdown(analysis: Analysis) -> str:
    lines: list[str] = []
    lines.append("# Flakehound")
    lines.append("")
    lines.append(
        f"{len(analysis.runs)} runs, {analysis.tests} tests. "
        f"{len(analysis.flaky)} flaky, "
        f"{sum(1 for v in analysis.verdicts if v.status in {'broken', 'newly failing'})} failing, "
        f"{len(analysis.quarantine)} quarantined, {len(analysis.regressions)} slower than they were."
    )
    lines.append("")
    lines.append("| Run | Tests | Failures | Seconds |")
    lines.append("|---|---|---|---|")
    for run in analysis.runs:
        lines.append(f"| {run.label} | {len(run.cases)} | {run.failures} | {run.seconds:.2f} |")
    lines.append("")

    lines.append("## Flaky tests, in the order to fix them")
    lines.append("")
    if not analysis.flaky:
        lines.append("None: no test both passed and failed with more than one transition.")
    else:
        lines.append("| Test | Runs | Failures | Flips | Rate (95% lower bound) | Median | Score |")
        lines.append("|---|---|---|---|---|---|---|")
        for verdict in analysis.flaky:
            lines.append(
                f"| `{verdict.key}` | {verdict.informative} | {verdict.failures} | {verdict.flips} | "
                f"{verdict.failure_rate * 100:.0f}% ({verdict.failure_lower_bound * 100:.0f}%) | "
                f"{verdict.median_seconds * 1000:.0f} ms | {verdict.flake_score:.2f} |"
            )
        lines.append("")
        lines.append(
            "The score is the flip rate, weighted by how often the test fails and by how much "
            "history there is. A test that alternates every run scores highest because every run "
            "it touches is a run somebody has to interpret."
        )
    lines.append("")

    lines.append("## Failing now, and not flaky")
    lines.append("")
    failing = [verdict for verdict in analysis.verdicts if verdict.status in {"broken", "newly failing"}]
    if not failing:
        lines.append("None: every test that failed also passed at some point, which is flakiness rather than breakage.")
    else:
        for verdict in sorted(failing, key=lambda item: item.key):
            if verdict.status == "broken":
                lines.append(f"- `{verdict.key}` - **broken**: failed all {verdict.informative} runs it took part in.")
            else:
                lines.append(
                    f"- `{verdict.key}` - **failing since run {verdict.first_failure_run}** "
                    f"({verdict.failures} of {verdict.informative} runs). One transition, so this is a break, "
                    f"not a flake: quarantine it and you lose the signal you built it for."
                )
            if verdict.message:
                lines.append(f"  - last message: {verdict.message}")
    lines.append("")

    lines.append("## Slower than it used to be")
    lines.append("")
    if not analysis.regressions:
        lines.append(
            "No test moved by more than the threshold. A change needs a ratio of at least 1.5, "
            "an absolute move of at least 50 ms, and three robust standard deviations."
        )
    else:
        lines.append("| Test | Was | Now | Ratio | Robust z |")
        lines.append("|---|---|---|---|---|")
        for regression in analysis.regressions:
            lines.append(
                f"| `{regression.key}` | {regression.baseline_seconds * 1000:.0f} ms | "
                f"{regression.recent_seconds * 1000:.0f} ms | {regression.ratio:.2f}x | {regression.z_score:.1f} |"
            )
    lines.append("")

    lines.append("## What the lying costs")
    lines.append("")
    lines.append(
        f"{analysis.cost['flips_observed']:.0f} transitions were observed across the history, "
        f"{analysis.cost['flips_per_run']:.2f} per run. The suite takes "
        f"{analysis.cost['suite_seconds']:.1f} s of test time, so at 200 runs a week the "
        f"re-runs cost about {analysis.cost['wasted_minutes_per_week']:.1f} runner-minutes a week."
    )
    lines.append("")
    lines.append("Assumption: a flip costs one re-run of the whole suite. That is how pipelines "
                 "behave - the gate re-runs everything, not the one test.")
    lines.append("")

    if analysis.quarantine:
        lines.append("## Quarantine")
        lines.append("")
        lines.append("Take these out of the gate, keep running them, and fix them in the order listed.")
        lines.append("")
        lines.append("```")
        for verdict in analysis.quarantine:
            lines.append(f"--deselect {deselect_expression(verdict.key)}")
        lines.append("```")
        lines.append("")
    return "\n".join(lines)


def render_html(analysis: Analysis) -> str:
    rows = []
    for verdict in ranked(analysis.verdicts):
        colour = {
            "stable": "#0f766e",
            "flaky": "#b45309",
            "broken": "#9f1239",
            "newly failing": "#b45309",
            "recovered": "#0f766e",
        }.get(verdict.status, "#6b6257")
        rows.append(
            "<tr>"
            f"<td><code>{html.escape(verdict.key)}</code></td>"
            f"<td style='color:{colour};font-weight:600'>{html.escape(verdict.status)}</td>"
            f"<td class='num'>{verdict.informative}</td>"
            f"<td class='num'>{verdict.failures}</td>"
            f"<td class='num'>{verdict.flips}</td>"
            f"<td class='num'>{verdict.failure_rate * 100:.0f}%</td>"
            f"<td class='num'>{verdict.median_seconds * 1000:.0f} ms</td>"
            f"<td>{'yes' if verdict.quarantine else ''}</td>"
            "</tr>"
        )
    regression_rows = "".join(
        f"<tr><td><code>{html.escape(r.key)}</code></td><td class='num'>{r.baseline_seconds * 1000:.0f} ms</td>"
        f"<td class='num'>{r.recent_seconds * 1000:.0f} ms</td><td class='num'>{r.ratio:.2f}x</td></tr>"
        for r in analysis.regressions
    ) or "<tr><td colspan='4'>none</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Flakehound</title>
<style>
 body{{margin:0;background:#f6f4ef;color:#141a21;font:15px/1.55 -apple-system,"Segoe UI",system-ui,sans-serif}}
 .wrap{{max-width:1000px;margin:0 auto;padding:32px 22px 70px}}
 h1{{font-size:28px;margin:0 0 4px}} p.lede{{color:#6b6257;margin:0 0 20px}}
 table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #ddd6c9;border-radius:8px;overflow:hidden}}
 th,td{{text-align:left;padding:7px 10px;border-bottom:1px solid #eee7da;font-size:14px}}
 th{{background:#efe9dc;font-size:11.5px;text-transform:uppercase;letter-spacing:0.05em;color:#6b6257}}
 td.num{{text-align:right;font-variant-numeric:tabular-nums}}
 h2{{font-size:15px;text-transform:uppercase;letter-spacing:0.07em;color:#6b6257;margin:28px 0 8px}}
 code{{font-size:12.5px;background:#efe9dc;padding:1px 5px;border-radius:4px}}
</style></head><body><div class="wrap">
<h1>Flakehound</h1>
<p class="lede">{len(analysis.runs)} runs · {analysis.tests} tests · {len(analysis.flaky)} flaky ·
{len(analysis.broken)} broken · {len(analysis.quarantine)} quarantined ·
{len(analysis.regressions)} slower · about {analysis.cost['wasted_minutes_per_week']:.1f} runner-minutes a week
spent re-running tests that were lying</p>
<h2>Every test</h2>
<table><tr><th>Test</th><th>Status</th><th class="num">Runs</th><th class="num">Fails</th>
<th class="num">Flips</th><th class="num">Rate</th><th class="num">Median</th><th>Quarantine</th></tr>
{''.join(rows)}
</table>
<h2>Slower than it used to be</h2>
<table><tr><th>Test</th><th class="num">Was</th><th class="num">Now</th><th class="num">Ratio</th></tr>
{regression_rows}
</table>
</div></body></html>"""


def write_outputs(analysis: Analysis, out: str | Path) -> list[Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    markdown = out / "report.md"
    markdown.write_text(render_markdown(analysis) + "\n", encoding="utf-8")
    written.append(markdown)

    page = out / "report.html"
    page.write_text(render_html(analysis), encoding="utf-8")
    written.append(page)

    payload = out / "analysis.json"
    payload.write_text(json.dumps(analysis.as_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(payload)

    csv_path = out / "tests.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["test", "status", "runs", "failures", "flips", "failure_rate", "failure_lower_bound", "median_seconds", "quarantine"]
        )
        for verdict in ranked(analysis.verdicts):
            writer.writerow(
                [
                    verdict.key,
                    verdict.status,
                    verdict.informative,
                    verdict.failures,
                    verdict.flips,
                    round(verdict.failure_rate, 4),
                    round(verdict.failure_lower_bound, 4),
                    round(verdict.median_seconds, 4),
                    "yes" if verdict.quarantine else "",
                ]
            )
    written.append(csv_path)

    quarantine = out / "quarantine.txt"
    lines = [deselect_expression(verdict.key) for verdict in analysis.quarantine]
    quarantine.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    written.append(quarantine)
    return written
