# Flakehound — two-and-a-half minute demo

The starter guide asks for a 2–3 minute video with a timestamped script. Record at
1600×1000, terminal at 18 pt. Total 2:26.

Every number on screen is produced by the command shown. Nothing is a mock.

| Time | Screen | What to say |
|---|---|---|
| 0:00–0:14 | Terminal, `data/ci_runs/` listed — twelve XML files | "Twelve runs of the same test suite. Every CI pipeline writes these files, and every CI pipeline then deletes them. Which means every team argues about the same two questions with no evidence at all." |
| 0:14–0:32 | Run `python -m flakehound.cli analyse --runs data/ci_runs --out out`; four verdicts print | "Which failures are real, and was this always this slow. Twelve runs, seven tests, four things to say about them." |
| 0:32–0:56 | `out/report.md`, the flaky table | "One test is flaky: it fails every fourth run, three of twelve, six transitions, and a ninety-five percent lower bound on its failure rate of nine percent. That bound is why the report does not say 'twenty-five percent' — five runs with one failure is not a statement about anything." |
| 0:56–1:20 | The "Failing now, and not flaky" section | "And here is the important row. This test passed five times and has failed every run since the sixth. One transition, so it is a break, not a flake. A tool that ranked by failure rate would have told you to quarantine it — which throws away the only real message in the history." |
| 1:20–1:40 | The regression table | "This one got four and a half times slower on run seven: twenty milliseconds to ninety, against a robust z of thirty-five. And the test that doubled from two milliseconds to four is not in this table, because it does not matter." |
| 1:40–1:56 | The cost paragraph, then `out/quarantine.txt` | "What the lying costs: half a transition per run, times the suite, times two hundred runs a week. And here is the quarantine as the pipeline wants it — deselect lines, in pytest's own syntax." |
| 1:56–2:12 | `flakehound/flaky.py`, the status table in the README | "The whole method is four lines: transitions, not failure rate. No transitions and no failures is stable; no transitions and all failures is broken; two or more transitions is flaky; exactly one, ending in failure, is a break." |
| 2:12–2:26 | `python -m pytest -q` → `58 passed` | "Fifty-eight tests for the tool, including the two mistakes this project made: ranking by failure rate, and counting skips as evidence." |

## Closing line

"A pipeline that forgets every run keeps making the team re-run it. This costs one
folder of XML and one command."

## If something breaks on camera

- The analysis is deterministic for a given history; the numbers above match
  `data/ci_runs/` exactly.
- `demo/` fails on purpose. If you run `pytest` from the root you will see 58 passed,
  because `pytest.ini` keeps the demo suite out of the project's own run — show that
  file if a judge asks why the demo tests are "broken".
- To regenerate the history live (takes about five seconds):
  `python -m flakehound.cli collect --out data/ci_runs --runs 12`.
