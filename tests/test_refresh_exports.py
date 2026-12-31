"""Refreshing the report's own exports folder: replaced only after a run succeeds."""
import json
from pathlib import Path
from types import SimpleNamespace

import papermill
import pytest

from civic_notebook_tools.provenance.input_files import InputFiles
from civic_notebook_tools.runner import runner as library_runner
from flock import runner
from flock.snapshot_adapter import SnapshotAdapter
from tests.conftest import write_input_sources


def synthetic_inputs(root):
    names = ('novi/ij/ij_alpr_abuse.csv', 'novi/foia-other/N-example.md')
    for name in names:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text('synthetic input')
    write_input_sources(root, names)
    return root


@pytest.fixture
def fake_run(tmp_path, monkeypatch):
    """A refresh whose notebook and export step are stubs, writing into a temporary exports folder."""
    inputs = synthetic_inputs(tmp_path / 'inputs')
    exports = tmp_path / 'exports'
    monkeypatch.setattr(runner.shutil, 'which', lambda _: '/synthetic/pandoc')
    monkeypatch.setattr(SnapshotAdapter, 'external_version', lambda self, executable, *args: f'{executable} synthetic')
    monkeypatch.setattr(runner.ProjectRunner, 'output_directory', lambda self, report, output_root=None: exports)
    state = SimpleNamespace(inputs=inputs, exports=exports, fail_in_notebook=False, invalid_output=False)

    def execute_notebook(source, saved, **kwargs):
        injected = kwargs['parameters']
        Path(saved).write_text(json.dumps({'cells': [], 'metadata': {'papermill': {'parameters': injected}}}))
        if state.fail_in_notebook:
            raise RuntimeError('synthetic kernel failure')
        Path(injected['OUTPUT_DIR']).mkdir(parents=True, exist_ok=True)  # the notebook writes its tables here
        InputFiles(injected['INPUT_DIR'], injected['OUTPUT_DIR']).files('novi/ij/*.csv')  # and says which inputs it read

    def export_report(self, executed, mirror):
        (self.exports_directory(mirror) / 'Novi_Flock_Analysis.md').write_text('new report')

    def validate(directory, declaration, **kwargs):
        if state.invalid_output:
            raise ValueError('synthetic invalid output')

    monkeypatch.setattr(papermill, 'execute_notebook', execute_notebook)
    monkeypatch.setattr(SnapshotAdapter, 'export_report', export_report)
    monkeypatch.setattr(runner, 'validate_artifacts', validate)
    return state


def refresh_exports(inputs, report_id):
    """As `poe execute`: run one report into its own exports folder."""
    return runner.ProjectRunner(runner.CODE_DIR).execute(report_id, input_root=inputs)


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
    refresh_exports(fake_run.inputs, 'novi-just-the-facts')
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'new report'
    assert not (fake_run.exports / 'stale.tsv').exists()  # listed by the earlier manifest, not produced now
    manifest = json.loads((fake_run.exports / 'manifest.json').read_text())
    assert manifest['parameters'] == {'INCLUDE_COMMENTARY': False, 'REPRODUCE_PUBLICATION': ''}
    assert sorted(manifest['artifacts']) == ['Novi_Flock_Analysis.md']
    assert manifest['status'] == 'mixed' and 'mine.txt' in manifest['mixed_reason']  # the extra file is left alone


def test_a_refresh_with_nothing_else_in_the_folder_is_complete(fake_run):
    refresh_exports(fake_run.inputs, 'novi-analysis')
    manifest = json.loads((fake_run.exports / 'manifest.json').read_text())
    assert manifest['status'] == 'complete' and 'mixed_reason' not in manifest


def test_a_failed_refresh_leaves_the_earlier_files_untouched_and_marks_the_manifest_failed(fake_run):
    earlier_sealed_exports(fake_run.exports)
    fake_run.fail_in_notebook = True
    with pytest.raises(RuntimeError, match='synthetic kernel failure'):
        refresh_exports(fake_run.inputs, 'novi-analysis')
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
        refresh_exports(fake_run.inputs, 'novi-analysis')
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'old report'
    assert json.loads((fake_run.exports / 'manifest.json').read_text())['status'] == 'failed'


def manifest_of(fake_run):
    return json.loads((fake_run.exports / 'manifest.json').read_text())


def test_the_manifest_is_not_complete_while_the_files_are_being_replaced(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)
    real_publish = library_runner.publish_files
    seen = {}

    def watching(produced_dir, destination, previous):
        seen['status'] = manifest_of(fake_run)['status']
        seen['failure'] = manifest_of(fake_run)['failure']['error_type']
        return real_publish(produced_dir, destination, previous)

    monkeypatch.setattr(library_runner, 'publish_files', watching)
    refresh_exports(fake_run.inputs, 'novi-analysis')
    assert seen == {'status': 'failed', 'failure': 'PublishNotFinished'}
    assert manifest_of(fake_run)['status'] == 'complete'  # the seal replaced the marker


def test_a_failure_writing_the_new_manifest_does_not_leave_a_complete_one(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)

    real_write = library_runner.write_manifest

    def failing_write(directory, manifest):
        if manifest['status'] != 'failed':  # the run's own manifest; the markers are still written
            raise OSError('synthetic write failure')
        real_write(directory, manifest)

    monkeypatch.setattr(library_runner, 'write_manifest', failing_write)  # the last step, after the files are copied
    with pytest.raises(OSError, match='synthetic write failure'):
        refresh_exports(fake_run.inputs, 'novi-analysis')
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'new report'  # publishing had happened
    manifest = manifest_of(fake_run)
    assert manifest['status'] == 'failed' and manifest['failure']['message'] == 'synthetic write failure'


def test_an_error_while_sealing_stops_the_run_before_anything_is_published(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)

    def failing_seal(adapter, label, exports, **kwargs):
        raise RuntimeError('synthetic seal failure')

    monkeypatch.setattr(SnapshotAdapter, 'seal', failing_seal)
    with pytest.raises(RuntimeError, match='synthetic seal failure'):
        refresh_exports(fake_run.inputs, 'novi-analysis')
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'old report'  # untouched
    assert manifest_of(fake_run)['status'] == 'failed'


def test_a_failure_while_publishing_is_recorded(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)

    def partway(produced_dir, destination, previous):
        (destination / 'Novi_Flock_Analysis.md').write_text('half written')
        raise OSError('disk full')

    monkeypatch.setattr(library_runner, 'publish_files', partway)
    with pytest.raises(OSError, match='disk full'):
        refresh_exports(fake_run.inputs, 'novi-analysis')
    manifest = manifest_of(fake_run)
    assert manifest['status'] == 'failed' and manifest['failure']['error_type'] == 'OSError'


def test_a_kill_while_publishing_leaves_the_failed_marker(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)

    def interrupted(produced_dir, destination, previous):
        (destination / 'Novi_Flock_Analysis.md').write_text('half written')
        raise KeyboardInterrupt  # not an Exception: nothing after it, such as a handler, runs

    monkeypatch.setattr(library_runner, 'publish_files', interrupted)
    with pytest.raises(KeyboardInterrupt):
        refresh_exports(fake_run.inputs, 'novi-analysis')
    manifest = manifest_of(fake_run)
    assert manifest['status'] == 'failed' and manifest['failure']['error_type'] == 'PublishNotFinished'
    assert 'part old, part new' in manifest['failure']['message']


def test_a_manifest_is_not_written_over_files_that_do_not_match_it(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)
    real_publish = library_runner.publish_files

    def publish_then_corrupt(produced_dir, destination, previous):
        produced = real_publish(produced_dir, destination, previous)
        (destination / 'Novi_Flock_Analysis.md').write_text('changed after it was copied')
        return produced

    monkeypatch.setattr(library_runner, 'publish_files', publish_then_corrupt)
    with pytest.raises(ValueError, match='do not match the run.s manifest.*changed since it was hashed'):
        refresh_exports(fake_run.inputs, 'novi-analysis')
    manifest = manifest_of(fake_run)
    assert manifest['status'] == 'failed'  # not the complete manifest the run sealed


def test_a_run_whose_exports_did_not_start_empty_is_refused_not_called_complete(fake_run, monkeypatch):
    earlier_sealed_exports(fake_run.exports)
    real_mirror = SnapshotAdapter.make_mirror

    def stale_mirror(self, root):  # an adapter whose mirror is a copy of a project that already has exports
        mirror = real_mirror(self, root)
        exports = self.exports_directory(mirror)
        exports.mkdir(parents=True)
        (exports / 'stale.tsv').write_text('left there by something else')
        return mirror

    monkeypatch.setattr(SnapshotAdapter, 'make_mirror', stale_mirror)
    with pytest.raises(FileExistsError, match='must be empty before a run, but hold: stale.tsv'):
        refresh_exports(fake_run.inputs, 'novi-analysis')
    assert (fake_run.exports / 'Novi_Flock_Analysis.md').read_text() == 'old report'  # nothing was published


def test_a_successful_refresh_clears_an_earlier_failure(fake_run):
    earlier_sealed_exports(fake_run.exports)
    fake_run.fail_in_notebook = True
    with pytest.raises(RuntimeError):
        refresh_exports(fake_run.inputs, 'novi-analysis')
    fake_run.fail_in_notebook = False
    refresh_exports(fake_run.inputs, 'novi-analysis')
    manifest = json.loads((fake_run.exports / 'manifest.json').read_text())
    assert manifest['status'] == 'complete' and 'failure' not in manifest
    assert not (fake_run.exports / 'failed-run').exists()
