#!/usr/bin/env python3
"""Build the standard redacted Novi input tree.

Audit CSVs under novi/ are redacted. FOIA Markdown and the listed reviewed
support files are copied unchanged. Use a fresh output root for each run.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT_ROOT = PROJECT_ROOT / "data"
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "tmp" / "redacted-data"
TREE_SCRIPT = Path(__file__).with_name("redact_data_tree.py")

COPY_FILES = (
    "novi/ParticipatingAgencies10202026pm.xlsx",
    "novi/ice_287g_sources.csv",
    "novi/ice_287g_aliases.csv",
    "novi/ij/ij_alpr_abuse.csv",
    "novi/ij/ij_flock_matches.csv",
    "novi/ij/ij_corrections.csv",
    "supplemental_agency_data.csv",
    "novi/ij/ij_review.csv",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, default=DEFAULT_INPUT_ROOT,
                        help=f"Source data tree (default: {DEFAULT_INPUT_ROOT})")
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT,
                        help=f"New output tree (default: {DEFAULT_OUTPUT_ROOT})")
    args = parser.parse_args()

    command = [
        sys.executable, str(TREE_SCRIPT),
        "--input-root", str(args.input_root),
        "--output-root", str(args.output_root),
        "--redact-glob", "novi/*.csv",
        "--copy-glob", "novi/foia/*.md",
    ]
    for relative_path in COPY_FILES:
        command.extend(("--copy-file", relative_path))
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
