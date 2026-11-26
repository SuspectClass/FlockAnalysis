"""Run the shared baseline comparator mutation check against a capture."""

import argparse
import json
from pathlib import Path
import sys

from .snapshot_adapter import SnapshotAdapter


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--config", default="config/reports.toml")
    args = parser.parse_args(argv)
    try:
        adapter = SnapshotAdapter(args.project_root.resolve(), args.config)
        print(json.dumps(adapter.self_test(args.baseline), indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
