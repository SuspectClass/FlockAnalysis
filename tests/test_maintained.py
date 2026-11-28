"""A maintained CSV is never overwritten by regeneration."""

import logging
from pathlib import Path

import pandas as pd
import pytest

from flock.maintained import candidate_path, compare_csv, write_guarded

KEY = ["incident_id", "department"]


def frame(rows):
    return pd.DataFrame(rows, columns=["incident_id", "department", "summary", "report_summary"])


BASE = [("1", "A PD", "first", "first"), ("2", "B PD", "second", "second"), ("3", "C PD", "third", "third")]


def test_the_candidate_name_sits_beside_the_file():
    assert candidate_path(Path("/d/derived/misuse_notebook_input.csv")) == Path(
        "/d/derived/misuse_notebook_input.generated.csv")


def test_a_missing_file_is_written_in_place(tmp_path):
    target = tmp_path / "derived" / "input.csv"
    result = write_guarded(frame(BASE), target, key=KEY, encoding="utf-8-sig")
    assert result.path == target and result.maintained is False and result.difference is None
    assert pd.read_csv(target, dtype=str, encoding="utf-8-sig").shape == (3, 4)
    assert not candidate_path(target).exists()


def test_an_existing_file_is_left_byte_for_byte_and_the_result_is_staged_beside_it(tmp_path, caplog):
    target = tmp_path / "input.csv"
    edited = [("1", "A PD", "first, hand edited", "first, hand edited"), *BASE[1:]]
    frame(edited).to_csv(target, index=False, encoding="utf-8-sig")
    before = target.read_bytes()

    with caplog.at_level(logging.WARNING, logger="flock.maintained"):
        result = write_guarded(frame(BASE), target, key=KEY, encoding="utf-8-sig")

    assert target.read_bytes() == before  # the maintained file is untouched
    assert result.path == candidate_path(target) and result.maintained is True
    assert pd.read_csv(result.path, dtype=str, encoding="utf-8-sig")["summary"].tolist() == ["first", "second", "third"]
    assert "left unchanged" in caplog.text and str(candidate_path(target)) in caplog.text
    difference = result.difference
    assert difference is not None and not difference.identical
    assert (difference.keyed, difference.changed_rows) == (True, 1)
    assert difference.changed_cells == {"summary": 1, "report_summary": 1}
    assert "1 rows with different cells" in difference.describe() and "summary (1)" in difference.describe()


def test_a_second_run_replaces_the_candidate_instead_of_piling_up(tmp_path):
    target = tmp_path / "input.csv"
    frame(BASE).to_csv(target, index=False)
    write_guarded(frame(BASE[:2]), target, key=KEY)
    write_guarded(frame(BASE), target, key=KEY)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["input.csv", "input.generated.csv"]
    assert len(pd.read_csv(candidate_path(target))) == 3


def test_identical_content_is_reported_as_identical_even_if_rows_are_reordered(tmp_path):
    target = tmp_path / "input.csv"
    frame(BASE).to_csv(target, index=False)
    result = write_guarded(frame(list(reversed(BASE))), target, key=KEY)
    assert result.difference is not None and result.difference.identical
    assert result.difference.describe() == "identical to the maintained file"


def test_added_and_removed_rows_are_counted_by_key(tmp_path):
    maintained, candidate = tmp_path / "m.csv", tmp_path / "c.csv"
    frame(BASE).to_csv(maintained, index=False)
    frame([BASE[0], ("4", "D PD", "fourth", "fourth")]).to_csv(candidate, index=False)
    difference = compare_csv(maintained, candidate, KEY)
    assert (difference.rows_only_in_maintained, difference.rows_only_in_candidate, difference.changed_rows) == (2, 1, 0)


def test_columns_are_compared_and_a_nonunique_key_falls_back_to_whole_rows(tmp_path):
    maintained, candidate = tmp_path / "m.csv", tmp_path / "c.csv"
    pd.DataFrame({"id": ["1", "1"], "x": ["a", "b"], "old_only": ["p", "q"]}).to_csv(maintained, index=False)
    pd.DataFrame({"id": ["1", "1"], "x": ["a", "c"], "new_only": ["r", "s"]}).to_csv(candidate, index=False)
    difference = compare_csv(maintained, candidate, ["id"])  # "id" repeats, so it cannot match rows
    assert difference.keyed is False
    assert difference.columns_only_in_maintained == ("old_only",) and difference.columns_only_in_candidate == ("new_only",)
    assert (difference.rows_only_in_maintained, difference.rows_only_in_candidate) == (1, 1)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_a_byte_order_mark_does_not_count_as_a_difference(tmp_path, encoding):
    target = tmp_path / "input.csv"
    frame(BASE).to_csv(target, index=False, encoding="utf-8-sig")
    result = write_guarded(frame(BASE), target, key=KEY, encoding=encoding)
    assert result.difference is not None and result.difference.identical
