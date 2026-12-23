import json

import pandas as pd

from flock import ij_prepare as module


def _candidates():
    return pd.DataFrame([
        dict(incident_type='Error', date_display='January 2025', incident_id='1', original_source_url='https://a', source_title='A', location='Adrian', state='Michigan',
             agency_name='Adrian MI PD', agency_key='adrian pd', match_status='Ambiguous location candidates'),
        dict(incident_type='Error', date_display='January 2025', incident_id='1', original_source_url='https://a', source_title='A', location='Adrian', state='Michigan',
             agency_name='Adrian Township MI SO', agency_key='adrian township so', match_status='Ambiguous location candidates'),
        dict(incident_type='Error', date_display='January 2025', incident_id='2', original_source_url='https://b', source_title='B', location='Tampa', state='Florida',
             agency_name='Tampa FL PD', agency_key='tampa pd', match_status='Unique location candidate'),
        dict(incident_type='Error', date_display='January 2025', incident_id='3', original_source_url='https://c', source_title='C', location='Nowhere', state='Ohio',
             agency_name='', agency_key='', match_status='Unmatched'),
        dict(incident_type='Error', date_display='January 2025', incident_id='4', original_source_url='https://d', source_title='D', location='Lake', state='Ohio',
             agency_name='Lake County OH SO', agency_key='lake county so', match_status='Ambiguous location candidates'),
        dict(incident_type='Error', date_display='January 2025', incident_id='4', original_source_url='https://d', source_title='D', location='Lake', state='Ohio',
             agency_name='Lake Township OH PD', agency_key='lake township pd', match_status='Ambiguous location candidates'),
    ])


def test_only_selected_statuses_with_an_agency_become_review_rows():
    rows = module.build_review_queue(_candidates(), {'1': 'Summary one'}, ['Ambiguous location candidates'])
    assert list(rows.original_source_url) == ['https://a', 'https://d']
    row = rows.iloc[0]
    assert row.candidate_names == 'Adrian MI PD | Adrian Township MI SO'
    assert row.incident_ids == '1'
    assert row.summaries == 'Summary one'


def test_each_queue_row_lists_every_incident_under_the_article_for_the_page():
    row = module.build_review_queue(_candidates(), {'1': 'Summary one'}, ['Ambiguous location candidates']).iloc[0]
    details = json.loads(row.incident_details)
    assert [(d['incident_id'], d['location'], d['summary']) for d in details] == [('1', 'Adrian', 'Summary one')]


def test_statuses_are_selectable():
    rows = module.build_review_queue(_candidates(), {}, ['Unique location candidate'])
    assert list(rows.original_source_url) == ['https://b']


def test_a_single_plain_city_pd_is_the_only_proposal_but_all_candidates_stay_listed():
    row = module.build_review_queue(_candidates(), {}, ['Ambiguous location candidates']).iloc[0]
    assert row.reviewed_department == 'Adrian MI PD'
    assert 'Adrian Township MI SO' in row.candidate_names


def _agent_rows(*rows):
    return pd.DataFrame(rows, columns=['original_source_url', 'review_confidence', 'reviewed_department',
                                       'review_evidence'])


def test_weak_or_empty_agent_results_are_queued_with_the_agents_listed_agency_and_evidence(tmp_path):
    agencies = tmp_path / 'agencies.txt'
    agencies.write_text('Adrian MI PD\n', encoding='utf-8')
    agent = _agent_rows(
        ('https://a', '0.80', 'Adrian MI PD | Adrian Police Department | Lenawee Regional Sheriff',
         'Article names the town.'),
        ('https://b', '0.99', 'Tampa FL PD', 'Clear.'),
        ('https://d', '', '', 'Could not read the article.'))
    queue = module.build_agent_review_queue(_candidates(), {}, agent, [agencies], set())
    assert list(queue.original_source_url) == ['https://a', 'https://d']
    first = queue.iloc[0]
    assert first.reviewed_department == 'Adrian MI PD'
    assert first.review_confidence == '0.80'
    assert 'Not on the agency list: Lenawee Regional Sheriff' in first.review_evidence
    assert queue.iloc[1].reviewed_department == ''


def test_articles_a_person_already_decided_are_not_queued_again(tmp_path):
    agencies = tmp_path / 'agencies.txt'
    agencies.write_text('Adrian MI PD\n', encoding='utf-8')
    agent = _agent_rows(('https://a', '0.80', 'Adrian MI PD', 'Weak.'))
    queue = module.build_agent_review_queue(_candidates(), {}, agent, [agencies], {'https://a'})
    assert queue.empty


def test_without_a_single_plain_city_pd_every_candidate_is_proposed():
    row = module.build_review_queue(_candidates(), {}, ['Ambiguous location candidates']).iloc[1]
    assert row.reviewed_department == 'Lake County OH SO | Lake Township OH PD'


def _review_file(tmp_path, accepted):
    import csv
    from flock.article_review import FIELDS
    path = tmp_path / 'review.csv'
    with open(path, 'w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for key, scope in accepted:
            writer.writerow(dict(record_type='association', original_source_url='https://a', association_id=key,
                                 agency_key=key, human_decision='accepted', human_reviewer='me',
                                 applies_to_incidents=scope))
    return path


def _two_incidents():
    frame = _candidates()
    extra = frame[frame.incident_id == '1'].iloc[[0]].copy()
    extra['incident_id'] = '9'
    return pd.concat([frame, extra], ignore_index=True)


def test_an_article_with_several_incidents_and_several_unlimited_acceptances_is_queued(tmp_path):
    review = _review_file(tmp_path, [('MI|adrian pd', ''), ('MI|adrian township so', '')])
    queue = module.build_scope_review_queue(_two_incidents(), {}, review)
    assert list(queue.original_source_url) == ['https://a']
    assert queue.iloc[0].incident_ids == '1 | 9'


def test_it_is_not_queued_once_the_acceptances_are_limited_or_there_is_one_agency(tmp_path):
    limited = _review_file(tmp_path, [('MI|adrian pd', '1'), ('MI|adrian township so', '9')])
    assert module.build_scope_review_queue(_two_incidents(), {}, limited).empty
    single = _review_file(tmp_path, [('MI|adrian pd', '')])
    assert module.build_scope_review_queue(_two_incidents(), {}, single).empty


def test_an_incident_with_no_type_is_listed_with_a_blank_one():
    candidates = _candidates()
    candidates.loc[candidates.incident_id == '1', 'incident_type'] = float('nan')  # as read from a blank CSV field
    row = module.build_review_queue(candidates, {}, ['Ambiguous location candidates']).iloc[0]
    assert json.loads(row.incident_details)[0]['incident_type'] == ''  # valid JSON, so the review page can parse it


def test_a_queued_article_lists_all_its_incidents_even_if_only_one_needs_a_match():
    candidates = pd.concat([_candidates(), pd.DataFrame([
        dict(incident_type='Other Misuse', date_display='August 2024', incident_id='9', original_source_url='https://a',
             source_title='A', location='Mishawaka', state='Indiana', agency_name='', agency_key='', match_status='Unmatched')])])
    row = module.build_review_queue(candidates, {'1': 'One', '9': 'Nine'}, ['Ambiguous location candidates']).iloc[0]
    # the page lists both incidents, and the import accepts a correction for either only if the queue names it
    assert row.incident_ids == '1 | 9'
    assert [d['incident_id'] for d in json.loads(row.incident_details)] == ['1', '9']
    assert row.candidate_names == 'Adrian MI PD | Adrian Township MI SO'  # the candidates are still the matched incident's
