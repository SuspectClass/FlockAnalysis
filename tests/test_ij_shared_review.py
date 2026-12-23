"""One review file serves every notebook: accepted and rejected decisions carry across, unmatched ones do not."""
import csv

import pandas as pd

from flock.article_review import (FIELDS, apply_association_overrides, import_review_csv, load_review_overrides)

URL = 'https://example.com/a'


def _agencies(path, names):
    path.write_text('\n'.join(names) + '\n', encoding='utf-8')
    return path


def _write(path, rows, fields):
    with open(path, 'w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, '') for field in fields})
    return path


def _row(decision, key='', **extra):
    return dict(schema_version='1', record_type='association', original_source_url=URL,
                association_id=f'{URL}#{key or decision}', agency_key=key, human_decision=decision,
                human_reviewer='me@example.com', **extra)


def _setup(tmp_path):
    novi = _agencies(tmp_path / 'novi.txt', ['Adrian MI PD'])
    saginaw = _agencies(tmp_path / 'saginaw.txt', ['Adrian MI PD', 'Joliet IL PD'])
    source = tmp_path / 'queue.tsv'
    source.write_text(f'original_source_url\tincident_ids\n{URL}\t1\n', encoding='utf-8')
    return novi, saginaw, source


def test_unmatched_is_recorded_for_the_importing_notebook_only(tmp_path):
    novi, saginaw, source = _setup(tmp_path)
    changes = _write(tmp_path / 'changes.csv', [_row('unmatched')], ['schema_version', *FIELDS])
    store = tmp_path / 'ij_review.csv'
    import_review_csv(changes, agency_files=[saginaw], store_path=store, source_file=source, notebook='saginaw-twp')
    stored = list(csv.DictReader(open(store, encoding='utf-8-sig')))
    assert [(r['human_decision'], r['notebooks']) for r in stored] == [('unmatched', 'saginaw-twp')]
    assert URL in load_review_overrides(store, notebook='saginaw-twp', agency_files=[saginaw])
    assert load_review_overrides(store, notebook='novi', agency_files=[novi]) == {}


def test_accepted_applies_everywhere_but_only_where_the_agency_is_listed(tmp_path):
    novi, saginaw, source = _setup(tmp_path)
    changes = _write(tmp_path / 'changes.csv', [_row('accepted', 'IL|joliet pd')], ['schema_version', *FIELDS])
    store = tmp_path / 'ij_review.csv'
    import_review_csv(changes, agency_files=[saginaw], store_path=store, source_file=source, notebook='saginaw-twp')
    stored = list(csv.DictReader(open(store, encoding='utf-8-sig')))
    assert stored[0]['notebooks'] == ''
    # Novi's list lacks Joliet, so the row is invisible there and cannot hide Novi's own result.
    assert load_review_overrides(store, notebook='novi', agency_files=[novi]) == {}
    frame = pd.DataFrame([dict(original_source_url=URL, incident_id='1', matched_department='Agent pick')])
    assert apply_association_overrides(frame, [novi], store, notebook='novi').matched_department.tolist() == ['Agent pick']
    assert apply_association_overrides(frame, [saginaw], store, notebook='saginaw-twp').matched_department.tolist() == ['Joliet IL PD']


def test_importing_keeps_other_notebooks_unmatched_decisions_on_the_same_article(tmp_path):
    novi, saginaw, source = _setup(tmp_path)
    store = tmp_path / 'ij_review.csv'
    novi_changes = _write(tmp_path / 'n.csv', [_row('unmatched')], ['schema_version', *FIELDS])
    import_review_csv(novi_changes, agency_files=[novi], store_path=store, source_file=source, notebook='novi')
    saginaw_changes = _write(tmp_path / 's.csv', [_row('accepted', 'MI|adrian pd')], ['schema_version', *FIELDS])
    import_review_csv(saginaw_changes, agency_files=[saginaw], store_path=store, source_file=source, notebook='saginaw-twp')
    stored = list(csv.DictReader(open(store, encoding='utf-8-sig')))
    assert sorted((r['human_decision'], r['notebooks']) for r in stored) == [('accepted', ''), ('unmatched', 'novi')]


def test_a_later_accept_for_a_listed_agency_overrides_an_earlier_unmatched_decision(tmp_path):
    novi, _, _ = _setup(tmp_path)
    store = _write(tmp_path / 'ij_review.csv', [
        dict(_row('unmatched'), notebooks='novi'), dict(_row('accepted', 'MI|adrian pd'))], FIELDS)
    frame = pd.DataFrame([dict(original_source_url=URL, incident_id='1', matched_department='')])
    assert apply_association_overrides(frame, [novi], store, notebook='novi').matched_department.tolist() == ['Adrian MI PD']


def test_without_a_notebook_every_row_is_returned(tmp_path):
    store = _write(tmp_path / 'ij_review.csv', [dict(_row('unmatched'), notebooks='novi')], FIELDS)
    assert URL in load_review_overrides(store)
