"""Candidate Flock agencies for IJ incidents, and the queue of articles a person should review.

Candidates are the agencies on the agency list whose names match an incident's location.
The queue holds one row per article URL in the layout the article-review page expects.
"""
import json

import pandas as pd

from .agency_sources import load_agency_names
from .agency_names import identity
from .article_review import agency_names_by_key, load_review_overrides, normalize_decision
from .misuse import match_locations

DEFAULT_STATUSES = ['Ambiguous location candidates']
CANDIDATE_COLUMNS = [
    'incident_id', 'original_source_url', 'source_title', 'location', 'state', 'incident_type',
    'date_display', 'agency_name', 'agency_state', 'agency_key', 'match_status',
    'match_score', 'human_decision', 'human_reviewer',
]
QUEUE_COLUMNS = [
    'original_source_url', 'source_title', 'incident_ids', 'locations', 'candidate_names',
    'summaries', 'reviewed_department', 'review_confidence', 'review_evidence', 'incident_details',
]


def build_candidates(reports, agency_files, review_file, notebook=None):
    """Return one row per incident and candidate Flock organization, with any saved decision."""
    names = load_agency_names(agency_files)
    no_roster = pd.DataFrame(columns=['state_code', 'LAW ENFORCEMENT AGENCY', 'agency_key'])
    matches = match_locations(reports, no_roster, names)
    frame = reports.merge(matches, on='incident_id', validate='one_to_one')
    decisions = {}
    for url, groups in load_review_overrides(review_file, notebook=notebook, agency_files=agency_files).items():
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


def _details(group, summaries_by_incident):
    """The article's incidents as JSON, in the form the review page lists and corrects them."""
    incidents = group.drop_duplicates('incident_id').sort_values('incident_id')

    def text(value):  # IJ leaves some fields blank (a few incidents have no type); NaN is not valid JSON
        return '' if pd.isna(value) else str(value)

    return json.dumps([dict(incident_id=text(row.incident_id), location=text(row.location),
                            date_display=text(row.date_display), incident_type=text(row.incident_type),
                            summary=summaries_by_incident.get(str(row.incident_id), ''))
                       for row in incidents.itertuples()], ensure_ascii=False, allow_nan=False)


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
        article = candidates[candidates.original_source_url == url]  # the page lists every incident under the article
        incidents = sorted({str(i) for i in article.incident_id})
        proposed = _joined(name for _, incident in group.groupby('incident_id')
                           for name in proposed_agencies(incident))
        rows.append(dict(
            original_source_url=url, source_title=group.source_title.iloc[0],
            incident_ids=' | '.join(incidents), locations=_joined(group.location),
            candidate_names=_joined(group.agency_name),
            summaries=_joined(summaries_by_incident.get(i, '') for i in incidents),
            reviewed_department=proposed, review_confidence='', review_evidence='',
            incident_details=_details(article, summaries_by_incident)))
    return pd.DataFrame(rows, columns=QUEUE_COLUMNS)


def build_scope_review_queue(candidates, summaries_by_incident, review_file, notebook=None, agency_files=None):
    """Return queue rows for multi-incident articles with several accepted agencies not yet limited to incidents.

    A human decision applies to every incident under the article unless the agency row lists
    the incidents it applies to, so with several incidents and several accepted agencies each
    agency needs its incidents chosen on the review page.
    """
    rows = []
    for url, groups in load_review_overrides(review_file, notebook=notebook, agency_files=agency_files).items():
        accepted = [row for row in groups.get('association', [])
                    if normalize_decision(row.get('human_decision'), row.get('human_notes'))[0] == 'accepted']
        group = candidates[candidates.original_source_url == url]
        if (group.incident_id.nunique() < 2 or len(accepted) < 2
                or all(row.get('applies_to_incidents', '').strip() for row in accepted)):
            continue
        incidents = sorted({str(i) for i in group.incident_id})
        rows.append(dict(
            original_source_url=url, source_title=group.source_title.iloc[0],
            incident_ids=' | '.join(incidents), locations=_joined(group.location),
            candidate_names=_joined(group.agency_name),
            summaries=_joined(summaries_by_incident.get(i, '') for i in incidents),
            reviewed_department='', review_confidence='', review_evidence='',
            incident_details=_details(group, summaries_by_incident)))
    return pd.DataFrame(rows, columns=QUEUE_COLUMNS)


def build_agent_review_queue(candidates, summaries_by_incident, agent_results, agency_files, decided_urls,
                             min_agent_confidence=0.90):
    """Return queue rows for articles whose agent recommendation was not accepted and that no person decided.

    The export accepts an agent recommendation at or above min_agent_confidence. Weaker or
    empty ones need a person. The agent's agencies that are on the agency list are proposed,
    with its confidence and evidence; an agency it named that is not on the list is
    mentioned in the evidence instead.
    """
    names = agency_names_by_key(agency_files)
    score = pd.to_numeric(agent_results.review_confidence, errors='coerce')
    weak = agent_results[score.isna() | (score < min_agent_confidence)
                         | agent_results.reviewed_department.fillna('').str.strip().eq('')]
    rows = []
    for result in weak.itertuples():
        url = result.original_source_url
        group = candidates[candidates.original_source_url == url]
        if group.empty or url in decided_urls:
            continue
        states = sorted(set(group.state))
        proposed: list[str] = []
        unlisted: list[str] = []
        for name in [d.strip() for d in str(result.reviewed_department or '').split(' | ') if d.strip()]:
            keys = [identity(name, state) for state in states]
            hit = next((names[f'{code}|{key}'] for code, key in keys if f'{code}|{key}' in names), None)
            target = proposed if hit else unlisted
            if (hit or name) not in target:
                target.append(hit or name)
        evidence = str(result.review_evidence or '').strip()
        if unlisted:
            evidence = f"{evidence} (Not on the agency list: {', '.join(unlisted)}.)".strip()
        incidents = sorted({str(i) for i in group.incident_id})
        rows.append(dict(
            original_source_url=url, source_title=group.source_title.iloc[0],
            incident_ids=' | '.join(incidents), locations=_joined(group.location),
            candidate_names=_joined(group.agency_name),
            summaries=_joined(summaries_by_incident.get(i, '') for i in incidents),
            reviewed_department=' | '.join(proposed),
            review_confidence=str(result.review_confidence or ''), review_evidence=evidence,
            incident_details=_details(group, summaries_by_incident)))
    return pd.DataFrame(rows, columns=QUEUE_COLUMNS)
