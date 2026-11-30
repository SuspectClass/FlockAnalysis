"""The notebook records the settings it ran with in run_manifest.json."""

import json

import pandas as pd

from flock.delivery import write_outputs
from flock.report_contract import EXPORTED_TABLES

WINDOW = {"start_inclusive": "2026-08-01", "end_exclusive": "2026-09-01"}


def test_the_run_record_names_the_settings_the_run_used(tmp_path):
    frames = {name: pd.DataFrame({"a": [1]}) for name in EXPORTED_TABLES}
    write_outputs(frames, tmp_path, primary_window=WINDOW, supplemental_window=WINDOW,
                  parameters={"INCLUDE_COMMENTARY": False})
    record = json.loads((tmp_path / "run_manifest.json").read_text())
    assert record["parameters"] == {"INCLUDE_COMMENTARY": False}
