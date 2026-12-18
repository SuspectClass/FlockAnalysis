"""Run the report notebook in isolation, then keep its exports, sealed.

The notebook is executed and its report exported by `BaselineRunner.run_mode`, the same code a
snapshot capture runs for each mode, so every way of running the report goes through one
path. This module adds what a single run needs around it: preflight checks and where the
result goes.

* `execute`: a new run folder under the output root, with the notebooks kept for diagnosis.
* `refresh_exports`: the report's own exports folder, replaced only after the run succeeds.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from uuid import uuid4

from jupyter_client.kernelspec import KernelSpecManager

from . import labels
from .agreements import ROSTER
from .config import BASE_DIR, CODE_DIR, DATASET_FILES, PROJECT_ROOT, SUPPLEMENTAL_AGENCY_DATA
from .report_contract import validate_artifacts
from .run_manifest import FAILED_DIR, MANIFEST_FILE, MIXED, publish_files, read_manifest, write_manifest
from .storage.guide import guide_publication
from .seal import (FolderDifferences, PublishNotFinished, compare_folder, output_folder, record_failure,
                   require_locked_environment)
from .template_snapshot.snapshot_adapter import DEFAULT_CELL_TIMEOUT, SnapshotAdapter

REPORT_ID = 'novi-analysis'


def resolve_path(path: Path) -> Path:
    """A relative path is measured from the project root (the code folder; the main checkout's in a worktree)."""
    return (PROJECT_ROOT / path.expanduser()).resolve()


def mode_label(adapter: SnapshotAdapter, commentary: bool) -> str:
    """The configured mode that runs with commentary on or off."""
    for label, mode in adapter.run_modes.items():
        if mode.get('parameters', {}).get('INCLUDE_COMMENTARY') is commentary:
            return str(label)
    raise ValueError(f'No configured mode runs with INCLUDE_COMMENTARY={commentary}')


def preflight(inputs: Path, commentary: bool | None, kernel_name: str | None, timeout: int) -> tuple[bool, str]:
    """Refuse a run that cannot succeed, before anything is created. Returns (commentary, kernel)."""
    if timeout <= 0:
        raise ValueError('Timeout must be positive')
    require_locked_environment(CODE_DIR)  # fail now, not when the run is sealed at the end
    environment_value = os.environ.get('FLOCK_INCLUDE_COMMENTARY', '').strip().lower()
    if commentary is None:
        if environment_value and environment_value not in {'true', 'false', '1', '0', 'yes', 'no'}:
            raise ValueError('FLOCK_INCLUDE_COMMENTARY must be true or false')
        commentary = environment_value not in {'false', '0', 'no'}
    required = [inputs / path.relative_to(BASE_DIR / 'data') for path in (
        *DATASET_FILES.values(), ROSTER, SUPPLEMENTAL_AGENCY_DATA,
    )]
    required += [inputs / 'novi' / 'ij' / name for name in (
        'ij_alpr_abuse.csv', 'ij_flock_matches.csv', 'ij_corrections.csv')]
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
    named = kernel_name or os.environ.get('FLOCK_PAPERMILL_KERNEL')
    if named:
        argv = KernelSpecManager().get_kernel_spec(named).argv
        if Path(argv[0]).resolve() != Path(sys.executable).resolve() \
                or Path(argv[0]).parent.resolve() != Path(sys.executable).parent.resolve():
            raise ValueError(f'Kernel {named!r} must use the project Python: {sys.executable}')
    return commentary, named or ''


def publication_for(publication: str | None) -> str:
    """The publication the report's guide tells readers to reproduce: `publication` if the caller knows it (a
    rerun uses the one its original run recorded), else the publication of `[storage] guide_location` in the config ("" if nothing).
    Refuses here, before the run is started, if the address does not exist yet."""
    if publication is not None:
        return publication
    return guide_publication(CODE_DIR / 'config' / 'reports.toml', PROJECT_ROOT, REPORT_ID)


def make_adapter(inputs: Path, timeout: int, publication: str = '') -> SnapshotAdapter:
    adapter = SnapshotAdapter(CODE_DIR, report=REPORT_ID)
    adapter.override_parameter('REPRODUCE_PUBLICATION', publication)
    adapter.configure_input_dir(inputs)
    adapter.execution_timeout = timeout
    adapter.log_output = False  # as before: a single run reports progress, not the notebook's printed output
    adapter.git_at_start()  # the state the run starts from, read (and warned about) once, now
    return adapter


def execute(*, input_dir: Path = BASE_DIR / 'data',
            output_root: Path = BASE_DIR / 'exports' / 'novi-runs',
            commentary: bool | None = None, kernel_name: str | None = None,
            timeout: int = DEFAULT_CELL_TIMEOUT, publication: str | None = None) -> Path:
    """Run one mode in isolation; keep its exports, sealed, and its notebooks for diagnosis.

    `publication` is what the guide tells readers to reproduce (see `publication_for`)."""
    inputs = resolve_path(input_dir)
    parent = resolve_path(output_root)
    if parent == inputs or parent.is_relative_to(inputs):
        raise ValueError('Output root must be outside the input tree')
    commentary, named = preflight(inputs, commentary, kernel_name, timeout)
    adapter = make_adapter(inputs, timeout, publication_for(publication))
    label = mode_label(adapter, commentary)
    kernel = named or adapter.default_kernel_name
    run = parent / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:10])
    run.mkdir(parents=True, exist_ok=False)
    labels.show(('Run', run))
    print('\nRun log:', flush=True)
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
            validate_artifacts(run / 'exports', sealed=True)  # run_mode sealed it
            record['status'] = 'complete'
        except Exception as error:
            record.update(status='failed', error_type=type(error).__name__)
            # Papermill writes the executed notebook even when a cell fails; keep it for diagnosis.
            for kept, found in (('source.ipynb', scratch / f'{label}-materialized' / notebook_name),
                                ('executed.ipynb', scratch / f'{label}-executed' / notebook_name)):
                if found.is_file():
                    shutil.copyfile(found, run / kept)
            shutil.rmtree(run / 'exports', ignore_errors=True)
            print('\nRun failed', file=sys.stderr)
            print(labels.lines(('Run', run), ('Executed notebook', run / 'executed.ipynb'
                                                if (run / 'executed.ipynb').is_file() else None)), file=sys.stderr)
            raise
        finally:
            status.write_text(json.dumps(record, indent=2) + '\n')
    print('\nRun successful')
    labels.show(('Run', run), ('Commit', commit_summary(run / 'exports')), ('Exports', run / 'exports'))
    return run


def commit_summary(exports: Path) -> str | None:
    """The commit a sealed exports folder was made from, and whether the tree was clean, for the closing lines."""
    git = (read_manifest(exports) or {}).get('git') or {}
    commit = git.get('commit')
    return f"{str(commit)[:7]} ({'clean' if git.get('clean') else 'unclean'})" if commit else None


def refresh_exports(*, input_dir: Path = BASE_DIR / 'data', commentary: bool | None = None,
                    kernel_name: str | None = None, timeout: int = DEFAULT_CELL_TIMEOUT, publication: str | None = None) -> Path:
    """Run one mode and replace the report's exports folder with the result, sealed.

    The run happens in a scratch area, so the exports folder is untouched until the run has
    succeeded and its output is valid: a run that fails before then leaves the earlier files
    exactly as they were, with their manifest marked failed (and the executed notebook beside
    them, in `failed-run/`). Publishing is the one step that changes the folder, so the
    manifest is marked failed just before it, and the run's own manifest (sealed in the scratch
    exports by `run_mode`) is copied in last, once every other file is there. Whether publishing
    raises, is interrupted or is killed, the folder is never `complete` over files that are part
    old and part new. Files the folder holds that the run did not produce are left alone and
    make the manifest `mixed`.
    """
    inputs = resolve_path(input_dir)
    commentary, named = preflight(inputs, commentary, kernel_name, timeout)
    adapter = make_adapter(inputs, timeout, publication_for(publication))
    label = mode_label(adapter, commentary)
    kernel = named or adapter.default_kernel_name
    destination = output_folder(adapter)
    previous = read_manifest(destination)
    (notebook_name,) = [name for _, name in adapter.notebooks_for_mode(label)]
    publishing = False
    print('Run log:', flush=True)
    with tempfile.TemporaryDirectory(prefix='flock-run-') as scratch_name:
        scratch = Path(scratch_name)
        try:
            adapter.prepare_kernel(scratch / 'jupyter')
            ran = adapter.run_mode(label, kernel, scratch)
            validate_artifacts(ran.exports, sealed=True)
            manifest = read_manifest(ran.exports)
            if manifest is None:
                raise RuntimeError('The run did not seal its exports (no manifest.json)')
            (ran.exports / MANIFEST_FILE).unlink()  # it is copied last, below
            # From here the files change. Until the new manifest replaces it, the manifest must
            # not say complete over them, and this marker also covers an interrupt or a kill.
            record_failure(destination, PublishNotFinished(
                'a run was replacing the files and did not finish; they may be part old, part new'))
            publishing = True
            publish_files(ran.exports, destination, previous)
            # Before a manifest is written over the folder, check it against the folder as it is now.
            found = compare_folder(destination, manifest)
            if found.missing or found.changed:  # what was just copied must be what the manifest lists
                raise ValueError('The published files do not match the run\'s manifest: ' + '; '.join(
                    FolderDifferences(found.missing, [], found.changed).problems()[:10]))
            if found.unlisted:  # the folder holds files this run did not produce, so it is not one run's output
                manifest.update(status=MIXED, mixed_reason=f"files this run did not produce: {', '.join(found.unlisted)}")
            write_manifest(destination, manifest)
        except Exception as error:
            record_failure(destination, error)
            executed = scratch / f'{label}-executed' / notebook_name
            if executed.is_file():  # Papermill writes it even when a cell fails
                (destination / FAILED_DIR).mkdir(exist_ok=True)
                shutil.copyfile(executed, destination / FAILED_DIR / 'executed.ipynb')
            if publishing:
                print('Run failed while replacing the exports: they may be part old, part new, and their '
                      f'manifest is marked failed. Run again. Details in {destination / FAILED_DIR}',
                      file=sys.stderr)
            else:
                print(f'Run failed; the earlier exports are unchanged. Details in {destination / FAILED_DIR}',
                      file=sys.stderr)
            raise
    print('\nRun successful')
    labels.show(('Commit', commit_summary(destination)), ('Exports', destination))
    return destination
