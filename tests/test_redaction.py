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


def test_create_replaces_tldextract_with_an_offline_extractor(redactor):
    import tldextract

    assert isinstance(tldextract.extract, tldextract.TLDExtract)


def test_event_reason_masks_dates_and_pii_but_non_reason_dates_are_scoped(redactor):
    text = (
        "DOB: 02/03/1980; John Smith contact john.doe@example.org, "
        "phone 248-555-0199; home 123 Main St, Lansing, MI 48375. "
        "The incident occurred 06/01/2022."
    )
    result = redactor.redact_text(text, field="Reason", date_mode="all")
    assert "John Smith" not in result.text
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


def test_ranked_person_names_are_redacted_and_rank_is_preserved(redactor):
    for source, expected in (
        ("Det. Llovio", "Det. [REDACTED]"),
        ("Sgt. Comac", "Sgt. [REDACTED]"),
    ):
        result = redactor.redact_text(source, field="Reason")
        assert result.text == expected

    safe_label = redactor.redact_text("Officer Safety", field="Reason")
    assert safe_label.text == "Officer Safety"


def test_reviewed_pii_blocklist_catches_specific_missed_values(redactor):
    for source in (
        "Det. Llovio",
        "Sgt. Comac",
        "627 Raymond",
        "JAMEL JOY",
        "Therese Calo",
        "Damon Walker",
    ):
        result = redactor.redact_text(source, field="Reason")
        assert REDACTION in result.text
        assert result.text != source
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
    for phrase in (
        "Space Cadet",
        "Robbery Suspect",
        "Wildlife Commercial",
        "Suspect Identification",
        "Communications Center",
        "Fled Scene",
        "Assault Susp",
        "Strangulation Wyoming",
        "Crim Reck",
        "Wanted Fugitive",
    ):
        result = redactor.redact_text(phrase, field="Reason")
        assert result.text == phrase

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


def test_welfare_check_suspicious_reason_stays_visible(redactor):
    for phrase in (
        "Welfare Check - Suspicious",
        "Welfare Check - Suspicious Vehicle Ice Age Trail on Cty Tk H/Oak",
    ):
        result = redactor.redact_text(phrase, field="reason")
        assert result.text == phrase


def test_full_reviewed_non_pii_reason_list_stays_visible(redactor):
    labels = """Robbery Suspect
Wildlife Commercial
Suspect Identification
Communications Center
Fled Scene
Assault Susp
Vehicle
Strangulation Wyoming
Crim Reck
Wanted Fugitive
Offender Vehicle
Felonious Assault
Battery Home Invasion
S2
Officer Safety
X3
Stolen Property
Shooting Suspect
Involved Vehicle
Malicious Mischief
Order Violation
Vehicle Search
Stolen Veh
Cut Down
S33
Misch
Gross Misdemeanor
Stolen MV
Possible Repo
I94
Traffic Pursuit
Felony Crim Damage
Animal Abuse
Active Incident
Check Fraud
Driver
DRIVER DAMAGE
Trailer
Marijuana Case
Felony Fleeing
Cherokee NC
B75
Detroit Highwaymen
Ram
L6
f150
Investigation Atten
Drop
Stolen Property
Wanted Fugitive
Bulletin Fraud BOLO
Victim
CC Fraud
Rogers PD
Wicomico County Sheriff's
Stolen CC
Felony Hit
Run Vehicle
Damage
Hit Skip Vehicle
Run Crash Invest
Vehicle Search
Run - Vehicle
Pedestrian
Driver
Crash
Crim
Of Interest
Homicide Vehicle
Murder Invest
Criminal Justice Intel
Hunman Trafficking
Weapons Run
Boat Larceny Report
Toll Violations
Alert Felony
Academy Sports
Assist Other Agency
P59
Stolen Truck/Trailer Case
Of Interest
Vehicle Search
Jewel
Uhaul
Vehicle Seen
Publix Thefts
Serve
Missing Endangered
Runaway Juv
Biploar
Kia Forte
Whi
Possibly Being Followed
Dangerous
Driver
Active Warrant
Gross Misdemeanor
Felony Warrants
Wanton Endangerment
Vehicle Possible
Straw Purchases
Spotlighting Offense
Case
Space Cadet""".splitlines()
    for label in labels:
        assert redactor.redact_text(label, field="Reason").text == label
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


@pytest.fixture
def people(redactor):
    return Redactor(redactor.analyzer, pseudonym_salt="a-long-enough-test-salt")


def test_people_are_left_alone_unless_pseudonymizing_is_turned_on(redactor):
    row = {"Name": "Zora Quill", "Case #": "2026-000123", "User": "Zora Quill"}
    assert redactor.pseudonymize_row(row) == {}
    assert row == {"Name": "Zora Quill", "Case #": "2026-000123", "User": "Zora Quill"}


def test_a_person_gets_the_same_id_everywhere_whatever_the_spacing_or_case(people):
    row = {" Name": " zora  QUILL ", "User": "Zora Quill", "Case #": "2026-000123"}
    people.pseudonymize_row(row)
    assert row[" Name"] == row["User"] == people.person_id("Zora Quill")
    assert row["Case #"] == "***"
    assert people.person_id("Zane Quinn") != people.person_id("Zora Quill")
    assert Redactor(people.analyzer, pseudonym_salt="another-long-test-salt").person_id("Zora Quill") != people.person_id("Zora Quill")
    assert "Zora" not in people.person_id("Zora Quill")


def test_blank_masked_and_service_account_values_are_kept(people):
    row = {"Name": "***", "User": "Cloud Engineer - Admin - Flock", "Case #": ""}
    assert people.pseudonymize_row(row) == {}
    assert row == {"Name": "***", "User": "Cloud Engineer - Admin - Flock", "Case #": ""}


def test_event_detail_names_use_the_same_ids(people):
    reset = people.redact_event_details("Message: Password Reset Initialized\nReset User: Zora Quill\nUser Email: zq@example.org\n", entity_type="user")
    first = people.redact_event_details("FirstName: Zora\nName: Zora Quill\n", entity_type="user")
    assert people.person_id("Zora Quill") in reset.text and "Quill" not in reset.text and "zq@example.org" not in reset.text
    assert people.person_id("Zora") in first.text and people.person_id("Zora Quill") in first.text


def test_redact_csv_pseudonymizes_the_user_column_of_an_event_log(people, tmp_path):
    source, target = tmp_path / "events.csv", tmp_path / "out.csv"
    source.write_text("Timestamp,User,Event Type,Entity Type,Entity Details,Event Id\n"
                      "2026-08-17T19:15:56.000Z,Zora Quill,delete,networkShare,Network Name: Example PD,e1\n", encoding="utf-8")
    counts = redact_csv(source, target, people)
    row = next(csv.DictReader(target.open(encoding="utf-8")))
    assert row["User"] == people.person_id("Zora Quill") and counts["PSEUDONYMIZED_USER"] == 1
    assert row["Entity Details"].startswith("Network Name: Example PD")


def test_known_names_are_replaced_in_hotlist_names_and_audience_lists_in_any_file(people, tmp_path):
    source, target = tmp_path / "events.csv", tmp_path / "out.csv"
    source.write_text(
        "Timestamp,User,Event Type,Entity Type,Entity Details,Event Id\n"
        '2026-08-27T17:02:39.000Z,Zora Quill,create,customHotlist,"Name: Quill\nAudience Users: Zora Quill, Mac Donald\n",e1\n'
        '2026-08-27T17:08:00.000Z,Mac Donald,create,Custom Hotlist Entry,Hotlist Name: Zora Quill\n,e2\n'
        '2026-08-27T17:09:00.000Z,Mac Donald,create,networkShare,"Receiving Organization: Quill County MI SO\n",e3\n', encoding="utf-8")
    redact_csv(source, target, people)
    text = target.read_text(encoding="utf-8")
    assert "Quill" in text and text.count("Quill") == 1            # only the agency name keeps its word
    assert "Mac Donald" not in text and "Zora" not in text
    assert text.count(people.person_id("Zora Quill")) == 4          # user, hotlist surname, audience, hotlist entry name
    assert "Receiving Organization: Quill County MI SO" in text


def test_a_surname_shared_by_two_people_still_gets_replaced(people, tmp_path):
    source, target = tmp_path / "events.csv", tmp_path / "out.csv"
    source.write_text("Timestamp,User,Event Type,Entity Type,Entity Details,Event Id\n"
                      '2026-08-27T17:02:39.000Z,Zora Quill,create,customHotlist,"Name: Quill\n",e1\n'
                      '2026-08-27T17:03:39.000Z,Zane Quill,create,customHotlist,"Name: Quill\n",e2\n', encoding="utf-8")
    redact_csv(source, target, people)
    assert "Quill" not in target.read_text(encoding="utf-8")
