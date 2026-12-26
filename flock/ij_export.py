"""Build the shareable IJ outputs: incident-to-Flock-agency matches, and our corrections to IJ's data.

Matches come from the review file's accepted decisions, agent recommendations at or above a
confidence threshold, and agencies confirmed from the article. Corrections come from the
review file's article, incident and supplementary-source rows, each carrying the reviewer and
time the review page recorded.
"""
import pandas as pd

from .agency_names import identity
from .article_review import agency_names_by_key, apply_association_overrides, load_review_overrides
from .misuse import ARTICLE_CONFIRMED_AGENCIES

MATCH_COLUMNS = ['incident_id', 'flock_agency_name', 'agency_state', 'agency_key', 'decision_source',
                 'agent_confidence', 'reviewer', 'reviewed_at', 'notes']
CORRECTION_COLUMNS = ['scope', 'incident_id', 'original_source_url', 'field', 'original_value',
                      'corrected_value', 'note', 'reviewer', 'reviewed_at']
EXTRA_FIELDS = ['matched_department', 'matched_state_code', 'matched_agency_key', 'review_status',
                'review_confidence', 'human_reviewer', 'human_confidence',
                'agent_confidence', 'reviewer', 'reviewed_at', 'notes']
INCIDENT_FIELDS = [('corrected_incident_type', 'incident_type', 'incident_type'),
                   ('corrected_date_display', 'date_display', 'date_display'),
                   ('corrected_summary', 'summary', 'summary')]


def _preset_matches(agent_results, min_agent_confidence):
    """Return {url: [match]} for agent recommendations and article-confirmed agencies."""
    presets = {url: [dict(department=agency, status='Confirmed from article', confidence='', note=note)]
               for url, (agency, note) in ARTICLE_CONFIRMED_AGENCIES.items()}
    if agent_results is not None:
        results = pd.read_csv(agent_results, encoding='utf-8-sig', dtype=str).fillna('')
        for row in results.to_dict('records'):
            score = pd.to_numeric(pd.Series([row['review_confidence']]), errors='coerce').iloc[0]
            if pd.isna(score) or score < min_agent_confidence or row['original_source_url'] in presets:
                continue
            departments = [d.strip() for d in row['reviewed_department'].split(' | ') if d.strip()]
            presets[row['original_source_url']] = [
                dict(department=d, status=f'Accepted at agent confidence {score:.2f}', confidence=f'{score:.2f}',
                     note=row.get('review_evidence', '')) for d in departments]
    return presets


def _with_preset_matches(frame, presets, names):
    """Attach preset matches that resolve to an agency on the list; duplicate the incident per agency."""
    rows = []
    for record in frame.to_dict('records'):
        matches = []
        for match in presets.get(record['original_source_url'], []):
            state, key = identity(match['department'], record['state'])
            if f'{state}|{key}' in names:
                matches.append((names[f'{state}|{key}'], state, key, match))
        for department, state, key, match in matches or [('', '', '', {})]:
            rows.append({**record, 'matched_department': department, 'matched_state_code': state,
                         'matched_agency_key': key, 'review_status': match.get('status', ''),
                         'agent_confidence': match.get('confidence', ''), 'notes': match.get('note', '')})
    return pd.DataFrame(rows, columns=frame.columns)


def _decision_source(status):
    if status.startswith('Accepted by human'):
        return 'human'
    if status.startswith('Accepted at agent confidence'):
        return 'agent'
    return 'article' if status.startswith('Confirmed') else status


def build_matches(reports, agency_files, by_url, store, agent_results=None, min_agent_confidence=0.90, notebook=None):
    """Return the accepted incident-to-Flock-agency rows."""
    frame = reports.copy()
    for field in EXTRA_FIELDS:
        frame[field] = ''
    names = agency_names_by_key(agency_files)
    frame = _with_preset_matches(frame, _preset_matches(agent_results, min_agent_confidence), names)
    frame = apply_association_overrides(frame, agency_files, store_path=store, notebook=notebook)
    human = {(url, row['agency_key']): row for url, groups in by_url.items()
             for row in groups.get('association', []) if row.get('human_decision') == 'accepted'}
    rows = []
    for record in frame[frame.matched_department.fillna('').astype(str).str.strip().ne('')].to_dict('records'):
        source = _decision_source(record['review_status'])
        if source == 'human':
            row = human.get((record['original_source_url'],
                             f"{record['matched_state_code']}|{record['matched_agency_key']}"), {})
            record.update(agent_confidence='', reviewer=row.get('human_reviewer', ''),
                          reviewed_at=row.get('reviewed_at', ''), notes=row.get('human_notes', ''))
        rows.append(dict(
            incident_id=record['incident_id'], flock_agency_name=record['matched_department'],
            agency_state=record['matched_state_code'], agency_key=record['matched_agency_key'],
            decision_source=source, agent_confidence=record['agent_confidence'], reviewer=record['reviewer'],
            reviewed_at=record['reviewed_at'], notes=record['notes']))
    # Two accepted rows can name one agency (a reviewer changed the agency on an existing row); count it once.
    return (pd.DataFrame(rows, columns=MATCH_COLUMNS)
            .drop_duplicates(['incident_id', 'agency_key'])
            .sort_values(['flock_agency_name', 'incident_id']).reset_index(drop=True))


def build_corrections(reports, by_url):
    """Return our corrections to IJ's data, one row per corrected field."""
    incidents = {str(row['incident_id']): row for row in reports.to_dict('records')}
    titles = reports.groupby('original_source_url').source_title.agg(lambda x: ' | '.join(sorted(set(x))))
    rows = []

    def add(source, scope, incident_id, url, field, original, corrected, note):
        rows.append(dict(scope=scope, incident_id=incident_id, original_source_url=url, field=field,
                         original_value=original, corrected_value=corrected, note=note,
                         reviewer=source.get('human_reviewer', ''), reviewed_at=source.get('reviewed_at', '')))

    for url, groups in by_url.items():
        if url not in titles:
            continue
        article = (groups.get('article_correction') or [{}])[0]
        note = article.get('correction_notes', '').strip()
        title, new_url = article.get('correction_source_title', '').strip(), article.get('correction_source_url', '').strip()
        if title:
            add(article, 'article', '', url, 'source_title', titles[url], title, note)
        if new_url:
            add(article, 'article', '', url, 'source_url', url, new_url, note)
        if note and not (title or new_url):
            add(article, 'article', '', url, 'note', '', note, '')
        for source in groups.get('supplementary_source', []):
            add(source, 'article', '', url, 'supplementary_source', '', source['supplementary_url'], source['supplementary_text'])
        for correction in groups.get('incident_correction', []):
            incident_id = correction.get('incident_id', '')
            if incident_id not in incidents:
                continue
            for corrected_field, field, original_field in INCIDENT_FIELDS:
                value = correction.get(corrected_field, '').strip()
                if value:
                    add(correction, 'incident', incident_id, url, field, incidents[incident_id][original_field], value, note)
    return pd.DataFrame(rows, columns=CORRECTION_COLUMNS).sort_values(
        ['scope', 'original_source_url', 'incident_id', 'field'], kind='stable').reset_index(drop=True)


def build_exports(reports, agency_files, review_file, agent_results=None, min_agent_confidence=0.90, notebook=None):
    """Return (matches, corrections) built from the review file, agent results and article-confirmed agencies."""
    by_url = load_review_overrides(review_file, notebook=notebook, agency_files=agency_files)
    matches = build_matches(reports, agency_files, by_url, review_file, agent_results, min_agent_confidence, notebook)
    return matches, build_corrections(reports, by_url)
