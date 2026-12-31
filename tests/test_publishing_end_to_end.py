"""The publishing commands, run for real on a synthetic report that publishes to local folders.

Snapshots do not exercise publishing, so this is what says a change to it still works: each step is the
module its poe task runs, in its own process, in a throwaway Git checkout holding this project's package.
It writes only to the temporary directory, and its processes cannot look up other hosts (a push otherwise
asks GitHub whether the reproduce script can be fetched).
"""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
REPORT = "test-analysis"
FILES = ("pyproject.toml", "poetry.lock", ".gitignore", "README.md")
FOLDERS = ("flock", "scripts")
CONFIG = f'''[reports.{REPORT}]
source = "test_report.py"
input_root = "../data"
output_dir = "../exports/{REPORT}"
input_sources = "input_sources.csv"
'''
NOTEBOOK = '''# ---
# jupyter:
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown] tags=["report_internal"]
# A test report.

# %% tags=["report-declaration", "report_internal"]
REPORT_STEM = 'Test_Report'

# %% tags=["parameters"]
INCLUDE_COMMENTARY = True
REPRODUCE_PUBLICATION = ''
INPUT_DIR = '../data'
OUTPUT_DIR = '../exports/test-analysis'
TEMPLATE_NOTEBOOK_PATH = ''

# %% tags=["report_internal"]
from pathlib import Path

try:
    from flock.input_files import InputFiles
except ImportError:  # it has moved to CivicNotebookTools
    from civic_notebook_tools.provenance.input_files import InputFiles
from flock.report_export import InteractiveReport, preview_deferred_markdown

interactive_report = InteractiveReport(TEMPLATE_NOTEBOOK_PATH)
inputs = InputFiles(INPUT_DIR, OUTPUT_DIR if TEMPLATE_NOTEBOOK_PATH else None)
total = sum(int(line) for line in inputs.file("counts.csv").read_text().split()[1:])

# %% [markdown] tags=["markdown-template:executive-summary"]
# The total is {total}.

# %% tags=["report_internal"]
preview_deferred_markdown("executive-summary", f"The total is {total}.")

# %% tags=["report_internal"]
Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
(Path(OUTPUT_DIR) / "SCHEMAS.md").write_text("No tables.\\n")
interactive_report.write(OUTPUT_DIR)
'''
# Python imports `sitecustomize` at startup, so this reaches every process the commands start.
NO_NETWORK = '''import socket

_getaddrinfo = socket.getaddrinfo


def local_only(host, *args, **kwargs):
    if host not in (None, "localhost", "127.0.0.1", "::1"):
        raise socket.gaierror(f"the publishing test has no network: {host}")
    return _getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = local_only
'''


class Checkout:
    def __init__(self, base: Path):
        self.root, self.published = base / "project", base / "published"
        self.exports = base / "exports" / REPORT
        for name in FILES:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PROJECT / name, self.root / name)
        for name in FOLDERS:
            shutil.copytree(PROJECT / name, self.root / name, ignore=shutil.ignore_patterns("__pycache__"))
        self.write("config/reports.toml", CONFIG)
        self.write("test_report.py", NOTEBOOK)
        # The folders a person's own config names, in the untracked local file.
        self.write("config/reports.local.toml",
                   f'[locations.official]\nurl = "{self.published / "report"}"\nmode = "update"\n'
                   f'report = "{REPORT}"\ndata = "data"\n'
                   f'[locations.data]\nurl = "{self.published / "data"}"\nmode = "update"\n')
        counts = "count\n2\n3\n"
        (base / "data").mkdir()
        (base / "data/counts.csv").write_text(counts)
        (base / "data/input_sources.csv").write_text(
            "source_file,capture_basis,sha256\n"
            f"counts.csv,made by the test,{hashlib.sha256(counts.encode()).hexdigest()}\n")
        offline = base / "offline"
        offline.mkdir()
        (offline / "sitecustomize.py").write_text(NO_NETWORK)
        self.environment = {name: value for name, value in os.environ.items() if name != "NOTEBOOK_PROJECT_ROOT"}
        self.environment |= {"PYTHONPATH": os.pathsep.join((str(offline), str(self.root))),
                             "PYTHONDONTWRITEBYTECODE": "1"}
        for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "start")):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                           cwd=self.root, check=True, capture_output=True)

    def write(self, name: str, text: str) -> None:
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text)

    def run(self, *args: str, status: int = 0) -> str:
        done = subprocess.run([sys.executable, *args], cwd=self.root, env=self.environment,
                              capture_output=True, text=True, timeout=600)
        output = done.stdout + done.stderr
        assert done.returncode == status, f"{' '.join(args)} exited {done.returncode}:\n{output[-4000:]}"
        return output


@pytest.fixture
def checkout(tmp_path):
    return Checkout(tmp_path)


def test_a_published_run_can_be_checked_fetched_and_reproduced(checkout, tmp_path):
    checkout.run("scripts/execute_report.py", "--in-place", "--report", REPORT)
    checkout.run("-m", "flock.commands", "data", "--report", REPORT, "push", "--to", "data", "--yes")
    pushed = checkout.run("-m", "flock.commands", "publications", "push", "--to", "official")
    assert "could not be checked" in pushed  # no network
    checkout.run("-m", "flock.commands", "publications", "verify", "--at", "official")

    pulled = tmp_path / "pulled"
    checkout.run("-m", "flock.commands", "publications", "pull", "--from", "official", "--to", str(pulled))
    checkout.run("-m", "flock.commands", "compare-exports", str(pulled), str(checkout.exports))
    assert "identical" in checkout.run("-m", "flock.commands", "reproduce", str(pulled))

    # A published file changed behind the publication's back cannot be fetched as published.
    published = checkout.published / "report/Test_Report.md"
    published.write_text(published.read_text() + "extra\n")
    checkout.run("-m", "flock.commands", "publications", "pull", "--from", "official", "--to", str(tmp_path / "again"), status=1)


def test_build_and_publish_then_reproduce_published(checkout):
    checkout.run("-m", "flock.commands", "build-and-publish", "--to", "official", "--yes")
    assert "identical" in checkout.run("-m", "flock.commands", "reproduce-published", "--from", "official")
