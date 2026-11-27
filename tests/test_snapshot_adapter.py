"""Flock-specific wiring for the shared snapshot base."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from flock.template_snapshot.baseline_runner import BaselineRunner
from flock.template_snapshot.snapshot_adapter import SnapshotAdapter


def make_project(root: Path, *, input_patterns=("novi/**/*",), cleanup=True):
    root.mkdir(parents=True, exist_ok=True)
    (root / "config").mkdir()
    (root / "config" / "reports.toml").write_text(
        """[[reports]]
id = "test-report"
source = "novi_flock_data_analysis.py"
slug = "Test_Report"
title = "Test Report"
input_root = "../data"
inputs = """ + json.dumps(list(input_patterns)) + """

[reports.parameters]
INCLUDE_COMMENTARY = true
INPUT_DIR = "../data"
OUTPUT_DIR = "../exports/test-report"

[reports.modes.commentary-on.parameters]
INCLUDE_COMMENTARY = true

[snapshot]
png = "pixels"
tsv = "unordered"

[snapshot.cleanup]
enabled = """ + str(cleanup).lower() + """
keep_newest = 3
""",
        encoding="utf-8",
    )
    (root / "novi_flock_data_analysis.py").write_text("# notebook source\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[tool.poetry]\n", encoding="utf-8")
    (root / "poetry.lock").write_text("", encoding="utf-8")
    (root / "jupytext.toml").write_text("", encoding="utf-8")
    (root / "README.md").write_text("", encoding="utf-8")
    (root / "AGENTS.md").write_text("", encoding="utf-8")
    (root / "EXPORTS.md").write_text("", encoding="utf-8")
    (root / "scripts").mkdir()
    (root / "scripts" / "export_report.py").write_text("", encoding="utf-8")
    (root / "scripts" / "research.py").write_text("", encoding="utf-8")
    (root / "plans").mkdir()
    (root / "plans" / "plan.md").write_text("", encoding="utf-8")
    (root / "flock" / "template_snapshot" / "assets").mkdir(parents=True)
    (root / "flock" / "__init__.py").write_text("", encoding="utf-8")
    (root / "flock" / "kernel.py").write_text("", encoding="utf-8")
    (root / "flock" / "module.py").write_text("", encoding="utf-8")
    (root / "flock" / "template_snapshot" / "assets" / "diff2html.min.js").write_text("", encoding="utf-8")
    data = root.parent / "data" / "novi" / "nested"
    data.mkdir(parents=True, exist_ok=True)
    (data / "records.csv").write_text("input data\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root


def manifest_for(adapter, *, runs=None):
    capture = adapter.baseline_root.parent / "test-capture"
    saved = capture / "saved"
    (saved / "config").mkdir(parents=True)
    config = adapter.config_path.read_bytes()
    (saved / "config" / "reports.toml").write_bytes(config)
    (capture / "manifest.json").write_text(json.dumps({
        "snapshot_format": "copied-runner-2",
        "config": "config/reports.toml",
        "comparison_policy": adapter.comparison_policy,
        "selection": {"report": None, "mode": None},
        "saved_files": {"config/reports.toml": hashlib.sha256(config).hexdigest()},
        "code_hashes": {},
        "software": {"poetry_lock_sha256": None},
        "inputs": {},
        "runs": runs or {},
    }), encoding="utf-8")
    return capture


def test_code_files_are_an_allowlist_and_mirror_uses_a_run_local_kernel(tmp_path):
    root = make_project(tmp_path / "project")
    adapter = SnapshotAdapter(root)
    files = {path.relative_to(root).as_posix() for path in adapter.code_files()}

    assert adapter.cleanup_enabled is True
    assert adapter.cleanup_keep == 3
    assert [path.name for path in adapter.source_inputs] == ["records.csv"]
    assert "flock/module.py" in files
    assert "plans/plan.md" not in files
    assert "scripts/research.py" not in files

    mirror = adapter.make_mirror(tmp_path / "work")
    assert (mirror / "code" / "plans" / "plan.md").exists() is False
    assert (mirror / "code" / "scripts" / "research.py").exists() is False
    assert (mirror / "data").exists() is False
    kernel = json.loads((mirror / "jupyter/kernels/flockdata/kernel.json").read_text())
    assert kernel["argv"][:3] == [sys.executable, "-m", "flock.kernel"]
    assert adapter.execution_environment(mirror)["JUPYTER_PATH"] == str(mirror / "jupyter")
    (root / "plans" / "plan.md").write_text("edited during run", encoding="utf-8")
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    adapter.check_stable_and_save_config(mirror, snapshot)
    assert (snapshot / "saved" / "config" / "reports.toml").is_file()


def test_input_change_during_execution_aborts_and_saves_config(tmp_path):
    root = make_project(tmp_path / "project")
    adapter = SnapshotAdapter(root)
    mirror = adapter.make_mirror(tmp_path / "work")
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    input_path = root.parent / "data" / "novi" / "nested" / "records.csv"
    input_path.write_text("changed input\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="Input changed during snapshot execution"):
        adapter.check_stable_and_save_config(mirror, snapshot)
    assert (snapshot / "saved" / "config" / "reports.toml").is_file()


def test_manifest_path_traversal_is_rejected(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    capture = manifest_for(adapter, runs={"../escape": {"artifact_sha256": {}, "executed_notebooks": []}})
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: SimpleNamespace(
        comparison_policy=adapter.comparison_policy,
        required_exports_for_mode=lambda label: (),
    ))
    monkeypatch.setattr(BaselineRunner, "verify", lambda self, path: {"verified": True})

    with pytest.raises(ValueError, match="safe relative path"):
        adapter.verify(capture)


def test_manifest_with_unexecuted_code_cell_is_rejected(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    notebook = json.dumps({"cells": [{
        "cell_type": "code", "source": "print('unfinished')", "execution_count": None,
    }]})
    relative = "notebooks/report.ipynb"
    capture = manifest_for(adapter, runs={"test-report/commentary-on": {
        "executed_notebooks": [relative],
        "artifact_sha256": {relative: hashlib.sha256(notebook.encode()).hexdigest()},
    }})
    run = capture / "test-report" / "commentary-on" / "notebooks"
    run.mkdir(parents=True)
    (run / "report.ipynb").write_text(notebook, encoding="utf-8")
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: SimpleNamespace(
        comparison_policy=adapter.comparison_policy,
        required_exports_for_mode=lambda label: (),
    ))
    monkeypatch.setattr(BaselineRunner, "verify", lambda self, path: {"verified": True})

    with pytest.raises(ValueError, match="unexecuted cells"):
        adapter.verify(capture)


def test_compare_marks_different_policies_as_unequal(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    baseline = tmp_path / "baseline"
    candidate = tmp_path / "candidate"
    baseline.mkdir()
    candidate.mkdir()
    common = {"selection": {"report": None, "mode": None}}
    (baseline / "manifest.json").write_text(json.dumps({
        **common, "comparison_policy": {"png": "pixels", "tsv": "ordered"},
    }), encoding="utf-8")
    (candidate / "manifest.json").write_text(json.dumps({
        **common, "comparison_policy": {"png": "pixels", "tsv": "unordered"},
    }), encoding="utf-8")
    monkeypatch.setattr(adapter, "verify", lambda path: {"verified": True})
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: adapter)
    monkeypatch.setattr(BaselineRunner, "compare", lambda self, left, right: {
        "equal": True, "differences": [], "difference_count": 0,
    })

    result = adapter.compare(baseline, candidate)
    assert result["equal"] is False
    assert result["difference_count"] == 1
    assert result["differences"] == ["Comparison policy differs"]


def test_html_report_verifies_both_captures(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    baseline = tmp_path / "baseline"
    candidate = tmp_path / "candidate"
    baseline.mkdir()
    candidate.mkdir()
    (baseline / "manifest.json").write_text(json.dumps({"selection": {"report": None, "mode": None}}))
    (candidate / "manifest.json").write_text("{}")
    checked = []
    monkeypatch.setattr(adapter, "verify", lambda path: checked.append(path))
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: adapter)
    monkeypatch.setattr(BaselineRunner, "html_report", lambda self, *args, **kwargs: {"html": "review.html"})

    result = adapter.html_report(baseline, candidate, tmp_path / "review.html")
    assert checked == [baseline, candidate]
    assert result == {"html": "review.html"}
