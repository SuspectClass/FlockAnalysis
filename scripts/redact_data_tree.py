#!/usr/bin/env python3
"""Create a parallel data tree with selected CSV files redacted.

Paths are relative to the input and output roots. Every source to redact or
copy must be selected explicitly. Source files are preserved; existing outputs
are never overwritten. Only aggregate redaction counts are printed.

Example:
  poetry run python scripts/redact_data_tree.py \
      --input-root ../data \
      --output-root ../data/redacted \
      --redact-glob 'audit/*.csv' \
      --copy-glob 'reference/*.csv'
"""

from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path

from flock.redaction import Redactor, learn_people_from_csv, redact_csv


def _relative_matches(root: Path, patterns: list[str], *, label: str) -> list[Path]:
    matches: list[Path] = []
    for pattern in patterns:
        relative = Path(pattern)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"{label} patterns must stay inside the input root: {pattern!r}")
        found = sorted(path for path in root.glob(pattern) if path.is_file())
        if not found:
            raise FileNotFoundError(f"{label} pattern matched no files: {pattern!r}")
        matches.extend(found)
    unique = list(dict.fromkeys(matches))
    return unique


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", required=True, type=Path,
                        help="Root containing source data files.")
    parser.add_argument("--output-root", required=True, type=Path,
                        help="Separate root for generated redacted and copied files.")
    parser.add_argument("--redact-glob", action="append", default=[], metavar="PATTERN",
                        help="Relative glob of CSV files to redact; repeat as needed.")
    parser.add_argument("--copy-glob", action="append", default=[], metavar="PATTERN",
                        help="Relative glob of reviewed-safe files to copy unchanged; repeat as needed.")
    parser.add_argument("--copy-file", action="append", default=[], metavar="PATH",
                        help="Relative reviewed-safe file to copy unchanged; repeat as needed.")
    parser.add_argument("--pseudonymize-people", action="store_true",
                        help="Also replace the searcher and event-user names, and mask case numbers: each name becomes "
                             "Officer-<hash>, the same ID in every file. Needs --pseudonym-salt-file.")
    parser.add_argument("--pseudonym-salt-file", type=Path, metavar="FILE",
                        help="File holding the secret salt for the hash. Keep it out of the repository and the "
                             "published data; the same salt gives the same IDs on every run.")
    args = parser.parse_args()
    if not args.redact_glob:
        parser.error("at least one --redact-glob is required")
    if args.pseudonymize_people != bool(args.pseudonym_salt_file):
        parser.error("--pseudonymize-people and --pseudonym-salt-file go together")
    salt = None
    if args.pseudonym_salt_file:
        salt = args.pseudonym_salt_file.expanduser().read_text(encoding="utf-8").strip()
        if len(salt) < 16:
            parser.error("the salt file must hold at least 16 characters")

    input_root = args.input_root.expanduser().resolve()
    output_root = args.output_root.expanduser().resolve()
    if not input_root.is_dir():
        parser.error(f"input root is not a directory: {input_root}")
    try:
        output_root.relative_to(input_root)
    except ValueError:
        pass
    else:
        parser.error("output root must be outside the input root")
    redact_sources = _relative_matches(input_root, args.redact_glob, label="redaction")
    copy_sources = _relative_matches(input_root, args.copy_glob, label="copy") if args.copy_glob else []
    for name in args.copy_file:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            parser.error(f"copy paths must stay inside the input root: {name!r}")
        source = input_root / relative
        if not source.is_file():
            parser.error(f"copy file does not exist: {source}")
        copy_sources.append(source)
    copy_sources = list(dict.fromkeys(copy_sources))

    overlap = set(redact_sources) & set(copy_sources)
    if overlap:
        parser.error("a file cannot be selected for both redaction and unchanged copying: "
                     + ", ".join(str(path.relative_to(input_root)) for path in sorted(overlap)))
    selected = [(source, "redact") for source in redact_sources] + [(source, "copy") for source in copy_sources]
    targets = [(source, output_root / source.relative_to(input_root), mode) for source, mode in selected]
    existing = [str(target) for _, target, _ in targets if target.exists()]
    if existing:
        parser.error("output files already exist; choose a new output root: " + ", ".join(existing))
    same_path = [str(source) for source, target, _ in targets if source.resolve() == target.resolve()]
    if same_path:
        parser.error("output root would overwrite source files: " + ", ".join(same_path))

    output_root.mkdir(parents=True, exist_ok=True)
    redactor = Redactor.create(pseudonym_salt=salt)
    for source, _, mode in targets:  # every name found in any file is replaced in all of them
        if mode == "redact":
            learn_people_from_csv(source, redactor)
    for source, target, mode in targets:
        if mode == "redact":
            start = time.perf_counter()
            counts = redact_csv(source, target, redactor)
            rows = counts.pop("ROWS_SCANNED", 0)
            print(f"{source.relative_to(input_root)}: rows={rows}, "
                  f"redactions={dict(sorted(counts.items()))}, elapsed={time.perf_counter() - start:.2f}s")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            print(f"Copied unchanged: {source.relative_to(input_root)}")
    print(f"Output root: {output_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
