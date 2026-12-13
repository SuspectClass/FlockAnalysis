import pandas as pd
import pytest
from openpyxl import Workbook

from flock.agreements import SOURCES_COLUMNS, SOURCES_FILE, load_roster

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


def test_the_capture_time_comes_from_the_sources_file_not_the_workbook(tmp_path):
    path = roster(tmp_path)
    sources(tmp_path)
    first = load_roster(path)[1].iloc[0]
    path.touch()  # a copy of the workbook has a different modification time
    again = load_roster(path)[1].iloc[0]
    assert first.captured_utc == again.captured_utc == '2026-10-27T02:23:23.575655+00:00'
    assert first.captured_detroit == '2026-10-26T22:23:23.575655-04:00'
    assert first.download_url == 'https://example.org/r' and first.capture_basis == 'downloaded by hand'


def test_a_missing_sources_file_or_row_says_what_to_add(tmp_path):
    path = roster(tmp_path)
    with pytest.raises(ValueError, match=r"ice_287g_sources.csv is missing: add a row for roster.xlsx"):
        load_roster(path)
    sources(tmp_path, source_file='other.xlsx')
    with pytest.raises(ValueError, match=r"exactly one row for roster.xlsx; it has 0"):
        load_roster(path)


def test_a_capture_time_needs_an_offset_and_every_field_a_value(tmp_path):
    path = roster(tmp_path)
    sources(tmp_path, captured_utc='2026-10-27T02:23:23')
    with pytest.raises(ValueError, match="needs a UTC offset"):
        load_roster(path)
    sources(tmp_path, landing_url='')
    with pytest.raises(ValueError, match="empty field"):
        load_roster(path)
