"""Execute tracked notebook source in a fresh run, then export saved outputs."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from collections.abc import Iterator
import json
import os
from pathlib import Path
import shutil
import sys
from uuid import uuid4

import jupytext
from jupyter_client.kernelspec import KernelSpecManager
import papermill

from .agreements import ROSTER
from .config import BASE_DIR, CODE_DIR, DATASET_FILES, PROJECT_ROOT, SUPPLEMENTAL_AGENCY_DATA
from .report_export import write_report
from .report_contract import validate_artifacts
from .seal import require_locked_environment, seal


def resolve_path(path: Path) -> Path:
    return (PROJECT_ROOT / path.expanduser()).resolve()


@contextmanager
def commentary_environment(commentary: bool) -> Iterator[None]:
    previous = os.environ.get('FLOCK_INCLUDE_COMMENTARY')
    os.environ['FLOCK_INCLUDE_COMMENTARY'] = str(commentary).lower()
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop('FLOCK_INCLUDE_COMMENTARY', None)
        else:
            os.environ['FLOCK_INCLUDE_COMMENTARY'] = previous


def execute(*, input_dir: Path = BASE_DIR / 'data',
            output_root: Path = BASE_DIR / 'exports' / 'novi-runs',
            commentary: bool | None = None, kernel_name: str | None = None,
            timeout: int = 300) -> Path:
    """Preserve the interactive notebook and retain diagnostics on run failure."""
    inputs = resolve_path(input_dir)
    parent = resolve_path(output_root)
    if timeout <= 0:
        raise ValueError('Timeout must be positive')
    if parent == inputs or parent.is_relative_to(inputs):
        raise ValueError('Output root must be outside the input tree')
    require_locked_environment(CODE_DIR)  # fail now, not when the run is sealed at the end
    environment_value = os.environ.get('FLOCK_INCLUDE_COMMENTARY', '').strip().lower()
    if commentary is None:
        if environment_value and environment_value not in {'true', 'false', '1', '0', 'yes', 'no'}:
            raise ValueError('FLOCK_INCLUDE_COMMENTARY must be true or false')
        commentary = environment_value not in {'false', '0', 'no'}
    required = [inputs / path.relative_to(BASE_DIR / 'data') for path in (
        *DATASET_FILES.values(), ROSTER, SUPPLEMENTAL_AGENCY_DATA,
    )]
    required += [inputs / 'derived' / 'misuse_notebook_input.csv',
                 inputs / 'ij_alpr_abuse_all_2026_10_27.csv']
    foia = sorted((inputs / 'novi' / 'foia').glob('N*.md'))
    missing = [str(path) for path in required if not path.is_file()]
    if missing or not foia:
        raise FileNotFoundError('Required inputs missing: ' + ', '.join(
            missing + ([] if foia else [str(inputs / 'novi' / 'foia' / 'N*.md')])
        ))
    if shutil.which('pandoc') is None:
        raise RuntimeError('Pandoc is required for report execution/export')
    kernel = kernel_name or os.environ.get('FLOCK_PAPERMILL_KERNEL', 'flockdata')
    spec = KernelSpecManager().get_kernel_spec(kernel)
    if (Path(spec.argv[0]).resolve() != Path(sys.executable).resolve()
            or Path(spec.argv[0]).parent.resolve() != Path(sys.executable).parent.resolve()):
        raise ValueError(f'Kernel {kernel!r} must use the project Python: {sys.executable}')
    run = parent / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:10])
    run.mkdir(parents=True, exist_ok=False)
    print(f'Run directory: {run}', flush=True)
    source = run / 'source.ipynb'
    executed = run / 'executed.ipynb'
    exports = run / 'exports'
    parameters = {'INPUT_DIR': str(inputs), 'OUTPUT_DIR': str(exports),
                  'INCLUDE_COMMENTARY': commentary, 'TEMPLATE_NOTEBOOK_PATH': str(source)}
    record = {'status': 'running', 'parameters': parameters, 'kernel': kernel, 'timeout': timeout}
    status = run / 'execution.json'
    status.write_text(json.dumps(record, indent=2) + '\n')
    try:
        jupytext.write(jupytext.read(str(CODE_DIR / 'novi_flock_data_analysis.py')), str(source), fmt='ipynb')
        # Explicit CLI selection wins over the legacy environment override.
        with commentary_environment(commentary):
            papermill.execute_notebook(str(source), str(executed), parameters=parameters,
                                       kernel_name=kernel, cwd=str(CODE_DIR),
                                       execution_timeout=timeout, log_output=False)
        write_report(executed, exports)
        validate_artifacts(exports)
        seal(output_dir=exports, input_dir=inputs, project_root=CODE_DIR)
        record['status'] = 'complete'
    except Exception as error:
        record.update(status='failed', error_type=type(error).__name__)
        raise
    finally:
        status.write_text(json.dumps(record, indent=2) + '\n')
    return run
