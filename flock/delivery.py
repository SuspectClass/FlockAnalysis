"""Export selected analytical tables and run provenance."""
import json
import shutil
from datetime import datetime,timezone
from pathlib import Path
from .config import EXPORTS_DIR
from .report_contract import EXPORTED_TABLES
from .rigor import runtime_versions, fingerprint
from .analysis import export_tsv


def write_outputs(
    frames,
    output_dir=EXPORTS_DIR,
    input_files=(),
    *,
    provenance_files=(),
    primary_window,
    supplemental_window,
    parameters,
):
    """Write the exported tables and `run_manifest.json`.

    `parameters` are the settings this run used that change what it produces (not where it
    reads or writes). They are recorded so the run can be repeated, and `flock.seal` copies
    them into the folder's manifest.
    """
    if set(frames) != set(EXPORTED_TABLES):
        raise ValueError('Exported table names differ from the report contract')
    directory=Path(output_dir);directory.mkdir(parents=True,exist_ok=True)
    code_root=Path(__file__).resolve().parents[1]
    schema_path = directory/'SCHEMAS.md'
    if schema_path.is_file():
        previously_exported = {
            line[3:].strip() for line in schema_path.read_text(encoding='utf-8').splitlines()
            if line.startswith('## ') and line[3:].strip().endswith('.tsv')
            and Path(line[3:].strip()).name == line[3:].strip()
        }
        current_exports = {name + '.tsv' for name in frames}
        for stale_name in previously_exported - current_exports:
            (directory / stale_name).unlink(missing_ok=True)
    for name,frame in frames.items():
        export_tsv(frame,name+'.tsv',directory)
    input_hashes={}
    copied_inputs = [Path(input_file) for input_file in input_files]
    provenance_inputs = [Path(input_file) for input_file in provenance_files]
    provenance_dir = directory / 'foia-records'
    if provenance_inputs:
        provenance_dir.mkdir(parents=True, exist_ok=True)
    for source in [*copied_inputs, *provenance_inputs]:
        if not source.is_file():
            raise FileNotFoundError(source)
        if source in copied_inputs:
            shutil.copy2(source,directory/source.name)
        if source in provenance_inputs:
            shutil.copy2(source,provenance_dir/source.name)
        input_hashes[source.name]=fingerprint(source)
    (directory/'queries.sql').unlink(missing_ok=True)
    code_files=[*Path(__file__).parent.glob('*.py')]
    record={'executed_at_utc':datetime.now(timezone.utc).isoformat(),
      'primary_window':dict(primary_window),
      'supplemental_window':dict(supplemental_window),
      'parameters':dict(parameters),
      'runtime':runtime_versions(),
      'input_files_sha256':input_hashes,
      'code_sha256':{str(p.relative_to(code_root)):fingerprint(p) for p in sorted(code_files)}}
    (directory/'run_manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    # Column inventory accompanies human-written selection and counting definitions.
    docs=['# Generated table schemas\n\nSee code/EXPORTS.md for scope, selection rules, and interpretation.\n']
    for name,frame in frames.items():
        docs.append(f'## {name}.tsv\n\n{len(frame):,} data rows.\n\n| Column | pandas type |\n|---|---|')
        docs.extend(f'| `{col}` | {dtype} |' for col,dtype in frame.dtypes.items())
    (directory/'SCHEMAS.md').write_text('\n'.join(docs)+'\n')
    return directory
