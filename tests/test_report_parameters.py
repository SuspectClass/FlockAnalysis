"""A report's parameters are the notebook's defaults plus what its registry entry changes."""

from pathlib import Path

import pytest

from flock.config import CODE_DIR
from flock.snapshot_adapter import RESERVED, Registry, Report, SnapshotAdapter
from tests.test_seal import CONFIG, NOTEBOOK, write_project


def notebook(tmp_path, cell: str) -> Path:
    path = tmp_path / "n.py"
    path.write_text(cell)
    return path


def notebook_parameters(source: Path) -> dict:
    return Registry(source.parent).notebook_parameters(source)


def effective_parameters(source: Path, report_id: str, parameters: dict, overrides: dict | None = None) -> dict:
    report = Report(id=report_id, source=source.name, input_root="../data", output_dir="x", parameters=parameters)
    return Registry(source.parent).effective_parameters(report, overrides)


def test_the_defaults_are_the_literals_in_the_parameters_cell(tmp_path):
    assert notebook_parameters(notebook(tmp_path, NOTEBOOK)) == {
        "INCLUDE_COMMENTARY": True, "REPRODUCE_PUBLICATION": "", "INPUT_DIR": "../data", "OUTPUT_DIR": "../exports/demo",
        "TEMPLATE_NOTEBOOK_PATH": ""}


@pytest.mark.parametrize("source, message", [
    ('# %% tags=["parameters"]\nX = os.getcwd()\n', "must be literals: X"),
    ('# %% tags=["parameters"]\nimport os\n', "only literal assignments"),
    ('# %% tags=["parameters"]\nX, Y = 1, 2\n', "only literal assignments"),
    ("# %%\nX = 1\n", "exactly one code cell tagged 'parameters'"),
    ('# %% tags=["parameters"]\nX = 1\n\n# %% tags=["parameters"]\nY = 2\n', "exactly one code cell tagged 'parameters'"),
])
def test_a_parameters_cell_that_is_not_literals_is_refused(tmp_path, source, message):
    with pytest.raises(ValueError, match=message):
        notebook_parameters(notebook(tmp_path, source))


def test_precedence_is_the_notebook_then_the_report_then_the_overrides(tmp_path):
    source = notebook(tmp_path, NOTEBOOK)
    assert effective_parameters(source, "r", {}) == {"INCLUDE_COMMENTARY": True, "REPRODUCE_PUBLICATION": ""}
    assert effective_parameters(source, "r", {"INCLUDE_COMMENTARY": False}) == {
        "INCLUDE_COMMENTARY": False, "REPRODUCE_PUBLICATION": ""}
    assert effective_parameters(source, "r", {"INCLUDE_COMMENTARY": False}, {"INCLUDE_COMMENTARY": "x"}) == {
        "INCLUDE_COMMENTARY": "x", "REPRODUCE_PUBLICATION": ""}


def test_a_name_the_notebook_does_not_have_is_an_error_naming_its_level(tmp_path):
    source = notebook(tmp_path, NOTEBOOK)
    with pytest.raises(ValueError, match="The report's parameters for r name parameters the notebook does not have.*TYPO"):
        effective_parameters(source, "r", {"TYPO": 1})
    with pytest.raises(ValueError, match="Overrides for r .*TYPO"):
        effective_parameters(source, "r", {}, {"TYPO": 1})
    for reserved in sorted(RESERVED):  # the run supplies these; a report cannot set them
        with pytest.raises(ValueError, match=reserved):
            effective_parameters(source, "r", {reserved: "x"})


def test_a_variant_is_a_report_that_lists_only_the_difference(tmp_path):
    write_project(tmp_path / "code")
    adapter = SnapshotAdapter(tmp_path / "code", "config/reports.toml")
    assert sorted(adapter.members) == ["demo-plain/default", "demo/default"]
    assert adapter.run_parameters("demo/default")["INCLUDE_COMMENTARY"] is True
    assert adapter.run_parameters("demo-plain/default")["INCLUDE_COMMENTARY"] is False
    assert adapter.reports[1].parameters == {"INCLUDE_COMMENTARY": False}  # only what differs


def test_a_registry_that_still_lists_inputs_is_refused(tmp_path):
    write_project(tmp_path / "code", CONFIG.replace('output_dir = "../exports/demo"\n', 'output_dir = "../exports/demo"\ninputs = ["*.csv"]\n', 1))
    with pytest.raises(ValueError, match="InputFiles"):
        SnapshotAdapter(tmp_path / "code", "config/reports.toml")


def test_modes_a_reserved_name_and_a_mode_argument_are_refused(tmp_path):
    root = tmp_path / "code"
    for config, message in (
            (CONFIG.replace('output_dir = "../exports/demo"\n', 'output_dir = "../exports/demo"\n[reports.modes.x]\n', 1), "retired"),
            (CONFIG.replace("INCLUDE_COMMENTARY = false", 'OUTPUT_DIR = "x"'), "supplies"),
            (CONFIG.replace("INCLUDE_COMMENTARY = false", "TYPO = 1"), "do not have|does not have")):
        write_project(root, config)
        with pytest.raises(ValueError, match=message):
            SnapshotAdapter(root, "config/reports.toml")
    write_project(root)
    with pytest.raises(TypeError):
        SnapshotAdapter(root, "config/reports.toml", "demo", "commentary-on")  # modes are retired


def test_a_saved_registry_is_verified_without_the_notebook(tmp_path):
    """A capture keeps the registry but no notebook, so it expects only what the registry itself sets."""
    write_project(tmp_path / "code")
    (tmp_path / "code" / "demo.py").unlink()
    saved = SnapshotAdapter(tmp_path / "code", "config/reports.toml", read_defaults=False)
    assert saved.run_parameters("demo/default") == {} and saved.run_parameters("demo-plain/default") == {
        "INCLUDE_COMMENTARY": False}


def test_the_real_registry_has_the_report_and_its_just_the_facts_variant():
    adapter = SnapshotAdapter(CODE_DIR)
    assert sorted(adapter.members) == ["novi-analysis/default", "novi-immigration/default", "novi-just-the-facts/default",
                                       "saginaw-twp-analysis/default"]
    assert adapter.run_parameters("novi-analysis/default") == {"INCLUDE_COMMENTARY": True, "REPRODUCE_PUBLICATION": ""}
    assert adapter.run_parameters("novi-just-the-facts/default") == {"INCLUDE_COMMENTARY": False, "REPRODUCE_PUBLICATION": ""}
    assert adapter.reports[1].parameters == {"INCLUDE_COMMENTARY": False}
    assert adapter.run_parameters("saginaw-twp-analysis/default") == {"INCLUDE_COMMENTARY": True, "REPRODUCE_PUBLICATION": ""}
    assert len({entry.output_dir for entry in adapter.reports}) == 4  # each report has its own exports folder
