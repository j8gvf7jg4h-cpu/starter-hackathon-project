import pytest

from flakehound.junit import Case, Run


def make_run(label: str, outcomes: dict[str, str], seconds: dict[str, float] | None = None) -> Run:
    seconds = seconds or {}
    cases = []
    for key, outcome in outcomes.items():
        suite, _, name = key.partition("::")
        cases.append(
            Case(
                suite=suite,
                name=name or "test",
                outcome=outcome,
                seconds=seconds.get(key, 0.01),
                message="boom" if outcome == "fail" else "",
            )
        )
    return Run(label=label, cases=tuple(cases))


@pytest.fixture()
def alternating():
    """One test that alternates, one that is always green, one that broke at run 4."""
    runs = []
    for index in range(6):
        runs.append(
            make_run(
                f"run {index:03d}",
                {
                    "mod::test_flip": "pass" if index % 2 == 0 else "fail",
                    "mod::test_green": "pass",
                    "mod::test_break": "pass" if index < 3 else "fail",
                },
                {"mod::test_flip": 0.01, "mod::test_green": 0.02, "mod::test_break": 0.03},
            )
        )
    return runs
