"""The notebook reads every input through the library's `InputFiles`, so the manifest names it."""
from pathlib import Path


def test_the_notebook_reads_its_inputs_only_through_input_files():
    """A file the notebook opens any other way would be missing from the manifest, so build no input path by hand."""
    source = (Path(__file__).resolve().parent.parent / "novi_flock_data_analysis.py").read_text()
    assert "inputs = InputFiles(" in source
    # `discover(...)` only lists the locality's folder; the files it finds are then asked for with `inputs.file(...)`.
    source_without_discover = source.replace("discover(\n    INPUT_ROOT / LOCALITY_DIR,", "discover(\n    LOCALITY_FOLDER,")
    for forbidden in ("INPUT_ROOT /", "BASE_DIR / 'data' /", "BASE_DIR / \"data\" /", "IJ_DIR", "/ 'novi'"):
        assert forbidden not in source_without_discover, f"{forbidden!r}: ask `inputs.file(...)` for the file instead"
