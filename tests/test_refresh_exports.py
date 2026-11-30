"""Refreshing the report's own exports folder: replaced only after a run succeeds."""
import json
from pathlib import Path
from types import SimpleNamespace

import papermill
import pytest

from flock import runner
from flock.template_snapshot.snapshot_adapter import SnapshotAdapter


def synthetic_inputs(root):
    required = [root / path.relative_to(runner.BASE_DIR / 'data') for path in (
        *runner.DATASET_FILES.values(), runner.ROSTER, runner.SUPPLEMENTAL_AGENCY_DATA
    )]
    required += [root / 'derived' / 'misuse_notebook_input.csv',
                 root / 'ij_alpr_abuse_all_2026_10_27.csv', root / 'novi' / 'foia' / 'N-example.md']
    for path in required:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('synthetic input')
    return root


@pytest.fixture
def fake_run(tmp_path, monkeypatch):
    """A refresh whose notebook and export step are stubs, writing into a temporary exports folder."""
    inputs = synthetic_inputs(tmp_path / 'inputs')
    exports = tmp_path / 'exports'
    monkeypatch.setattr(runner.shutil, 'which', lambda _: '/synthetic/pandoc')
    monkeypatch.setattr(runner, 'output_folder', lambda adapter, output_dir: exports)
    state = SimpleNamespace(inputs=inputs, exports=exports, fail_in_notebook=False, invalid_output=False)

    def execute_notebook(source, saved, **kwargs):
        injected = kwargs['parameters']
        Path(saved).write_text(json.dumps({'cells': [], 'metadata': {'papermill': {'parameters': injected}}}))
        if state.fail_in_notebook:
            raise RuntimeError('synthetic kernel failure')
        Path(injected['OUTPUT_DIR']).mkdir(parents=True, exist_ok=True)
        (Path(injected['OUTPUT_DIR']) / 'run_manifest.json').write_text(
            json.dumps({'parameters': {'INCLUDE_COMMENTARY': injected['INCLUDE_COMMENTARY']}}))

    def export_report(self, executed, mirror):
        (self.exports_directory(mirror) / 'Novi_Flock_Analysis.md').write_text('new report')

    def validate(directory):
        if state.invalid_output:
            raise ValueError('synthetic invalid output')

    monkeypatch.setattr(papermill, 'execute_notebook', execute_notebook)
    monkeypatch.setattr(SnapshotAdapter, 'export_report', export_report)
    monkeypatch.setattr(runner, 'validate_artifacts', validate)
    return state


def earlier_sealed_exports(folder):
    """What an earlier successful run left: a report, a stale file it listed, and a manifest."""
    folder.mkdir(parents=True)
    (folder / 'Novi_Flock_Analysis.md').write_text('old report')
    (folder / 'stale.tsv').write_text('left over from the earlier run')
    (folder / 'manifest.json').write_text(json.dumps({
        'schema_version': 3, 'kind': 'run', 'status': 'complete',
        'artifacts': {'Novi_Flock_Analysis.md': 'x', 'stale.tsv': 'y'}}))


def test_refresh_replaces_the_earlier_exports_and_seals_them(fake_run):
    earlier_sealed_exports(fake_run.exports)
    (fake_run.exports / 'mine.txt').write_text('written by something else')
    runner.refresh_exports(input_dir=fake_run.inputs, commentary=False)
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'new report'
    assert not (fake_run.exports / 'stale.tsv').exists()  # listed by the earlier manifest, not produced now
    manifest = json.loads((fake_run.exports / 'manifest.json').read_text())
    assert manifest['parameters'] == {'INCLUDE_COMMENTARY': False}
    assert sorted(manifest['artifacts']) == ['Novi_Flock_Analysis.md', 'run_manifest.json']
    assert manifest['status'] == 'mixed' and 'mine.txt' in manifest['mixed_reason']  # the extra file is left alone


def test_a_refresh_with_nothing_else_in_the_folder_is_complete(fake_run):
    runner.refresh_exports(input_dir=fake_run.inputs)
    manifest = json.loads((fake_run.exports / 'manifest.json').read_text())
    assert manifest['status'] == 'complete' and 'mixed_reason' not in manifest


def test_a_failed_refresh_leaves_the_earlier_files_untouched_and_marks_the_manifest_failed(fake_run):
    earlier_sealed_exports(fake_run.exports)
    fake_run.fail_in_notebook = True
    with pytest.raises(RuntimeError, match='synthetic kernel failure'):
        runner.refresh_exports(input_dir=fake_run.inputs)
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'old report'
    assert (fake_run.exports / 'stale.tsv').exists()
    manifest = json.loads((fake_run.exports / 'manifest.json').read_text())
    assert manifest['status'] == 'failed' and manifest['failure']['error_type'] == 'RuntimeError'
    assert 'Novi_Flock_Analysis.md' in manifest['artifacts']  # the earlier manifest is kept
    assert (fake_run.exports / 'failed-run' / 'executed.ipynb').is_file()


def test_output_that_fails_validation_is_not_published(fake_run):
    earlier_sealed_exports(fake_run.exports)
    fake_run.invalid_output = True
    with pytest.raises(ValueError, match='synthetic invalid output'):
        runner.refresh_exports(input_dir=fake_run.inputs)
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'old report'
    assert json.loads((fake_run.exports / 'manifest.json').read_text())['status'] == 'failed'


def manifest_of(fake_run):
    return json.loads((fake_run.exports / 'manifest.json').read_text())


def test_the_manifest_is_not_complete_while_the_files_are_being_replaced(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)
    real_publish = runner.publish_files
    seen = {}

    def watching(produced_dir, destination, previous):
        seen['status'] = manifest_of(fake_run)['status']
        seen['failure'] = manifest_of(fake_run)['failure']['error_type']
        return real_publish(produced_dir, destination, previous)

    monkeypatch.setattr(runner, 'publish_files', watching)
    runner.refresh_exports(input_dir=fake_run.inputs)
    assert seen == {'status': 'failed', 'failure': 'PublishNotFinished'}
    assert manifest_of(fake_run)['status'] == 'complete'  # the seal replaced the marker


def test_a_seal_that_fails_after_publishing_does_not_leave_a_complete_manifest(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)

    def failing_seal(**kwargs):
        raise ValueError('synthetic seal failure')

    monkeypatch.setattr(runner, 'seal', failing_seal)
    with pytest.raises(ValueError, match='synthetic seal failure'):
        runner.refresh_exports(input_dir=fake_run.inputs)
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'new report'  # publishing had happened
    manifest = manifest_of(fake_run)
    assert manifest['status'] == 'failed' and manifest['failure']['message'] == 'synthetic seal failure'


def test_a_failure_while_publishing_is_recorded(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)

    def partway(produced_dir, destination, previous):
        (destination / 'Novi_Flock_Analysis.md').write_text('half written')
        raise OSError('disk full')

    monkeypatch.setattr(runner, 'publish_files', partway)
    with pytest.raises(OSError, match='disk full'):
        runner.refresh_exports(input_dir=fake_run.inputs)
    manifest = manifest_of(fake_run)
    assert manifest['status'] == 'failed' and manifest['failure']['error_type'] == 'OSError'


def test_a_kill_while_publishing_leaves_the_failed_marker(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)

    def interrupted(produced_dir, destination, previous):
        (destination / 'Novi_Flock_Analysis.md').write_text('half written')
        raise KeyboardInterrupt  # not an Exception: nothing after it, such as a handler, runs

    monkeypatch.setattr(runner, 'publish_files', interrupted)
    with pytest.raises(KeyboardInterrupt):
        runner.refresh_exports(input_dir=fake_run.inputs)
    manifest = manifest_of(fake_run)
    assert manifest['status'] == 'failed' and manifest['failure']['error_type'] == 'PublishNotFinished'
    assert 'part old, part new' in manifest['failure']['message']


def test_a_successful_refresh_clears_an_earlier_failure(fake_run):
    earlier_sealed_exports(fake_run.exports)
    fake_run.fail_in_notebook = True
    with pytest.raises(RuntimeError):
        runner.refresh_exports(input_dir=fake_run.inputs)
    fake_run.fail_in_notebook = False
    runner.refresh_exports(input_dir=fake_run.inputs)
    manifest = json.loads((fake_run.exports / 'manifest.json').read_text())
    assert manifest['status'] == 'complete' and 'failure' not in manifest
    assert not (fake_run.exports / 'failed-run').exists()
