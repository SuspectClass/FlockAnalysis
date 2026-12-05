"""Join IJ incidents to the shared matches and corrections files.

``scripts/ij_flock_export.py`` writes the two files; ``MISUSE_ARTICLE_REVIEW.md``
defines their columns. This module is the reading side: it returns one row per
accepted (incident, Flock agency), with the effective ``report_*`` display fields
that apply our corrections to IJ's values.
"""
import json
from pathlib import Path

import pandas as pd

from .misuse import load_misuse

MATCH_COLUMNS = ['incident_id', 'flock_agency_name', 'agency_state', 'agency_key', 'decision_source']
CORRECTION_COLUMNS = ['scope', 'incident_id', 'original_source_url', 'field', 'corrected_value', 'note']
INCIDENT_CORRECTION_TARGETS = {
    'incident_type': 'report_incident_type',
    'date_display': 'report_date_display',
    'summary': 'report_summary',
}


def _read(path, required, label):
    frame = pd.read_csv(Path(path), encoding='utf-8-sig', dtype=str, keep_default_na=False)
    missing = [name for name in required if name not in frame]
    if missing:
        raise ValueError(f'{label} file {path} is missing columns: {missing}')
    return frame


def _article_corrections(corrections):
    """Return {url: {field: value}} for article-scope corrections, plus notes and extra sources."""
    articles: dict[str, dict] = {}
    for row in corrections[corrections.scope.eq('article')].to_dict('records'):
        entry = articles.setdefault(row['original_source_url'], {'sources': [], 'notes': ''})
        field = row['field']
        if field == 'supplementary_source':
            entry['sources'].append({'url': row['corrected_value'], 'text': row['note']})
            continue
        if field == 'note':
            entry['notes'] = entry['notes'] or row['corrected_value']
        else:
            entry[field] = row['corrected_value']
            entry['notes'] = entry['notes'] or row['note']
    return articles


def load_ij_matches(incidents_path, matches_path, corrections_path):
    """Return (frame, provenance): accepted incident-agency rows with corrections applied."""
    reports, provenance = load_misuse(incidents_path)
    matches = _read(matches_path, MATCH_COLUMNS, 'Matches')
    corrections = _read(corrections_path, CORRECTION_COLUMNS, 'Corrections')
    known = set(reports.incident_id.astype(str))
    unknown = sorted(set(matches.incident_id) - known)
    if unknown:
        raise ValueError(f'Matches file lists incidents that are not in the IJ file: {unknown[:5]}')
    matches = matches.rename(columns={'flock_agency_name': 'matched_department',
                                      'agency_state': 'matched_state_code',
                                      'agency_key': 'matched_agency_key'})
    frame = (reports.assign(_key=reports.incident_id.astype(str))
             .merge(matches.rename(columns={'incident_id': '_key'}), on='_key', how='inner', validate='one_to_many')
             .drop(columns='_key').reset_index(drop=True))
    frame['report_source_title'] = frame.source_title
    frame['report_source_url'] = frame.original_source_url
    frame['report_incident_type'] = frame.incident_type
    frame['report_summary'] = frame.summary
    frame['report_date_display'] = ''
    frame['report_supplementary_sources'] = '[]'
    frame['correction_notes'] = ''
    for url, article in _article_corrections(corrections).items():
        mask = frame.original_source_url.eq(url)
        for target, field in [('report_source_title', 'source_title'), ('report_source_url', 'source_url')]:
            if article.get(field):
                frame.loc[mask, target] = article[field]
        if article['notes']:
            frame.loc[mask, 'correction_notes'] = article['notes']
        if article['sources']:
            frame.loc[mask, 'report_supplementary_sources'] = json.dumps(article['sources'], ensure_ascii=False)
    for row in corrections[corrections.scope.eq('incident')].to_dict('records'):
        if row['field'] in INCIDENT_CORRECTION_TARGETS:
            target = INCIDENT_CORRECTION_TARGETS[row['field']]
            frame.loc[frame.incident_id.astype(str).eq(row['incident_id']), target] = row['corrected_value']
    return frame.replace('', float('nan')), provenance
