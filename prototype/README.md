# ⚙️ Running Flakehound

> Everything here runs from the repository root with one dependency and no
> network access. A judge should be able to reach the report in under two
> minutes.

---

## 📋 Prerequisites

| Tool | Version | Check with | Install |
|------|---------|-----------|---------|
| Python | 3.10+ (3.12 used here) | `python --version` | https://python.org |
| pytest | 7+ | installed by the step below | `pip install -r requirements.txt` |
| Git | any | `git -v` | https://git-scm.com |

No account, API key, database, service or `.env` file is needed. There is no
build step and nothing is compiled.

---

## 1️⃣ Clone the repository

```bash
git clone https://github.com/<your-account>/<your-fork>.git
cd <your-fork>
```

## 2️⃣ Install the one dependency

```bash
python -m pip install -r requirements.txt     # pytest
```

## 3️⃣ Run it on the shipped history

```bash
python -m flakehound.cli analyse --runs data/ci_runs --out out
```

Expected output (this is the actual output of the shipped history):

```
12 runs · 7 tests · 1 flaky · 0 broken · 1 newly failing · 1 quarantined · 1 slower
  failing     demo.test_sample_suite::test_export_started_breaking_on_run_six  since run 6 (7/12)
  quarantine  demo.test_sample_suite::test_retry_budget_flips  (3/12 failed, 6 flips)
  slower      demo.test_sample_suite::test_report_cache_got_slower_on_run_seven  20 → 90 ms (4.50x)
  cost        0.1 runner-minutes a week at 200 runs
wrote out/report.md, out/report.html, out/analysis.json, out/tests.csv, out/quarantine.txt
```

If the numbers differ, the XML in `data/ci_runs/` was modified — regenerate the
history by actually running the demo suite twelve times:

```bash
python -m flakehound.cli collect --out data/ci_runs --runs 12
```

## 4️⃣ Check the tool itself

```bash
python -m pytest -q          # 58 passed
```

`pytest.ini` keeps this run from collecting `demo/`, which fails on purpose.

## 5️⃣ Read the result

| File | What it is for |
|---|---|
| `out/report.md` | the judgement, in the order to act on it |
| `out/report.html` | the same table for a wall or a pull request |
| `out/analysis.json` | the numbers, for a bot or a dashboard |
| `out/tests.csv` | the rows, for a spreadsheet |
| `out/quarantine.txt` | `--deselect` lines, ready for the next gate |

---

## 🧯 Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `pytest` reports failures in `demo/` | run from inside `demo/`, or `pytest.ini` was not copied | run from the repository root; `pytest.ini` must be at the root |
| `ModuleNotFoundError: flakehound` | run outside the repository root | `cd` to the root, or `python -m flakehound.cli` from there |
| `JUnitReportError` naming a file | a file in `--runs` is not a JUnit XML report | point `--runs` at the directory pytest writes with `--junitxml` |
| Runs come out in the wrong order | files are read in sorted filename order, which *is* the run order | zero-pad the numbers: `run_001.xml`, `run_002.xml` … `run_012.xml` (a bare `run_1.xml` sorts after `run_012.xml`) |

## 🔁 Running it on a real pipeline

```yaml
- name: test
  run: pytest -q --junitxml=artifacts/run_${{ github.run_number }}.xml
- uses: actions/upload-artifact@v4
  with: {name: junit, path: artifacts/}
```

Keep the last twelve XML files, then:

```bash
python -m flakehound.cli analyse --runs artifacts --out out --per-week 400
```

`out/quarantine.txt` goes into the next gate as `--deselect` arguments, and
`out/analysis.json` is what a bot comments on a pull request with.
