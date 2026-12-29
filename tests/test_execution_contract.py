"""Saved-artifact and isolated-run failure contracts, without private inputs."""
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import jupytext
import papermill
import pytest

from flock import runner
from civic_notebook_tools.provenance.input_files import InputFiles
from flock.report_contract import read_declaration_file
from flock.template_snapshot.snapshot_adapter import SnapshotAdapter
from tests.conftest import write_input_sources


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
    with pytest.raises(ValueError, match='outside'):
        runner.execute(input_dir=inputs, output_root=inputs / 'exports', report_id='novi-analysis')
    for name in ('novi/ij/ij_alpr_abuse.csv', 'novi/foia-other/N-example.md'):
        (inputs / name).parent.mkdir(parents=True, exist_ok=True)
        (inputs / name).write_text('synthetic placeholder')
    monkeypatch.setattr(runner.shutil, 'which', lambda _: '/synthetic/pandoc')
    monkeypatch.setattr(runner.KernelSpecManager, 'get_kernel_spec', lambda self, _: SimpleNamespace(argv=['/wrong/python']))
    with pytest.raises(ValueError, match='project Python'):  # an installed kernel named explicitly is checked
        runner.execute(input_dir=inputs, output_root=runs, kernel_name='installed-kernel', report_id='novi-analysis')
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


def test_isolated_run_refuses_a_drifted_environment_before_it_starts(tmp_path, monkeypatch):
    monkeypatch.setattr('civic_notebook_tools.provenance.lockcheck.drift', lambda lock, ignore=(): ['pandas 9.9 is installed, the lock has 2.3'])
    runs = tmp_path / 'runs'
    with pytest.raises(RuntimeError, match='poetry sync'):
        runner.execute(input_dir=tmp_path / 'inputs', output_root=runs, report_id='novi-analysis')
    assert not runs.exists()  # no run directory, no notebook execution


def test_isolated_run_seals_with_the_inputs_it_read(tmp_path, monkeypatch):
    inputs = tmp_path / 'inputs'
    runs = tmp_path / 'runs'
    for name in ('novi/ij/ij_alpr_abuse.csv', 'novi/foia-other/N-example.md'):
        (inputs / name).parent.mkdir(parents=True, exist_ok=True)
        (inputs / name).write_text('placeholder from a non-default input directory')
    write_input_sources(inputs, ('novi/ij/ij_alpr_abuse.csv', 'novi/foia-other/N-example.md'))
    monkeypatch.setattr(runner.shutil, 'which', lambda _: '/synthetic/pandoc')
    monkeypatch.setattr(SnapshotAdapter, 'external_version', lambda self, executable, *args: f'{executable} synthetic')

    def execute_notebook(source, saved, **kwargs):
        # What the notebook does (writes into its output directory), and what Papermill leaves
        # behind: the executed notebook, recording the parameters it was given.
        injected = kwargs['parameters']
        Path(injected['OUTPUT_DIR']).mkdir(parents=True, exist_ok=True)
        InputFiles(injected['INPUT_DIR'], injected['OUTPUT_DIR']).files('novi/ij/*.csv', 'novi/foia-other/*')  # what the notebook reads
        Path(saved).write_text(json.dumps({'cells': [], 'metadata': {'papermill': {'parameters': injected}}}))

    def export_report(self, executed, mirror):
        exports = self.exports_directory(mirror)
        exports.mkdir(parents=True, exist_ok=True)
        (exports / 'Novi_Flock_Analysis.md').write_text('report')

    monkeypatch.setattr(papermill, 'execute_notebook', execute_notebook)
    monkeypatch.setattr(SnapshotAdapter, 'export_report', export_report)
    monkeypatch.setattr(runner, 'validate_artifacts', lambda exports, declaration, **kwargs: None)
    run = runner.execute(input_dir=inputs, output_root=runs, report_id='novi-just-the-facts')
    manifest = json.loads((run / 'exports' / 'manifest.json').read_text())
    assert manifest['parameters'] == {'INCLUDE_COMMENTARY': False, 'REPRODUCE_PUBLICATION': ''}  # novi-just-the-facts changes one setting
    assert manifest['report_id'] == 'novi-just-the-facts'
    expected = hashlib.sha256(b'placeholder from a non-default input directory').hexdigest()
    assert manifest['status'] == 'complete'
    table = manifest['inputs'].pop('input_sources.csv')  # the source table counts as an input
    assert table == hashlib.sha256((inputs / 'input_sources.csv').read_bytes()).hexdigest()
    assert set(manifest['inputs']) == {'novi/ij/ij_alpr_abuse.csv', 'novi/foia-other/N-example.md'}  # what the notebook read
    assert set(manifest['inputs'].values()) == {expected}  # every hash is of the files this run read
    assert sorted(manifest['artifacts']) == ['Novi_Flock_Analysis.md']


def test_the_guides_publication_is_looked_up_unless_the_caller_knows_it(monkeypatch):
    asked = []
    monkeypatch.setattr(runner, 'guide_publication', lambda *args: asked.append(args) or 'file:///live/publication.json')
    assert runner.publication_for('1Known', 'novi-analysis') == '1Known' and asked == []  # a rerun uses the one its run recorded
    assert runner.publication_for('', 'novi-analysis') == '' and asked == []  # "no link" is an answer too
    assert runner.publication_for(None, 'novi-analysis') == 'file:///live/publication.json'
    assert asked and asked[0][2] == 'novi-analysis'
    asked.clear()
    runner.publication_for(None, 'novi-just-the-facts')
    assert asked[0][2] == 'novi-just-the-facts'  # each report has its own publication


def test_a_run_can_be_given_the_publication_its_guide_names(adapter):
    adapter.override_parameter('INCLUDE_COMMENTARY', 'x')
    assert {adapter.run_parameters(label)['INCLUDE_COMMENTARY'] for label in adapter.members} == {'x'}
    with pytest.raises(ValueError, match="name parameters the notebook does not have"):
        adapter.override_parameter('NO_SUCH_PARAMETER', 'x')


def test_every_way_to_run_the_report_gives_a_cell_the_same_default_time():
    """Nothing but the adapter names a default, so a [snapshot] timeout in the config applies to every way to run."""
    import inspect

    from flock.template_snapshot.snapshot_adapter import DEFAULT_CELL_TIMEOUT

    assert DEFAULT_CELL_TIMEOUT == 60
    assert SnapshotAdapter.execution_timeout == DEFAULT_CELL_TIMEOUT
    for function in (runner.execute, runner.refresh_exports):
        assert inspect.signature(function).parameters['timeout'].default is None


def test_a_timeout_in_the_config_is_used_unless_the_command_line_gives_one(tmp_path):
    from tests.test_snapshot_adapter import make_project

    root = make_project(tmp_path / 'project')
    config = root / 'config' / 'reports.toml'
    config.write_text(config.read_text().replace('[snapshot]\n', '[snapshot]\ntimeout = 90\n'))
    assert SnapshotAdapter(root).execution_timeout == 90
    config.write_text(config.read_text().replace('timeout = 90\n', ''))
    assert SnapshotAdapter(root).execution_timeout == 60  # none given: the adapter's default
    config.write_text(config.read_text().replace('[snapshot]\n', '[snapshot]\ntimeout = 0\n'))
    with pytest.raises(ValueError, match='timeout'):
        SnapshotAdapter(root)


def test_a_notebook_that_ended_without_writing_its_report_fails_the_run(tmp_path):
    from flock.template_snapshot.snapshot_adapter import SnapshotAdapter as Adapter
    adapter = Adapter(runner.CODE_DIR)
    mirror = tmp_path / 'mirror'
    exports = adapter.exports_directory(mirror)
    exports.mkdir(parents=True)
    notebook = runner.CODE_DIR / 'novi_flock_data_analysis.py'
    jupytext.write(jupytext.read(notebook), tmp_path / 'executed.ipynb', fmt='ipynb')  # the declaration is in the notebook
    REPORT_FILES = read_declaration_file(notebook).report_files
    with pytest.raises(RuntimeError, match='did not write the report.*interactive_report.write'):
        adapter.export_report(tmp_path / 'executed.ipynb', mirror)
    for name in REPORT_FILES:
        (exports / name).parent.mkdir(parents=True, exist_ok=True)
        (exports / name).write_text('x')
    (exports / REPORT_FILES[0]).write_text('')  # present but empty counts as missing
    with pytest.raises(RuntimeError, match=REPORT_FILES[0]):
        adapter.export_report(tmp_path / 'executed.ipynb', mirror)
    (exports / REPORT_FILES[0]).write_text('x')
    adapter.export_report(tmp_path / 'executed.ipynb', mirror)
