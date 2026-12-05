#!/usr/bin/env python3
"""Export reviewed IJ ALPR-abuse matches as two shareable CSV files.

The matches file maps an IJ incident_id to a Flock agency: one row per accepted
(incident, agency). decision_source says where the match came from: a human
review store, an agent recommendation at or above the confidence threshold
(--agent-results), or an article-confirmed agency. A URL with a human decision
takes it over the others; a URL reviewed in more than one store takes the store
given last.

The corrections file lists our corrections to IJ's data in long form, one row per
corrected field, with IJ's original value beside the corrected one. The review page
does not record who made a correction or when, so every correction row gets
--correction-reviewer and the time the export ran.

Neither file copies IJ's incident data, so a recipient joins them to the IJ CSV on
incident_id. Nothing from the Novi audit logs is used. See MISUSE_ARTICLE_REVIEW.md
for the column definitions.

  poetry run python scripts/ij_flock_export.py \\
      --incidents ../data/ij_alpr_abuse_all_2026_10_27.csv \\
      --agencies ../data/michigan/agencies.txt \\
      --overrides ../data/ij_article_review_overrides.csv \\
      --overrides ../data/michigan/review/michigan-overrides.csv \\
      --agent-results path/to/ij_alpr_abuse_article_review_results.csv \\
      --correction-reviewer reviewer@example.com \\
      --matches-output ../data/michigan/ij_flock_matches.csv \\
      --corrections-output ../data/michigan/ij_corrections.csv
"""
from pathlib import Path
import argparse
import csv
import sys
import tempfile
from datetime import datetime, timezone

import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR))

from flock.agreements import identity
from flock.article_review import FIELDS, agency_names_by_key, apply_association_overrides, load_review_overrides
from flock.misuse import ARTICLE_CONFIRMED_AGENCIES, load_misuse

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


def _merged_store(store_paths, path):
    """Write one review store holding every URL's rows from the last store that has the URL."""
    by_url = {}
    for store in store_paths:
        by_url.update(load_review_overrides(store))
    with open(path, 'w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction='ignore')
        writer.writeheader()
        for groups in by_url.values():
            for rows in groups.values():
                writer.writerows(rows)
    return by_url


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


def build_matches(reports, agency_files, by_url, store, agent_results=None, min_agent_confidence=0.90):
    """Return the accepted incident-to-Flock-agency rows."""
    frame = reports.copy()
    for field in EXTRA_FIELDS:
        frame[field] = ''
    names = agency_names_by_key(agency_files)
    frame = _with_preset_matches(frame, _preset_matches(agent_results, min_agent_confidence), names)
    frame = apply_association_overrides(frame, agency_files, store_path=store)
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
    return (pd.DataFrame(rows, columns=MATCH_COLUMNS)
            .sort_values(['flock_agency_name', 'incident_id']).reset_index(drop=True))


def build_corrections(reports, by_url, reviewer='', reviewed_at=''):
    """Return our corrections to IJ's data, one row per corrected field."""
    incidents = {str(row['incident_id']): row for row in reports.to_dict('records')}
    titles = reports.groupby('original_source_url').source_title.agg(lambda x: ' | '.join(sorted(set(x))))
    rows = []

    def add(scope, incident_id, url, field, original, corrected, note):
        rows.append(dict(scope=scope, incident_id=incident_id, original_source_url=url, field=field,
                         original_value=original, corrected_value=corrected, note=note,
                         reviewer=reviewer, reviewed_at=reviewed_at))

    for url, groups in by_url.items():
        if url not in titles:
            continue
        article = (groups.get('article_correction') or [{}])[0]
        note = article.get('correction_notes', '').strip()
        title, new_url = article.get('correction_source_title', '').strip(), article.get('correction_source_url', '').strip()
        if title:
            add('article', '', url, 'source_title', titles[url], title, note)
        if new_url:
            add('article', '', url, 'source_url', url, new_url, note)
        if note and not (title or new_url):
            add('article', '', url, 'note', '', note, '')
        for source in groups.get('supplementary_source', []):
            add('article', '', url, 'supplementary_source', '', source['supplementary_url'], source['supplementary_text'])
        for correction in groups.get('incident_correction', []):
            incident_id = correction.get('incident_id', '')
            if incident_id not in incidents:
                continue
            for corrected_field, field, original_field in INCIDENT_FIELDS:
                value = correction.get(corrected_field, '').strip()
                if value:
                    add('incident', incident_id, url, field, incidents[incident_id][original_field], value, note)
    return pd.DataFrame(rows, columns=CORRECTION_COLUMNS).sort_values(
        ['scope', 'original_source_url', 'incident_id', 'field']).reset_index(drop=True)


def build_exports(reports, agency_files, store_paths, agent_results=None, min_agent_confidence=0.90,
                  correction_reviewer='', reviewed_at=''):
    """Return (matches, corrections) built from the review stores, agent results and article-confirmed agencies."""
    with tempfile.TemporaryDirectory() as directory:
        store = Path(directory) / 'merged-overrides.csv'
        by_url = _merged_store(store_paths, store)
        matches = build_matches(reports, agency_files, by_url, store, agent_results, min_agent_confidence)
    return matches, build_corrections(reports, by_url, correction_reviewer, reviewed_at)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--incidents', type=Path, required=True, help='IJ ALPR-abuse incident CSV.')
    parser.add_argument('--agencies', type=Path, action='append', required=True, metavar='FILE',
                        help='Agency list: one Flock organization name per line, no header. Repeat for several files.')
    parser.add_argument('--overrides', type=Path, action='append', required=True, metavar='FILE',
                        help='Review store CSV; repeat for several. Later stores win for a URL they both hold.')
    parser.add_argument('--agent-results', type=Path, help='Agent review results CSV; recommendations at or above '
                        '--min-agent-confidence are included unless a human decided that URL.')
    parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                        help='Minimum agent confidence from 0 to 1 to include a recommendation (default: 0.90).')
    parser.add_argument('--correction-reviewer', required=True,
                        help='Reviewer recorded on every correction row (the review page does not store one).')
    parser.add_argument('--matches-output', type=Path, required=True, help='Matches CSV to write.')
    parser.add_argument('--corrections-output', type=Path, required=True, help='Corrections CSV to write.')
    args = parser.parse_args()
    for output in (args.matches_output, args.corrections_output):
        if output.exists():
            parser.error(f'{output} already exists; choose a new path.')
    reports, _ = load_misuse(args.incidents)
    reviewed_at = datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
    matches, corrections = build_exports(reports, args.agencies, args.overrides, args.agent_results,
                                         args.min_agent_confidence, args.correction_reviewer, reviewed_at)
    for frame, output in ((matches, args.matches_output), (corrections, args.corrections_output)):
        output.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(output, index=False, encoding='utf-8-sig')
    print(f'Wrote {len(matches)} matches ({matches.incident_id.nunique()} incidents, '
          f'{matches.flock_agency_name.nunique()} agencies) to {args.matches_output}')
    print(f'Wrote {len(corrections)} corrections to {args.corrections_output}')


if __name__ == '__main__':
    main()
