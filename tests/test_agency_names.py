import pandas as pd
import pytest

from flock import get_db, query
from flock.agency_sources import load_agency_names
from flock.agency_names import normalize_agency_name
from flock.ice_roster import crosswalk, load_aliases
from flock.rigor import event_details, prepare, quality
from flock.story import classify_agencies
from tests.test_rigor import AUDITS, STUDY, make_inputs


def test_edge_and_repeated_whitespace_is_removed_and_nothing_else_changes():
    assert normalize_agency_name('  Novi  MI\tPD ') == 'Novi MI PD'
    assert normalize_agency_name('Saint Clair County SO') == 'Saint Clair County SO'  # spelling and case stay as exported
    assert normalize_agency_name('novi mi pd') == 'novi mi pd'
    assert normalize_agency_name(None) is None
    assert normalize_agency_name('') == ''


def _padded_inputs(tmp_path):
    files = make_inputs(tmp_path)
    for table in ('network_august', 'network_september'):
        text = files[table].read_text().replace('Novi MI PD', ' Novi  MI PD ')
        files[table].write_text(text)
    shared = tmp_path / 'shared.csv'
    shared.write_text('Organization Name,Networks I\'m Sharing,Networks Shared With Me\n'
                      'Adrian MI PD,Novi,\n Adrian  MI PD ,Novi,\n')
    files['shared_networks'] = shared
    return files


def test_padded_names_are_one_name_after_load_and_the_exported_text_is_kept(tmp_path):
    files = _padded_inputs(tmp_path)
    with get_db(files) as con:
        audit = query('SELECT org_name, org_name_as_exported FROM network_august', con)
        assert set(audit.org_name) == {'Novi MI PD'}
        assert set(audit.org_name_as_exported) == {' Novi  MI PD '}
        shared = query('SELECT organization_name, organization_name_as_exported FROM shared_networks ORDER BY 2', con)
        assert shared.organization_name.tolist() == ['Adrian MI PD', 'Adrian MI PD']
        assert query('SELECT count(DISTINCT organization_name) AS n FROM shared_networks', con).n[0] == 1


def test_a_padded_name_is_not_counted_twice_when_sources_are_combined(tmp_path):
    files = _padded_inputs(tmp_path)
    with get_db(files) as con:
        names = query('SELECT DISTINCT org_name FROM network_august UNION SELECT DISTINCT organization_name FROM shared_networks', con)
    assert sorted(names.org_name) == ['Adrian MI PD', 'Novi MI PD']


def test_quality_counts_rows_whose_name_was_padded_or_doubled(tmp_path):
    files = _padded_inputs(tmp_path)
    with get_db(files) as con:
        prepare(con, **STUDY)
        padded = quality(con, AUDITS).set_index('dataset').padded_agency_rows
    assert padded['network_august'] == 4
    assert padded['organization_audit'] == 0


def test_event_log_recipients_are_normalized(tmp_path):
    files = make_inputs(tmp_path)
    files['event_logs'].write_text(
        'Timestamp,User,Event Type,Entity Type,Entity Details,Event Id\n'
        '2026-08-01T04:00:00Z,A,create,networkShare,"Receiving Organization:  Adrian  MI PD ",e1\n')
    with get_db(files) as con:
        prepare(con, **STUDY)
        assert event_details(con).receiving_organization.tolist() == ['Adrian MI PD']


def test_supplemental_names_and_aliases_match_padded_labels(tmp_path):
    supplemental = pd.DataFrame({'department_name': [' Adrian  MI PD '], 'county': ['Lenawee'], 'state': ['MI'],
                                 'jurisdiction': ['city']})
    outside = pd.DataFrame({'org_name': ['Adrian MI PD'], 'rows': [3]})
    result = classify_agencies(outside, supplemental, home_county='Oakland')
    assert result.county.tolist() == ['Lenawee']
    listed_twice = pd.concat([supplemental, supplemental.assign(department_name='Adrian MI PD')])
    assert classify_agencies(outside, listed_twice, home_county='Oakland').county.tolist() == ['Lenawee']  # the rows agree
    conflicting = pd.concat([supplemental, supplemental.assign(department_name='Adrian MI PD', county='Wayne')])
    with pytest.raises(ValueError, match='must agree'):
        classify_agencies(outside, conflicting, home_county='Oakland')
    aliases = tmp_path / 'aliases.csv'
    aliases.write_text('org_name,state_code,roster_agency_name,reviewer,reviewed_at,note\n'
                       ' Adrian  Police ,MI, Adrian  PD ,r,2026-10-01,n\n')
    assert load_aliases(aliases) == {'Adrian Police': ('MI', 'Adrian PD')}
    roster = pd.DataFrame({'state_code': ['MI'], 'agency_key': ['adrian pd'], 'LAW ENFORCEMENT AGENCY': ['Adrian PD'],
                           'source_record': [2], 'SUPPORT TYPE': ['Warrant Service Officer'],
                           'signed_date': [pd.Timestamp('2026-01-01')]})
    matched = crosswalk([' Adrian  Police '], roster, load_aliases(aliases))
    assert matched.match_status.tolist() == ['Matched reviewed alias']


def test_agency_list_files_merge_padded_duplicates(tmp_path):
    path = tmp_path / 'a.txt'
    path.write_text('Adrian MI PD\n  Adrian   MI PD \n')
    assert load_agency_names([path]) == ['Adrian MI PD']
