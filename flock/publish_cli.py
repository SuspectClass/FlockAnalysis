"""`poe build-and-publish` and `poe reproduce-published`: the publish and check cycle as single commands.

    poe build-and-publish --to LOCATION [--report ID] [--skip-build] [--dry-run] [--yes]
        [--no-compare-published] [--no-push-data] [--no-check-reproduce] [--allow-extra-files]
    poe build-and-publish --all [--skip-report ID ...]
    poe build-and-publish --report ID --report ID ...
    poe reproduce-published --from LOCATION [--report ID] [--dir DIR] [--keep]

`build-and-publish` does every check it has unless an option turns one off. It checks what it can first, runs
the report into its exports folder (replaced only if the run succeeds), then:

- compares what is about to be published with what the location holds now, and asks before going on if the files
  differ, or if they match but were made from something else (commit, inputs, ...). If nothing at all changed,
  nothing is pushed.
- publishes the input data to the location's `data` location (asking first); with `--no-push-data`, checks instead
  that the data already published holds the run's inputs, and asks if it does not.
- pushes the report, refusing an exports folder with files the run did not record, and verifies the location.
- pulls the publication back, reruns it and compares, also when nothing was pushed.

`--yes` runs the same checks and prints the same results, asks nothing, and publishes even if nothing changed.

With `--all`, or `--report` more than once, the reports are done one at a time, each to its `guide_location`; `--all`
takes every report that has one. If one fails or is declined, the rest are not started, and the command that
finishes the job is printed.
`reproduce-published` pulls a publication, downloads the input data it names, reruns its report on that data from
this checkout and compares; it never moves the checkout. A location that declares `report = "<id>"` supplies the report.

Adapted from DataNotebookTemplate src/notebook_project/publish_cli.py at 83c73c1.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable
from functools import partial
from pathlib import Path

from . import reproduce, runner
from .compare import CompareError, compare_exports, sealed_manifest
from .compare import report as comparison_text
from .config import BASE_DIR, CODE_DIR
from civic_notebook_tools.project.registry import report_entries
from civic_notebook_tools.provenance.git_provenance import git_state
from civic_notebook_tools.provenance.lockcheck import require_locked_environment
from civic_notebook_tools.gdrive import gdrive_google
from civic_notebook_tools.storage import cli as publications_cli
from civic_notebook_tools.storage import data_cli
from civic_notebook_tools.storage.base import NothingPublished, StorageError
from civic_notebook_tools.storage.data import DATA_PUBLICATION, version_matching
from civic_notebook_tools.storage.guide import guide_location
from civic_notebook_tools.storage.locations import Location, data_location, load_locations, open_for_pull, resolve
from civic_notebook_tools.storage.publication import PUBLICATION, PublishError, is_reserved, plan_folder
from civic_notebook_tools.storage.pull import pull
from .commands import DATA, PUBLICATIONS
from .publishing import PUBLISHING, Publishing
from .snapshot_adapter import SnapshotAdapter

CONFIG = CODE_DIR / "config" / "reports.toml"


def google_ready() -> bool:
    """Whether the Google packages are installed and a sign-in has been saved (nothing is sent to Google)."""
    return importlib.util.find_spec("googleapiclient") is not None and gdrive_google.TOKEN_FILE.is_file()


def refuse(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def project() -> Publishing:
    """This checkout, as the publishing commands see it."""
    return PUBLISHING.at(CODE_DIR, CONFIG)


def command_options() -> list[str]:
    """What tells a `publications` or `data` command which checkout it is for."""
    return ["--project-root", str(CODE_DIR)]


def locate(command: str, report: str | None, choice: str | None) -> tuple[str, str, Location]:
    """The report, the location's name (or folder) and the location, as `poe publications` would find them."""
    locations = load_locations(CONFIG)
    report, choice = publications_cli.locate(command, report, choice, locations)
    location = resolve(choice, locations)
    report, _ = publications_cli.report_settings(project(), report)  # refuses an unknown or unnamed report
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
        storage, _ = open_for_pull(location, CODE_DIR, report)
    except NothingPublished:
        return False
    if is_reserved(storage.read(PUBLICATION)):
        return False
    pull(storage, destination)
    return True


def exports_to_publish(report: str) -> Path:
    """The folder `publications push` would send."""
    _, exports = publications_cli.report_settings(project(), report)
    return publications_cli.default_source(exports)


def as_published(folder: Path, destination: Path) -> Path:
    """A copy of `folder` holding only the manifest and the files `publications push` would send."""
    plan = plan_folder(folder)
    destination.mkdir(parents=True)
    (destination / "manifest.json").write_bytes(plan.manifest_bytes)
    for file in plan.files:
        target = destination / file.path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file.source, target)
    return destination


def check_exports(report: str, *, allow_extra: bool) -> int:
    """Refuse before anything is published what `publications push` would refuse after the data is."""
    try:
        plan_folder(exports_to_publish(report), strict=not allow_extra)
    except StorageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def compare_published(location: Location, report: str, plan: dict[str, bool], *, yes: bool) -> int:
    """Compare the run with what is published; set `plan["publish"]` to False if it should not be pushed.

    Returns 1, stopping everything, only when different files are declined.
    """
    review = BASE_DIR / "exports" / "reviews" / f"{report}-vs-published.html"
    try:
        candidate = exports_to_publish(report)
        with tempfile.TemporaryDirectory(prefix="published-") as scratch:
            published = Path(scratch) / "published"
            if not pull_published(location, report, published):
                print("Nothing is published there yet, so there is nothing to compare with.")
                return 0
            review.parent.mkdir(parents=True, exist_ok=True)
            comparison = compare_exports(published, as_published(candidate, Path(scratch) / "to-publish"), review=review)
            print(comparison_text(comparison, review=review, names=("published", "to publish")))
    except (CompareError, StorageError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if comparison.differences:
        if yes or data_cli.confirmed("The files differ from what is published. Go on?"):
            return 0
        print("Nothing was published.")
        return 1
    changed = [row.name for row in comparison.provenance if not row.same]
    if yes:
        return 0
    if not changed:
        print("Nothing changed since it was published, so nothing is pushed.")
    elif data_cli.confirmed(f"The files are identical, but the {', '.join(changed)} differ. "
                            "Publish to update the record?"):
        return 0
    else:
        print("Nothing is pushed.")
    plan["publish"] = False
    return 0


def check_data(location: Location, report: str, *, yes: bool) -> int:
    """Whether the data already published holds every input of the run, for a publish that does not push it."""
    try:
        inputs = sealed_manifest(exports_to_publish(report))["inputs"]
        locations = load_locations(CONFIG)
        storage, _ = open_for_pull(data_location(location.data, locations), CODE_DIR, report,
                                   record=DATA_PUBLICATION)
        version_matching(storage, inputs)
    except PublishError as error:  # no published version has these inputs
        print(f"warning: {error}. The publication could not be reproduced from the published data.", file=sys.stderr)
        if yes or data_cli.confirmed("Publish the report anyway?"):
            return 0
        print("The report was not published.")
        return 1
    except (CompareError, StorageError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print("The published data holds every input of this run.")
    return 0


def report_ids() -> list[str]:
    with CONFIG.open("rb") as stream:
        return [entry["id"] for entry in report_entries(tomllib.load(stream))]


def warn_shared_data(reports: list[str]) -> None:
    """Warn where reports publish their input data to one location: each push replaces its list of files."""
    locations = load_locations(CONFIG)
    users: dict[str, list[str]] = {}
    for report in report_ids():
        where = guide_location(CONFIG, report)
        if where in locations and (data := locations[where].data):
            users.setdefault(data, []).append(report)
    for data, sharing in users.items():
        if len(sharing) > 1 and set(sharing) & set(reports):
            print(f"warning: {' and '.join(sharing)} publish their input data to the same location, {data}. A data "
                  "push for one replaces the list of files the other needs; give each its own data location.",
                  file=sys.stderr)


def chosen_reports(args: argparse.Namespace) -> list[str]:
    """The reports of a run over several: those named, or with `--all` every one with a `guide_location`."""
    known = report_ids()
    if unknown := [name for name in [*args.report, *args.skip_report] if name not in known]:
        raise ValueError(f"unknown report: {', '.join(unknown)} (reports: {', '.join(known)})")
    if not args.all:
        if without := [name for name in args.report if guide_location(CONFIG, name) is None]:
            raise ValueError(f"no guide_location, so nowhere to publish: {', '.join(without)}")
        return list(dict.fromkeys(args.report))
    chosen = []
    for name in known:
        if name in args.skip_report:
            print(f"skipping {name}: --skip-report")
        elif guide_location(CONFIG, name) is None:
            print(f"skipping {name}: it has no guide_location")
        else:
            chosen.append(name)
    if not chosen:
        raise ValueError("there is no report to publish")
    return chosen


def resume_command(args: argparse.Namespace, done: list[str], left: list[str]) -> str:
    """The command that does the reports `left`, with the same options."""
    words = ["poetry", "run", "poe", "build-and-publish"]
    if args.all:
        words.append("--all")
        for name in dict.fromkeys([*args.skip_report, *done]):
            words += ["--skip-report", name]
    else:
        for name in left:
            words += ["--report", name]
    words += [f"--{option.replace('_', '-')}" for option in
              ("skip_build", "no_compare_published", "no_push_data", "no_check_reproduce", "allow_extra_files",
               "keep", "yes") if getattr(args, option)]
    return shlex.join(words)


def build_and_publish(argv: list[str]) -> int:
    """Rebuild each chosen report as a sealed run and publish it, with every check that is not turned off."""
    parser = argparse.ArgumentParser(
        prog="build-and-publish",
        description="Run a report into its exports folder, then publish it to a location. Every check is on unless "
                    "turned off.")
    parser.add_argument("--to", help="The location to publish to, or a folder (default: the location that declares --report)")
    parser.add_argument("--report", action="append", default=[],
                        help="Report id; needed only when the location does not say which. Repeat to publish several, "
                             "each to its guide_location")
    parser.add_argument("--all", action="store_true", help="Every report with a guide_location, one at a time")
    parser.add_argument("--skip-report", action="append", default=[], help="With --all: leave this report out (repeatable)")
    parser.add_argument("--skip-build", action="store_true", help="Publish what is already in the report's exports folder")
    parser.add_argument("--no-compare-published", action="store_true",
                        help="Do not compare with what the location holds now; publish without that question")
    parser.add_argument("--no-push-data", action="store_true",
                        help="Do not publish the input data; check that the published data holds the run's inputs")
    parser.add_argument("--no-check-reproduce", action="store_true",
                        help="Do not pull the publication back and rerun it")
    parser.add_argument("--allow-extra-files", action="store_true",
                        help="Publish although the exports folder has files the run did not record (they are not sent)")
    parser.add_argument("--dir", help="Pull into this new folder for the rerun (kept only with --keep)")
    parser.add_argument("--keep", action="store_true", help="Keep the copy pulled for the rerun")
    parser.add_argument("--dry-run", action="store_true", help="Run the first checks and print the steps, change nothing")
    parser.add_argument("--yes", action="store_true", help="Ask nothing, and publish even if nothing changed")
    args = parser.parse_args(argv)
    several = args.all or len(args.report) > 1
    if args.all and args.report:
        return refuse("--all and --report cannot be combined; use --skip-report to leave reports out")
    if args.skip_report and not args.all:
        return refuse("--skip-report goes with --all")
    if several and (args.to or args.dir):
        return refuse("--to and --dir are for one report; several each go to their guide_location")
    try:
        if several:
            targets = [locate("push", name, guide_location(CONFIG, name)) for name in chosen_reports(args)]
        else:
            targets = [locate("push", args.report[0] if args.report else None, args.to)]
        warn_shared_data([report for report, _, _ in targets])
    except (StorageError, ValueError) as error:
        return refuse(str(error))
    # everything that can be checked for all of them is checked before the first is built
    for target in targets:
        if code := preflight(args, target[2]):
            return code
    done: list[str] = []
    for number, (report, where, location) in enumerate(targets, 1):
        if several:
            print(f"\n=== {report} ({number} of {len(targets)}) to {where} ===", flush=True)
        try:
            code = publish_one(args, report, where, location)
        except KeyboardInterrupt:
            print("\nInterrupted.", file=sys.stderr)
            code = 130
        if code != 0:
            if several:
                left = [name for name, _, _ in targets[number - 1:]]
                print(f"Finished: {', '.join(done) or 'none'}. Not finished: {', '.join(left)}.\n"
                      f"To continue:\n    {resume_command(args, done, left)}", file=sys.stderr)
            return code
        done.append(report)
    return 0


def preflight(args: argparse.Namespace, location: Location) -> int:
    """What can be known to fail before anything is built."""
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
    return 0


def publish_one(args: argparse.Namespace, report: str, where: str, location: Location) -> int:
    """Build one report and publish it to `location`."""
    shared = [*command_options(), "--report", report]
    plan = {"publish": True}  # compare-published turns this off
    push = [*shared, "push", "--to", where, *([] if args.allow_extra_files else ["--strict"])]
    steps: list[tuple[str, Callable[[], int]]] = [] if args.skip_build else [("execute", partial(build, report))]
    steps.append(("check-exports", partial(check_exports, report, allow_extra=args.allow_extra_files)))
    if not args.no_compare_published:
        steps.append(("compare-published", partial(compare_published, location, report, plan, yes=args.yes)))
    publishing = set()
    if not location.data:
        print(f"note: {where} names no data location, so no input data is published or checked")
    elif args.no_push_data:
        publishing.add("check-data")
        steps.append(("check-data", partial(check_data, location, report, yes=args.yes)))
    else:  # before the report, so the publication never names data that lacks the run's inputs
        publishing.add("data push")
        data = [*shared, "push", "--to", location.data, *(["--yes"] if args.yes else [])]
        steps.append(("data push", partial(DATA.main, data)))
    publishing.add("publications push")
    steps += [("publications push", partial(PUBLICATIONS.main, push)),
              # a file changed after the push shows now
              ("publications verify", partial(PUBLICATIONS.main, [*shared, "verify", "--at", where]))]
    if not args.no_check_reproduce:
        check = ["--report", report, "--from", where, *(["--dir", args.dir] if args.dir else []), *(["--keep"] if args.keep else [])]
        steps.append(("reproduce-published", partial(reproduce_published, check)))
    for name, step in steps:
        if args.dry_run:
            print(f"would run: {name} (report {report}, location {where})")
            continue
        if name in publishing and not plan["publish"]:
            continue
        print(f"running: {name}", flush=True)
        if (code := step()) != 0:
            pushed = " (the publication is already on the location; `poe publications rollback` can restore the " \
                     "earlier one)" if plan["publish"] else " (nothing was pushed)"
            hint = {"reproduce-published": pushed,
                    "publications verify": " (the files on the location do not match its publication; "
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

    code = PUBLICATIONS.main([*command_options(), "--report", report, "pull", "--from", where, "--to", str(pulled)])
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
        code = DATA.main([*command_options(), "--report", report, "pull", "--from", pointer["url"], "--to", str(downloaded),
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
