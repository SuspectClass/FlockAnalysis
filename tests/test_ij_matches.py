import json

import pandas as pd
import pytest

from flock.ij_matches import load_ij_matches

IJ_COLUMNS = ['incident_id', 'source_title', 'location', 'state', 'date_display', 'date_raw', 'incident_type',
              'camera_vendor', 'summary', 'original_source_url', 'latitude', 'longitude', 'quality_flags',
              'database_url']
MATCH_COLUMNS = ['incident_id', 'flock_agency_name', 'agency_state', 'agency_key', 'decision_source']
CORRECTION_COLUMNS = ['scope', 'incident_id', 'original_source_url', 'field', 'original_value', 'corrected_value', 'note']


def _ij(tmp_path):
    rows = [
        [1, 'A title', 'Adrian', 'Michigan', 'January 2025', '2025-01-01', 'Error', 'Flock', 'Summary A', 'https://a', 0, 0, '', 'db'],
        [2, 'B title', 'Joliet', 'Illinois', 'February 2025', '2025-02-01', 'Misuse', 'Flock', 'Summary B', 'https://b', 0, 0, '', 'db'],
        [3, 'C title', 'Nowhere', 'Ohio', 'March 2025', '2025-03-01', 'Misuse', 'Flock', 'Summary C', 'https://c', 0, 0, '', 'db'],
    ]
    path = tmp_path / 'ij_alpr_abuse_all_2026_01_01.csv'
    pd.DataFrame(rows, columns=IJ_COLUMNS).to_csv(path, index=False)
    return path


def _csv(path, columns, rows):
    pd.DataFrame(rows, columns=columns).to_csv(path, index=False)
    return path


def _matches(tmp_path, rows):
    return _csv(tmp_path / 'matches.csv', MATCH_COLUMNS, rows)


def _corrections(tmp_path, rows=()):
    return _csv(tmp_path / 'corrections.csv', CORRECTION_COLUMNS, list(rows))


def test_only_matched_incidents_are_rows_with_the_agency_columns(tmp_path):
    matches = _matches(tmp_path, [['2', 'Joliet IL PD', 'IL', 'joliet pd', 'human'],
                                  ['1', 'Adrian MI PD', 'MI', 'adrian pd', 'agent']])
    frame, provenance = load_ij_matches(_ij(tmp_path), matches, _corrections(tmp_path))
    assert list(frame.incident_id) == [1, 2]
    assert list(frame.matched_department) == ['Adrian MI PD', 'Joliet IL PD']
    assert list(frame.matched_state_code) == ['MI', 'IL']
    assert list(frame.matched_agency_key) == ['adrian pd', 'joliet pd']
    assert list(frame.decision_source) == ['agent', 'human']
    assert provenance.rows.iloc[0] == 3


def test_without_corrections_the_report_fields_equal_ijs_values(tmp_path):
    matches = _matches(tmp_path, [['1', 'Adrian MI PD', 'MI', 'adrian pd', 'human']])
    frame, _ = load_ij_matches(_ij(tmp_path), matches, _corrections(tmp_path))
    row = frame.iloc[0]
    assert (row.report_source_title, row.report_source_url, row.report_incident_type, row.report_summary) == (
        'A title', 'https://a', 'Error', 'Summary A')
    assert row.report_supplementary_sources == '[]'
    assert pd.isna(row.report_date_display) and pd.isna(row.correction_notes)


def test_corrections_override_the_report_fields_but_not_ijs_columns(tmp_path):
    matches = _matches(tmp_path, [['1', 'Adrian MI PD', 'MI', 'adrian pd', 'human'],
                                  ['2', 'Joliet IL PD', 'IL', 'joliet pd', 'human']])
    corrections = _corrections(tmp_path, [
        ['article', '', 'https://a', 'source_title', 'A title', 'Better title', 'The headline was wrong.'],
        ['article', '', 'https://a', 'source_url', 'https://a', 'https://a2', 'The headline was wrong.'],
        ['article', '', 'https://a', 'supplementary_source', '', 'https://x', 'Confirms the dates'],
        ['article', '', 'https://a', 'supplementary_source', '', 'https://y', 'Second source'],
        ['incident', '1', 'https://a', 'summary', 'Summary A', 'Fixed summary', ''],
        ['incident', '1', 'https://a', 'date_display', 'January 2025', 'December 2024', ''],
        ['incident', '1', 'https://a', 'incident_type', 'Error', 'Misidentification', ''],
        ['article', '', 'https://b', 'note', '', 'Search began in 2024.', ''],
    ])
    frame, _ = load_ij_matches(_ij(tmp_path), matches, corrections)
    first, second = frame.iloc[0], frame.iloc[1]
    assert (first.report_source_title, first.report_source_url) == ('Better title', 'https://a2')
    assert (first.source_title, first.original_source_url) == ('A title', 'https://a')
    assert first.correction_notes == 'The headline was wrong.'
    assert json.loads(first.report_supplementary_sources) == [
        {'url': 'https://x', 'text': 'Confirms the dates'}, {'url': 'https://y', 'text': 'Second source'}]
    assert (first.report_summary, first.summary) == ('Fixed summary', 'Summary A')
    assert (first.report_date_display, first.report_incident_type) == ('December 2024', 'Misidentification')
    assert second.correction_notes == 'Search began in 2024.'
    assert second.report_source_title == 'B title'


def test_an_incident_correction_applies_to_that_incident_only(tmp_path):
    matches = _matches(tmp_path, [['1', 'Adrian MI PD', 'MI', 'adrian pd', 'human'],
                                  ['2', 'Joliet IL PD', 'IL', 'joliet pd', 'human']])
    corrections = _corrections(tmp_path, [['incident', '2', 'https://b', 'summary', 'Summary B', 'Fixed B', '']])
    frame, _ = load_ij_matches(_ij(tmp_path), matches, corrections)
    assert list(frame.report_summary) == ['Summary A', 'Fixed B']


def test_matches_for_incidents_missing_from_the_ij_file_are_an_error(tmp_path):
    matches = _matches(tmp_path, [['99', 'Adrian MI PD', 'MI', 'adrian pd', 'human']])
    with pytest.raises(ValueError, match='not in the IJ file'):
        load_ij_matches(_ij(tmp_path), matches, _corrections(tmp_path))


def test_a_file_missing_a_column_is_an_error_naming_it(tmp_path):
    matches = _csv(tmp_path / 'matches.csv', ['incident_id'], [['1']])
    with pytest.raises(ValueError, match='Matches file .*flock_agency_name'):
        load_ij_matches(_ij(tmp_path), matches, _corrections(tmp_path))
