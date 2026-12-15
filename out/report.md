# Flakehound

12 runs, 7 tests. 1 flaky, 1 failing, 1 quarantined, 1 slower than they were.

| Run | Tests | Failures | Seconds |
|---|---|---|---|
| run 001 | 7 | 0 | 0.02 |
| run 002 | 7 | 1 | 0.02 |
| run 003 | 7 | 0 | 0.02 |
| run 004 | 7 | 0 | 0.02 |
| run 005 | 7 | 0 | 0.02 |
| run 006 | 7 | 2 | 0.02 |
| run 007 | 7 | 1 | 0.09 |
| run 008 | 7 | 1 | 0.09 |
| run 009 | 7 | 1 | 0.09 |
| run 010 | 7 | 2 | 0.09 |
| run 011 | 7 | 1 | 0.09 |
| run 012 | 7 | 1 | 0.09 |

## Flaky tests, in the order to fix them

| Test | Runs | Failures | Flips | Rate (95% lower bound) | Median | Score |
|---|---|---|---|---|---|---|
| `demo.test_sample_suite::test_retry_budget_flips` | 12 | 3 | 6 | 25% (9%) | 0 ms | 0.32 |

The score is the flip rate, weighted by how often the test fails and by how much history there is. A test that alternates every run scores highest because every run it touches is a run somebody has to interpret.

## Failing now, and not flaky

- `demo.test_sample_suite::test_export_started_breaking_on_run_six` - **failing since run 6** (7 of 12 runs). One transition, so this is a break, not a flake: quarantine it and you lose the signal you built it for.
  - last message: assert 12 < 6

## Slower than it used to be

| Test | Was | Now | Ratio | Robust z |
|---|---|---|---|---|
| `demo.test_sample_suite::test_report_cache_got_slower_on_run_seven` | 20 ms | 90 ms | 4.50x | 35.0 |

## What the lying costs

6 transitions were observed across the history, 0.50 per run. The suite takes 0.1 s of test time, so at 200 runs a week the re-runs cost about 0.1 runner-minutes a week.

Assumption: a flip costs one re-run of the whole suite. That is how pipelines behave - the gate re-runs everything, not the one test.

## Quarantine

Take these out of the gate, keep running them, and fix them in the order listed.

```
--deselect demo/test_sample_suite.py::test_retry_budget_flips
```

