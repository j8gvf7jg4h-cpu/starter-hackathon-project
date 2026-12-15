"""Reading JUnit XML, which is the only CI format every runner writes.

pytest, Jest, JUnit, Go's gotestsum and half of the cloud builders can emit it, and
it is boring on purpose: a test case, a duration, and an optional child element
saying whether it failed, errored or was skipped. That is enough to answer the two
questions a pipeline cannot answer about itself - which tests are lying, and which
have quietly got slower.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
import xml.etree.ElementTree as ET

PASSED = "pass"
FAILED = "fail"
ERROR = "error"
SKIPPED = "skip"


class HistoryError(ValueError):
    """A run file that cannot be read, named with the file and the reason."""


@dataclass(frozen=True)
class Case:
    """One test in one run."""

    suite: str
    name: str
    outcome: str
    seconds: float
    message: str = ""

    @property
    def key(self) -> str:
        return f"{self.suite}::{self.name}"

    @property
    def informative(self) -> bool:
        return self.outcome in {PASSED, FAILED, ERROR}

    @property
    def failed(self) -> bool:
        return self.outcome in {FAILED, ERROR}


@dataclass(frozen=True)
class Run:
    """One execution of the suite."""

    label: str
    cases: tuple[Case, ...]
    source: str = ""

    def by_key(self) -> dict[str, Case]:
        return {case.key: case for case in self.cases}

    @property
    def failures(self) -> int:
        return sum(1 for case in self.cases if case.failed)

    @property
    def seconds(self) -> float:
        return sum(case.seconds for case in self.cases)

    def as_dict(self) -> dict[str, object]:
        return {
            "label": self.label,
            "source": self.source,
            "cases": len(self.cases),
            "failures": self.failures,
            "seconds": round(self.seconds, 3),
        }


def _message(child: ET.Element) -> str:
    text = child.get("message") or ""
    if not text:
        body = (child.text or "").strip()
        text = body.splitlines()[0] if body else ""
    return text[:300]


def _outcome(element: ET.Element) -> tuple[str, str]:
    for child in element:
        tag = child.tag.lower()
        if tag in {"failure", "error"}:
            return (FAILED if tag == "failure" else ERROR), _message(child)
        if tag == "skipped":
            return SKIPPED, child.get("message", "")
    return PASSED, ""


def parse_run(path: str | Path, label: str | None = None) -> Run:
    """Parse one JUnit file. Both `<testsuites>` and `<testsuite>` roots are accepted."""
    path = Path(path)
    if not path.exists():
        raise HistoryError(f"no file at {path}")
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise HistoryError(f"{path}: not valid XML ({error})") from None

    suites = [root] if root.tag.lower() == "testsuite" else [element for element in root if element.tag.lower() == "testsuite"]
    if not suites and root.tag.lower() == "testsuites":
        suites = [root]
    cases: list[Case] = []
    for suite in suites:
        suite_name = suite.get("name", "suite")
        for element in suite.iter("testcase"):
            outcome, message = _outcome(element)
            name = element.get("name", "unnamed")
            cases.append(
                Case(
                    suite=element.get("classname", suite_name),
                    name=name,
                    outcome=outcome,
                    seconds=float(element.get("time", "0") or 0.0),
                    message=message,
                )
            )
    if not cases:
        raise HistoryError(f"{path}: no testcase elements - is this a JUnit report?")
    return Run(label=label or path.stem, cases=tuple(cases), source=str(path))


def load_history(directory: str | Path) -> list[Run]:
    """Every run in a directory, in filename order.

    Filename order is the run order: CI writes `run_001.xml`, `run_002.xml`, and the
    order is the only chronology the files reliably carry.
    """
    directory = Path(directory)
    if not directory.exists():
        raise HistoryError(f"no directory at {directory}")
    files = sorted(path for path in directory.iterdir() if path.suffix.lower() in {".xml"})
    if not files:
        raise HistoryError(f"{directory} contains no .xml run files")
    runs = []
    for index, path in enumerate(files, start=1):
        runs.append(parse_run(path, label=f"run {index:03d}"))
    return runs


def merge(runs: Iterable[Run]) -> list[str]:
    """Every test key that appears in any run, in a stable order."""
    seen: dict[str, None] = {}
    for run in runs:
        for case in run.cases:
            seen.setdefault(case.key, None)
    return list(seen)
