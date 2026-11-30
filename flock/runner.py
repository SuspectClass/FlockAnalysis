"""Execute tracked notebook source in a fresh, isolated run, then keep and seal its exports.

The notebook is executed and its report exported by `BaselineRunner.run_mode`, the same code a
snapshot capture runs for each mode, so a run made here and a snapshot of the same mode go
through one path. This module adds what a single run needs around it: preflight checks, its
own run folder, and `execution.json`.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile
from uuid import uuid4

from jupyter_client.kernelspec import KernelSpecManager
import sys

from .agreements import ROSTER
from .config import BASE_DIR, CODE_DIR, DATASET_FILES, SUPPLEMENTAL_AGENCY_DATA
from .report_contract import validate_artifacts
from .seal import require_locked_environment, seal
from .template_snapshot.snapshot_adapter import SnapshotAdapter

REPORT_ID = 'novi-analysis'


def resolve_path(path: Path) -> Path:
    return (CODE_DIR / path.expanduser()).resolve()


def mode_label(adapter: SnapshotAdapter, commentary: bool) -> str:
    """The configured mode that runs with commentary on or off."""
    for label, mode in adapter.run_modes.items():
        if mode.get('parameters', {}).get('INCLUDE_COMMENTARY') is commentary:
            return str(label)
    raise ValueError(f'No configured mode runs with INCLUDE_COMMENTARY={commentary}')


def execute(*, input_dir: Path = BASE_DIR / 'data',
            output_root: Path = BASE_DIR / 'exports' / 'novi-runs',
            commentary: bool | None = None, kernel_name: str | None = None,
            timeout: int = 300) -> Path:
    """Run one mode in isolation; keep its exports, sealed, and its notebooks for diagnosis."""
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
    # By default the run uses a kernel written for it (see prepare_kernel), which is the
    # project Python by construction. A kernel named here is an installed one, so check it.
    kernel = kernel_name or os.environ.get('FLOCK_PAPERMILL_KERNEL')
    if kernel:
        argv = KernelSpecManager().get_kernel_spec(kernel).argv
        if Path(argv[0]).resolve() != Path(sys.executable).resolve() \
                or Path(argv[0]).parent.resolve() != Path(sys.executable).parent.resolve():
            raise ValueError(f'Kernel {kernel!r} must use the project Python: {sys.executable}')

    adapter = SnapshotAdapter(CODE_DIR, report=REPORT_ID)
    adapter.configure_input_dir(inputs)
    adapter.execution_timeout = timeout
    adapter.log_output = False  # a single run reports progress, not the notebook's printed output
    label = mode_label(adapter, commentary)
    run = parent / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:10])
    run.mkdir(parents=True, exist_ok=False)
    print(f'Run directory: {run}', flush=True)
    kernel = kernel or adapter.default_kernel_name
    record: dict[str, object] = {'status': 'running', 'mode': label, 'kernel': kernel, 'timeout': timeout}
    status = run / 'execution.json'
    status.write_text(json.dumps(record, indent=2) + '\n')
    with tempfile.TemporaryDirectory(prefix='flock-run-') as scratch_name:
        scratch = Path(scratch_name)
        (notebook_name,) = [name for _, name in adapter.notebooks_for_mode(label)]
        try:
            adapter.prepare_kernel(scratch / 'jupyter')
            ran = adapter.run_mode(label, kernel, scratch)
            shutil.copytree(ran.exports, run / 'exports')
            shutil.copyfile(scratch / f'{label}-materialized' / notebook_name, run / 'source.ipynb')
            shutil.copyfile(dict(ran.executed)[notebook_name], run / 'executed.ipynb')
            validate_artifacts(run / 'exports')
            seal(output_dir=run / 'exports', input_dir=inputs, project_root=CODE_DIR)
            record['status'] = 'complete'
        except Exception as error:
            record.update(status='failed', error_type=type(error).__name__)
            # Papermill writes the executed notebook even when a cell fails; keep it for diagnosis.
            for kept, found in (('source.ipynb', scratch / f'{label}-materialized' / notebook_name),
                                ('executed.ipynb', scratch / f'{label}-executed' / notebook_name)):
                if found.is_file():
                    shutil.copyfile(found, run / kept)
            shutil.rmtree(run / 'exports', ignore_errors=True)
            raise
        finally:
            status.write_text(json.dumps(record, indent=2) + '\n')
    return run
