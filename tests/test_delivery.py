"""The notebook's exported tables are written without a manifest of their own."""

import pandas as pd

from flock.delivery import write_outputs

TABLES = ('first_table', 'second_table')  # the notebook decides which tables it exports


def test_the_tables_and_their_schemas_are_written_and_the_folder_is_left_for_the_seal(tmp_path):
    frames = {name: pd.DataFrame({"a": [1]}) for name in TABLES}
    write_outputs(frames, tmp_path)
    assert (tmp_path / "SCHEMAS.md").is_file()
    assert all((tmp_path / f"{name}.tsv").is_file() for name in TABLES)
    # What describes the run is the sealed manifest.json, written once the report is exported.
    assert not (tmp_path / "foia-records").exists()  # the FOIA records are published as inputs
    assert not (tmp_path / "run_manifest.json").exists()
    assert not (tmp_path / "manifest.json").exists()
