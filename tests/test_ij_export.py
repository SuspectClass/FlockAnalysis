import csv
import importlib.util
from pathlib import Path

import pandas as pd

from flock.article_review import FIELDS

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'ij_flock_export.py'
spec = importlib.util.spec_from_file_location('ij_flock_export', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def _reports():
    return pd.DataFrame([
        dict(incident_id='1', original_source_url='https://a', source_title='A title', location='Adrian', state='Michigan',
             incident_type='Error', date_display='January 2025', summary='Summary A', date_raw='2025-01-01'),
        dict(incident_id='2', original_source_url='https://b', source_title='B title', location='Joliet', state='Illinois',
             incident_type='Misuse', date_display='February 2025', summary='Summary B', date_raw='2025-02-01'),
        dict(incident_id='3', original_source_url='https://c', source_title='C title', location='Nowhere', state='Ohio',
             incident_type='Misuse', date_display='March 2025', summary='Summary C', date_raw='2025-03-01'),
    ])


def _store(path, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, '') for field in FIELDS})
    return path


def _accept(url, key, decision='accepted', **extra):
    return dict(record_type='association', original_source_url=url, association_id=f'{url}#{key}',
                agency_key=key, human_decision=decision, human_reviewer='someone@example.com',
                reviewed_at='2026-12-05T10:00:00Z', **extra)


def _agent_results(path, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['original_source_url', 'review_confidence',
                                                    'reviewed_department', 'review_evidence'])
        writer.writeheader()
        writer.writerows(rows)
    return path


def _agencies(tmp_path, text):
    path = tmp_path / 'agencies.txt'
    path.write_text(text, encoding='utf-8')
    return path


def test_only_accepted_human_matches_are_rows_with_reviewer_time_and_notes(tmp_path):
    agencies = _agencies(tmp_path, 'Adrian MI PD\nAdrian MI SO\nJoliet IL PD\n')
    store = _store(tmp_path / 'store.csv', [
        _accept('https://a', 'MI|adrian pd', human_notes='Clear from the article'),
        _accept('https://a', 'MI|adrian so', 'rejected'),
        _accept('https://b', 'IL|joliet pd'),
    ])
    matches, _ = module.build_exports(_reports(), [agencies], [store])
    assert list(matches.flock_agency_name) == ['Adrian MI PD', 'Joliet IL PD']
    assert list(matches.agency_key) == ['adrian pd', 'joliet pd']
    first = matches.iloc[0]
    assert (first.decision_source, first.reviewer, first.reviewed_at, first.notes) == (
        'human', 'someone@example.com', '2026-12-05T10:00:00Z', 'Clear from the article')
    assert first.agent_confidence == ''
    assert list(matches.columns) == module.MATCH_COLUMNS


def test_the_last_store_wins_for_a_url_both_hold(tmp_path):
    agencies = _agencies(tmp_path, 'Adrian MI PD\nAdrian MI SO\n')
    first = _store(tmp_path / 'first.csv', [_accept('https://a', 'MI|adrian pd')])
    second = _store(tmp_path / 'second.csv', [_accept('https://a', 'MI|adrian so')])
    matches, _ = module.build_exports(_reports(), [agencies], [first, second])
    assert list(matches.flock_agency_name) == ['Adrian MI SO']


def test_agent_recommendations_at_or_above_the_threshold_carry_confidence_and_evidence(tmp_path):
    agencies = _agencies(tmp_path, 'Adrian MI PD\nJoliet IL PD\n')
    results = _agent_results(tmp_path / 'results.csv', [
        dict(original_source_url='https://a', review_confidence='0.97', reviewed_department='Adrian MI PD',
             review_evidence='Article names the department.'),
        dict(original_source_url='https://b', review_confidence='0.60', reviewed_department='Joliet IL PD',
             review_evidence='Unclear.'),
    ])
    matches, _ = module.build_exports(_reports(), [agencies], [], results)
    assert list(matches.flock_agency_name) == ['Adrian MI PD']
    row = matches.iloc[0]
    assert (row.decision_source, row.agent_confidence, row.notes, row.reviewer) == (
        'agent', '0.97', 'Article names the department.', '')


def test_a_human_decision_replaces_the_agent_recommendation_for_that_url(tmp_path):
    agencies = _agencies(tmp_path, 'Adrian MI PD\nAdrian MI SO\n')
    results = _agent_results(tmp_path / 'results.csv', [
        dict(original_source_url='https://a', review_confidence='0.99', reviewed_department='Adrian MI PD',
             review_evidence='Agent evidence.')])
    store = _store(tmp_path / 'store.csv', [_accept('https://a', 'MI|adrian so')])
    matches, _ = module.build_exports(_reports(), [agencies], [store], results)
    assert list(matches.flock_agency_name) == ['Adrian MI SO']
    assert list(matches.decision_source) == ['human']
    assert list(matches.agent_confidence) == ['']


def test_an_agent_agency_that_is_not_on_the_agency_list_is_dropped(tmp_path):
    agencies = _agencies(tmp_path, 'Adrian MI PD\n')
    results = _agent_results(tmp_path / 'results.csv', [
        dict(original_source_url='https://b', review_confidence='0.99', reviewed_department='Joliet IL PD',
             review_evidence='')])
    matches, _ = module.build_exports(_reports(), [agencies], [], results)
    assert matches.empty


def test_article_confirmed_agencies_are_included_with_their_note(tmp_path, monkeypatch):
    agencies = _agencies(tmp_path, 'Adrian MI SO\n')
    monkeypatch.setattr(module, 'ARTICLE_CONFIRMED_AGENCIES',
                        {'https://a': ("Adrian Sheriff's Office", 'Article names the sheriff.')})
    matches, _ = module.build_exports(_reports(), [agencies], [])
    row = matches.iloc[0]
    assert (row.flock_agency_name, row.decision_source, row.notes) == ('Adrian MI SO', 'article', 'Article names the sheriff.')


def test_corrections_are_long_form_with_ijs_original_value(tmp_path):
    agencies = _agencies(tmp_path, 'Adrian MI PD\n')
    store = _store(tmp_path / 'store.csv', [
        _accept('https://a', 'MI|adrian pd'),
        dict(record_type='article_correction', original_source_url='https://a', correction_source_title='Better title',
             correction_notes='The headline was wrong.'),
        dict(record_type='incident_correction', original_source_url='https://a', incident_id='1',
             corrected_summary='Fixed summary', corrected_date_display='December 2024'),
        dict(record_type='supplementary_source', original_source_url='https://a', supplementary_url='https://x',
             supplementary_text='Confirms the dates'),
        dict(record_type='article_correction', original_source_url='https://b'),
    ])
    _, corrections = module.build_exports(_reports(), [agencies], [store], correction_reviewer='me@example.com',
                                          reviewed_at='2026-12-05T18:00:00Z')
    rows = {(r.scope, r.field): r for r in corrections.itertuples()}
    assert set(rows) == {('article', 'source_title'), ('article', 'supplementary_source'),
                         ('incident', 'summary'), ('incident', 'date_display')}
    title = rows[('article', 'source_title')]
    assert (title.original_value, title.corrected_value, title.note) == ('A title', 'Better title', 'The headline was wrong.')
    summary = rows[('incident', 'summary')]
    assert (summary.incident_id, summary.original_value, summary.corrected_value) == ('1', 'Summary A', 'Fixed summary')
    assert rows[('incident', 'date_display')].original_value == 'January 2025'
    source = rows[('article', 'supplementary_source')]
    assert (source.corrected_value, source.note) == ('https://x', 'Confirms the dates')
    assert list(corrections.columns) == module.CORRECTION_COLUMNS
    assert set(corrections.reviewer) == {'me@example.com'}
    assert set(corrections.reviewed_at) == {'2026-12-05T18:00:00Z'}


def test_a_notes_only_article_correction_becomes_a_note_row(tmp_path):
    agencies = _agencies(tmp_path, 'Adrian MI PD\n')
    store = _store(tmp_path / 'store.csv', [
        dict(record_type='article_correction', original_source_url='https://a', correction_notes='Search began in 2024.')])
    _, corrections = module.build_exports(_reports(), [agencies], [store])
    row = corrections.iloc[0]
    assert (row.scope, row.field, row.corrected_value) == ('article', 'note', 'Search began in 2024.')


def test_several_supplementary_sources_for_one_article_keep_their_store_order(tmp_path):
    agencies = _agencies(tmp_path, 'Adrian MI PD\n')
    store = _store(tmp_path / 'store.csv', [
        dict(record_type='supplementary_source', original_source_url='https://a', supplementary_url=f'https://{name}',
             supplementary_text=name) for name in ('z', 'a', 'm')])
    _, corrections = module.build_exports(_reports(), [agencies], [store])
    assert list(corrections.corrected_value) == ['https://z', 'https://a', 'https://m']
