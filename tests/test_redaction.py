"""Regression cases for field-scoped local redaction."""

import csv

import pytest

from flock.redaction import REDACTION, Redactor, redact_csv


@pytest.fixture(scope="module")
def redactor():
    pytest.importorskip("presidio_analyzer")
    pytest.importorskip("spacy")
    try:
        return Redactor.create()
    except OSError as exc:
        pytest.skip(f"spaCy model not installed: {exc}")


def test_event_reason_masks_dates_and_pii_but_non_reason_dates_are_scoped(redactor):
    text = (
        "DOB: 02/03/1980; John Doe contact john.doe@example.org, "
        "phone 248-555-0199; home 123 Main St, Lansing, MI 48375. "
        "The incident occurred 06/01/2022."
    )
    result = redactor.redact_text(text, field="Reason", date_mode="all")
    assert "John Doe" not in result.text
    assert "john.doe@example.org" not in result.text
    assert "248-555-0199" not in result.text
    assert "123 Main St" not in result.text
    assert "02/03/1980" not in result.text
    assert "06/01/2022" not in result.text


def test_audit_reason_redacts_only_dates_with_dob_context(redactor):
    row = {
        " Reason": "DOB: 02/03/1980; Incident occurred 06/01/2022.",
        " Time Frame": "01/01/2020 - 01/03/2020",
    }
    output, _ = redactor.redact_audit_row(row)
    assert "02/03/1980" not in output[" Reason"]
    assert "06/01/2022" in output[" Reason"]
    assert output[" Time Frame"] == row[" Time Frame"]


def test_prompt_redacts_dob_date_but_keeps_other_dates(redactor):
    row = {"Text Prompt": "Find John Smith, DOB 02/03/1980; event was 06/01/2022."}
    output, _ = redactor.redact_audit_row(row)
    assert "02/03/1980" not in output["Text Prompt"]
    assert "06/01/2022" in output["Text Prompt"]


def test_free_text_plate_requires_plate_context(redactor):
    result = redactor.redact_text(
        "Plate ABC1234 was seen on 06/01/2022.", field="Reason", date_mode="none"
    )
    assert "ABC1234" not in result.text
    ordinary = redactor.redact_text("Plate number three was seen.", field="Reason")
    assert "Plate number three" in ordinary.text


def test_structured_event_details_skip_case_and_official_fields(redactor):
    details = (
        "License: ABC1234\n"
        "Reason: Jane Doe lives at 123 Oak Street, Lansing, MI 48375. DOB 04/05/1985.\n"
        "Case: 2026-000123\n"
        "Receiving Organization: Example Police Department\n"
        "Expiry: 2026-07-01\n"
        "Reset User: Officer Jane Doe\n"
    )
    result = redactor.redact_event_details(details)
    assert f"License: {REDACTION}" in result.text
    assert "Jane Doe lives at" not in result.text
    assert "123 Oak Street" not in result.text
    assert "04/05/1985" not in result.text
    assert "Case: 2026-000123" in result.text
    assert "Receiving Organization: Example Police Department" in result.text
    assert "Expiry: 2026-07-01" in result.text
    assert "Reset User: Officer Jane Doe" in result.text


def test_hotlist_camera_and_structured_fields_are_preserved(redactor):
    details = (
        "Hotlist Name: John Smith\n"
        "Camera Names: 123 Oak Street\n"
        "Deleted Plates: License: ABC1234\n"
        "Recipient Organizations: John Doe Police Department\n"
        "Permissions Not Available for Request: Admin\n"
        "New Mexico: Jane Doe\n"
        "Case: 24-8675309\n"
        "Network Name: Example Police\n"
        "Reset User: Jane Doe\n"
    )
    result = redactor.redact_event_details(details)
    assert "Hotlist Name: John Smith" in result.text
    assert "Camera Names: 123 Oak Street" in result.text
    assert "Deleted Plates: License: [REDACTED]" in result.text
    assert "Recipient Organizations: John Doe Police Department" in result.text
    assert "Permissions Not Available for Request: Admin" in result.text
    assert "New Mexico: Jane Doe" in result.text
    assert "Case: 24-8675309" in result.text
    assert "Network Name: Example Police" in result.text
    assert "Reset User: Jane Doe" in result.text


def test_role_name_is_not_treated_as_person(redactor):
    result = redactor.redact_event_details("Name: Admin", entity_type="role")
    assert result.text == "Name: Admin"


def test_reason_suffix_person_and_acronym_filter(redactor):
    reason = "Threats/Harassment - Jordan Example Threats"
    result = redactor.redact_text(reason, field="Reason")
    assert "Jordan Example" not in result.text
    acronym = redactor.redact_text("LFA", field="Reason")
    assert acronym.text == "LFA"
    leo_code = redactor.redact_text(
        "Disorderly Conduct/Disturbance - Leo", field="Reason"
    )
    assert leo_code.text == "Disorderly Conduct/Disturbance - Leo"
    leo_name = redactor.redact_text(
        "Disorderly Conduct/Disturbance - Leo Smith", field="Reason"
    )
    assert "Leo Smith" not in leo_name.text
    case_reference = redactor.redact_text(
        "Wanted Person (Arrest Warrant/Fugitive) - ME-73-001104", field="Reason"
    )
    assert case_reference.text.endswith("ME-73-001104")
    short_code = redactor.redact_text(
        "Wanted Person (Arrest Warrant/Fugitive) - s17", field="Reason"
    )
    assert short_code.text.endswith("s17")


def test_reviewed_dropdown_reason_labels_stay_visible_and_dob_is_narrow(redactor):
    label = redactor.redact_text("Credit card fraud", field="Reason")
    assert label.text == "Credit card fraud"
    sex_offense = redactor.redact_text("Sex Offenses - CSC", field="Reason")
    assert sex_offense.text == "Sex Offenses - CSC"
    operation_label = redactor.redact_text(
        "Stolen Property Offenses - Operation Berry Picker", field="Reason"
    )
    assert operation_label.text == "Stolen Property Offenses - Operation Berry Picker"
    suffix_label = redactor.redact_text("B/M - Darker Skin Tone", field="Reason")
    assert suffix_label.text == "B/M - Darker Skin Tone"
    dob_reason = redactor.redact_text(
        "DOB: 11/19/1990 - FELONY FRAUD WARRANTS", field="Reason", date_mode="all"
    )
    assert dob_reason.text == "DOB: [REDACTED] - FELONY FRAUD WARRANTS"
    person_reason = redactor.redact_text(
        "DOB: 11/19/1990; John Smith was identified.", field="Reason", date_mode="all"
    )
    assert "John Smith" not in person_reason.text
    assert "11/19/1990" not in person_reason.text


def test_user_field_uses_stable_initials_and_collision_numbers(redactor):
    first = redactor.redact_event_details("User: Zora Quill")
    repeat = redactor.redact_event_details("User: Zora Quill")
    second = redactor.redact_event_details("User: Zane Quinn")
    audience = redactor.redact_event_details("Audience Users: Zora Quill")
    user_name = redactor.redact_event_details("Name: Zane Quinn", entity_type="user")
    assert first.text == "User: ZQ1"
    assert repeat.text == "User: ZQ1"
    assert second.text == "User: ZQ2"
    assert audience.text == "Audience Users: ZQ1"
    assert user_name.text == "Name: ZQ2"


def test_audit_rows_mask_plate_reason_and_prompt_but_keep_official_name(redactor):
    row = {
        "Name": "Officer Jane Doe",
        "Org Name": "Example Police Department",
        "License Plate": "ABC1234",
        "Reason": "John Smith lives at 123 Oak Street, Lansing, MI 48375.",
        "Time Frame": "01/01/2020 - 01/03/2020",
        "Case #": "2026-000123",
        "Text Prompt": "Look for Jane Doe at 123 Oak Street.",
    }
    redacted, counts = redactor.redact_audit_row(row)
    assert redacted["License Plate"] == REDACTION
    assert "John Smith" not in redacted["Reason"]
    assert "123 Oak Street" not in redacted["Reason"]
    assert "Jane Doe" not in redacted["Text Prompt"]
    assert redacted["Name"] == row["Name"]
    assert redacted["Org Name"] == row["Org Name"]
    assert redacted["Case #"] == row["Case #"]
    assert redacted["Time Frame"] == row["Time Frame"]
    assert counts["LICENSE_PLATE"] == 1


def test_audit_header_whitespace_is_normalized(redactor):
    row = {
        " License Plate": "ABC1234",
        " Reason": "DOB 02/03/1980",
        " Case #": "00123",
    }
    redacted, _ = redactor.redact_audit_row(row)
    assert redacted[" License Plate"] == REDACTION
    assert "02/03/1980" not in redacted[" Reason"]
    assert redacted[" Case #"] == "00123"


def test_csv_streaming_writes_separate_file_and_preserves_source(tmp_path, redactor):
    source = tmp_path / "input.csv"
    target = tmp_path / "redacted.csv"
    with source.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["License Plate", "Reason", "Case #"])
        writer.writeheader()
        writer.writerow({"License Plate": "ABC1234", "Reason": "DOB 02/03/1980", "Case #": "00123"})
    original = source.read_text(encoding="utf-8")
    counts = redact_csv(source, target, redactor)
    with target.open(newline="", encoding="utf-8") as handle:
        row = next(csv.DictReader(handle))
    assert row["License Plate"] == REDACTION
    assert "02/03/1980" not in row["Reason"]
    assert row["Case #"] == "00123"
    assert source.read_text(encoding="utf-8") == original
    assert counts["ROWS_SCANNED"] == 1
    with pytest.raises(FileExistsError):
        redact_csv(source, target, redactor)
