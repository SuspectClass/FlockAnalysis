#!/usr/bin/env python3
"""Run privacy-safe checks on an event-style audit CSV.

The script emits counts and row numbers only. It validates all explicit plate
labels and email patterns in the file, DOB-cued date examples, and a balanced
positive/control sample. It does not claim complete PII accuracy.
"""

from __future__ import annotations

import csv
import random
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flock.redaction import DETAIL_FIELD, Redactor

DATE = re.compile(r"\b(?:\d{1,2}[/-]){2}\d{2,4}\b")
LABELLED_PLATE = re.compile(r"(?i)(?<=License: )[A-Z0-9]{5,8}\b")
EMAIL = re.compile(r"(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b")
SAMPLE_SIZE = 25
SEED = 20261107
DOB_CUE = re.compile(r"(?i)\b(?:dob|d\.?o\.?b\.?|date of birth|birth(?:day|date)?|born)\b")
BOUNDARY = re.compile(r"[.;?!\n]")


@dataclass
class ValidationSample:
    row_number: int
    text: str
    group: str


def select_sample(rows: list[dict[str, str]]) -> list[ValidationSample]:
    """Select a deterministic positive/control sample from the supplied file."""
    plate_rows = [
        i for i, row in enumerate(rows, 1)
        if LABELLED_PLATE.search(row.get("Entity Details", "") or "")
    ]

    def contains_reason_date(value: str) -> bool:
        return bool(DATE.search(fields(value).get("reason", "")))

    controls = [
        i for i, row in enumerate(rows, 1)
        if row.get("Entity Type") == "networkShare"
        and not LABELLED_PLATE.search(row.get("Entity Details", "") or "")
        and not EMAIL.search(row.get("Entity Details", "") or "")
        and not contains_reason_date(row.get("Entity Details", "") or "")
    ]
    rng = random.Random(SEED)
    if len(plate_rows) < SAMPLE_SIZE:
        raise ValueError(f"Need {SAMPLE_SIZE} explicit plate examples; found {len(plate_rows)}")
    positive_ids = set(rng.sample(plate_rows, SAMPLE_SIZE))
    if len(controls) < SAMPLE_SIZE:
        raise ValueError("Not enough network-share control records")
    control_ids = set(rng.sample(controls, SAMPLE_SIZE))

    selected = [
        ValidationSample(
            i,
            rows[i - 1].get("Entity Details", "") or "",
            "positive" if i in positive_ids else "control",
        )
        for i in sorted(positive_ids | control_ids)
    ]
    if len(selected) != SAMPLE_SIZE * 2:
        raise ValueError("Sample is not exactly balanced")
    return selected


def fields(text: str) -> dict[str, str]:
    matches = list(DETAIL_FIELD.finditer(text))
    return {
        match.group(1).strip().lower(): text[match.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)].strip()
        for i, match in enumerate(matches)
    }


def _has_nearby_dob_cue(text: str, start: int, end: int) -> bool:
    before = BOUNDARY.split(text[max(0, start - 80):start])[-1]
    after = BOUNDARY.split(text[end:min(len(text), end + 80)])[0]
    return bool(DOB_CUE.search(before) or DOB_CUE.search(after))


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path,
                        help="Event-style audit CSV to validate.")
    args = parser.parse_args()
    with args.input.open(newline="", encoding="utf-8-sig") as source:
        rows = list(csv.DictReader(source))
    redactor = Redactor.create()
    errors: list[str] = []
    counts: Counter[str] = Counter()
    results: dict[int, str] = {}
    for row_number, row in enumerate(rows, 1):
        original = row.get("Entity Details", "") or ""
        result = redactor.redact_event_details(original, entity_type=row.get("Entity Type", "") or "")
        results[row_number] = result.text
        counts.update(result.counts)
        counts["ROWS_SCANNED"] += 1

    plate_total = sum(len(LABELLED_PLATE.findall(row.get("Entity Details", "") or "")) for row in rows)
    plate_remaining = sum(len(LABELLED_PLATE.findall(results[i])) for i in range(1, len(rows) + 1))
    plate_fail_rows = [i for i, row in enumerate(rows, 1) if LABELLED_PLATE.search(results[i])]
    email_total = sum(len(EMAIL.findall(row.get("Entity Details", "") or "")) for row in rows)
    email_remaining = sum(len(EMAIL.findall(results[i])) for i in range(1, len(rows) + 1))
    counts["EXPLICIT_PLATE_VALUES"] = plate_total
    counts["PLATE_VALUES_REMAINING"] = plate_remaining
    counts["EMAILS_FOUND_BY_PATTERN"] = email_total
    counts["EMAILS_REMAINING"] = email_remaining
    if plate_remaining:
        errors.append(f"{plate_remaining} labeled plate value(s) remain")
    if email_remaining:
        errors.append(f"{email_remaining} email pattern(s) remain")

    dob_dates = 0
    dob_dates_remaining = 0
    dob_fail_rows = []
    for row_number, row in enumerate(rows, 1):
        original_fields = fields(row.get("Entity Details", "") or "")
        output_fields = fields(results[row_number])
        for field_name in ("reason", "text prompt"):
            original_text = original_fields.get(field_name, "")
            output_text = output_fields.get(field_name, "")
            original_matches = [match for match in DATE.finditer(original_text)
                                if _has_nearby_dob_cue(original_text, match.start(), match.end())]
            output_matches = [match for match in DATE.finditer(output_text)
                              if _has_nearby_dob_cue(output_text, match.start(), match.end())]
            dob_dates += len(original_matches)
            dob_dates_remaining += len(output_matches)
            if output_matches:
                dob_fail_rows.append(row_number)
    counts["DOB_CUED_DATES"] = dob_dates
    counts["DOB_CUED_DATES_REMAINING"] = dob_dates_remaining
    if dob_dates_remaining:
        errors.append(f"{dob_dates_remaining} DOB-cued date value(s) remain")

    sample = select_sample(rows)
    controls = [record for record in sample if record.group == "control"]
    protected = {"case", "case #", "case number", "expiry", "receiving organization", "network name", "state", "reset user"}
    protected_values_changed = 0
    controls_changed = 0
    for record in sample:
        before = fields(record.text)
        after = fields(results[record.row_number])
        if record.group == "control" and results[record.row_number] != record.text:
            controls_changed += 1
        for key in protected:
            if key in before and before.get(key) != after.get(key):
                protected_values_changed += 1
    counts["CONTROL_RECORDS"] = len(controls)
    counts["CONTROL_RECORDS_CHANGED"] = controls_changed
    counts["PROTECTED_FIELD_VALUES_CHANGED"] = protected_values_changed
    if protected_values_changed:
        errors.append(f"{protected_values_changed} protected structured-field value(s) changed")
    print(f"rows scanned: {counts['ROWS_SCANNED']}")
    print(f"labeled plates masked: {plate_total - plate_remaining}/{plate_total}")
    print(f"email patterns masked: {email_total - email_remaining}/{email_total}")
    print(f"DOB-cued dates masked in Reason/Text Prompt: {dob_dates - dob_dates_remaining}/{dob_dates}")
    print(f"ordinary controls: {len(controls)}; changed controls: {controls_changed}")
    print(f"protected structured values changed: {protected_values_changed}")
    if plate_fail_rows:
        print(f"plate-match rows still visible (row numbers only): {plate_fail_rows}")
    if dob_fail_rows:
        print(f"DOB-cued date rows still visible: {sorted(set(dob_fail_rows))}")
    print(f"redactions by type: {dict(sorted((k, v) for k, v in counts.items() if k not in {'ROWS_SCANNED', 'EXPLICIT_PLATE_VALUES', 'PLATE_VALUES_REMAINING', 'EMAILS_FOUND_BY_PATTERN', 'EMAILS_REMAINING', 'DOB_CUED_DATES', 'DOB_CUED_DATES_REMAINING', 'CONTROL_RECORDS', 'CONTROL_RECORDS_CHANGED', 'PROTECTED_FIELD_VALUES_CHANGED'}))}")
    if errors:
        print("validation: FAIL")
        for error in errors:
            print(f"- {error}")
        return 1
    print("validation: PASS for these explicit fixtures and controls; name/address recall is not established")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
