# Flakehound — eight slides

The starter's presentation guide asks for eight slides and a spoken walk-through.
This is the deck in outline: one claim per slide, and the number that backs it.

## 1. Title
**Flakehound** — the memory your pipeline does not have.
Park Hae Yong · 305 CodeFest, Session B.

## 2. The problem
Two questions, asked weekly, answered by re-running a build:
- "Is this failure real?"
- "Was this always this slow?"
The data exists in every run. It is deleted after every run.

## 3. What it reads
JUnit XML — the one format pytest, Jest, JUnit and gotestsum all write.
Twelve runs ship with the project. No agents, no account, no database.

## 4. What it says
Four verdicts per test: stable, flaky, broken, newly failing — plus "recovered".
The classification is by **transitions**, not by failure rate.
*The demo history contains both a flake and a break, and they look identical to a
failure-rate table.*

## 5. Why transitions
| Sequence | Failure rate | What it is |
|---|---|---|
| fail fail fail pass pass pass | 50% | fixed |
| pass fail pass fail pass fail | 50% | a coin |
Same number, opposite action. Only the sequence separates them.

## 6. How sure it is
Wilson 95% lower bound on every rate: 1 failure in 5 runs is 1%–70%, not 20%.
Quarantine needs four observations and two transitions; below that the tool says
"we do not know yet" rather than moving a test out of the gate.

## 7. What it costs
Flips per run × suite duration × pipeline volume. On the shipped history: 0.5
transitions per run, ~0.1 runner-minutes a week at 200 runs — stated with its
assumption (a flip costs a whole-suite re-run, because that is what a gate does).

## 8. What is next
- Keep the history for you (GitHub App), so retention is not a decision.
- Name the cause: correlate transitions with dependency bumps and shared fixtures.
- Ratchet: refuse a pull request that adds a flaky test.

---

## Spoken version (about three minutes for the whole deck)

> "Slide four is the whole idea. Failure rate is the wrong metric, and I built it
> first: my initial version ranked by failure rate and told the team to quarantine
> the one test in the history that was carrying a real message — a test that passed
> five times and has failed every run since. Transitions fixed it. The demo history
> now contains that case on purpose, so the mistake cannot come back quietly."

## Questions to expect

**"Why not just use the existing flaky-test services?"**
> "They need an account and an agent and a schema. This needs a folder. For a team
> that has never had the data, the adoption problem is the whole problem."

**"What if the suite is slow and the history is short?"**
> "Then the tool says less. The quarantine needs four observations, the regression
> needs seven runs, and the rate always prints its lower bound. A short history
> produces 'we do not know yet', which is the correct output."

**"Does it handle retries?"**
> "It sees one outcome per run, which is what the JUnit file records. If your runner
> retries internally and only reports the last attempt, the file already hides the
> flake — that is a runner configuration, and the README's pipeline example sets
> `--junitxml` without retries for exactly that reason."
