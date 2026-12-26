import pytest
from datetime import date

from flock.sources import discover, extra_audits, period, window_label

NOVI = ['Flock Organization Audit Log8_1_2026-8_29_2026-Novi MI PD-Audit.csv',
        'Network Audit Log8_1_2026-8_31_2026-Novi MI PD-Network-Audit.csv',
        'Network Audit Log8_31_2026-9_29_2026-Novi MI PD-Network-Audit.csv',
        'SharedNetworks_2026_October_5.csv', 'event-logs.csv']
SAGINAW = ['8_1_2026-8_31_2026-Saginaw Township MI PD-Organization Audit.csv',
           '9_1_2026-9_30_2026-Saginaw Township MI PD-Organization Audit.csv',
           '10_1_2026-10_31_2026-Saginaw Township MI PD-Organization Audit.csv',
           '8_1_2026-8_31_2026-Saginaw_Township_MI_PD-Network-Audit.csv',
           '9_1_2026-9_30_2026-Saginaw Township MI PD-Network-Audit.csv',
           '10_1_2026-10_31_2026-Saginaw Township MI PD-Network-Audit.csv',
           'Shared Networks.csv', 'event-logs.csv']


def folder(tmp_path, names):
    for name in names:
        (tmp_path / name).write_text('x')
    return tmp_path


def test_period_from_file_name():
    assert str(period('Network Audit Log8_31_2026-9_29_2026-Novi MI PD-Network-Audit.csv')[0]) == '2026-08-31'
    assert period('event-logs.csv') is None


def test_novi_files_found_by_role(tmp_path):
    found = discover(folder(tmp_path, NOVI), study=('2026-08-01', '2026-08-28'), supplemental=('2026-09-01', '2026-09-28'))
    assert {k: v.name for k, v in found.items()} == {
        'organization_audit': NOVI[0], 'network_august': NOVI[1], 'network_september': NOVI[2],
        'shared_networks': NOVI[3], 'event_logs': 'event-logs.csv'}


def test_monthly_exports_are_assigned_to_their_window(tmp_path):
    found = discover(folder(tmp_path, SAGINAW), study=('2026-08-01', '2026-09-01'), supplemental=('2026-09-01', '2026-10-01'))
    assert found['organization_audit'].name == SAGINAW[0]
    assert found['network_august'].name == SAGINAW[3]
    assert found['network_september'].name == SAGINAW[4]
    assert found['shared_networks'].name == 'Shared Networks.csv'


def test_several_exports_in_one_window_are_refused(tmp_path):
    names = SAGINAW + ['8_1_2026-8_15_2026-Saginaw Township MI PD-Network-Audit.csv']
    with pytest.raises(FileNotFoundError, match='found 2'):
        discover(folder(tmp_path, names), study=('2026-08-01', '2026-09-01'), supplemental=('2026-09-01', '2026-10-01'))


def test_missing_role_is_refused(tmp_path):
    with pytest.raises(FileNotFoundError, match=r'event-logs\.csv'):
        discover(folder(tmp_path, SAGINAW[:-1]), study=('2026-08-01', '2026-09-01'), supplemental=('2026-09-01', '2026-10-01'))


def test_window_label_for_the_ranges_a_report_names():
    assert window_label(date(2026, 8, 1), date(2026, 8, 29)) == 'August 1–29, 2026'
    assert window_label(date(2026, 8, 31), date(2026, 9, 29)) == 'August 31–September 29, 2026'
    assert window_label(date(2026, 12, 15), date(2027, 1, 14)) == 'December 15, 2026–January 14, 2027'


def test_months_beyond_the_windows_are_named_by_role_and_month(tmp_path):
    directory = folder(tmp_path, SAGINAW)
    used = discover(directory, study=('2026-08-01', '2026-09-01'), supplemental=('2026-09-01', '2026-10-01')).values()
    assert {k: v.name for k, v in extra_audits(directory, used).items()} == {
        'organization_audit_2026_09': SAGINAW[1], 'organization_audit_2026_10': SAGINAW[2],
        'network_audit_2026_10': SAGINAW[5]}


def test_there_are_no_extra_exports_when_the_windows_cover_every_audit(tmp_path):
    directory = folder(tmp_path, NOVI)
    used = discover(directory, study=('2026-08-01', '2026-08-28'), supplemental=('2026-09-01', '2026-09-28')).values()
    assert extra_audits(directory, used) == {}


def test_two_extra_exports_for_one_month_are_refused(tmp_path):
    names = SAGINAW + ['10_1_2026-10_15_2026-Saginaw Township MI PD-Network-Audit.csv']
    directory = folder(tmp_path, names)
    used = discover(directory, study=('2026-08-01', '2026-09-01'), supplemental=('2026-09-01', '2026-10-01')).values()
    with pytest.raises(FileNotFoundError, match='Combine them'):
        extra_audits(directory, used)
