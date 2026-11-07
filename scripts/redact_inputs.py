#!/usr/bin/env python3
"""Create a separate local redacted CSV copy using Flock's field policy.

Example:
  poetry run python scripts/redact_inputs.py \
      --input ../data/input.csv \
      --output ../data/redacted/input.csv

Only aggregate counts are printed. Existing outputs and source files are never
overwritten. A generated file is a prototype output pending validation.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from flock.redaction import Redactor, redact_csv


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    start = time.perf_counter()
    redactor = Redactor.create()
    initialized = time.perf_counter()
    counts = redact_csv(args.input, args.output, redactor)
    elapsed = time.perf_counter() - start
    print(f"rows scanned: {counts.pop('ROWS_SCANNED', 0)}")
    print(f"output: {args.output}")
    print(f"redactions by type: {dict(sorted(counts.items()))}")
    print(f"Presidio initialization: {initialized - start:.2f}s; total elapsed: {elapsed:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
