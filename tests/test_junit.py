import pytest

from flakehound.junit import HistoryError, load_history, merge, parse_run

SIMPLE = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="3" failures="1" errors="1" skipped="1">
    <testcase classname="demo.test_a" name="test_ok" time="0.010"/>
    <testcase classname="demo.test_a" name="test_bad" time="0.020">
      <failure message="assert 1 == 2">assert 1 == 2</failure>
    </testcase>
    <testcase classname="demo.test_b" name="test_err" time="0.030">
      <error message="KeyError: 'x'">traceback</error>
    </testcase>
    <testcase classname="demo.test_b" name="test_skip" time="0.000">
      <skipped message="no network"/>
    </testcase>
  </testsuite>
</testsuites>
"""

BARE = """<?xml version="1.0"?>
<testsuite name="single" tests="1">
  <testcase classname="m" name="t" time="0.5"/>
</testsuite>
"""


def test_outcomes_are_read(tmp_path):
    path = tmp_path / "run.xml"
    path.write_text(SIMPLE)
    run = parse_run(path)
    outcomes = {case.key: case.outcome for case in run.cases}
    assert outcomes == {
        "demo.test_a::test_ok": "pass",
        "demo.test_a::test_bad": "fail",
        "demo.test_b::test_err": "error",
        "demo.test_b::test_skip": "skip",
    }


def test_failures_count_errors_too(tmp_path):
    path = tmp_path / "run.xml"
    path.write_text(SIMPLE)
    assert parse_run(path).failures == 2


def test_message_and_seconds_survive(tmp_path):
    path = tmp_path / "run.xml"
    path.write_text(SIMPLE)
    cases = parse_run(path).by_key()
    assert cases["demo.test_a::test_bad"].message == "assert 1 == 2"
    assert cases["demo.test_a::test_bad"].seconds == pytest.approx(0.02)


def test_label_defaults_to_the_filename(tmp_path):
    path = tmp_path / "run_007.xml"
    path.write_text(SIMPLE)
    assert parse_run(path).label == "run_007"


def test_a_bare_testsuite_root_is_accepted(tmp_path):
    path = tmp_path / "bare.xml"
    path.write_text(BARE)
    run = parse_run(path)
    assert len(run.cases) == 1
    assert run.cases[0].suite == "m"


def test_missing_file_is_named(tmp_path):
    with pytest.raises(HistoryError, match="no file at"):
        parse_run(tmp_path / "nope.xml")


def test_broken_xml_is_named(tmp_path):
    path = tmp_path / "bad.xml"
    path.write_text("<testsuites><oops>")
    with pytest.raises(HistoryError, match="not valid XML"):
        parse_run(path)


def test_a_file_without_testcases_is_refused(tmp_path):
    path = tmp_path / "empty.xml"
    path.write_text("<testsuites><testsuite name='x'></testsuite></testsuites>")
    with pytest.raises(HistoryError, match="no testcase elements"):
        parse_run(path)


def test_history_is_read_in_filename_order(tmp_path):
    for index in (3, 1, 2):
        (tmp_path / f"run_{index:03d}.xml").write_text(SIMPLE)
    runs = load_history(tmp_path)
    assert [run.label for run in runs] == ["run 001", "run 002", "run 003"]


def test_history_of_an_empty_directory_is_refused(tmp_path):
    with pytest.raises(HistoryError, match="no .xml run files"):
        load_history(tmp_path)


def test_history_of_a_missing_directory_is_refused(tmp_path):
    with pytest.raises(HistoryError, match="no directory at"):
        load_history(tmp_path / "nope")


def test_merge_keeps_a_stable_order(tmp_path):
    path = tmp_path / "run.xml"
    path.write_text(SIMPLE)
    run = parse_run(path)
    assert merge([run, run]) == list(run.by_key())
