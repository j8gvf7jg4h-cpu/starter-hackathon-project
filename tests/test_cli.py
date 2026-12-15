import json

from flakehound.cli import main


def test_the_shipped_history_analyses(tmp_path, capsys):
    assert main(["analyse", "--runs", "data/ci_runs", "--out", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert "quarantine" in out
    assert "slower" in out


def test_check_prints_one_line(capsys):
    assert main(["check", "--runs", "data/ci_runs"]) == 0
    out = capsys.readouterr().out
    assert "12 runs" in out
    assert "flaky" in out
    assert "newly failing" in out


def test_a_missing_history_is_reported(tmp_path, capsys):
    assert main(["analyse", "--runs", str(tmp_path / "nope"), "--out", str(tmp_path)]) == 2
    assert "cannot read the history" in capsys.readouterr().err


def test_collect_writes_runs(tmp_path):
    assert main(["collect", "--out", str(tmp_path / "runs"), "--runs", "3"]) == 0
    files = sorted((tmp_path / "runs").glob("*.xml"))
    assert len(files) == 3
    assert files[0].name == "run_001.xml"
