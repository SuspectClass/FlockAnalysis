"""Check the nontrivial joins, access history, and deferred-summary contract."""

import nbformat
import pandas as pd
import pytest

from flock.report_export import DEFERRED_MARKDOWN_MIME, resolve_deferred_markdown
from flock.story import misuse_detail_from_csv, reconstruct_access


def test_access_history_preserves_deletes_preexisting_and_event_order():
    events = pd.DataFrame([
        ('2026-03-01 10:00', 'a', 'created', 'create', 'Auto-approved'),
        ('2026-03-01 11:00', 'b', 'deleted-first', 'delete', 'Reviewer'),
        ('2026-03-02 10:00', 'c', 'created', 'delete', 'Reviewer'),
        ('2026-03-02 10:00', 'd', 'created', 'create', 'Reviewer'),
        ('2026-03-03 10:00', 'e', 'created', 'delete', 'Reviewer'),
    ], columns=['event_at_local', 'event_id', 'recipient_key', 'event_type', 'user'])
    events['event_at_local'] = pd.to_datetime(events.event_at_local)
    original = events.copy(deep=True)
    timeline, history = reconstruct_access(
        events, {'unlogged', 'created'}, auto_actor='Auto-approved',
        auto_label='Auto', named_label='Named', preexisting_label='Prior',
        category_order=['Prior', 'Named', 'Auto'],
    )
    assert timeline.to_numpy().tolist() == [[1, 0, 1], [1, 0, 1], [1, 0, 0]]
    history = history.set_index('recipient_key')
    assert history.loc['deleted-first', 'assumed_preexisting']
    assert history.loc['unlogged', 'assumed_preexisting']
    assert history.loc['created', 'approval_path'] == 'Auto'
    assert history.loc['created', 'first_event_type'] == 'create'
    pd.testing.assert_frame_equal(events, original)


def article_inputs():
    articles = pd.DataFrame({
        'matched_state_code': ['MI', 'MI'], 'matched_agency_key': ['sample', 'sample'],
        'matched_department': ['Reviewed name', 'Reviewed name'],
        'incident_id': ['incident-1', 'incident-2'],
        'original_source_url': ['https://example.org/1', 'https://example.org/2'],
        # Deliberately stale counts must never contribute to the result.
        'august_search_rows': [999, 999], 'august_immigration_rows': [999, 999],
    })
    snapshot = pd.DataFrame({
        'organization_name': ['Sample MI PD', 'No reports MI PD'],
        'snapshot_state_code': ['MI', 'MI'], 'snapshot_agency_key': ['sample', 'none'],
        'outgoing': [True, True], 'incoming': [False, False],
    })
    activity = pd.DataFrame({
        'matched_state_code': ['MI'], 'matched_agency_key': ['sample'],
        'august_search_rows': [17], 'august_immigration_rows': [3],
    })
    return articles, snapshot, activity


def test_ij_counts_are_audit_derived_and_not_multiplied_by_articles():
    articles, snapshot, activity = article_inputs()
    # The notebook no longer needs legacy count columns in its review input.
    articles = articles.drop(columns=['august_search_rows', 'august_immigration_rows'])
    result = misuse_detail_from_csv(articles, snapshot, activity)
    assert result.misuse_incident_rows.tolist() == [2, 0]
    assert result.august_search_rows.tolist() == [17, 0]
    assert result.august_immigration_rows.tolist() == [3, 0]
    assert result.matched_department.iloc[0] == 'Sample MI PD'


def test_ij_join_rejects_duplicate_activity_identities():
    articles, snapshot, activity = article_inputs()
    with pytest.raises(pd.errors.MergeError):
        misuse_detail_from_csv(articles, snapshot, pd.concat([activity, activity]))


def deferred_notebook(text='Resolved summary'):
    return nbformat.v4.new_notebook(cells=[
        nbformat.v4.new_markdown_cell('# Executive summary {count}', metadata={
            'tags': ['markdown-template:executive-summary']}),
        nbformat.v4.new_markdown_cell('# Findings'),
        nbformat.v4.new_code_cell('# Final preview', metadata={'tags': ['report_internal']}, outputs=[
            nbformat.v4.new_output('display_data', data={
                'text/markdown': text, DEFERRED_MARKDOWN_MIME: {'executive-summary': text},
            }),
        ]),
    ])


def test_deferred_summary_uses_final_text_at_original_position():
    notebook = deferred_notebook()
    resolve_deferred_markdown(notebook)
    assert notebook.cells[0].source == 'Resolved summary'
    assert 'markdown-template:executive-summary' not in notebook.cells[0].metadata.tags
    assert notebook.cells[1].source == '# Findings'
    # Explicit current values override saved previews during interactive export.
    current_notebook = deferred_notebook()
    resolve_deferred_markdown(current_notebook, {'executive-summary': 'Current summary'})
    assert current_notebook.cells[0].source == 'Current summary'


def test_deferred_commentary_off_clears_old_summary():
    notebook = deferred_notebook()
    resolve_deferred_markdown(notebook)
    commentary_off_notebook = deferred_notebook()
    resolve_deferred_markdown(commentary_off_notebook, {'executive-summary': ''})
    assert commentary_off_notebook.cells[0].source == ''


def test_deferred_summary_requires_finalization_and_unique_slots():
    notebook = deferred_notebook()
    notebook.cells[-1].outputs = []
    with pytest.raises(ValueError, match='run notebook finalization'):
        resolve_deferred_markdown(notebook)
    notebook.cells.append(nbformat.v4.new_markdown_cell('', metadata={
        'tags': ['markdown-template:executive-summary']}))
    with pytest.raises(ValueError, match='unique'):
        resolve_deferred_markdown(notebook, {'executive-summary': 'Resolved'})


def test_deferred_summary_rejects_duplicate_previews():
    notebook = deferred_notebook()
    notebook.cells[-1].outputs *= 2
    with pytest.raises(ValueError, match='Duplicate'):
        resolve_deferred_markdown(notebook)


def test_internal_tag_takes_precedence_over_deferred_slot():
    notebook = deferred_notebook()
    notebook.cells[0].metadata.tags.append('report_internal')
    resolve_deferred_markdown(notebook)
    assert notebook.cells[0].source == '# Executive summary {count}'
