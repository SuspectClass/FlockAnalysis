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
