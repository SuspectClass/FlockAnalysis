from pathlib import Path

from flock import labels


def test_rows_are_aligned_folders_are_absolute_and_empty_rows_are_skipped(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    out = labels.lines(("Run", Path("a/../b")), ("Exports (baseline)", "text"), ("Review", None))
    assert out == f"Run:                 {tmp_path.resolve()}/b\nExports (baseline):  text"
