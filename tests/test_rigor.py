import csv
from flock import get_db, query
from flock.rigor import prepare, quality, detail_fields, manifest, record_type, require_claim
AUDITS = ('organization_audit', 'network_august', 'network_september')
STUDY = dict(start='2026-08-01', end='2026-08-28', timezone='America/Detroit', local_agency='Novi MI PD', audits=AUDITS)

HEADER=['ID',' Name',' Org Name',' Total Networks Searched',' Time Frame',' License Plate',' Reason',' Case #',' Filters',' Search Time',' Search Type',' Text Prompt',' Moderation']


def make_inputs(tmp_path):
    rows=[['before','A','Novi MI PD','1','','','Reason','','','08/01/2026, 03:59:59 AM UTC','search','',''],
          ['start','A','Novi MI PD','1','','','Reason','','','08/01/2026, 04:00:00 AM UTC','search','',''],
          ['last','A','Novi MI PD','1','','','Reason','***','','08/28/2026, 03:59:59 AM UTC','search','',''],
          ['end','A','Novi MI PD','1','','','Reason','123','','08/28/2026, 04:00:00 AM UTC','search','','']]
    files={}
    for table in AUDITS:
        path=tmp_path/(table+'.csv')
        with path.open('w',newline='') as stream:
            writer=csv.writer(stream);writer.writerow(HEADER);writer.writerows(rows)
        files[table]=path
    events=tmp_path/'events.csv'
    events.write_text('Timestamp,User,Event Type,Entity Type,Entity Details,Event Id\n2026-08-01T04:00:00Z,A,create,networkShare,,e1\n')
    files['event_logs']=events
    return files


def test_detroit_boundaries_and_masked_cases(tmp_path):
    with get_db(make_inputs(tmp_path)) as con:
        prepare(con, **STUDY)
        assert query('SELECT id FROM local_searches ORDER BY search_at_utc',con).id.tolist()==['start','last']
        assert set(query('SELECT agency_group FROM local_searches', con).agency_group) == {'Local'}
        assert query("SELECT case_status FROM local_searches WHERE id='last'",con).iloc[0,0]=='Masked'
        assert query('SELECT source_record FROM local_searches ORDER BY search_at_utc',con).source_record.tolist()==[3,4]


def test_detail_parser_keeps_colons_inside_value():
    assert detail_fields('Network Name: Novi MI PD\nValue: A: B\n')['Value']=='A: B'


def test_a_supported_claim_passes():
    require_claim(3 > 0, 'some searches were made')


def test_an_unsupported_claim_stops_the_run_and_names_the_statement():
    import pytest
    with pytest.raises(ValueError, match='needs rewriting: some searches were made'):
        require_claim(0 > 0, 'some searches were made')


def test_manifest_lists_the_drive_ids_it_is_given_and_none_for_other_tables(tmp_path):
    files = make_inputs(tmp_path)
    with get_db(files) as con:
        rows = manifest(con, files, source_ids={'event_logs': ('abc', 'def')}).set_index('dataset')
    assert rows.loc['event_logs', 'drive_url'] == 'https://drive.google.com/file/d/abc/view; https://drive.google.com/file/d/def/view'
    assert rows.loc['organization_audit', 'drive_url'] == ''


def test_informational_files_are_listed_with_their_type(tmp_path):
    records = [tmp_path / 'N1-response.md', tmp_path / 'Response.PDF', tmp_path / 'notes', tmp_path / 'sheet.xlsx']
    for record in records:
        record.write_text('x')
    rows = manifest(None, files={}, provenance_files=records, source_ids={})
    assert list(rows.dataset) == ['foia_record'] * 4
    assert list(rows.source_type) == ['markdown', 'pdf', 'file', 'xlsx']
    assert record_type(tmp_path / 'a.MD') == 'markdown'


def test_quality_covers_the_usual_audits_unless_told_otherwise(tmp_path):
    files = make_inputs(tmp_path)
    files['network_audit_2026_10'] = files['network_august']
    with get_db(files) as con:
        prepare(con, **{**STUDY, 'audits': (*AUDITS, 'network_audit_2026_10')})
        assert set(quality(con, AUDITS).dataset) == set(AUDITS)
        assert set(quality(con, audits=(*AUDITS, 'network_audit_2026_10')).dataset) == {*AUDITS, 'network_audit_2026_10'}


def test_extra_audit_tables_are_typed_too(tmp_path):
    files = make_inputs(tmp_path)
    files['network_audit_2026_10'] = files['network_august']
    with get_db(files) as con:
        prepare(con, **{**STUDY, 'audits': (*AUDITS, 'network_audit_2026_10')})
        assert query('SELECT count(*) AS n FROM network_audit_2026_10_typed', con).n.iloc[0] == 4
