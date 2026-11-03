"""Capture an immutable, isolated Papermill baseline for the analysis notebook."""

from __future__ import annotations

import argparse
import csv
import hashlib
import difflib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import webbrowser
import zipfile
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import papermill as pm
import jupytext


CODE_DIR = Path(__file__).resolve().parents[1]
BASE_DIR = CODE_DIR.parent
NOTEBOOK_SOURCE = CODE_DIR / "novi_flock_data_analysis.py"
NOTEBOOK_NAME = "novi_flock_data_analysis.ipynb"
DATA_DIR = BASE_DIR / "data"
REVIEW_INPUT = BASE_DIR / "data" / "derived" / "misuse_notebook_input.csv"
SOURCE_INPUTS = [
    *(path for path in (BASE_DIR / "data" / "novi").glob("*") if path.is_file()),
    BASE_DIR / "data" / "ij_alpr_abuse_all_2026_10_27.csv",
    REVIEW_INPUT,
    CODE_DIR / "foia" / "requests.md",
    CODE_DIR / "foia" / "responses.md",
]
COPY_IGNORE = shutil.ignore_patterns(
    ".git", ".venv", "__pycache__", ".pytest_cache", "tmp", ".notebook-baselines",
    "novi_flock_data_analysis.ipynb", "*.pyc"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def external_version(executable: str, *args: str) -> str | None:
    """Return a tool's first version line, or None when it is unavailable."""
    path = shutil.which(executable)
    if path is None:
        return None
    result = subprocess.run([path, *args], text=True, capture_output=True, check=False)
    if result.returncode:
        return None
    return next((line.strip() for line in result.stdout.splitlines() if line.strip()), None)


def _package_version(distribution: str) -> str | None:
    try:
        return version(distribution)
    except PackageNotFoundError:
        return None


def _normalize_notebook(value):
    """Normalize source-format/run metadata while retaining cell results and prose."""
    if isinstance(value, dict):
        result = {}
        injected_parameters = "injected-parameters" in value.get("metadata", {}).get("tags", [])
        is_cell = value.get("cell_type") in {"code", "markdown", "raw"}
        is_code_cell = value.get("cell_type") == "code"
        for key, item in value.items():
            if key == "execution_count" or key == "execution":
                continue
            if key == "lines_to_next_cell":
                # Jupytext adds this source-layout hint when reconstructing cells.
                continue
            if is_cell and key == "id":
                # Cell IDs are retained by --sync but regenerated when a fresh
                # notebook is reconstructed from the tracked text pair.
                result[key] = "CELL_ID"
                continue
            if is_code_cell and key == "source":
                # Source is expected to change during refactors; compare the
                # executed outputs below, while keeping Markdown source exact.
                result[key] = "CODE_CELL_SOURCE"
                continue
            if key == "tags" and item == []:
                # Jupytext omits empty tag arrays in py:percent and reads them
                # back as absent metadata; actual tags remain strictly checked.
                continue
            if key == "metadata" and isinstance(item, dict) and "jupytext" in item:
                # Pairing/version metadata describes serialization, not report
                # content. Cell tags and notebook kernelspec remain compared.
                item = {metadata_key: metadata_value for metadata_key, metadata_value in item.items()
                        if metadata_key != "jupytext"}
            if key == "papermill" and isinstance(item, dict):
                # Runtime details are checked through the manifest and outputs;
                # these bookkeeping fields vary between equivalent executions.
                item = {metadata_key: metadata_value for metadata_key, metadata_value in item.items()
                        if metadata_key not in {"version", "default_parameters", "environment_variables"}}
            if key in {"start_time", "end_time", "duration", "input_path", "output_path"}:
                continue
            if key == "id" and injected_parameters:
                result[key] = "PAPERMILL_PARAMETER_CELL"
                continue
            result[key] = _normalize_notebook(item)
        return result
    if isinstance(value, list):
        return [_normalize_notebook(item) for item in value]
    if isinstance(value, str):
        value = re.sub(r"T_[0-9a-fA-F]{5,}", "T_GENERATED_ID", value)
        return re.sub(r"(pandas\.io\.formats\.style\.Styler at )0x[0-9a-fA-F]+", r"\1MEMORY_ADDRESS", value)
    return value


def _docx_members(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        members = {}
        for name in archive.namelist():
            content = archive.read(name)
            if name == "docProps/core.xml":
                content = re.sub(
                    rb"(<dcterms:(?:created|modified)[^>]*>).*?(</dcterms:(?:created|modified)>)",
                    rb"\1TIMESTAMP\2", content,
                )
            members[name] = content
    return members


def _artifact_value(path: Path):
    """Return stable comparison values for known artifact formats."""
    if path.suffix.lower() == ".ipynb":
        return _normalize_notebook(json.loads(path.read_text(encoding="utf-8")))
    if path.suffix.lower() == ".docx":
        return _docx_members(path)
    if path.suffix.lower() == ".png":
        try:
            from PIL import Image
            import io
            image = Image.open(path).convert("RGBA")
            return (image.size, image.tobytes())
        except ImportError:
            return path.read_bytes()
    if path.suffix.lower() == ".tsv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, delimiter="\t")
            rows = [tuple(sorted(row.items())) for row in reader]
            return (tuple(reader.fieldnames or ()), tuple(sorted(rows)))
    if path.name == "run_manifest.json":
        value = json.loads(path.read_text(encoding="utf-8"))
        value.pop("executed_at_utc", None)
        # Source identity is expected to change as a phase changes code. Each
        # run still retains its full hashes; content comparison checks all
        # other manifest fields and compares the actual report artifacts.
        value.pop("code_sha256", None)
        return value
    return path.read_bytes()


def _changed_paths(left, right, path="$", limit=8):
    """Locate a few structural differences without printing private cell data."""
    if left == right:
        return []
    if isinstance(left, dict) and isinstance(right, dict):
        result = []
        for key in sorted(left.keys() | right.keys()):
            child = f"{path}.{key}"
            if key not in left or key not in right:
                result.append(child)
            else:
                result.extend(_changed_paths(left[key], right[key], child, limit - len(result)))
            if len(result) >= limit:
                break
        return result
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            return [f"{path} (length {len(left)} vs {len(right)})"]
        result = []
        for index, (a, b) in enumerate(zip(left, right)):
            result.extend(_changed_paths(a, b, f"{path}[{index}]", limit - len(result)))
            if len(result) >= limit:
                break
        return result
    return [path]


def compare(baseline: Path, candidate: Path) -> dict:
    """Compare captured outputs, preserving a path-level list of discrepancies."""
    baseline = baseline.expanduser().resolve()
    candidate = candidate.expanduser().resolve()
    expected = json.loads((baseline / "manifest.json").read_text(encoding="utf-8"))
    actual = json.loads((candidate / "manifest.json").read_text(encoding="utf-8"))
    differences = []
    # Git identity is retained in each manifest for provenance, while this
    # output comparison enforces the executable notebook, data, and runtime.
    # Source revision and notebook hash are provenance, not compatibility
    # requirements: each refactor checkpoint must be compared with the fixed
    # Phase 0 output even though its source necessarily changes.
    for key in ("python", "papermill", "kernel_name", "inputs"):
        if expected.get(key) != actual.get(key):
            differences.append(f"manifest.json: {key} differs")
    if set(expected["runs"]) != set(actual["runs"]):
        differences.append("manifest.json: commentary run modes differ")
    for mode in sorted(set(expected["runs"]) & set(actual["runs"])):
        left, right = baseline / mode, candidate / mode
        left_linked_images = _linked_report_images(left)
        right_linked_images = _linked_report_images(right)

        def included_files(run: Path, linked_images: set[str]) -> set[str]:
            files = set()
            for path in run.rglob("*"):
                if not path.is_file():
                    continue
                relative = str(path.relative_to(run))
                if relative == "novi_flock_data_analysis.ipynb":
                    # The executed notebook below is authoritative. This input
                    # copy can be serialized differently (e.g. Jupytext) and
                    # can contain a stale Papermill injected-parameters cell.
                    continue
                if (
                    relative.startswith("exports/Novi_Flock_Analysis_files/")
                    and path.suffix.lower() == ".png"
                    and relative not in linked_images
                ):
                    # Older exports contain unlinked duplicate output images;
                    # only rendered report figures are part of the deliverable.
                    continue
                files.add(relative)
            return files

        left_files = included_files(left, left_linked_images)
        right_files = included_files(right, right_linked_images)
        for name in sorted(left_files - right_files):
            differences.append(f"{mode}/{name}: missing from candidate")
        for name in sorted(right_files - left_files):
            differences.append(f"{mode}/{name}: unexpected candidate file")
        for name in sorted(left_files & right_files):
            try:
                a, b = _artifact_value(left / name), _artifact_value(right / name)
            except Exception as exc:
                differences.append(f"{mode}/{name}: could not compare ({exc})")
                continue
            if isinstance(a, dict) and isinstance(b, dict) and name.endswith(".docx"):
                if a.keys() != b.keys():
                    differences.append(f"{mode}/{name}: DOCX member inventory differs")
                for member in sorted(a.keys() & b.keys()):
                    if a[member] != b[member]:
                        differences.append(f"{mode}/{name}:{member}: differs")
            elif a != b:
                detail = ""
                if name.endswith(".tsv"):
                    detail = "; row order ignored"
                elif name.endswith(".ipynb"):
                    detail = "; differing fields: " + ", ".join(_changed_paths(a, b))
                differences.append(f"{mode}/{name}: differs{detail}")
    return {"equal": not differences, "difference_count": len(differences), "differences": differences}


def _linked_report_images(run: Path) -> set[str]:
    """List PNGs actually referenced by the rendered Markdown report."""
    report = run / "exports" / "Novi_Flock_Analysis.md"
    if not report.is_file():
        return set()
    images = set()
    for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", report.read_text(encoding="utf-8")):
        target_path = Path(target)
        if target_path.parent.name == "Novi_Flock_Analysis_files" and target_path.suffix.lower() == ".png":
            images.add(str(Path("exports") / target_path.parent / target_path.name))
    return images


def git_identity() -> dict[str, str]:
    def git(*args: str) -> str:
        return subprocess.check_output(
            ["git", *args], cwd=CODE_DIR, text=True, stderr=subprocess.DEVNULL
        ).strip()

    return {
        "commit": git("rev-parse", "HEAD"),
        "working_tree_status": git("status", "--porcelain"),
        "tracked_diff_sha256": hashlib.sha256(
            subprocess.check_output(["git", "diff", "HEAD", "--"], cwd=CODE_DIR)
        ).hexdigest(),
        "working_tree_files_sha256": {
            str(path.relative_to(CODE_DIR)): sha256(path)
            for path in sorted(CODE_DIR.rglob("*"))
            if path.is_file()
            and not set(path.relative_to(CODE_DIR).parts).intersection(
                {".git", ".venv", "__pycache__", ".pytest_cache", "tmp", ".notebook-baselines"}
            )
        },
    }


def make_mirror(root: Path) -> Path:
    """Copy code into a disposable project tree and link source data read-only."""
    mirror = root / "project"
    shutil.copytree(CODE_DIR, mirror / "code", ignore=COPY_IGNORE)
    (mirror / "data").mkdir()
    for path in DATA_DIR.iterdir():
        if path.name == "derived":
            continue
        (mirror / "data" / path.name).symlink_to(path.resolve(), target_is_directory=path.is_dir())

    exports = mirror / "exports" / "novi-analysis"
    exports.mkdir(parents=True)
    derived = mirror / "data" / "derived"
    derived.mkdir()
    if not REVIEW_INPUT.is_file():
        raise FileNotFoundError(f"Required accepted IJ input is missing: {REVIEW_INPUT}")
    shutil.copy2(REVIEW_INPUT, derived / REVIEW_INPUT.name)
    return mirror


def capture(destination: Path, kernel_name: str) -> None:
    destination = destination.expanduser().resolve()
    if destination.exists():
        raise FileExistsError(
            f"Refusing to replace existing baseline: {destination}\n"
            "Choose a new destination to capture a separate baseline."
        )
    if not NOTEBOOK_SOURCE.is_file():
        raise FileNotFoundError(NOTEBOOK_SOURCE)
    missing = [path for path in SOURCE_INPUTS if not path.is_file()]
    if missing:
        raise FileNotFoundError("Required baseline inputs are missing:\n" + "\n".join(map(str, missing)))

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".flock-papermill-", dir=destination.parent
    ) as temp:
        temp_root = Path(temp)
        snapshot = temp_root / "baseline"
        snapshot.mkdir()
        records = {}
        for include_commentary in (True, False):
            label = "commentary-on" if include_commentary else "commentary-off"
            run_dir = temp_root / label
            run_dir.mkdir()
            mirror = make_mirror(temp_root / f"{label}-workspace")
            notebook_path = mirror / "code" / NOTEBOOK_NAME
            jupytext.write(jupytext.read(str(NOTEBOOK_SOURCE)), str(notebook_path), fmt="ipynb")
            executed = run_dir / NOTEBOOK_NAME
            env_key = "FLOCK_INCLUDE_COMMENTARY"
            prior_value = os.environ.get(env_key)
            pythonpath_key = "PYTHONPATH"
            prior_pythonpath = os.environ.get(pythonpath_key)
            os.environ[env_key] = str(include_commentary).lower()
            os.environ[pythonpath_key] = str(mirror / "code") + (
                os.pathsep + prior_pythonpath if prior_pythonpath else ""
            )
            try:
                pm.execute_notebook(
                    str(notebook_path),
                    str(executed),
                    kernel_name=kernel_name,
                    parameters={"INCLUDE_COMMENTARY": include_commentary},
                    cwd=str(mirror / "code"),
                    log_output=True,
                )
            finally:
                if prior_value is None:
                    os.environ.pop(env_key, None)
                else:
                    os.environ[env_key] = prior_value
                if prior_pythonpath is None:
                    os.environ.pop(pythonpath_key, None)
                else:
                    os.environ[pythonpath_key] = prior_pythonpath

            # Papermill writes the executed notebook after cells finish. Export now
            # so saved outputs, rather than the source notebook's stale outputs,
            # are the captured report baseline.
            subprocess.run(
                [
                    sys.executable,
                    str(mirror / "code" / "scripts" / "export_report.py"),
                    "--notebook",
                    str(executed),
                    "--output-dir",
                    str(mirror / "exports" / "novi-analysis"),
                ],
                cwd=mirror / "code",
                env={
                    **os.environ,
                    "PYTHONPATH": str(mirror / "code") + (
                        os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""
                    ),
                },
                check=True,
            )

            shutil.copy2(executed, run_dir / "executed.ipynb")
            notebook_data = json.loads(executed.read_text(encoding="utf-8"))
            recorded_parameters = notebook_data.get("metadata", {}).get("papermill", {}).get("parameters", {})
            if recorded_parameters.get("INCLUDE_COMMENTARY") is not include_commentary:
                raise RuntimeError(
                    f"Papermill recorded INCLUDE_COMMENTARY={recorded_parameters.get('INCLUDE_COMMENTARY')} "
                    f"for {label}; expected {include_commentary}"
                )
            errors = [
                cell.get("id", f"cell-{index}")
                for index, cell in enumerate(notebook_data.get("cells", []))
                if any(output.get("output_type") == "error" for output in cell.get("outputs", []))
            ]
            if errors:
                raise RuntimeError(f"Notebook contains error outputs in {label}: {', '.join(errors)}")
            shutil.copytree(mirror / "exports" / "novi-analysis", run_dir / "exports")
            shutil.copytree(run_dir, snapshot / label)
            records[label] = {
                "executed_notebook": "executed.ipynb",
                "exports_directory": "exports",
                "artifact_sha256": {
                    str(path.relative_to(run_dir)): sha256(path)
                    for path in sorted(run_dir.rglob("*"))
                    if path.is_file()
                },
            }

        manifest = {
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "source": str(NOTEBOOK_SOURCE.relative_to(CODE_DIR)),
            "source_sha256": sha256(NOTEBOOK_SOURCE),
            "git": git_identity(),
            "python": sys.version,
            "papermill": pm.__version__,
            "software": {
                "poetry": external_version("poetry", "--version"),
                "pandoc": external_version("pandoc", "--version"),
                "jupytext": _package_version("jupytext"),
                "poetry_lock_sha256": sha256(CODE_DIR / "poetry.lock")
                if (CODE_DIR / "poetry.lock").is_file() else None,
            },
            "kernel_name": kernel_name,
            "inputs": {str(path.relative_to(BASE_DIR)): sha256(path) for path in SOURCE_INPUTS},
            "runs": records,
        }
        (snapshot / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        # Publish only after both runs complete; baseline replacement is never automatic.
        if destination.exists():
            raise FileExistsError(f"Refusing to replace existing baseline: {destination}")
        snapshot.rename(destination)


def verify(destination: Path) -> dict:
    """Validate the two-mode capture metadata, notebook execution, and required exports."""
    destination = destination.expanduser().resolve()
    manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    expected_modes = {"commentary-on": True, "commentary-off": False}
    if set(manifest.get("runs", {})) != set(expected_modes):
        raise RuntimeError(f"Expected both commentary modes, found {sorted(manifest.get('runs', {}))}")
    verified = {}
    for mode, expected_commentary in expected_modes.items():
        run = destination / mode
        notebook = json.loads((run / "executed.ipynb").read_text(encoding="utf-8"))
        parameters = notebook.get("metadata", {}).get("papermill", {}).get("parameters", {})
        actual_commentary = parameters.get("INCLUDE_COMMENTARY")
        if actual_commentary is not expected_commentary:
            raise RuntimeError(f"{mode}: INCLUDE_COMMENTARY recorded as {actual_commentary!r}")
        errors = [
            cell.get("id", f"cell-{index}")
            for index, cell in enumerate(notebook.get("cells", []))
            if any(output.get("output_type") == "error" for output in cell.get("outputs", []))
        ]
        if errors:
            raise RuntimeError(f"{mode}: notebook has error outputs in {', '.join(errors)}")
        exports = run / "exports"
        required = ["Novi_Flock_Analysis.md", "Novi_Flock_Analysis.docx", "run_manifest.json"]
        missing = [name for name in required if not (exports / name).is_file()]
        if missing:
            raise RuntimeError(f"{mode}: required exports missing: {', '.join(missing)}")
        verified[mode] = {
            "include_commentary": actual_commentary,
            "error_outputs": 0,
            "export_files": sum(path.is_file() for path in exports.rglob("*")),
        }
    return {"verified": True, "modes": verified}


def self_test(baseline: Path) -> dict:
    """Prove the comparator rejects a changed report in a disposable copy."""
    with tempfile.TemporaryDirectory(prefix="flock-baseline-self-test-") as temp:
        mutated = Path(temp) / "mutated"
        shutil.copytree(baseline, mutated)
        report = mutated / "commentary-on" / "exports" / "Novi_Flock_Analysis.md"
        report.write_bytes(report.read_bytes() + b"\nIntentional comparator self-test mutation.\n")
        result = compare(baseline, mutated)
        expected = "commentary-on/exports/Novi_Flock_Analysis.md: differs"
        if expected not in result["differences"]:
            raise RuntimeError(f"Comparator failed to detect intentional mutation: {result}")
        return {"self_test_passed": True, "detected_difference": expected}


def _review_files(run: Path) -> set[str]:
    linked_images = _linked_report_images(run)
    return {
        str(path.relative_to(run))
        for path in run.rglob("*")
        if path.is_file()
        and path.name != "novi_flock_data_analysis.ipynb"
        and not (
            str(path.relative_to(run)).startswith("exports/Novi_Flock_Analysis_files/")
            and path.suffix.lower() == ".png"
            and str(path.relative_to(run)) not in linked_images
        )
    }


def _review_diff(left: Path, right: Path, relative: str) -> str:
    """Return a compact, format-aware preview of an already-normalized diff."""
    suffix = Path(relative).suffix.lower()
    if suffix in {".md", ".txt", ".sql", ".csv", ".tsv", ".json"}:
        def lines(path: Path) -> list[str]:
            if suffix == ".tsv":
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.reader(stream, delimiter="\t")
                    rows = list(reader)
                return (["\t".join(rows[0])] if rows else []) + [
                    "\t".join(row) for row in sorted(rows[1:])
                ]
            if suffix == ".csv":
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.reader(stream))
                return ([",".join(rows[0])] if rows else []) + [
                    ",".join(row) for row in sorted(rows[1:])
                ]
            if suffix == ".json":
                try:
                    return json.dumps(json.loads(path.read_text(encoding="utf-8")), indent=2, sort_keys=True).splitlines()
                except (json.JSONDecodeError, UnicodeDecodeError):
                    pass
            return path.read_text(encoding="utf-8", errors="replace").splitlines()

        diff = list(difflib.unified_diff(
            lines(left), lines(right), fromfile="baseline (normalized)",
            tofile="candidate (normalized)", lineterm="", n=2,
        ))
        limit = 160
        if len(diff) > limit:
            diff = diff[:limit] + [f"… truncated ({len(diff) - limit} more diff lines) …"]
        return "\n".join(diff) or "No textual preview available; normalized comparison found a difference."
    if suffix == ".ipynb":
        a, b = _artifact_value(left), _artifact_value(right)
        return "Differing normalized fields:\n" + "\n".join(_changed_paths(a, b, limit=80))
    if suffix == ".png":
        try:
            from PIL import Image
            with Image.open(left) as a, Image.open(right) as b:
                return f"PNG pixels differ. Baseline size: {a.size}; candidate size: {b.size}."
        except Exception:
            return "PNG binary content differs."
    if suffix == ".docx":
        a, b = _docx_members(left), _docx_members(right)
        names = sorted(a.keys() | b.keys())
        changed = [name for name in names if name not in a or name not in b or a[name] != b[name]]
        return "Changed DOCX package members:\n" + "\n".join(changed[:100])
    return "Binary content differs."


def html_report(baseline: Path, candidate: Path, output: Path) -> dict:
    """Write a self-contained local HTML overview of capture differences."""
    baseline, candidate, output = (p.expanduser().resolve() for p in (baseline, candidate, output))
    grouped: dict[str, list[tuple[str, str, str]]] = {}
    counts = {"added": 0, "removed": 0, "changed": 0}
    for mode in sorted({p.name for p in baseline.iterdir() if p.is_dir()} | {p.name for p in candidate.iterdir() if p.is_dir()}):
        left_run, right_run = baseline / mode, candidate / mode
        left_files = _review_files(left_run) if left_run.is_dir() else set()
        right_files = _review_files(right_run) if right_run.is_dir() else set()
        for relative in sorted(left_files | right_files):
            left, right = left_run / relative, right_run / relative
            if relative not in left_files:
                status, preview = "added", "File is present only in the candidate."
            elif relative not in right_files:
                status, preview = "removed", "File is present only in the baseline."
            else:
                try:
                    if _artifact_value(left) == _artifact_value(right):
                        continue
                    status, preview = "changed", _review_diff(left, right, relative)
                except Exception as exc:
                    status, preview = "changed", f"Could not create preview: {exc}"
            counts[status] += 1
            grouped.setdefault(relative, []).append((mode, status, preview))
    total = sum(counts.values())
    output.parent.mkdir(parents=True, exist_ok=True)
    cards = []
    diff_payload = {}
    diff_index = 0
    for relative, mode_changes in sorted(grouped.items()):
        statuses = {status for _, status, _ in mode_changes}
        overall = next(iter(statuses)) if len(statuses) == 1 else "changed"
        mode_fragments = []
        for mode, status, preview in mode_changes:
            if status == "changed" and Path(relative).suffix.lower() in {".md", ".txt", ".sql", ".csv", ".tsv", ".json"}:
                diff_index += 1
                diff_id = f"diff-{diff_index}"
                diff_payload[diff_id] = preview
                body = f'<div class="diff2html" id="{diff_id}"></div>'
            else:
                body = f'<pre>{html.escape(preview)}</pre>'
            mode_fragments.append(
                f'<details class="mode"><summary>{html.escape(mode)} <span class="badge">{html.escape(status)}</span></summary>{body}</details>'
            )
        mode_details = "".join(mode_fragments)
        cards.append(
            f'<details class="change {overall}" open><summary><span class="badge">{overall}</span> '
            f'<code>{html.escape(relative)}</code> <small>({len(mode_changes)} mode(s))</small></summary>{mode_details}</details>'
        )
    diff_js = (CODE_DIR / "scripts" / "diff2html.min.js").read_text(encoding="utf-8")
    diff_css = (CODE_DIR / "scripts" / "diff2html.min.css").read_text(encoding="utf-8")
    diff_json = json.dumps(diff_payload, ensure_ascii=False).replace("<", "\\u003c")
    content = f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Notebook baseline review</title>
<style>
{diff_css}
body{{font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#18212b}}
h1{{margin-bottom:.25rem}} .meta{{color:#52606d;margin:0 0 1.2rem}} .counts{{display:flex;gap:.6rem;flex-wrap:wrap;margin:1rem 0 1.5rem}}
.pill,.badge{{padding:.15rem .55rem;border-radius:1rem;background:#eef2f6}} .removed .badge{{background:#ffe1df}} .added .badge{{background:#dff5e5}} .changed .badge{{background:#fff0c2}}
details.change{{border:1px solid #d6dde5;border-radius:6px;margin:.5rem 0;overflow:hidden}} summary{{cursor:pointer;padding:.65rem .8rem;background:#f7f9fb}}
details.mode{{margin-left:1rem;border-top:1px solid #e2e7ec}} details.mode summary{{background:white;font-size:.92rem}}
summary code{{overflow-wrap:anywhere}} pre{{white-space:pre-wrap;overflow-wrap:anywhere;max-height:32rem;overflow:auto;padding:.8rem;margin:0;font:12px/1.45 ui-monospace,monospace;background:#fbfcfd}}
.diff2html{{max-height:36rem;max-width:100%;overflow:auto;min-width:0}} .d2h-wrapper{{font-size:12px;max-width:100%;overflow-wrap:anywhere}}
.d2h-file-wrapper{{max-width:100%;overflow:hidden}} .d2h-diff-table{{width:100%}}
.d2h-code-linenumber,.d2h-code-side-linenumber{{position:static!important;vertical-align:top}}
.d2h-code-line,.d2h-code-side-line{{display:block!important;padding:0 .5em!important;width:auto!important;white-space:normal!important}}
.d2h-code-line-ctn{{display:inline!important;white-space:pre-wrap!important;overflow-wrap:anywhere;word-break:break-word}}
input{{padding:.55rem;width:min(100%,32rem);margin:.3rem 0 1rem}} .empty{{padding:1rem;background:#eef8f0}}
</style>
<h1>Notebook baseline review</h1>
<p class="meta"><strong>Baseline:</strong> {html.escape(str(baseline))}<br><strong>Candidate:</strong> {html.escape(str(candidate))}</p>
<div class="counts"><span class="pill">{total} mode/file changes</span><span class="pill">{counts['removed']} removed</span><span class="pill">{counts['added']} added</span><span class="pill">{counts['changed']} changed</span></div>
<label for="filter">Filter changes by mode, path, or status</label><br><input id="filter" type="search" placeholder="e.g. SCHEMAS.md or removed">
<main id="changes">{''.join(cards) if cards else '<p class="empty">No normalized differences.</p>'}</main>
<script>{diff_js}</script>
<script>const diffs={diff_json};Object.entries(diffs).forEach(([id,diff])=>{{const target=document.getElementById(id);if(target)target.innerHTML=Diff2Html.html(diff,{{drawFileList:false,matching:'lines',outputFormat:'line-by-line',colorScheme:'light'}});}});document.getElementById('filter').addEventListener('input',e=>{{const q=e.target.value.toLowerCase();document.querySelectorAll('.change').forEach(x=>x.hidden=!x.innerText.toLowerCase().includes(q));}});</script>
</html>'''
    output.write_text(content, encoding="utf-8")
    return {"html": str(output), "mode_file_changes": total, **counts}


def _baseline_root() -> Path:
    return CODE_DIR / ".notebook-baselines"


def _default_current() -> Path:
    root = _baseline_root()
    current = root / ".current"
    # Support the pre-workflow symlink until the first explicit acceptance
    # creates the new hidden .current link.
    return current if current.exists() else root / "current"


def _set_link(name: str, target: Path) -> Path:
    """Atomically point a local baseline alias at a completed capture."""
    root = _baseline_root()
    root.mkdir(parents=True, exist_ok=True)
    link = root / name
    resolved_target = target.expanduser().resolve()
    if not resolved_target.is_dir():
        raise FileNotFoundError(f"Baseline run does not exist: {resolved_target}")
    temporary = root / f".{name.lstrip('.')}-new-{os.getpid()}"
    if temporary.exists() or temporary.is_symlink():
        temporary.unlink()
    os.symlink(os.path.relpath(resolved_target, root), temporary)
    os.replace(temporary, link)
    return link


def accept(run: Path | None = None) -> dict:
    """Promote a completed run to .current without executing another run."""
    root = _baseline_root().resolve()
    latest = root / ".latest"
    selected = run.expanduser().resolve() if run is not None else latest.resolve()
    if not selected.is_relative_to(root):
        raise ValueError(f"Refusing to accept a capture outside {root}: {selected}")
    # A completed capture must carry its manifest and both report modes.
    verify(selected)
    link = _set_link(".current", selected)
    return {"accepted": str(selected), "current_link": str(link)}


def repeat(
    baseline: Path,
    destination: Path,
    kernel_name: str,
    *,
    include_html: bool = False,
) -> dict:
    capture(destination, kernel_name)
    result = compare(baseline, destination)
    (destination / "comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    _set_link(".latest", destination)
    if include_html:
        result["html"] = html_report(baseline, destination, destination / "review.html")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    capture_parser = subparsers.add_parser("capture", help="Capture an immutable baseline")
    capture_parser.add_argument("destination", type=Path, help="New, non-existing baseline directory")
    repeat_parser = subparsers.add_parser("repeat", help="Run both modes and compare to a baseline")
    repeat_parser.add_argument(
        "paths", nargs="*", type=Path,
        help="No paths: compare current to a timestamped run; one path: output directory; two: baseline and output",
    )
    repeat_parser.add_argument("--html", action="store_true", help="Also generate a local HTML diff overview")
    repeat_parser.add_argument(
        "--accept", nargs="?", const="", metavar="RUN",
        help="Promote RUN (or .latest when omitted) to .current; do not execute a run",
    )
    compare_parser = subparsers.add_parser("compare", help="Compare two existing captures")
    compare_parser.add_argument("baseline", type=Path)
    compare_parser.add_argument("candidate", type=Path)
    verify_parser = subparsers.add_parser("verify", help="Validate a two-mode capture")
    verify_parser.add_argument("capture", type=Path)
    self_test_parser = subparsers.add_parser("self-test", help="Prove the comparator catches a changed report")
    self_test_parser.add_argument("baseline", type=Path)
    html_parser = subparsers.add_parser("html", help="Generate a local HTML overview of capture differences")
    html_parser.add_argument("baseline", type=Path)
    html_parser.add_argument("candidate", type=Path)
    html_parser.add_argument("--output", type=Path, help="Output HTML path (default: candidate/review.html)")
    parser.add_argument(
        "--kernel-name",
        default=os.environ.get("FLOCK_PAPERMILL_KERNEL", "flockdata"),
        help="Jupyter kernel to use (default: flockdata; override with FLOCK_PAPERMILL_KERNEL)",
    )
    args = parser.parse_args()
    if args.command == "capture":
        capture(args.destination, args.kernel_name)
    elif args.command == "repeat":
        if args.accept is not None:
            if args.paths or args.html:
                parser.error("--accept cannot be combined with run paths or --html")
            result = accept(Path(args.accept) if args.accept else None)
            print(json.dumps(result, indent=2))
            return
        if len(args.paths) > 2:
            parser.error("repeat accepts at most two paths")
        if len(args.paths) == 2:
            baseline, destination = args.paths
        elif len(args.paths) == 1:
            baseline, destination = _default_current(), args.paths[0]
        else:
            baseline = _default_current()
            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            destination = _baseline_root() / timestamp
        result = repeat(baseline, destination, args.kernel_name, include_html=args.html)
        print(json.dumps(result, indent=2))
        if args.html and result.get("html"):
            review_path = Path(result["html"]["html"]).resolve()
            print(f"Review HTML: {review_path}")
            webbrowser.open_new_tab(review_path.as_uri())
        if not result["equal"]:
            raise SystemExit(1)
    elif args.command == "compare":
        result = compare(args.baseline, args.candidate)
        print(json.dumps(result, indent=2))
        if not result["equal"]:
            raise SystemExit(1)
    elif args.command == "verify":
        print(json.dumps(verify(args.capture), indent=2))
    elif args.command == "html":
        output = args.output or args.candidate / "review.html"
        print(json.dumps(html_report(args.baseline, args.candidate, output), indent=2))
    else:
        print(json.dumps(self_test(args.baseline), indent=2))


if __name__ == "__main__":
    main()
