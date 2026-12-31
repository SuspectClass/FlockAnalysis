"""The command groups this project takes from the library: `snapshot`, `publications` and `data`, each the
poe task of the same name; `compare-exports`, `reproduce`, `checkout-run`, `build-and-publish` and
`reproduce-published`; and `gdrive-login` with `gdrive-token`.

Change a command by overriding it in the group's subclass here.
"""
import sys

from civic_notebook_tools.commands.command_line import CommandLine
from civic_notebook_tools.gdrive.commands import GoogleDriveCommands
from civic_notebook_tools.reproduction.commands import ReproductionCommands
from civic_notebook_tools.reproduction.publish_cli import RUN_ERRORS, Publisher
from civic_notebook_tools.snapshot.cli import SnapshotCommands
from civic_notebook_tools.storage.cli import PublicationCommands
from civic_notebook_tools.storage.data_cli import DataCommands

from .publishing import PUBLISHING
from .snapshot_adapter import SnapshotAdapter


class ProjectSnapshot(SnapshotCommands):
    adapter_class = SnapshotAdapter


class ProjectPublisher(Publisher):
    def clean_exports(self, report: str) -> int:
        """Nothing is deleted first: a failed run leaves the earlier exports as they were."""
        print("Nothing removed: the exports folder is replaced only if the run succeeds.")
        return 0

    def execute(self, report: str) -> int:
        """As the library's, without its closing lines: the runner prints its own."""
        try:
            self.project.run_report(report)
        except RUN_ERRORS as error:
            return self.run_failed(error)
        return 0


class ProjectReproduction(ReproductionCommands):
    adapter_class = SnapshotAdapter
    publisher_class = ProjectPublisher

    def options(self, command: str) -> dict:
        if command == "build-and-publish":  # no folder is deleted first here
            return {"description": "Run a report into its exports folder, then publish it to a location. "
                                   "Every check is on unless turned off."}
        return super().options(command)

    def run_reproduce(self, args) -> int:
        try:
            return super().run_reproduce(args)
        except ValueError as error:  # the run had a setting this checkout does not
            print(f"error: {error}", file=sys.stderr)
            return 2


PUBLICATIONS = PublicationCommands(PUBLISHING)
DATA = DataCommands(PUBLISHING)
REPRODUCTION = ProjectReproduction(PUBLISHING, publications=PUBLICATIONS, data=DATA)
COMMANDS = CommandLine([ProjectSnapshot(), PUBLICATIONS, DATA, GoogleDriveCommands(PUBLISHING), REPRODUCTION])


def snapshot(argv: list[str] | None = None) -> int:
    return COMMANDS.run_group("snapshot", argv)


def main(argv: list[str] | None = None) -> int:
    """`GROUP ...` runs one group as a program named after it, so its usage line starts with that name."""
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in COMMANDS.commands:
        return COMMANDS.run_group(args[0], args[1:])
    return COMMANDS.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
