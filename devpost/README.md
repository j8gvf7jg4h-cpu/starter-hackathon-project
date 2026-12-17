# Flakehound

**305 CodeFest Edition December 2026 (Session B, virtual) — Devpost submission text · Park Hae Yong (solo)**

> Paste each section into the matching Devpost field. The repository URL and the demo
> video URL can only be added by the entrant and are marked `[ ]`.
>
> Session B requirements: a public repository **forked from the starter**, a demo
> video, a filled README, and a choice of track. The Hack University OneStop
> registration form is separate and is required for judging — `FORK_SETUP.md` lists
> everything.

---

## Project name

Flakehound

## Elevator pitch (short description)

The memory a CI pipeline does not have: read the JUnit reports it already writes,
and say which failures are flakes, which are breaks, and which tests quietly got
slower — with a quarantine list ready for the next build.

## Inspiration

Every team I have worked with has the same two arguments, weekly. "Is this failure
real?" — asked at 11 pm in front of a red pipeline, answered by re-running it.
"Was this always this slow?" — asked about a test suite nobody has measured since it
was written.

Both answers are in data the pipeline already produces and immediately deletes. A
JUnit XML file has the outcome of every test and its duration; keep twelve of them
and the questions become arithmetic. What was missing was not information, it was
memory.

I also wanted to build something I would actually install. A tool that needs a
SaaS account, an API key and a YAML schema is a tool that gets a pilot and no
adoption. This one is a directory of XML files and one command with no arguments
it cannot guess.

## What it does

**It classifies every test in the history.** Stable, flaky, broken, newly failing,
recovered — with the classification driven by *transitions*, not by the failure
rate. A test that failed four times early and has passed since is a fixed test; a
test that alternates is a coin. Both have the same failure rate, and only the
sequence tells them apart.

**It refuses to be confident too early.** The failure rate comes with a Wilson 95%
lower bound, so "one failure in five runs" reads as the 1%–70% it actually is. And
a quarantine needs four observations and two transitions: below that the honest
answer is that we do not know yet, and the tool says nothing.

**It finds the tests that got slower.** Median of the last three runs against the
median of the earlier ones, with a MAD-based spread and an absolute floor. On the
demo history it finds a 20 ms → 90 ms move (4.50×, robust z 35) and ignores a
2 ms → 4 ms doubling that would have been noise.

**It prices the lying.** Flips observed per run, multiplied by the suite's duration
and the pipeline's real volume: "about 0.1 runner-minutes a week at 200 runs", with
the assumption spelled out — a flip costs a re-run of the whole suite, because that
is what a gate does.

**It hands back something a pipeline can use.** `quarantine.txt` is a list of
`--deselect` expressions in pytest's own syntax, converting JUnit's dotted
classnames into paths and detecting class-based tests by the naming convention.
`analysis.json` is the payload for a bot; `tests.csv` is for the person who will
argue with it in a spreadsheet.

## How we built it

**Python 3.12, standard library, pytest.** No CI client, no database, no service.
The input is a directory of XML; the output is five files.

- `junit.py` — a parser that accepts both `<testsuites>` and `<testsuite>` roots,
  reads pass/fail/error/skip with messages and durations, and raises a named error
  for a file that is not a JUnit report.
- `flaky.py` — the sequence logic, Wilson intervals, the ranking score, quarantine
  criteria and the cost model.
- `runtime.py` — median, MAD, and the three-condition regression test.
- `report.py` — markdown, HTML, JSON, CSV, and the deselect conversion.
- `collect.py` — regenerates the demo history by running the demo suite twelve
  times, so the numbers in the README are an analysis of real runs.

`demo/` is the subject, not the project: seven tests that are deliberately unhealthy,
one pathology each, driven by an environment variable so the same code produces a
different outcome per run — which is exactly how a flaky test looks in life.

## Challenges we ran into

**Failure rate is the wrong metric and I built it first.** My first version ranked
by failure rate and confidently told the team to quarantine the test that had been
failing since run 6 — a real break, and the one message in the history worth
reading. Transitions fixed it, and the demo history now contains exactly that case
so the mistake cannot come back silently.

**Skips nearly became evidence.** A test skipped on half the runs has a short
sequence and a meaningless rate; counting skips as passes would have called it
flaky and counting them as failures would have called it broken. They are dropped,
and there is a test for it.

**`--deselect` needs a path the JUnit file does not contain.** JUnit records
`classname="tests.test_api.TestThing"` with no way to know whether the last segment
is a module or a class. The converter uses the naming convention (a capital first
letter means a class) and says so in a comment, because a silent wrong guess here
produces a quarantine file that silently does not quarantine anything.

**The regression threshold needed two conditions, not one.** A ratio alone flagged
every 2 ms test in the suite as soon as the machine hiccuped. The absolute floor and
the robust z are both there because of that afternoon.

## Accomplishments we're proud of

- The demo history is real: twelve pytest runs, twelve JUnit files, and the numbers
  in the README come from analysing them.
- The tool distinguishes the break from the flake in the shipped data, which is the
  single thing it exists to do.
- 58 tests for the tool itself, including the two failure modes above and the
  deselect conversion.
- One command, one dependency (pytest), no network, and five output formats — one of
  which a pipeline can consume without parsing anything.

## What we learned

Technical: the interesting question about a test suite is not "how many passed" but
"what changed", and a history is the only way to ask it. Everything here is a
statistic on a sequence, and the sequence is the part nobody stores.

Everything else: a report is a decision document. The most useful line in the
output is not the flaky ranking, it is "failing since run 6 — one transition, so this
is a break, not a flake: quarantine it and you lose the signal you built it for."

## What's next

- **A GitHub App that keeps the history for you**, so nobody has to think about
  retention windows.
- **Blame the flake, not just find it.** Correlate transitions with what changed
  between runs — a dependency bump, a timing-sensitive test, a shared fixture — and
  name the likely cause in the report.
- **A ratchet.** Refuse a pull request that adds a flaky test, the way coverage
  ratchets refuse one that lowers coverage.

## Built with

- Python 3.12 — the parsers, the statistics, the reports
- JUnit XML — the input format every runner already writes
- pytest — the demo suite and the tool's own 58 tests
- Markdown, HTML, JSON, CSV — five outputs, no dashboard to host

## Try it out

- Public repository (fork of the starter): https://github.com/j8gvf7jg4h-cpu/starter-hackathon-project
- Demo video (2–3 minutes): https://youtu.be/Nap07mOibDw

```bash
python -m pip install -r requirements.txt
python -m flakehound.cli analyse --runs data/ci_runs --out out
```

## Disclosure

- **Prior work:** none. Flakehound was written for this event and has not been
  submitted anywhere else. It is not derived from any of the projects in my other
  submissions.
- **AI assistance:** the code, the tests and this text were written with an AI
  assistant as a pair-programming and editing aid. Every number quoted here was
  produced by running the code in this repository.
- **Data:** `data/ci_runs/` is twelve real runs of the included demo suite, with no
  customer data, no repository history and no personal information. The demo tests
  are deliberately unhealthy and are excluded from the project's own test run.
