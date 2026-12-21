import pandas as pd
import pytest
from openpyxl import Workbook

from flock.agreements import SOURCES_COLUMNS, SOURCES_FILE, load_287g_agencies

HEADER = ['STATE', 'LAW ENFORCEMENT AGENCY', 'TYPE', 'COUNTY', 'SUPPORT TYPE', 'SIGNED', 'MOA', 'ADDENDUM']


def roster(folder):
    book = Workbook()
    sheet = book.active
    sheet.title = 'Sheet1'
    sheet.append(HEADER)
    sheet.append(['Michigan', 'Novi Police Department', 'Municipal', 'Oakland', 'Task Force', '2025-01-02', None, None])
    path = folder / 'roster.xlsx'
    book.save(path)
    return path


def sources(folder, **changes):
    row = dict(source_file='roster.xlsx', download_url='https://example.org/r', landing_url='https://example.org',
               captured_utc='2026-10-27T02:23:23.575655+00:00', capture_basis='downloaded by hand')
    pd.DataFrame([{**row, **changes}], columns=SOURCES_COLUMNS).to_csv(folder / SOURCES_FILE, index=False)


def test_a_roster_described_in_its_sources_file_loads(tmp_path):
    path = roster(tmp_path)
    sources(tmp_path)
    agencies = load_287g_agencies(path)
    assert list(agencies.state_code) == ['MI'] and len(agencies) == 1


def test_a_missing_sources_file_or_row_says_what_to_add(tmp_path):
    path = roster(tmp_path)
    with pytest.raises(ValueError, match=r"ice_287g_sources.csv is missing: add a row for roster.xlsx"):
        load_287g_agencies(path)
    sources(tmp_path, source_file='other.xlsx')
    with pytest.raises(ValueError, match=r"exactly one row for roster.xlsx; it has 0"):
        load_287g_agencies(path)


def test_a_capture_time_needs_an_offset_and_every_field_a_value(tmp_path):
    path = roster(tmp_path)
    sources(tmp_path, captured_utc='2026-10-27T02:23:23')
    with pytest.raises(ValueError, match="needs a UTC offset"):
        load_287g_agencies(path)
    sources(tmp_path, landing_url='')
    with pytest.raises(ValueError, match="empty field"):
        load_287g_agencies(path)
