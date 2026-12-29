"""Run the tracked notebook source in isolation, then export and seal the report.

By default the result goes to a new run folder under --output-dir. With --in-place it replaces
the report's own exports folder, but only once the run has succeeded.
"""
import argparse
import tomllib
from pathlib import Path

from flock.config import BASE_DIR, CODE_DIR
from civic_notebook_tools.project.registry import report_entries
from flock.runner import execute, refresh_exports
from flock.template_snapshot.snapshot_adapter import DEFAULT_CELL_TIMEOUT
from flock.storage.base import LocationError, StorageError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--in-place', action='store_true',
                        help="Replace the report's exports folder instead of making a new run folder")
    parser.add_argument('--input-dir', type=Path, default=BASE_DIR / 'data')
    parser.add_argument('--output-dir', type=Path, default=BASE_DIR / 'exports' / 'runs',
                        help='Where run folders go (not used with --in-place)')
    parser.add_argument('--report', help='The report to run (an id in config/reports.toml; default: every report)')
    parser.add_argument('--kernel-name', default=None)
    parser.add_argument('--timeout', type=int, default=None,
                        help=f'Seconds a cell may run (default: [snapshot] timeout in config/reports.toml, else {DEFAULT_CELL_TIMEOUT})')
    args = parser.parse_args()
    if args.report:
        reports = [args.report]
    else:
        config = tomllib.loads((CODE_DIR / 'config' / 'reports.toml').read_text(encoding='utf-8'))
        reports = [entry['id'] for entry in report_entries(config)]
    try:  # a guide publication that cannot be found is said plainly, before anything long starts
        for report in reports:  # the first failure stops the rest
            print(f'\nReport: {report}', flush=True)
            if args.in_place:
                refresh_exports(input_dir=args.input_dir, report_id=report,
                                kernel_name=args.kernel_name, timeout=args.timeout)
            else:
                execute(input_dir=args.input_dir, output_root=args.output_dir, report_id=report,
                        kernel_name=args.kernel_name, timeout=args.timeout)
    except (LocationError, StorageError) as error:
        raise SystemExit(f'error: {error}') from error


if __name__ == '__main__':
    main()
