import csv
import json

import pytest

from flakehound.report import analyse, deselect_expression, render_html, render_markdown, write_outputs
from flakehound.junit import HistoryError


def test_markdown_names_the_flaky_test(alternating):
    analysis = analyse_from(alternating)
    markdown = render_markdown(analysis)
    assert "# Flakehound" in markdown
    assert "mod::test_flip" in markdown
    assert "flaky" in markdown.lower()
    assert "Quarantine" in markdown


def test_markdown_separates_breakage_from_flakiness(alternating):
    markdown = render_markdown(analyse_from(alternating))
    assert "Failing now, and not flaky" in markdown
    assert "mod::test_break" in markdown
    assert "failing since run 4" in markdown


def test_markdown_reports_the_cost(alternating):
    markdown = render_markdown(analyse_from(alternating))
    assert "runner-minutes a week" in markdown
    assert "re-run" in markdown


def test_html_is_a_page_with_the_table(alternating):
    page = render_html(analyse_from(alternating))
    assert page.startswith("<!DOCTYPE html>")
    assert "mod::test_flip" in page
    assert "<table>" in page


def test_deselect_for_a_module_test():
    assert deselect_expression("demo.test_sample::test_x") == "demo/test_sample.py::test_x"


def test_deselect_for_a_class_test():
    assert deselect_expression("tests.test_api.TestThing::test_x") == "tests/test_api.py::TestThing::test_x"


def test_outputs_are_written(alternating, tmp_path):
    analysis = analyse_from(alternating)
    written = write_outputs(analysis, tmp_path)
    names = {path.name for path in written}
    assert names == {"report.md", "report.html", "analysis.json", "tests.csv", "quarantine.txt"}
    for path in written:
        assert path.exists()


def test_csv_is_parseable(alternating, tmp_path):
    write_outputs(analyse_from(alternating), tmp_path)
    with (tmp_path / "tests.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 3
    flaky = next(row for row in rows if row["test"] == "mod::test_flip")
    assert flaky["quarantine"] == "yes"


def test_json_carries_the_summary(alternating, tmp_path):
    write_outputs(analyse_from(alternating), tmp_path)
    payload = json.loads((tmp_path / "analysis.json").read_text())
    assert payload["summary"]["flaky"] == 1
    assert payload["summary"]["newly_failing"] == 1
    assert payload["cost"]["flips_per_run"] > 0


def test_quarantine_file_is_a_deselect_list(alternating, tmp_path):
    write_outputs(analyse_from(alternating), tmp_path)
    text = (tmp_path / "quarantine.txt").read_text().strip()
    assert text == "mod.py::test_flip"


def test_a_directory_without_runs_is_refused(tmp_path):
    with pytest.raises(HistoryError):
        analyse(tmp_path)


def analyse_from(runs):
    """Run the real pipeline over in-memory runs by writing them to a directory."""
    import tempfile
    from pathlib import Path
    from xml.sax.saxutils import escape

    directory = Path(tempfile.mkdtemp())
    for index, run in enumerate(runs, start=1):
        parts = ['<?xml version="1.0" encoding="utf-8"?>', "<testsuites>", '<testsuite name="pytest">']
        for case in run.cases:
            if case.outcome == "fail":
                body = '<failure message="' + escape(case.message) + '"/>'
            elif case.outcome == "error":
                body = '<error message="' + escape(case.message) + '"/>'
            elif case.outcome == "skip":
                body = "<skipped/>"
            else:
                body = ""
            opening = (
                '<testcase classname="' + escape(case.suite) + '" name="' + escape(case.name) +
                '" time="' + str(case.seconds) + '"'
            )
            parts.append(opening + ("/>" if not body else ">" + body + "</testcase>"))
        parts.append("</testsuite></testsuites>")
        (directory / f"run_{index:03d}.xml").write_text("".join(parts))
    return analyse(directory)
