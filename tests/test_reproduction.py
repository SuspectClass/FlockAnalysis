"""What FlockData adds to the library's compare, reproduce and publish commands: how a report is run for them."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from civic_notebook_tools.provenance.run_manifest import write_manifest
from civic_notebook_tools.reproduction import reproduce
from flock import runner
from civic_notebook_tools.reproduction.publish_cli import Publisher
from flock.commands import REPRODUCTION
from flock.publishing import PUBLISHING

COMMIT = "a" * 40
LOCK = "L" * 64


def manifest(**changes) -> dict:
    return {"kind": "run", "status": "complete", "run_id": "r1", "parameters": {"INCLUDE_COMMENTARY": True},
            "git": {"commit": COMMIT, "clean": True}, "lock_sha256": LOCK, "python": "3.14.7 (main)",
            "pandoc": "pandoc 3.1", "inputs": {}, "artifacts": {}, "report_id": "demo",
            "report_config": "config/reports.toml", "schema_version": 3, **changes}


def make_folder(root: Path, text: str = "hello", **changes) -> Path:
    root.mkdir(parents=True)
    (root / "report.md").write_text(text)
    write_manifest(root, manifest(**changes))
    return root


@pytest.fixture
def checkout(adapter, monkeypatch):
    """The throwaway project of the `adapter` fixture, as the checkout the runner is installed from."""
    monkeypatch.setattr(runner, "CODE_DIR", adapter.root)
    return PUBLISHING.at(adapter.root)


@pytest.fixture
def ran(monkeypatch, tmp_path):
    """The runner's run of a report, recorded instead of run."""
    calls = []

    def execute(self, report_id, *, input_root=None, output_root=None, parameters=None):
        calls.append((report_id, {"input_root": input_root, "output_root": output_root, "parameters": parameters}))
        if output_root is None:
            return tmp_path / "exports"
        make_folder(output_root / report_id, run_id="r2", parameters=parameters)
        return output_root / report_id

    monkeypatch.setattr(runner.ProjectRunner, "execute", execute)
    return calls


def test_a_build_replaces_the_reports_own_exports(checkout, ran, tmp_path):
    assert checkout.run_report("demo") == tmp_path / "exports"
    assert ran == [("demo", {"input_root": None, "output_root": None, "parameters": None})]


def test_a_build_can_go_to_a_folder_of_its_own(checkout, tmp_path):
    (report,) = [entry for entry in checkout.reports() if entry.id == "demo"]
    built = tmp_path / "built" / "demo"
    assert checkout.output_folder(report, tmp_path / "built") == built.resolve()
    assert checkout.runner().output_directory(checkout.runner().registry().report("demo"), tmp_path / "built") \
        == built.resolve()


@pytest.mark.parametrize("publication", ["", "file:///published/publication.json"])
def test_reproduce_reruns_with_the_runs_parameters_and_publication(checkout, ran, tmp_path, monkeypatch, capsys,
                                                                   publication):
    parameters = {"INCLUDE_COMMENTARY": False, "REPRODUCE_PUBLICATION": publication}
    pulled = make_folder(tmp_path / "pulled", parameters=parameters)
    monkeypatch.setattr(reproduce, "gather_facts",
                        lambda *_: reproduce.Facts(commit=COMMIT, clean=True, lock_sha256=LOCK))
    assert REPRODUCTION.main(["reproduce", "--project-root", str(checkout.code_root), str(pulled)]) == 0
    ((report_id, given),) = ran
    assert report_id == "demo" and given["output_root"] is not None
    assert given["parameters"] == parameters
    assert capsys.readouterr().out.rstrip().endswith("Result:               identical")


def test_the_runner_gives_the_notebook_the_runs_parameters_not_the_checkouts(checkout, tmp_path):
    run = checkout.runner()
    report = run.registry().report("demo")
    assert run.registry().effective_parameters(report, run.run_overrides(report, None))["INCLUDE_COMMENTARY"] is True
    given = run.run_overrides(report, {"INCLUDE_COMMENTARY": False, "REPRODUCE_PUBLICATION": ""})
    assert run.registry().effective_parameters(report, given)["INCLUDE_COMMENTARY"] is False


def test_a_parameter_the_notebook_no_longer_has_is_said_plainly(tmp_path, monkeypatch, capsys):
    def gone(*_, **__):
        raise ValueError("demo names parameters the notebook does not have: OLD_SETTING")

    monkeypatch.setattr(reproduce, "reproduce", gone)
    assert REPRODUCTION.main(["reproduce", str(tmp_path)]) == 2
    assert "error: demo names parameters the notebook does not have: OLD_SETTING" in capsys.readouterr().err


def test_only_the_checkout_the_runner_is_installed_from_is_run(tmp_path, ran):
    with pytest.raises(ValueError, match="installed from"):
        PUBLISHING.at(tmp_path).run_report("demo")
    assert ran == []


def test_compare_defaults_to_the_reports_own_exports_folder(checkout, tmp_path, capsys):
    pulled = make_folder(tmp_path / "pulled")
    (report,) = [entry for entry in checkout.reports() if entry.id == "demo"]
    make_folder(checkout.output_folder(report).resolve(), run_id="r2")
    assert REPRODUCTION.main(["compare-exports", "--project-root", str(checkout.code_root), str(pulled)]) == 0
    assert "identical" in capsys.readouterr().out


def test_build_and_publish_deletes_nothing_before_the_run(checkout, tmp_path, ran):
    (report,) = [entry for entry in checkout.reports() if entry.id == "demo"]
    exports = make_folder(checkout.output_folder(report).resolve())
    assert Publisher(checkout).execute("demo") == 0
    assert (exports / "report.md").is_file()
    assert [report_id for report_id, _ in ran] == ["demo"]


def test_a_failed_build_is_an_error_status(checkout, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise RuntimeError("the notebook failed")

    publisher = Publisher(SimpleNamespace(run_report=fail, code_root=checkout.code_root), publications=object(),
                          data=object())
    assert publisher.execute("demo") == 2
    assert "RuntimeError: the notebook failed" in capsys.readouterr().err
