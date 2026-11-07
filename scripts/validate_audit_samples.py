#!/usr/bin/env python3
"""Validate redaction policy on deterministic samples from audit CSV files.

Uses reservoir sampling across each file; prints only filenames, counts, and
aggregate detector categories. It does not save sample text or redacted output.
"""

from __future__ import annotations

import argparse
import csv
import random
import re
import time
from collections import Counter
from pathlib import Path

from flock.redaction import REDACTION, Redactor

SEED = 20261108
KEEP_COLUMNS = ("Name", "Org Name", "Case #", "Time Frame", "Search Time", "Search Type")
DATE_PATTERN = re.compile(
    r"(?i)\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|20\d{2}-\d{2}-\d{2}|"
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    r"\s+\d{1,2}(?:,?\s+20\d{2})?)\b"
)
DOB_CUE = re.compile(r"(?i)\b(?:dob|d\.?o\.?b\.?|date of birth|birth(?:day|date)?|born)\b")
BOUNDARY = re.compile(r"[.;?!\n]")


def value_for(row: dict[str, str], column: str) -> str:
    key = next((k for k in row if k.strip().casefold() == column.casefold()), None)
    return (row.get(key) or "") if key else ""


def has_nearby_dob_cue(text: str, start: int, end: int) -> bool:
    before = BOUNDARY.split(text[max(0, start - 80):start])[-1]
    after = BOUNDARY.split(text[end:min(len(text), end + 80)])[0]
    return bool(DOB_CUE.search(before) or DOB_CUE.search(after))


def sample_rows(path: Path, count: int, rng: random.Random) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]], int, int, int]:
    positive: list[dict[str, str]] = []
    controls: list[dict[str, str]] = []
    positive_seen = control_seen = 0
    reason_date_count = reason_date_cue_count = 0
    cue_rows: list[dict[str, str]] = []
    seen = 0
    with path.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            seen += 1
            reason = value_for(row, "Reason")
            row_has_cue_date = False
            for date in DATE_PATTERN.finditer(reason):
                reason_date_count += 1
                if has_nearby_dob_cue(reason, date.start(), date.end()):
                    reason_date_cue_count += 1
                    row_has_cue_date = True
            if row_has_cue_date:
                cue_rows.append(row)
            value = value_for(row, "License Plate").strip()
            destination = positive if value and value.casefold() not in {"nan", "none", "null", "n/a"} else controls
            if destination is positive:
                positive_seen += 1
                local_seen = positive_seen
            else:
                control_seen += 1
                local_seen = control_seen
            if len(destination) < count:
                destination.append(row)
            else:
                slot = rng.randrange(local_seen)
                if slot < count:
                    destination[slot] = row
    return positive, controls, cue_rows, seen, reason_date_count, reason_date_cue_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", required=True, type=Path,
                        help="Audit CSV to validate; repeat for each file.")
    parser.add_argument("--sample-size", type=int, default=50)
    args = parser.parse_args()
    redactor = Redactor.create()
    rng = random.Random(SEED)
    failures = 0
    total_rows = total_sampled = plate_values = 0
    reason_date_count = reason_date_cue_count = 0
    cue_rows: list[dict[str, str]] = []
    aggregate: Counter[str] = Counter()
    start = time.perf_counter()
    for path in args.input:
        positives, controls, file_cue_rows, population, file_date_count, file_date_cue_count = sample_rows(path, args.sample_size, rng)
        cue_rows.extend(file_cue_rows)
        reason_date_count += file_date_count
        reason_date_cue_count += file_date_cue_count
        sample = positives + controls
        total_rows += population
        total_sampled += len(sample)
        file_plates = 0
        for row in sample:
            output, counts = redactor.redact_audit_row(row)
            aggregate.update(counts)
            plate = value_for(row, "License Plate").strip()
            if plate:
                file_plates += 1
                if value_for(output, "License Plate") != REDACTION:
                    failures += 1
            for column in KEEP_COLUMNS:
                original_key = next((k for k in row if k.strip().casefold() == column.casefold()), None)
                output_key = next((k for k in output if k.strip().casefold() == column.casefold()), None)
                if original_key and output_key and output.get(output_key) != row.get(original_key):
                    failures += 1
        plate_values += file_plates
        print(f"{path.name}: population={population}, sampled={len(sample)} ({len(positives)} populated-plate / {len(controls)} controls), plates masked={file_plates}")
    print(f"total rows represented: {total_rows}; rows analyzed: {total_sampled}")
    print(f"sampled plate values: {plate_values}; preserved-field mismatches: {failures}")
    print(f"Reason date patterns across audit exports: {reason_date_count}; with nearby DOB cue: {reason_date_cue_count}")
    cue_detected = cue_candidates = 0
    for row in cue_rows:
        reason = value_for(row, "Reason")
        expected = [m for m in DATE_PATTERN.finditer(reason) if has_nearby_dob_cue(reason, m.start(), m.end())]
        found = [
            (start, end) for start, end, kind in redactor._pii_spans(reason, person=False, date_mode="dob_context")
            if kind == "DATE_TIME_IN_REASON"
        ]
        cue_candidates += len(expected)
        cue_detected += sum(any(start < end2 and end > start2 for start2, end2 in found) for start, end in ((m.start(), m.end()) for m in expected))
    print(f"Presidio recognized DOB-cued Reason date patterns: {cue_detected}/{cue_candidates} across all cue-positive audit records")
    print(f"aggregate sampled redactions: {dict(sorted(aggregate.items()))}")
    print(f"elapsed: {time.perf_counter() - start:.2f}s")
    if failures:
        print("validation: FAIL")
        return 1
    if cue_detected < cue_candidates:
        print("validation: FAIL (some DOB-cued date patterns were not recognized)")
        return 1
    print("validation: PASS for sampled plate columns and preserved fields; free-text recall is not established")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
