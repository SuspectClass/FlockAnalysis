"""`poe build-and-publish` and `poe reproduce-published`: the publish and check cycle as single commands.

    poe build-and-publish --to LOCATION [--report ID] [--skip-build] [--dry-run] [--check-reproduce] [--compare-published] [--yes]
    poe reproduce-published --from LOCATION [--report ID] [--dir DIR] [--keep]

`build-and-publish` checks what it can first, then runs the report into its exports folder (replaced only if
the run succeeds), publishes the input data to the location's `data` location, pushes the report, verifies the
location and, with `--check-reproduce`, reproduces what it pushed. It asks before publishing the data;
`--yes` skips the questions. With `--compare-published` it first compares what is about to
be published with what the location holds now, and asks before going on if any file differs.
`reproduce-published` pulls a publication, downloads the input data it names, reruns its report on that data from
this checkout and compares; it never moves the checkout. A location that declares `report = "<id>"` supplies the report.

Adapted from DataNotebookTemplate src/notebook_project/publish_cli.py at 83c73c1.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from functools import partial
from pathlib import Path

from . import reproduce, runner
from .compare import CompareError, compare_exports
from .compare import report as comparison_text
from .config import BASE_DIR, CODE_DIR, PROJECT_ROOT
from civic_notebook_tools.provenance.git_provenance import git_state
from civic_notebook_tools.provenance.lockcheck import require_locked_environment
from .storage import cli as publications_cli
from .storage import data_cli, gdrive_google
from .storage.base import NothingPublished, StorageError
from .storage.locations import Location, load_locations, open_for_pull, resolve
from .storage.publication import PUBLICATION, is_reserved
from .storage.pull import pull
from .template_snapshot.snapshot_adapter import SnapshotAdapter

CONFIG = CODE_DIR / "config" / "reports.toml"


def google_ready() -> bool:
    """Whether the Google packages are installed and a sign-in has been saved (nothing is sent to Google)."""
    return importlib.util.find_spec("googleapiclient") is not None and gdrive_google.TOKEN_FILE.is_file()


def refuse(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def locate(command: str, report: str | None, choice: str | None) -> tuple[str, str, Location]:
    """The report, the location's name (or folder) and the location, as `poe publications` would find them."""
    locations, default = load_locations(CONFIG)
    report, choice = publications_cli.locate(command, report, choice, locations, default)
    choice = choice or default
    location = resolve(choice, locations, default)
    report, _ = publications_cli.report_settings(CONFIG, report)  # refuses an unknown or unnamed report
    return report, str(choice), location


def occupied(folder: str | None) -> bool:
    path = Path(folder) if folder else None
    return path is not None and path.exists() and (not path.is_dir() or any(path.iterdir()))


def build(report: str) -> int:
    """`poe execute` for one report, as its own process so that it starts from the files on disk."""
    return subprocess.run([sys.executable, str(CODE_DIR / "scripts" / "execute_report.py"), "--in-place",
                           "--report", report], cwd=CODE_DIR).returncode


def pull_published(location: Location, report: str, destination: Path) -> bool:
    """Download what the location publishes now into `destination`; False if nothing is published there."""
    try:
        storage, _ = open_for_pull(location, PROJECT_ROOT, report)
    except NothingPublished:
        return False
    if is_reserved(storage.read(PUBLICATION)):
        return False
    pull(storage, destination)
    return True


def compare_published(location: Location, report: str, *, yes: bool) -> int:
    """Compare what `publications push` would send with what is published, and ask before going on if they differ."""
    review = BASE_DIR / "exports" / "reviews" / f"{report}-vs-published.html"
    try:
        _, output_dir = publications_cli.report_settings(CONFIG, report)
        candidate = publications_cli.default_source(PROJECT_ROOT / output_dir, report)
        with tempfile.TemporaryDirectory(prefix="published-") as scratch:
            published = Path(scratch) / "published"
            if not pull_published(location, report, published):
                print("Nothing is published there yet, so there is nothing to compare with.")
                return 0
            review.parent.mkdir(parents=True, exist_ok=True)
            comparison = compare_exports(published, candidate, review=review)
            print(comparison_text(comparison, review=review, names=("published", "to publish")))
    except (CompareError, StorageError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if not comparison.differences or yes or data_cli.confirmed("The files differ from what is published. Go on?"):
        return 0
    print("Nothing was published.")
    return 1


def build_and_publish(argv: list[str]) -> int:
    """Rebuild one report as a sealed run and publish it to its location, checking first what could fail afterwards."""
    parser = argparse.ArgumentParser(
        prog="build-and-publish",
        description="Run a report into its exports folder, then publish it to a location. Checks the location, the Git "
                    "tree, the environment and the Google sign-in first.")
    parser.add_argument("--to", help="The location to publish to, or a folder (default: [storage] default)")
    parser.add_argument("--report", help="Report id; needed only when the location does not say which")
    parser.add_argument("--skip-build", action="store_true", help="Publish what is already in the report's exports folder")
    parser.add_argument("--check-reproduce", action="store_true",
                        help="After the push, pull the publication back, rerun the report and compare (reproduce-published)")
    parser.add_argument("--dir", help="With --check-reproduce: pull into this new folder (kept only with --keep)")
    parser.add_argument("--keep", action="store_true", help="With --check-reproduce: keep the pulled copy")
    parser.add_argument("--compare-published", action="store_true",
                        help="Before publishing, compare with what the location holds now; ask if files differ")
    parser.add_argument("--dry-run", action="store_true", help="Run the checks and print the steps, change nothing")
    parser.add_argument("--yes", action="store_true", help="Publish without asking for confirmation")
    args = parser.parse_args(argv)
    try:
        report, where, location = locate("push", args.report, args.to)
    except (StorageError, ValueError) as error:
        return refuse(str(error))
    if location.url.startswith(("gdrive:", "https://drive.google.com/")) and not google_ready():
        return refuse("Google Drive needs the optional packages and a saved sign-in: `poetry install --with storage`, "
                      "then `poe gdrive-login --write`.")
    if not args.skip_build:
        if (state := git_state(CODE_DIR))["clean"] is not True:
            return refuse("the Git tree is not clean, so the run could not be published: "
                          + (", ".join(state["changed_files"][:6]) or state.get("note") or "unknown"))
        try:
            require_locked_environment(CODE_DIR)
        except RuntimeError as error:
            return refuse(str(error))
    if occupied(args.dir):
        return refuse(f"{args.dir} exists and is not empty; choose a new folder")
    shared = ["--report", report]
    steps: list[tuple[str, Callable[[], int]]] = [] if args.skip_build else [("execute", partial(build, report))]
    if args.compare_published:
        steps.append(("compare-published", partial(compare_published, location, report, yes=args.yes)))
    if location.data:  # before the report, so the publication never names data that lacks the run's inputs
        data = ["--report", report, "push", "--to", location.data, *(["--yes"] if args.yes else [])]
        steps.append(("data push", partial(data_cli.main, data)))
    else:
        print(f"note: {where} names no data location, so no input data is published")
    steps += [("publications push", partial(publications_cli.main, [*shared, "push", "--to", where])),
              # a file changed after the push shows now
              ("publications verify", partial(publications_cli.main, [*shared, "verify", "--at", where]))]
    if args.check_reproduce:
        check = [*shared, "--from", where, *(["--dir", args.dir] if args.dir else []), *(["--keep"] if args.keep else [])]
        steps.append(("reproduce-published", partial(reproduce_published, check)))
    for name, step in steps:
        if args.dry_run:
            print(f"would run: {name} (report {report}, location {where})")
            continue
        print(f"running: {name}", flush=True)
        if (code := step()) != 0:
            hint = {"reproduce-published": " (the publication is already on the location; `poe publications rollback` "
                                           "can restore the earlier one)",
                    "publications verify": " (the files on the location differ from what was just published; "
                                           "the output above says which)"}
            print(f"error: build-and-publish stopped at {name}" + hint.get(name, ""), file=sys.stderr)
            return code
    return 0


def reproduce_published(argv: list[str]) -> int:
    """Pull a publication back, rerun its report from this checkout, and compare.

    The pulled copy goes in a new temporary folder, or in `--dir`, and the input data in `<that folder>-data`. A
    publication that names no data is rerun on this checkout's data folder. Both are deleted after an identical result
    unless `--keep` was given. The rerun stays under `../exports/runs`, as `poe reproduce` leaves it.
    """
    parser = argparse.ArgumentParser(
        prog="reproduce-published",
        description="Pull a publication, rerun its report from this checkout and compare. This checkout is never moved; "
                    "from a commit other than the one that made the publication it still runs, with a note saying so.")
    parser.add_argument("--from", dest="source", required=True, help="The location to pull from, or a folder")
    parser.add_argument("--report", help="Report id; needed only when the location does not say which")
    parser.add_argument("--dir", help="Pull into this new or empty folder, not a temporary one; deleted unless --keep")
    parser.add_argument("--keep", action="store_true", help="Keep the pulled copy and its data, and print where they are")
    args = parser.parse_args(argv)
    try:
        report, where, _ = locate("pull", args.report, args.source)
    except (StorageError, ValueError) as error:
        return refuse(str(error))
    if occupied(args.dir):
        return refuse(f"{args.dir} exists and is not empty; choose a new folder")
    pulled = Path(args.dir).resolve() if args.dir else Path(tempfile.mkdtemp(prefix="reproduce-published-")).resolve()
    downloaded = pulled.with_name(pulled.name + "-data")
    if downloaded.exists():
        return refuse(f"{downloaded} exists; choose another folder or remove it")

    def finish(code: int) -> int:
        made = [folder for folder in (pulled, downloaded) if folder.exists()]
        if code == 0 and not args.keep:
            for folder in made:
                shutil.rmtree(folder, ignore_errors=True)
        else:
            print(f"Kept: {', '.join(map(str, made))}", file=sys.stderr if code else sys.stdout)
        return code

    code = publications_cli.main(["--report", report, "pull", "--from", where, "--to", str(pulled)])
    if code != 0:
        return finish(code)
    published = json.loads((pulled / "manifest.json").read_text(encoding="utf-8")).get("git", {}).get("commit")
    here = git_state(CODE_DIR)
    force = here["commit"] != published or here["clean"] is not True
    if force:  # the rerun is still worth running: it shows whether this code still reproduces the publication
        print(f"note: the publication was made at commit {str(published)[:8]}; this checkout is at "
              f"{str(here['commit'])[:8]}" + ("" if here["clean"] else " and has uncommitted changes")
              + ". The rerun uses this checkout's code, so a difference may come from changes since.", file=sys.stderr)
    record = pulled / "publication.json"
    pointer = json.loads(record.read_text(encoding="utf-8")).get("data") if record.is_file() else None
    data = BASE_DIR / "data"
    if pointer:
        code = data_cli.main(["--report", report, "pull", "--from", pointer["url"], "--to", str(downloaded),
                              "--for-publication", str(pulled)])
        if code != 0:  # no fallback to the local data: the point is that the publication stands on its own
            return finish(code)
        data = downloaded
    else:
        print("note: this publication does not say where its input data is, so the rerun reads this checkout's data "
              "folder; that shows the code reproduces it, not that the publication stands on its own.", file=sys.stderr)
    adapter = SnapshotAdapter(CODE_DIR, report=report)
    adapter.configure_input_dir(data)
    try:
        code = reproduce.reproduce(pulled, force=force, adapter=adapter, run=partial(runner.execute, input_dir=data))
    except CompareError as error:
        print(f"error: {error}", file=sys.stderr)
        code = 2
    if code != 0:
        print("error: the rerun differs from the publication, or failed; see above", file=sys.stderr)
    return finish(code)


COMMANDS = {"build-and-publish": build_and_publish, "reproduce-published": reproduce_published}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in COMMANDS:
        print(f"usage: python -m flock.publish_cli {{{','.join(COMMANDS)}}} [options]", file=sys.stderr)
        return 2
    return COMMANDS[args[0]](args[1:])


if __name__ == "__main__":
    raise SystemExit(main())
