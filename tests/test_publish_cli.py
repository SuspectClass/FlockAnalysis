"""`build-and-publish` and `reproduce-published`, with the steps they run faked."""
import json

from pathlib import Path
from types import SimpleNamespace

import pytest

from civic_notebook_tools.storage.base import StorageError
from civic_notebook_tools.storage.local import open_for_pull
from flock import publish_cli
from tests.publication_helpers import make_folder


@pytest.fixture
def steps(tmp_path, monkeypatch):
    """A clean checkout whose build, publications commands and rerun only record that they were run."""
    ran: list[str] = []
    codes: dict[str, int] = {}

    def publications(argv):
        name = next(word for word in argv if word in ('push', 'verify', 'pull'))
        ran.append(name)
        if name == 'pull':
            pulled = Path(argv[argv.index('--to') + 1])
            pulled.mkdir(exist_ok=True)
            (pulled / 'manifest.json').write_text(json.dumps({'git': {'commit': 'abc'}}))
            if 'pointer' in codes:
                (pulled / 'publication.json').write_text(json.dumps({'data': {'url': 'data-folder'}}))
        return codes.get(name, 0)

    monkeypatch.setattr(publish_cli.PUBLICATIONS, 'main', publications)
    def data(argv):
        words = argv[argv.index('--report') + 2:]  # after what says which checkout and report
        ran.append(' '.join(['data', *words]) if words[0] == 'push' else 'data pull')
        if words[0] == 'pull':
            Path(argv[argv.index('--to') + 1]).mkdir()
        return codes.get('data', 0)

    monkeypatch.setattr(publish_cli.DATA, 'main', data)
    monkeypatch.setattr(publish_cli.data_cli, 'confirmed', lambda question: not codes.get('declined'))
    monkeypatch.setattr(publish_cli, 'SnapshotAdapter',
                        lambda *args, **kwargs: type('Adapter', (), {'configure_input_dir': lambda self, path: None})())
    monkeypatch.setattr(publish_cli, 'build', lambda report: ran.append(f'execute {report}') or codes.get('execute', 0))
    monkeypatch.setattr(publish_cli.reproduce, 'reproduce',
                        lambda pulled, **kwargs: ran.append('rerun') or codes.get('rerun', 0))
    monkeypatch.setattr(publish_cli, 'git_state', lambda root: {'commit': 'abc', 'clean': True, 'changed_files': []})
    monkeypatch.setattr(publish_cli, 'require_locked_environment', lambda root: None)
    monkeypatch.setattr(publish_cli, 'exports_to_publish', lambda report: tmp_path / 'exports')
    monkeypatch.setattr(publish_cli, 'plan_folder', lambda folder, strict: codes.update(strict=strict))
    monkeypatch.setattr(publish_cli, 'pull_published', lambda location, report, destination: False)
    monkeypatch.setattr(publish_cli, 'warn_shared_data', lambda reports: None)
    return ran, codes


def publish(tmp_path, *options):
    return publish_cli.main(['build-and-publish', '--report', 'novi-analysis', '--to', str(tmp_path / 'out'), *options])


def test_it_builds_then_publishes_then_verifies(tmp_path, steps):
    assert publish(tmp_path, '--no-check-reproduce') == 0
    assert steps[0] == ['execute novi-analysis', 'push', 'verify']


def test_it_reproduces_what_it_pushed_and_removes_the_pulled_copy(tmp_path, steps):
    pulled = tmp_path / 'pulled'
    assert publish(tmp_path, '--dir', str(pulled)) == 0
    assert steps[0] == ['execute novi-analysis', 'push', 'verify', 'pull', 'rerun']
    assert not pulled.exists()


def test_a_rerun_that_differs_keeps_the_pulled_copy(tmp_path, steps):
    steps[1]['rerun'] = 1
    pulled = tmp_path / 'pulled'
    assert publish(tmp_path, '--dir', str(pulled)) == 1
    assert pulled.exists()


def test_only_the_files_that_would_be_sent_are_compared(tmp_path):
    exports = make_folder(tmp_path / 'exports', {'figures/map.png': b'map'})
    (exports / '.DS_Store').write_text('Finder')
    (exports / 'notes.txt').write_text('added after the run')
    copied = publish_cli.as_published(exports, tmp_path / 'to-publish')
    assert sorted(path.relative_to(copied).as_posix() for path in copied.rglob('*') if path.is_file()) == [
        'figures/map.png', 'manifest.json']


def test_a_failed_build_publishes_nothing(tmp_path, steps):
    steps[1]['execute'] = 1
    assert publish(tmp_path) == 1
    assert steps[0] == ['execute novi-analysis']


def test_a_dry_run_runs_no_step(tmp_path, steps):
    assert publish(tmp_path, '--dry-run') == 0
    assert steps[0] == []


def test_an_unclean_tree_is_refused_before_the_build(tmp_path, steps, monkeypatch):
    monkeypatch.setattr(publish_cli, 'git_state',
                        lambda root: {'commit': 'abc', 'clean': False, 'changed_files': ['notebook.py']})
    assert publish(tmp_path) == 2
    assert steps[0] == []


@pytest.fixture
def with_data(tmp_path, monkeypatch):
    """The location names a data location."""
    where = publish_cli.Location(str(tmp_path / 'out'), 'update', 'shared', 'shared-data', 'novi-analysis')
    monkeypatch.setattr(publish_cli, 'locate', lambda command, report, choice: ('novi-analysis', 'shared', where))


def test_the_input_data_is_published_before_the_report(tmp_path, steps, with_data):
    assert publish(tmp_path, '--no-check-reproduce', '--yes') == 0
    assert steps[0] == ['execute novi-analysis', 'data push --to shared-data --yes', 'push', 'verify']


def test_data_that_is_not_published_stops_the_report_push(tmp_path, steps, with_data):
    steps[1]['data'] = 1
    assert publish(tmp_path) == 1
    assert steps[0] == ['execute novi-analysis', 'data push --to shared-data']


def test_the_rerun_uses_the_published_data_and_removes_it(tmp_path, steps):
    steps[1]['pointer'] = 1
    pulled = tmp_path / 'pulled'
    assert publish(tmp_path, '--dir', str(pulled)) == 0
    assert steps[0][-3:] == ['pull', 'data pull', 'rerun']
    assert not pulled.exists() and not (tmp_path / 'pulled-data').exists()


def test_data_that_cannot_be_downloaded_is_not_replaced_by_local_data(tmp_path, steps):
    steps[1].update(pointer=1, data=1)
    assert publish(tmp_path, '--dir', str(tmp_path / 'pulled')) == 1
    assert 'rerun' not in steps[0]


@pytest.fixture
def comparison(tmp_path, steps, monkeypatch):
    """Something is published; comparing finds the files in `differences` and the provenance in `changed`."""
    found = SimpleNamespace(differences=[], changed=[])

    def compare(published, candidate, review):
        steps[0].append('compare')
        rows = [SimpleNamespace(name=name, same=False) for name in found.changed]
        return SimpleNamespace(differences=found.differences, provenance=rows)

    monkeypatch.setattr(publish_cli, 'BASE_DIR', tmp_path)
    monkeypatch.setattr(publish_cli, 'pull_published', lambda location, report, destination: True)
    monkeypatch.setattr(publish_cli, 'compare_exports', compare)
    monkeypatch.setattr(publish_cli, 'as_published', lambda folder, destination: destination)
    monkeypatch.setattr(publish_cli, 'comparison_text', lambda *args, **kwargs: 'compared')
    return found


RERUN = ['verify', 'pull', 'rerun']


def test_by_default_it_compares_pushes_strictly_and_reruns(tmp_path, steps, comparison):
    comparison.differences.append('report.docx')
    assert publish(tmp_path) == 0
    assert steps[0] == ['execute novi-analysis', 'compare', 'push', *RERUN]
    assert steps[1]['strict'] is True


def test_each_check_can_be_turned_off(tmp_path, steps, comparison):
    assert publish(tmp_path, '--no-compare-published', '--no-check-reproduce', '--allow-extra-files') == 0
    assert steps[0] == ['execute novi-analysis', 'push', 'verify']
    assert steps[1]['strict'] is False


def test_nothing_changed_pushes_nothing_but_still_reruns(tmp_path, steps, comparison, with_data):
    assert publish(tmp_path) == 0
    assert steps[0] == ['execute novi-analysis', 'compare', *RERUN]


def test_yes_publishes_although_nothing_changed(tmp_path, steps, comparison):
    assert publish(tmp_path, '--yes') == 0
    assert steps[0] == ['execute novi-analysis', 'compare', 'push', *RERUN]


@pytest.mark.parametrize('declined, pushed', [(0, ['push']), (1, [])])
def test_identical_files_made_from_something_else_are_asked_about(tmp_path, steps, comparison, declined, pushed):
    comparison.changed.append('code commit')
    steps[1]['declined'] = declined
    assert publish(tmp_path) == 0
    assert steps[0] == ['execute novi-analysis', 'compare', *pushed, *RERUN]


def test_declining_a_difference_publishes_nothing(tmp_path, steps, comparison):
    comparison.differences.append('report.docx')
    steps[1]['declined'] = 1
    assert publish(tmp_path) == 1
    assert steps[0] == ['execute novi-analysis', 'compare']


def test_extra_files_are_refused_before_anything_is_published(tmp_path, steps, comparison, with_data, monkeypatch):
    def refuse(folder, strict):
        raise StorageError('Files in the folder are not in the manifest')

    monkeypatch.setattr(publish_cli, 'plan_folder', refuse)
    assert publish(tmp_path) == 2
    assert steps[0] == ['execute novi-analysis']


@pytest.mark.parametrize('held, options, declined, code, pushed', [
    (True, [], 1, 0, ['push']),
    (False, [], 0, 0, ['push']),
    (False, [], 1, 1, []),
    (False, ['--yes'], 1, 0, ['push']),
])
def test_without_a_data_push_the_published_data_is_checked(tmp_path, steps, with_data, monkeypatch, held, options,
                                                           declined, code, pushed):
    def matching(storage, inputs):
        if not held:
            raise publish_cli.PublishError('No version of the published data matches')

    monkeypatch.setattr(publish_cli, 'sealed_manifest', lambda folder: {'inputs': {}})
    monkeypatch.setattr(publish_cli, 'load_locations', lambda config: {})
    monkeypatch.setattr(publish_cli, 'data_location', lambda *args: None)
    monkeypatch.setattr(publish_cli, 'open_for_pull', lambda *args, **kwargs: (None, ''))
    monkeypatch.setattr(publish_cli, 'version_matching', matching)
    steps[1]['declined'] = declined
    assert publish(tmp_path, '--no-push-data', '--no-check-reproduce', *options) == code
    assert steps[0] == ['execute novi-analysis', *pushed, *(['verify'] if pushed else [])]


def test_an_unpublished_folder_is_told_apart_from_a_failure(tmp_path):
    with pytest.raises(publish_cli.NothingPublished):
        open_for_pull(str(tmp_path), 'update', tmp_path, 'novi-analysis')


@pytest.fixture
def reports(tmp_path, steps, monkeypatch):
    """Three reports; `draft` has no guide location."""
    destinations = {'one': 'one-out', 'two': 'two-out', 'draft': None}
    monkeypatch.setattr(publish_cli, 'report_ids', lambda: list(destinations))
    monkeypatch.setattr(publish_cli, 'guide_location', lambda config, report: destinations[report])
    monkeypatch.setattr(publish_cli, 'locate', lambda command, report, choice: (
        report, choice, publish_cli.Location(str(tmp_path / str(choice)), 'update', choice, None, report)))
    return destinations


def run_all(*options):
    return publish_cli.main(['build-and-publish', '--no-check-reproduce', '--no-compare-published', *options])


def test_all_does_each_report_that_has_a_guide_location_one_at_a_time(steps, reports, capsys):
    assert run_all('--all') == 0
    assert steps[0] == ['execute one', 'push', 'verify', 'execute two', 'push', 'verify']
    assert 'skipping draft' in capsys.readouterr().out


def test_reports_can_be_left_out_or_named(steps, reports):
    assert run_all('--all', '--skip-report', 'one') == 0
    assert run_all('--report', 'two', '--report', 'one') == 0
    assert [step for step in steps[0] if step.startswith('execute')] == ['execute two', 'execute two', 'execute one']


@pytest.mark.parametrize('options, command', [
    (['--all', '--yes'], '--all --skip-report one --no-compare-published --no-check-reproduce --yes'),
    (['--report', 'one', '--report', 'two'], '--report two --no-compare-published --no-check-reproduce'),
])
def test_a_failure_says_how_to_continue(steps, reports, capsys, monkeypatch, options, command):
    monkeypatch.setattr(publish_cli, 'build',
                        lambda report: steps[0].append(f'execute {report}') or int(report == 'two'))
    assert run_all(*options) == 1
    message = capsys.readouterr().err
    assert 'Finished: one. Not finished: two.' in message
    assert f'poetry run poe build-and-publish {command}\n' in message


@pytest.mark.parametrize('options', [
    ['--all', '--report', 'one'],
    ['--all', '--to', 'elsewhere'],
    ['--skip-report', 'one'],
    ['--report', 'one', '--report', 'draft'],
    ['--all', '--skip-report', 'typo'],
])
def test_options_that_do_not_fit_are_refused_before_anything_runs(steps, reports, options):
    assert run_all(*options) == 2
    assert steps[0] == []


def test_reports_sharing_a_data_location_are_warned_about(monkeypatch, capsys):
    monkeypatch.setattr(publish_cli, 'report_ids', lambda: ['one', 'two'])
    monkeypatch.setattr(publish_cli, 'guide_location', lambda config, report: report)
    monkeypatch.setattr(publish_cli, 'load_locations', lambda config: {
        name: SimpleNamespace(data='shared-data') for name in ('one', 'two')})
    publish_cli.warn_shared_data(['one'])
    assert 'one and two publish their input data to the same location, shared-data' in capsys.readouterr().err
