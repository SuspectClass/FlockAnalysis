"""Candidate Flock agencies for IJ incidents, and the queue of articles a person should review.

Candidates are the agencies on the agency list whose names match an incident's location.
The queue holds one row per article URL in the layout the article-review page expects.
"""
import pandas as pd

from .agency_sources import load_agency_names
from .agreements import identity
from .article_review import load_review_overrides, normalize_decision
from .misuse import match_locations

DEFAULT_STATUSES = ['Ambiguous location candidates']
CANDIDATE_COLUMNS = [
    'incident_id', 'original_source_url', 'source_title', 'location', 'state', 'incident_type',
    'date_display', 'agency_name', 'agency_state', 'agency_key', 'match_status',
    'match_score', 'human_decision', 'human_reviewer',
]
QUEUE_COLUMNS = [
    'original_source_url', 'source_title', 'incident_ids', 'locations', 'candidate_names',
    'summaries', 'reviewed_department', 'review_confidence', 'review_evidence',
]


def build_candidates(reports, agency_files, review_file):
    """Return one row per incident and candidate Flock organization, with any saved decision."""
    names = load_agency_names(agency_files)
    no_roster = pd.DataFrame(columns=['state_code', 'LAW ENFORCEMENT AGENCY', 'agency_key'])
    matches = match_locations(reports, no_roster, names)
    frame = reports.merge(matches, on='incident_id', validate='one_to_one')
    decisions = {}
    for url, groups in load_review_overrides(review_file).items():
        for row in groups.get('association', []):
            decision, _ = normalize_decision(row.get('human_decision'), row.get('human_notes'))
            decisions[(url, row.get('agency_key', ''))] = (decision, row.get('human_reviewer', ''))
    rows = []
    for rec in frame.itertuples(index=False):
        candidates = rec.candidate_names.split(' | ') if isinstance(rec.candidate_names, str) else []
        for name in candidates or ['']:
            state, key = identity(name, None) if name else ('', '')
            decision, reviewer = decisions.get((rec.original_source_url, f'{state}|{key}'), ('', ''))
            rows.append(dict(
                incident_id=rec.incident_id, original_source_url=rec.original_source_url,
                source_title=rec.source_title, location=rec.location, state=rec.state,
                incident_type=rec.incident_type, date_display=rec.date_display,
                agency_name=name, agency_state=state, agency_key=key,
                match_status=rec.match_status, match_score=rec.match_score,
                human_decision=decision, human_reviewer=reviewer))
    return pd.DataFrame(rows, columns=CANDIDATE_COLUMNS)


def _joined(values):
    return ' | '.join(sorted({str(v) for v in values if str(v).strip()}))


def proposed_agencies(incident_rows):
    """Return the agency names to propose for one incident's candidate rows.

    When exactly one candidate is "<location> PD", only that one is proposed: a city
    location usually means the city police department, not the county sheriff or a
    campus, airport or specialty unit that shares its name.
    """
    first = incident_rows.iloc[0]
    location_key = identity(first.location, first.state)[1]
    plain = incident_rows[incident_rows.agency_key == f'{location_key} pd']
    return list(plain.agency_name if len(plain) == 1 else incident_rows.agency_name)


def build_review_queue(candidates, summaries_by_incident, statuses=None):
    """Return one queue row per article URL that has an incident with a selected match status.

    The agencies proposed for each incident go in reviewed_department, so each becomes a
    pending association row to accept or reject. Every candidate stays in candidate_names.
    """
    statuses = statuses or DEFAULT_STATUSES
    selected = candidates[candidates.match_status.isin(statuses) & candidates.agency_name.notna()
                          & candidates.agency_name.ne('')]
    rows = []
    for url, group in selected.groupby('original_source_url', sort=True):
        incidents = sorted({str(i) for i in group.incident_id})
        proposed = _joined(name for _, incident in group.groupby('incident_id')
                           for name in proposed_agencies(incident))
        rows.append(dict(
            original_source_url=url, source_title=group.source_title.iloc[0],
            incident_ids=' | '.join(incidents), locations=_joined(group.location),
            candidate_names=_joined(group.agency_name),
            summaries=_joined(summaries_by_incident.get(i, '') for i in incidents),
            reviewed_department=proposed, review_confidence='', review_evidence=''))
    return pd.DataFrame(rows, columns=QUEUE_COLUMNS)
