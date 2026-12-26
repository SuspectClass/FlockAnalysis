import csv
from flock import get_db, query
from flock.rigor import prepare, detail_fields, manifest, require_claim
from flock.config import AUDITS
STUDY = dict(start='2026-08-01', end='2026-08-28', timezone='America/Detroit', novi_agency='Novi MI PD')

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
        assert query('SELECT id FROM novi_searches ORDER BY search_at_utc',con).id.tolist()==['start','last']
        assert set(query('SELECT agency_group FROM novi_searches', con).agency_group) == {'Local'}
        assert query("SELECT case_status FROM novi_searches WHERE id='last'",con).iloc[0,0]=='Masked'
        assert query('SELECT source_record FROM novi_searches ORDER BY search_at_utc',con).source_record.tolist()==[3,4]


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
