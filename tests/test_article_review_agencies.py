import pytest

from flock.article_review import _validate, agency_names_by_key

AGENCIES = ['Sharonville OH PD', 'Adrian MI PD', 'Unknown Place PD']


@pytest.fixture
def agency_file(tmp_path):
    path = tmp_path / 'agencies.txt'
    path.write_text('\n'.join(AGENCIES) + '\n', encoding='utf-8')
    return path


def test_agency_names_by_key_maps_state_and_normalized_name_to_flock_name(agency_file):
    names = agency_names_by_key([agency_file])
    assert names['OH|sharonville pd'] == 'Sharonville OH PD'
    assert names['MI|adrian pd'] == 'Adrian MI PD'


def test_names_without_a_state_are_skipped(agency_file):
    assert 'Unknown Place PD' not in agency_names_by_key([agency_file]).values()


def test_validate_rejects_an_agency_key_outside_the_agency_list(agency_file, tmp_path):
    source = tmp_path / 'incidents.csv'
    source.write_text(
        'incident_id,original_source_url\n1,https://example.com/a\n', encoding='utf-8')
    row = {
        'schema_version': '1', 'record_type': 'association',
        'original_source_url': 'https://example.com/a', 'association_id': 'a1',
        'agency_key': 'TX|nowhere pd', 'human_decision': 'pending',
    }
    with pytest.raises(ValueError, match='not in the agency list'):
        _validate([row], agency_files=[agency_file], source_file=source)


def _accepted(scope):
    return {
        'schema_version': '1', 'record_type': 'association', 'original_source_url': 'https://example.com/a',
        'association_id': 'a1', 'agency_key': 'MI|adrian pd', 'human_decision': 'accepted',
        'human_reviewer': 'me@example.com', 'applies_to_incidents': scope,
    }


def test_an_association_may_be_limited_to_incidents_under_the_article(agency_file, tmp_path):
    source = tmp_path / 'queue.tsv'
    source.write_text('original_source_url\tincident_ids\nhttps://example.com/a\t1 | 2\n', encoding='utf-8')
    rows = _validate([_accepted('2')], agency_files=[agency_file], source_file=source)
    assert rows['https://example.com/a'][0]['applies_to_incidents'] == '2'


def test_an_association_limited_to_an_incident_not_under_the_article_is_rejected(agency_file, tmp_path):
    source = tmp_path / 'queue.tsv'
    source.write_text('original_source_url\tincident_ids\nhttps://example.com/a\t1 | 2\n', encoding='utf-8')
    with pytest.raises(ValueError, match='incidents not under .*: 9'):
        _validate([_accepted('2 | 9')], agency_files=[agency_file], source_file=source)
