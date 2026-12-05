import importlib.util
from pathlib import Path

import pandas as pd

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'michigan_review_tsv.py'
spec = importlib.util.spec_from_file_location('michigan_review_tsv', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def _candidates():
    return pd.DataFrame([
        dict(incident_id='1', original_source_url='https://a', source_title='A', location='Adrian', state='Michigan',
             agency_name='Adrian MI PD', agency_key='adrian pd', match_status='Ambiguous location candidates'),
        dict(incident_id='1', original_source_url='https://a', source_title='A', location='Adrian', state='Michigan',
             agency_name='Adrian Township MI SO', agency_key='adrian township so', match_status='Ambiguous location candidates'),
        dict(incident_id='2', original_source_url='https://b', source_title='B', location='Tampa', state='Florida',
             agency_name='Tampa FL PD', agency_key='tampa pd', match_status='Unique location candidate'),
        dict(incident_id='3', original_source_url='https://c', source_title='C', location='Nowhere', state='Ohio',
             agency_name='', agency_key='', match_status='Unmatched'),
        dict(incident_id='4', original_source_url='https://d', source_title='D', location='Lake', state='Ohio',
             agency_name='Lake County OH SO', agency_key='lake county so', match_status='Ambiguous location candidates'),
        dict(incident_id='4', original_source_url='https://d', source_title='D', location='Lake', state='Ohio',
             agency_name='Lake Township OH PD', agency_key='lake township pd', match_status='Ambiguous location candidates'),
    ])


def test_only_selected_statuses_with_an_agency_become_review_rows():
    rows = module.build_review_rows(_candidates(), {'1': 'Summary one'}, ['Ambiguous location candidates'])
    assert list(rows.original_source_url) == ['https://a', 'https://d']
    row = rows.iloc[0]
    assert row.candidate_names == 'Adrian MI PD | Adrian Township MI SO'
    assert row.incident_ids == '1'
    assert row.summaries == 'Summary one'


def test_statuses_are_selectable():
    rows = module.build_review_rows(_candidates(), {}, ['Unique location candidate'])
    assert list(rows.original_source_url) == ['https://b']


def test_a_single_plain_city_pd_is_the_only_proposal_but_all_candidates_stay_listed():
    row = module.build_review_rows(_candidates(), {}, ['Ambiguous location candidates']).iloc[0]
    assert row.reviewed_department == 'Adrian MI PD'
    assert 'Adrian Township MI SO' in row.candidate_names


def test_without_a_single_plain_city_pd_every_candidate_is_proposed():
    row = module.build_review_rows(_candidates(), {}, ['Ambiguous location candidates']).iloc[1]
    assert row.reviewed_department == 'Lake County OH SO | Lake Township OH PD'
