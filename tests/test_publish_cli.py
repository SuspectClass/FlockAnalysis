"""`build-and-publish` and `reproduce-published`, with the steps they run faked."""
import json

from types import SimpleNamespace

import pytest

from flock import publish_cli
from flock.storage.local import open_for_pull


@pytest.fixture
def steps(tmp_path, monkeypatch):
    """A clean checkout whose build, publications commands and rerun only record that they were run."""
    ran: list[str] = []
    codes: dict[str, int] = {}

    def publications(argv):
        name = next(word for word in argv if word in ('push', 'verify', 'pull'))
        ran.append(name)
        if name == 'pull':
            pulled = tmp_path / 'pulled'
            pulled.mkdir(exist_ok=True)
            (pulled / 'manifest.json').write_text(json.dumps({'git': {'commit': 'abc'}}))
            if 'pointer' in codes:
                (pulled / 'publication.json').write_text(json.dumps({'data': {'url': 'data-folder'}}))
        return codes.get(name, 0)

    monkeypatch.setattr(publish_cli.publications_cli, 'main', publications)
    def data(argv):
        ran.append(' '.join(['data', *argv[2:]]) if argv[2] == 'push' else 'data pull')
        if argv[2] == 'pull':
            (tmp_path / 'pulled-data').mkdir()
        return codes.get('data', 0)

    monkeypatch.setattr(publish_cli.data_cli, 'main', data)
    monkeypatch.setattr(publish_cli.data_cli, 'confirmed', lambda question: not codes.get('declined'))
    monkeypatch.setattr(publish_cli, 'SnapshotAdapter',
                        lambda *args, **kwargs: type('Adapter', (), {'configure_input_dir': lambda self, path: None})())
    monkeypatch.setattr(publish_cli, 'build', lambda report: ran.append(f'execute {report}') or codes.get('execute', 0))
    monkeypatch.setattr(publish_cli.reproduce, 'reproduce',
                        lambda pulled, **kwargs: ran.append('rerun') or codes.get('rerun', 0))
    monkeypatch.setattr(publish_cli, 'git_state', lambda root: {'commit': 'abc', 'clean': True, 'changed_files': []})
    monkeypatch.setattr(publish_cli, 'require_locked_environment', lambda root: None)
    return ran, codes


def publish(tmp_path, *options):
    return publish_cli.main(['build-and-publish', '--report', 'novi-analysis', '--to', str(tmp_path / 'out'), *options])


def test_it_builds_then_publishes_then_verifies(tmp_path, steps):
    assert publish(tmp_path) == 0
    assert steps[0] == ['execute novi-analysis', 'push', 'verify']


def test_it_reproduces_what_it_pushed_and_removes_the_pulled_copy(tmp_path, steps):
    pulled = tmp_path / 'pulled'
    assert publish(tmp_path, '--check-reproduce', '--dir', str(pulled)) == 0
    assert steps[0] == ['execute novi-analysis', 'push', 'verify', 'pull', 'rerun']
    assert not pulled.exists()


def test_a_rerun_that_differs_keeps_the_pulled_copy(tmp_path, steps):
    steps[1]['rerun'] = 1
    pulled = tmp_path / 'pulled'
    assert publish(tmp_path, '--check-reproduce', '--dir', str(pulled)) == 1
    assert pulled.exists()


def test_a_failed_build_publishes_nothing(tmp_path, steps):
    steps[1]['execute'] = 1
    assert publish(tmp_path) == 1
    assert steps[0] == ['execute novi-analysis']


def test_a_dry_run_runs_no_step(tmp_path, steps):
    assert publish(tmp_path, '--dry-run', '--check-reproduce') == 0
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
    assert publish(tmp_path, '--yes') == 0
    assert steps[0] == ['execute novi-analysis', 'data push --to shared-data --yes', 'push', 'verify']


def test_data_that_is_not_published_stops_the_report_push(tmp_path, steps, with_data):
    steps[1]['data'] = 1
    assert publish(tmp_path) == 1
    assert steps[0] == ['execute novi-analysis', 'data push --to shared-data']


def test_the_rerun_uses_the_published_data_and_removes_it(tmp_path, steps):
    steps[1]['pointer'] = 1
    pulled = tmp_path / 'pulled'
    assert publish(tmp_path, '--check-reproduce', '--dir', str(pulled)) == 0
    assert steps[0][-3:] == ['pull', 'data pull', 'rerun']
    assert not pulled.exists() and not (tmp_path / 'pulled-data').exists()


def test_data_that_cannot_be_downloaded_is_not_replaced_by_local_data(tmp_path, steps):
    steps[1].update(pointer=1, data=1)
    assert publish(tmp_path, '--check-reproduce', '--dir', str(tmp_path / 'pulled')) == 1
    assert 'rerun' not in steps[0]


@pytest.fixture
def comparison(tmp_path, steps, monkeypatch):
    """Something is published, and comparing with it finds the files in the returned list."""
    differences: list[str] = []
    monkeypatch.setattr(publish_cli, 'BASE_DIR', tmp_path)
    monkeypatch.setattr(publish_cli.publications_cli, 'default_source', lambda exports, report: tmp_path / 'exports')
    monkeypatch.setattr(publish_cli, 'pull_published', lambda location, report, destination: True)
    monkeypatch.setattr(publish_cli, 'compare_exports',
                        lambda published, candidate, review: steps[0].append('compare')
                        or SimpleNamespace(differences=differences))
    monkeypatch.setattr(publish_cli, 'comparison_text', lambda *args, **kwargs: 'compared')
    return differences


def test_identical_files_are_published_after_the_comparison(tmp_path, steps, comparison):
    assert publish(tmp_path, '--compare-published') == 0
    assert steps[0] == ['execute novi-analysis', 'compare', 'push', 'verify']


def test_declining_a_difference_publishes_nothing(tmp_path, steps, comparison):
    comparison.append('report.docx')
    steps[1]['declined'] = 1
    assert publish(tmp_path, '--compare-published') == 1
    assert steps[0] == ['execute novi-analysis', 'compare']


def test_an_empty_location_has_nothing_to_compare(tmp_path, steps, comparison, monkeypatch):
    monkeypatch.setattr(publish_cli, 'pull_published', lambda location, report, destination: False)
    assert publish(tmp_path, '--compare-published') == 0
    assert steps[0] == ['execute novi-analysis', 'push', 'verify']


def test_an_unpublished_folder_is_told_apart_from_a_failure(tmp_path):
    with pytest.raises(publish_cli.NothingPublished):
        open_for_pull(str(tmp_path), 'update', tmp_path, 'novi-analysis')


def test_yes_goes_on_past_a_difference(tmp_path, steps, comparison):
    comparison.append('report.docx')
    steps[1]['declined'] = 1
    assert publish(tmp_path, '--compare-published', '--yes') == 0
    assert steps[0] == ['execute novi-analysis', 'compare', 'push', 'verify']
