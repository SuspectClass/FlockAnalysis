"""Saved-artifact and isolated-run failure contracts, without private inputs."""
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import jupytext
import nbformat
import papermill
import pytest

from flock import runner
from flock.report_export import validate_saved_execution, write_report
from flock.template_snapshot.snapshot_adapter import SnapshotAdapter


def notebook():
    return nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(
        'value = 1', execution_count=1, outputs=[]
    )])


@pytest.mark.parametrize('problem', ['unexecuted', 'error', 'interrupted'])
def test_export_rejects_incomplete_execution_before_writing(tmp_path, problem):
    nb = notebook()
    if problem == 'unexecuted':
        nb.cells[0].execution_count = None
    elif problem == 'error':
        nb.cells[0].outputs = [nbformat.v4.new_output('error', ename='ValueError', evalue='failure', traceback=[])]
    else:
        nb.metadata.papermill = {'exception': False, 'end_time': None}
    saved = tmp_path / 'executed.ipynb'
    nbformat.write(nb, saved)
    with pytest.raises(ValueError):
        write_report(saved, tmp_path / 'exports')
    assert not (tmp_path / 'exports').exists()


def test_saved_complete_notebook_and_missing_pandoc(tmp_path, monkeypatch):
    nb = notebook()
    validate_saved_execution(nb)
    saved = tmp_path / 'executed.ipynb'
    nbformat.write(nb, saved)
    monkeypatch.setattr('flock.report_export.shutil.which', lambda _: None)
    with pytest.raises(RuntimeError, match='Pandoc'):
        write_report(saved, tmp_path / 'exports')
    assert not (tmp_path / 'exports').exists()


def test_parameter_cell_is_literal_defaults_only():
    nb = jupytext.read(str(runner.CODE_DIR / 'novi_flock_data_analysis.py'))
    cells = [cell for cell in nb.cells if 'parameters' in cell.metadata.get('tags', [])]
    assert len(cells) == 1
    for statement in ast.parse(cells[0].source).body:
        assert isinstance(statement, ast.Assign)
        ast.literal_eval(statement.value)


def test_run_preflight_and_failed_execution_retention(tmp_path, monkeypatch):
    inputs = tmp_path / 'inputs'
    runs = tmp_path / 'runs'
    with pytest.raises(FileNotFoundError, match='Required inputs'):
        runner.execute(input_dir=inputs, output_root=runs)
    assert not runs.exists()
    with pytest.raises(ValueError, match='outside'):
        runner.execute(input_dir=inputs, output_root=inputs / 'exports')
    required = [inputs / path.relative_to(runner.BASE_DIR / 'data') for path in (
        *runner.DATASET_FILES.values(), runner.ROSTER, runner.SUPPLEMENTAL_AGENCY_DATA
    )]
    required += [inputs / 'novi' / 'ij' / name for name in (
        'ij_alpr_abuse.csv', 'ij_flock_matches.csv', 'ij_corrections.csv')]
    required += [inputs / 'novi' / 'foia' / 'N-example.md']
    for path in required:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('synthetic placeholder')
    monkeypatch.setattr(runner.shutil, 'which', lambda _: '/synthetic/pandoc')
    monkeypatch.setattr(runner.KernelSpecManager, 'get_kernel_spec', lambda self, _: SimpleNamespace(argv=['/wrong/python']))
    with pytest.raises(ValueError, match='project Python'):  # an installed kernel named explicitly is checked
        runner.execute(input_dir=inputs, output_root=runs, kernel_name='installed-kernel')
    assert not runs.exists()
    monkeypatch.undo()  # the default run needs no installed kernel: it writes one for itself
    monkeypatch.setattr(runner, 'guide_publication', lambda *args: '')  # undo() also removed the autouse one
    monkeypatch.setattr(runner.shutil, 'which', lambda _: '/synthetic/pandoc')

    def fail_execution(source, saved, **kwargs):
        assert kwargs['parameters']['INCLUDE_COMMENTARY'] is False
        assert Path(source).is_file()
        Path(saved).write_text('retained failure artifact')
        raise RuntimeError('synthetic kernel failure')

    monkeypatch.setattr(papermill, 'execute_notebook', fail_execution)
    with pytest.raises(RuntimeError, match='synthetic kernel failure'):
        runner.execute(input_dir=inputs, output_root=runs, report_id='novi-just-the-facts')
    run, = runs.iterdir()
    assert (run / 'executed.ipynb').read_text() == 'retained failure artifact'
    assert '"status": "failed"' in (run / 'execution.json').read_text()
    assert not (run / 'exports').exists()


def test_parameter_only_papermill_metadata_is_not_an_interrupted_run():
    nb = notebook()
    nb.metadata.papermill = {"parameters": {"INCLUDE_COMMENTARY": True}}
    validate_saved_execution(nb)


def test_isolated_run_refuses_a_drifted_environment_before_it_starts(tmp_path, monkeypatch):
    monkeypatch.setattr('flock.seal.drift', lambda lock: ['pandas 9.9 is installed, the lock has 2.3'])
    runs = tmp_path / 'runs'
    with pytest.raises(RuntimeError, match='poetry sync'):
        runner.execute(input_dir=tmp_path / 'inputs', output_root=runs)
    assert not runs.exists()  # no run directory, no notebook execution


def test_isolated_run_seals_with_the_inputs_it_read(tmp_path, monkeypatch):
    inputs = tmp_path / 'inputs'
    runs = tmp_path / 'runs'
    required = [inputs / path.relative_to(runner.BASE_DIR / 'data') for path in (
        *runner.DATASET_FILES.values(), runner.ROSTER, runner.SUPPLEMENTAL_AGENCY_DATA
    )]
    required += [inputs / 'novi' / 'ij' / name for name in (
        'ij_alpr_abuse.csv', 'ij_flock_matches.csv', 'ij_corrections.csv')]
    required += [inputs / 'novi' / 'foia' / 'N-example.md']
    for path in required:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('placeholder from a non-default input directory')
    monkeypatch.setattr(runner.shutil, 'which', lambda _: '/synthetic/pandoc')
    monkeypatch.setattr(SnapshotAdapter, 'external_version', lambda self, executable, *args: f'{executable} synthetic')

    def execute_notebook(source, saved, **kwargs):
        # What the notebook does (writes into its output directory), and what Papermill leaves
        # behind: the executed notebook, recording the parameters it was given.
        injected = kwargs['parameters']
        Path(injected['OUTPUT_DIR']).mkdir(parents=True, exist_ok=True)
        Path(saved).write_text(json.dumps({'cells': [], 'metadata': {'papermill': {'parameters': injected}}}))

    def export_report(self, executed, mirror):
        exports = self.exports_directory(mirror)
        exports.mkdir(parents=True, exist_ok=True)
        (exports / 'Novi_Flock_Analysis.md').write_text('report')

    monkeypatch.setattr(papermill, 'execute_notebook', execute_notebook)
    monkeypatch.setattr(SnapshotAdapter, 'export_report', export_report)
    monkeypatch.setattr(runner, 'validate_artifacts', lambda exports, **kwargs: None)
    run = runner.execute(input_dir=inputs, output_root=runs, report_id='novi-just-the-facts')
    manifest = json.loads((run / 'exports' / 'manifest.json').read_text())
    assert manifest['parameters'] == {'INCLUDE_COMMENTARY': False, 'REPRODUCE_PUBLICATION': ''}  # novi-just-the-facts changes one setting
    assert manifest['report_id'] == 'novi-just-the-facts'
    expected = hashlib.sha256(b'placeholder from a non-default input directory').hexdigest()
    assert manifest['status'] == 'complete'
    assert 'novi/foia/N-example.md' in manifest['inputs']
    assert set(manifest['inputs'].values()) == {expected}  # every hash is of the files this run read
    assert sorted(manifest['artifacts']) == ['Novi_Flock_Analysis.md']


def test_the_guides_publication_is_looked_up_unless_the_caller_knows_it(monkeypatch):
    asked = []
    monkeypatch.setattr(runner, 'guide_publication', lambda *args: asked.append(args) or 'file:///live/publication.json')
    assert runner.publication_for('1Known') == '1Known' and asked == []  # a rerun uses the one its run recorded
    assert runner.publication_for('') == '' and asked == []  # "no link" is an answer too
    assert runner.publication_for(None) == 'file:///live/publication.json'
    assert asked and asked[0][2] == runner.DEFAULT_REPORT
    asked.clear()
    runner.publication_for(None, 'novi-just-the-facts')
    assert asked[0][2] == 'novi-just-the-facts'  # each report has its own publication


def test_a_run_can_be_given_the_publication_its_guide_names(adapter):
    adapter.override_parameter('INCLUDE_COMMENTARY', 'x')
    assert {adapter.mode_parameters(label)['INCLUDE_COMMENTARY'] for label in adapter.members} == {'x'}
    with pytest.raises(ValueError, match="name parameters the notebook does not have"):
        adapter.override_parameter('NO_SUCH_PARAMETER', 'x')


def test_every_way_to_run_the_report_gives_a_cell_the_same_default_time():
    import inspect

    from flock.template_snapshot.snapshot_adapter import DEFAULT_CELL_TIMEOUT

    assert DEFAULT_CELL_TIMEOUT == 60
    assert SnapshotAdapter.execution_timeout == DEFAULT_CELL_TIMEOUT
    for function in (runner.execute, runner.refresh_exports):
        assert inspect.signature(function).parameters['timeout'].default == DEFAULT_CELL_TIMEOUT
