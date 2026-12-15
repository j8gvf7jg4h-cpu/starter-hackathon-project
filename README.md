# Flakehound

**Find the tests that lie, and the ones that got slower.**

**305 CodeFest Edition December 2026 · Session B (virtual) · solo entry · Park Hae Yong**

A pipeline has no memory. Every run reports its own durations and its own failures,
and then throws them away — so the two questions a team asks most often have no
answer in the tooling: *which of these failures is real*, and *was this always this
slow?*

Flakehound reads the JUnit XML that every runner already writes, keeps the history
that nobody keeps, and answers both:

- **Which tests lie.** A test that alternates is not a test; it is a coin the team
  keeps flipping and pays for in re-runs. The measure is the *transition* count, not
  the failure rate — a test that failed four times and has passed ever since and a
  test that alternates have the same failure rate and nothing else in common.
- **Which tests got slow.** Median of the last three runs against the median of the
  ones before, with a MAD-based spread so one noisy afternoon does not become a
  regression, and an absolute floor so a 2 ms test that doubled does not either.

## Run it

```bash
python -m pip install -r requirements.txt     # pytest and nothing else
python -m flakehound.cli analyse --runs data/ci_runs --out out
```

No account, no key, no network. Python 3.12, standard library only.

```
12 runs · 7 tests · 1 flaky · 0 broken · 1 newly failing · 1 quarantined · 1 slower
  failing     demo.test_sample_suite::test_export_started_breaking_on_run_six  since run 6 (7/12)
  quarantine  demo.test_sample_suite::test_retry_budget_flips  (3/12 failed, 6 flips)
  slower      demo.test_sample_suite::test_report_cache_got_slower_on_run_seven  20 → 90 ms (4.50x)
  cost        0.1 runner-minutes a week at 200 runs
```

It writes five things:

| File | What it is for |
|---|---|
| `out/report.md` | the whole judgement, in the order to act on it |
| `out/report.html` | the same table for a wall or a pull request |
| `out/analysis.json` | the numbers, for a dashboard or a bot |
| `out/tests.csv` | the rows, for a spreadsheet |
| `out/quarantine.txt` | `--deselect` lines, ready to paste into CI |

Other entry points:

```bash
python -m flakehound.cli check --runs data/ci_runs      # one line, for a cron job
python -m flakehound.cli collect --out data/ci_runs --runs 12
python -m pytest -q                                     # 58 tests
```

## What the shipped history shows

`data/ci_runs/` is twelve real runs of `demo/`, produced by running pytest twelve
times and keeping each JUnit file. The demo suite is deliberately unhealthy, and
each pathology is one line of code that reads like the real thing:

| Test | What it does | What Flakehound says |
|---|---|---|
| `test_retry_budget_flips` | fails on every fourth run | **flaky**, 3/12 failed, 6 transitions, quarantined |
| `test_export_started_breaking_on_run_six` | passes five times, fails forever after | **failing since run 6** — one transition, so it is a break, not a flake |
| `test_report_cache_got_slower_on_run_seven` | twice the work from run 7 | **4.50× slower**, 20 → 90 ms, robust z 35 |
| `test_optional_network_probe_is_skipped_some_runs` | skipped on some runs | stable — a skip is not evidence, and is dropped from the sequence |
| three more | ordinary green tests | stable |

The distinction in rows one and two is the product. A tool that ranked by failure
rate would put the broken test at the top and tell you to quarantine it — which is
exactly the wrong advice: the test that has been failing since run 6 is the one
carrying a real message.

## How it decides

**Flakiness is transitions, not failures.** Each test's history is reduced to a
sequence of pass/fail outcomes, skips dropped. The flip count is the number of
times the sequence changes. Then:

| Transitions | Failures | Verdict |
|---|---|---|
| 0 | 0 | stable |
| 0 | all | broken |
| ≥ 2 | some but not all | **flaky** |
| 1, ending in failure | some | newly failing — a break, not a flake |
| 1, ending in pass | some | recovered |

**Confidence comes from a Wilson interval.** Five runs with one failure has a
failure rate of 20% and a 95% lower bound of about 1%: the point estimate is not a
statement, and the report prints the bound next to it so nobody quotes the wrong
number in a retro.

**The ranking score** is the flip rate, weighted by how often the test fails and by
how much history exists. A test that alternates every run scores highest, because
every run it touches is a run somebody has to interpret.

**Quarantine** needs four observations and two transitions. Below that, the honest
answer is "we do not know yet", and the tool says nothing rather than moving a test
out of the gate on the strength of two runs.

**Runtime regressions** need all three of: a ratio of at least 1.5, an absolute move
of at least 50 ms, and three robust standard deviations against the baseline's MAD.
The absolute floor exists because timing noise is proportional to nothing — every CI
machine measures a 2 ms test badly, and a test that went 2 ms → 4 ms has doubled and
does not matter.

**The cost** is stated with its assumption: a flip costs one re-run of the *whole*
suite, because that is what a gate does — it re-runs everything, not the one test.

## Where it fits in a pipeline

```yaml
- name: test
  run: pytest -q --junitxml=artifacts/run_${{ github.run_number }}.xml
- uses: actions/upload-artifact@v4
  with: {name: junit, path: artifacts/}
```

Collect the files, keep the last N, then:

```bash
python -m flakehound.cli analyse --runs artifacts --out out --per-week 400
```

`quarantine.txt` goes into the next gate as `--deselect` lines; `analysis.json` is
the thing a bot comments on a pull request with.

## Files

```
flakehound/junit.py    JUnit XML: both roots, outcomes, messages, durations
flakehound/flaky.py    the sequence logic, Wilson bounds, ranking, rerun cost
flakehound/runtime.py  median/MAD, the three-condition regression test
flakehound/report.py   markdown, HTML, JSON, CSV and the deselect list
flakehound/collect.py  regenerates the demo history by running the demo suite
flakehound/cli.py      analyse / check / collect
demo/                  the deliberately unhealthy suite the history is made from
data/ci_runs/          twelve real runs, as pytest wrote them
tests/                 58 tests for the tool itself
out/                   the generated report, HTML, JSON, CSV, quarantine list
```

## Installing into the starter repository

The event requires development inside a fork of
`HACKUNIVERSITYWORLDWIDE/starter-hackathon-project`. Everything here is written to
live at the repository root with no build step: copy `flakehound/`, `demo/`, `tests/`,
`data/`, `requirements.txt` and `pytest.ini` into the fork, replace the template
`README.md` with this one, and put `SUBMISSION.md` in `devpost/`, `DEMO_SCRIPT.md` in
`demo-video/` and `PRESENTATION.md` in `presentation/`. `FORK_SETUP.md` has the exact
list and the commands.

## Tests

58 tests, and the ones that matter check behaviour rather than plumbing:

- a skip is asserted not to count as evidence, so a test that is skipped half the
  time cannot be called flaky on three data points;
- a test that broke once is asserted to be classified as *newly failing*, not as
  flaky — the distinction the tool exists for;
- a 2 ms → 4 ms doubling is asserted not to be a regression, and a 4.5× move is;
- the deselect conversion is tested for both a module-level test and a class-based
  one, because `--deselect` needs `path.py::Class::test` and the JUnit file does not
  say which is which;
- and the demo history is regenerated by actually running pytest, so the analysis in
  the README is an analysis of real runs, not of XML somebody typed.
