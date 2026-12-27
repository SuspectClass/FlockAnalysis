"""The two forms of the report registry."""
import tomllib

import pytest

from flock.registry import report_entries

BODY = 'source = "x.py"\ninput_root = "../data"\noutput_dir = "../exports/{id}"\n'


def parse(text):
    return tomllib.loads(text)


def test_a_report_is_a_table_named_by_its_id():
    config = parse(f"[reports.a]\n{BODY.format(id='a')}\n[reports.b]\n{BODY.format(id='b')}")
    assert [entry["id"] for entry in report_entries(config)] == ["a", "b"]
    assert report_entries(config)[1]["output_dir"] == "../exports/b"


def test_the_list_form_a_capture_or_past_run_saved_is_still_read():
    config = parse(f'[[reports]]\nid = "a"\n{BODY.format(id="a")}')
    assert [entry["id"] for entry in report_entries(config)] == ["a"]


def test_a_table_that_names_another_id_is_rejected():
    with pytest.raises(ValueError, match="Report 'a' has a different id: 'b'"):
        report_entries(parse(f'[reports.a]\nid = "b"\n{BODY.format(id="a")}'))


def test_a_reports_parameters_are_a_table_inside_it():
    config = parse(f"[reports.a]\n{BODY.format(id='a')}\n[reports.a.parameters]\nX = 1\n")
    assert report_entries(config)[0]["parameters"] == {"X": 1}
