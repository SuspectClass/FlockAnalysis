"""Load and conservatively link the IJ ALPR misuse-report database."""
from pathlib import Path
from difflib import SequenceMatcher

import pandas as pd

from .agency_names import identity
from .config import BASE_DIR


MISUSE_FILE = BASE_DIR / 'data' / 'novi' / 'ij' / 'ij_alpr_abuse.csv'  # the Novi report's IJ export

# How the report names IJ's incident types: IJ's "Error" is a misidentification, and "Other Misuse" and an incident with
# no type are one group.
INCIDENT_TYPE_LABELS = {
    'Error': 'Misidentification',
    'Other Misuse': 'Other / Not Specified',
    'Not specified': 'Other / Not Specified',
}


def incident_type_label(incident_type):
    """The report's name for one incident type; a type with no relabeling stays as it is."""
    return INCIDENT_TYPE_LABELS.get(incident_type, incident_type)


def incident_type_labels(reviewed_types, original_types):
    """The report's names for a column of incident types: the reviewed type, else the original, else "Not specified"."""
    return (
        reviewed_types.fillna(original_types)
        .fillna('Not specified').replace('', 'Not specified')
        .replace(INCIDENT_TYPE_LABELS)
    )


# Article checks are explicit, source-linked decisions. All other candidate
# articles remain pending review; this is not a training or fuzzy-match rule.
ARTICLE_CONFIRMED_AGENCIES = {
    'https://www.tampabay28.com/news/region-pinellas/pinellas-sheriff-acknowledges-gaps-in-flock-style-camera-oversight-after-deputys-arrest': (
        'Pinellas County Sheriff\'s Office',
        'Article identifies the Pinellas County Sheriff\'s Office (PCSO) and says a PCSO deputy used its ALPR system.',
    ),
    'https://www.wect.com/2026/09/01/brunswick-co-sheriffs-office-employee-resigns-amid-investigation-into-flock-system-misuse/': (
        'Brunswick County Sheriff\'s Office',
        'Article identifies the Brunswick County Sheriff\'s Office and says its employee allegedly misused that agency\'s Flock system.',
    ),
    'https://www.clickorlando.com/news/investigators/2026/08/20/brevard-deputy-of-the-year-quits-after-egregious-misconduct-exposed/': (
        'Brevard County Sheriff\'s Office',
        'Article identifies the Brevard County Sheriff\'s Office and says its deputy improperly accessed its Flock ALPR system.',
    ),
}


def load_ij_misuse_incidents(path=MISUSE_FILE):
    """Read the supplied incident database."""
    path = Path(path)
    df = pd.read_csv(path, encoding='utf-8-sig')
    required = ['incident_id', 'source_title', 'location', 'state', 'date_display',
                'date_raw', 'incident_type', 'camera_vendor', 'summary',
                'original_source_url', 'latitude', 'longitude', 'quality_flags',
                'database_url']
    if list(df.columns) != required:
        raise ValueError(f'Unexpected misuse-report columns: {df.columns.tolist()}')
    if not df.incident_id.is_unique:
        raise ValueError('Misuse incident_id is not unique')
    df.insert(0, 'source_record', range(2, len(df) + 2))
    df['reported_date'] = pd.to_datetime(df.date_raw, errors='coerce')
    df['state_code'] = [identity('', state)[0] for state in df.state]
    df['location_key'] = [identity(location, state)[1]
                          for location, state in zip(df.location, df.state)]
    df['source_file'] = path.name
    return df


def _score(location_key, agency_key):
    """Return a conservative location-to-agency score, or zero."""
    if not location_key or not agency_key:
        return 0.0
    if agency_key == location_key:
        return 1.0
    if agency_key.startswith(location_key + ' '):
        return 0.95
    # Some reports use a city/county without its legal suffix. Require the
    # location to be a complete leading token sequence, never a substring.
    loc_tokens = location_key.split()
    agency_tokens = agency_key.split()
    if len(loc_tokens) >= 1 and agency_tokens[:len(loc_tokens)] == loc_tokens:
        return 0.90
    return 0.0


def match_locations(reports, roster, audit_names):
    """Match incident locations to roster/audit agency names without forcing ties."""
    roster_names = (roster[['state_code', 'LAW ENFORCEMENT AGENCY', 'agency_key']]
                    .drop_duplicates().rename(columns={'LAW ENFORCEMENT AGENCY': 'agency_name'}))
    roster_names['source_kind'] = '287(g) roster'
    audit = pd.DataFrame({'agency_name': sorted(set(audit_names))})
    audit[['state_code', 'agency_key']] = pd.DataFrame(
        [identity(n, None) for n in audit.agency_name], index=audit.index)
    audit['source_kind'] = 'Flock audit label'
    names = pd.concat([roster_names[['state_code', 'agency_name', 'agency_key', 'source_kind']], audit],
                      ignore_index=True).drop_duplicates(['state_code', 'agency_name', 'source_kind'])
    by_state = {state: list(group.itertuples(index=False))
                for state, group in names.groupby('state_code')}

    rows = []
    for row in reports[['incident_id', 'location', 'state', 'state_code', 'location_key']].itertuples(index=False):
        candidates = []
        state_candidates = by_state.get(row.state_code, [])
        for candidate in state_candidates:
            score = _score(row.location_key, candidate.agency_key)
            if score:
                candidates.append((score, candidate))
        if candidates:
            best = max(score for score, _ in candidates)
            best_rows = [candidate for score, candidate in candidates if score == best]
            # Different source labels can identify the same normalized agency.
            unique = {(c.state_code, c.agency_key) for c in best_rows}
            status = 'Unique location candidate' if len(unique) == 1 else 'Ambiguous location candidates'
            roster_best = sorted({c.agency_name for c in best_rows if c.source_kind == '287(g) roster'})
            audit_best = sorted({c.agency_name for c in best_rows if c.source_kind == 'Flock audit label'})
            matched_key = next(iter(unique)) if status == 'Unique location candidate' else (None, None)
            rows.append(dict(incident_id=row.incident_id, matched_state_code=matched_key[0], matched_agency_key=matched_key[1],
                             match_status=status,
                             match_score=best, candidate_count=len(unique),
                             candidate_names=' | '.join(sorted({c.agency_name for c in best_rows})),
                             roster_candidate_names=' | '.join(roster_best) or None,
                             audit_candidate_names=' | '.join(audit_best) or None,
                             roster_candidate=(status == 'Unique location candidate' and bool(roster_best)),
                             audit_candidate=(status == 'Unique location candidate' and bool(audit_best))))
        else:
            # Fuzzy suggestions are saved for human review only and never enter joins.
            possible = [(SequenceMatcher(None, row.location_key, c.agency_key).ratio(), c)
                        for c in state_candidates if row.location_key and c.agency_key]
            suggestions = sorted(possible, key=lambda item: item[0], reverse=True)[:3]
            rows.append(dict(incident_id=row.incident_id, matched_state_code=row.state_code, matched_agency_key=None,
                             match_status='Unmatched',
                             match_score=0.0, candidate_count=0, candidate_names=None,
                             roster_candidate_names=None, audit_candidate_names=None,
                             suggested_names=' | '.join(dict.fromkeys(c.agency_name for _, c in suggestions)) or None,
                             suggested_scores=' | '.join(f'{score:.3f}' for score, _ in suggestions) or None,
                             roster_candidate=False, audit_candidate=False))
        if candidates:
            rows[-1]['suggested_names'] = None
            rows[-1]['suggested_scores'] = None
    return pd.DataFrame(rows)
