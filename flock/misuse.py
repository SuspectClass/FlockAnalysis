"""Load and conservatively link the IJ ALPR misuse-report database."""
from pathlib import Path
from difflib import SequenceMatcher
from datetime import datetime
import shutil

import pandas as pd

from .agreements import identity, load_roster
from .config import BASE_DIR, DERIVED_DATA_DIR, EXPORTS_DIR, DATASET_FILES
from .rigor import fingerprint


MISUSE_FILE = BASE_DIR / 'data' / 'ij_alpr_abuse_all_2026_10_27.csv'
MISUSE_MATCH_FILE = EXPORTS_DIR / 'ij_alpr_abuse_agency_matches.csv'
MISUSE_NOTEBOOK_FILE = DERIVED_DATA_DIR / 'misuse_notebook_input.csv'
MISUSE_SEARCH_COUNT_WINDOW = 'August 1–27, 2026 (America/Detroit)'
MISUSE_SOURCE_URL = 'https://ij.org/the-ij-database-of-alpr-abuse/'
CODE_DIR = Path(__file__).resolve().parents[1]

# Article checks are explicit, source-linked decisions. All other candidate
# articles remain pending review; this is not a training or fuzzy-match rule.
VERIFIED_ARTICLE_REVIEWS = {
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


def load_misuse(path=MISUSE_FILE):
    """Read the supplied incident database and retain source provenance."""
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
    stat = path.stat()
    provenance = pd.DataFrame([dict(
        source_file=path.name, rows=len(df), bytes=stat.st_size,
        sha256=fingerprint(path), source_url=MISUSE_SOURCE_URL,
        loaded_mtime_utc=pd.Timestamp(stat.st_mtime, unit='s', tz='UTC').isoformat(),
        capture_basis='Filesystem mtime for the supplied local export',
        null_incident_type=int(df.incident_type.isna().sum()),
        null_camera_vendor=int(df.camera_vendor.isna().sum()),
        null_quality_flags=int(df.quality_flags.isna().sum()),
    )])
    return df, provenance


def load_misuse_matches(path=MISUSE_MATCH_FILE):
    """Load the helper-generated, human-reviewable incident/agency CSV."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f'Missing {path}. Run `python scripts/misuse_workflow.py candidates` from code/ first.')
    df = pd.read_csv(path, encoding='utf-8-sig')
    required = ['incident_id', 'location', 'state', 'date_raw', 'incident_type',
                'summary', 'original_source_url', 'candidate_status',
                'candidate_department_names', 'candidate_sources', 'matched_department',
                'review_status', 'review_note']
    missing = [name for name in required if name not in df]
    if missing:
        raise ValueError(f'Misuse agency-match file is missing columns: {missing}')
    if not df.incident_id.is_unique:
        raise ValueError('Misuse agency-match file must have one row per incident_id')
    df['reported_date'] = pd.to_datetime(df.date_raw, errors='coerce')
    df['state_code'] = [identity('', state)[0] for state in df.state]
    df['matched_department'] = df.matched_department.fillna('').astype(str).str.strip()
    df['matched_state_code'] = [identity(name, state)[0] if name else ''
                                for name, state in zip(df.matched_department, df.state)]
    df['matched_agency_key'] = [identity(name, state)[1] if name else ''
                                for name, state in zip(df.matched_department, df.state)]
    stat = path.stat()
    raw_stat = MISUSE_FILE.stat()
    provenance = pd.DataFrame([dict(
        source_file=path.name, rows=len(df), bytes=stat.st_size,
        sha256=fingerprint(path), source_url=MISUSE_SOURCE_URL,
        derived_from_file=MISUSE_FILE.name, derived_from_sha256=fingerprint(MISUSE_FILE),
        source_file_bytes=raw_stat.st_size,
        loaded_mtime_utc=pd.Timestamp(stat.st_mtime, unit='s', tz='UTC').isoformat(),
        capture_basis='Generated by scripts/misuse_workflow.py; matched_department is reviewable',
        confirmed_department_rows=int(df.matched_department.ne('').sum()),
        pending_review_rows=int(df.review_status.str.contains('Pending', case=False, na=False).sum()),
    )])
    return df, provenance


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


def analyze_misuse(con, tables):
    """Analyze the helper-generated review CSV; do not rerun candidate matching here."""
    reports, provenance = load_misuse_matches()
    roster = tables.get('ice_287g_roster')
    if roster is None:
        roster, _ = load_roster()
    joined = reports.copy()
    # Only manual confirmations or confidence-qualified human approvals in
    # matched_department are treated as confirmed.
    august = con.execute("""
        SELECT org_name, COUNT(*) AS august_search_rows,
               SUM(CASE WHEN contains(lower(coalesce(reason, '')), 'immigration') THEN 1 ELSE 0 END)
                   AS august_immigration_rows
        FROM network_august_typed
        WHERE agency_group='Outside'
          AND local_date >= DATE '2026-08-01'
          AND local_date < DATE '2026-08-28'
        GROUP BY org_name
    """).fetchdf()
    august[['state_code', 'agency_key']] = pd.DataFrame(
        [identity(name, None) for name in august.org_name], index=august.index)
    august = august.groupby(['state_code', 'agency_key'], as_index=False).agg(
        august_search_rows=('august_search_rows', 'sum'),
        august_immigration_rows=('august_immigration_rows', 'sum'))
    august = august.rename(columns={'state_code': 'matched_state_code',
                                   'agency_key': 'matched_agency_key'})
    tables['misuse_august_agency_activity'] = august.copy()
    joined = joined.merge(august,
                          on=['matched_state_code', 'matched_agency_key'], how='left', validate='many_to_one')
    joined['august_search_rows'] = joined.august_search_rows.fillna(0).astype(int)
    joined['august_immigration_rows'] = joined.august_immigration_rows.fillna(0).astype(int)

    # Independently compare accepted incident departments with the Oct 5
    # sharing snapshot. This is separate from the ICE 287(g) roster linkage.
    snapshot = tables.get('sharing_snapshot')
    if snapshot is None:
        snapshot_path = DATASET_FILES['shared_networks']
        snapshot = pd.read_csv(snapshot_path, encoding='utf-8-sig')
        snapshot = snapshot.rename(columns={
            'Organization Name': 'organization_name',
            'Networks Shared With Me': 'networks_shared_with_me',
            "Networks I'm Sharing": 'networks_i_m_sharing',
        })
        snapshot['source_record'] = range(2, len(snapshot) + 2)
        snapshot['outgoing'] = snapshot.networks_i_m_sharing.fillna('').astype(str).str.strip().ne('')
        snapshot['incoming'] = snapshot.networks_shared_with_me.fillna('').astype(str).str.strip().ne('')
    required = {'organization_name', 'outgoing', 'incoming'}
    if not required.issubset(snapshot.columns):
        raise ValueError(f'Sharing snapshot is missing fields: {sorted(required - set(snapshot.columns))}')
    snapshot = snapshot.copy()
    snapshot[['snapshot_state_code', 'snapshot_agency_key']] = pd.DataFrame(
        [identity(name, None) for name in snapshot.organization_name], index=snapshot.index)
    if snapshot.duplicated(['snapshot_state_code', 'snapshot_agency_key']).any():
        raise ValueError('Sharing snapshot has duplicate normalized agency keys; review before joining misuse incidents')

    accepted = joined.loc[joined.matched_department.fillna('').astype(str).str.strip().ne('')].copy()
    incident_agencies = (accepted.groupby(['matched_state_code', 'matched_agency_key'], as_index=False)
        .agg(matched_department=('matched_department', lambda x: ' | '.join(sorted(set(x.astype(str).str.strip())))),
             misuse_incident_rows=('incident_id', 'nunique'),
             misuse_source_urls=('original_source_url', 'nunique')))
    snapshot_detail = snapshot.merge(incident_agencies,
        left_on=['snapshot_state_code', 'snapshot_agency_key'],
        right_on=['matched_state_code', 'matched_agency_key'], how='inner', validate='one_to_one')
    snapshot_detail = snapshot_detail.merge(august, left_on=['snapshot_state_code', 'snapshot_agency_key'],
        right_on=['matched_state_code', 'matched_agency_key'], how='left', validate='one_to_one',
        suffixes=('', '_august'))
    for field in ['august_search_rows', 'august_immigration_rows']:
        if field not in snapshot_detail:
            snapshot_detail[field] = 0
        snapshot_detail[field] = snapshot_detail[field].fillna(0).astype(int)
    tables['misuse_shared_agency_detail'] = snapshot_detail[[
        'source_record', 'organization_name', 'snapshot_state_code', 'snapshot_agency_key',
        'networks_shared_with_me', 'networks_i_m_sharing', 'outgoing', 'incoming',
        'matched_department', 'misuse_incident_rows', 'misuse_source_urls',
        'august_search_rows', 'august_immigration_rows']].sort_values(
            ['outgoing', 'incoming', 'organization_name'], ascending=[False, False, True])

    direction_groups = [
        ('All snapshot relationships', snapshot),
        ('Novi sharing outward', snapshot.loc[snapshot.outgoing]),
        ('Both directions', snapshot.loc[snapshot.outgoing & snapshot.incoming]),
    ]
    summary_rows = []
    for label, population in direction_groups:
        keys = set(zip(population.snapshot_state_code, population.snapshot_agency_key))
        overlap = incident_agencies.loc[
            incident_agencies.apply(lambda row: (row.matched_state_code, row.matched_agency_key) in keys, axis=1)]
        overlap_keys = set(zip(overlap.matched_state_code, overlap.matched_agency_key))
        overlap_detail = tables['misuse_shared_agency_detail']
        overlap_detail = overlap_detail.loc[
            overlap_detail.apply(lambda row: (row.snapshot_state_code, row.snapshot_agency_key) in overlap_keys, axis=1)]
        accepted_in_population = accepted.loc[accepted.apply(
            lambda row: (row.matched_state_code, row.matched_agency_key) in overlap_keys, axis=1)]
        summary_rows.append(dict(
            relationship_group=label,
            snapshot_agencies=len(population),
            agencies_with_accepted_incidents=len(overlap),
            accepted_incident_records=int(overlap.misuse_incident_rows.sum()),
            source_article_urls=int(accepted_in_population.original_source_url.nunique()),
            august_search_rows=int(overlap_detail.august_search_rows.sum()),
            august_immigration_rows=int(overlap_detail.august_immigration_rows.sum()),
        ))
    tables['misuse_shared_agency_summary'] = pd.DataFrame(summary_rows)
    accepted_keys = set(zip(incident_agencies.matched_state_code, incident_agencies.matched_agency_key))
    snapshot_keys = set(zip(snapshot.snapshot_state_code, snapshot.snapshot_agency_key))
    matched_accepted = incident_agencies.loc[
        incident_agencies.apply(lambda row: (row.matched_state_code, row.matched_agency_key) in snapshot_keys, axis=1)]
    tables['misuse_sharing_snapshot_coverage'] = pd.DataFrame([dict(
        accepted_misuse_agencies=len(incident_agencies),
        accepted_misuse_agencies_in_snapshot=len(matched_accepted),
        accepted_misuse_agencies_not_in_snapshot=len(accepted_keys - snapshot_keys),
        accepted_incident_records=int(accepted.incident_id.nunique()),
        incident_records_from_agencies_in_snapshot=int(matched_accepted.misuse_incident_rows.sum()),
    )])
    roster_keys = set(zip(roster.state_code, roster.agency_key))
    audit_keys = set(zip(august.matched_state_code, august.matched_agency_key))
    has_match = joined.matched_department.ne('')
    joined['roster_match'] = [bool(ok and key in roster_keys) for ok, key in
                              zip(has_match, zip(joined.matched_state_code, joined.matched_agency_key))]
    joined['audit_match'] = [bool(ok and key in audit_keys) for ok, key in
                             zip(has_match, zip(joined.matched_state_code, joined.matched_agency_key))]
    joined['roster_candidate'] = joined.candidate_sources.fillna('').str.contains('287(g) roster', regex=False)
    joined['audit_candidate'] = joined.candidate_sources.fillna('').str.contains('Flock audit label', regex=False)
    tables['misuse_reports'] = reports
    tables['misuse_provenance'] = provenance
    tables['misuse_crosswalk'] = reports[['incident_id', 'location', 'state', 'candidate_status',
                                          'candidate_department_names', 'suggested_department_names',
                                          'suggested_scores', 'matched_department', 'review_status', 'review_note']].copy()
    review_rows = reports.copy()
    def article_status(group):
        departments = group.matched_department.fillna('').astype(str).str.strip()
        if group.review_status.str.startswith('Accepted at agent confidence').any():
            return 'Agent recommendation accepted at confidence threshold'
        if group.review_status.str.startswith(('Accepted at human confidence', 'Accepted by human reviewer')).any():
            return 'Human-confirmed recommendation'
        if departments.ne('').any():
            return 'Confirmed from article' if group.review_status.str.contains('Confirmed', case=False, na=False).any() else 'Department entered; review source'
        if group.candidate_department_names.fillna('').ne('').any():
            agent_reviewed = group.agent_model.fillna('').eq('gpt-6-luna (low)').any()
            if agent_reviewed and group.reviewed_department.fillna('').astype(str).str.strip().ne('').any():
                return 'Agent recommendation; human confirmation needed'
            if agent_reviewed:
                return 'Agent review unresolved; human review needed'
            custom = group.review_status.fillna('').astype(str).str.strip()
            defaults = {'Pending article review', 'Pending article review: ambiguous candidates',
                        'Unique location candidate; verify article', 'Ambiguous candidates; verify article',
                        'No location candidate; manual search needed',
                        'No exact location candidate; manual search needed'}
            reviewed = sorted(set(x for x in custom if x and x not in defaults))
            return ' | '.join(reviewed) if reviewed else 'Pending candidate article review'
        custom = group.review_status.fillna('').astype(str).str.strip()
        defaults = {'No location candidate; manual search needed', 'No exact location candidate; manual search needed'}
        reviewed = sorted(set(x for x in custom if x and x not in defaults))
        return ' | '.join(reviewed) if reviewed else 'No location candidate; article review needed'

    tables['misuse_article_review'] = (review_rows.groupby('original_source_url', as_index=False)
        .agg(source_title=('source_title', 'first'), incident_ids=('incident_id', lambda x: ' | '.join(map(str, sorted(x)))),
             locations=('location', lambda x: ' | '.join(sorted(set(x)))),
             candidate_names=('candidate_department_names', lambda x: ' | '.join(sorted({name for value in x.dropna() for name in str(value).split(' | ')}))),
             summaries=('summary', lambda x: ' | '.join(sorted(set(x)))),
             candidate_incident_rows=('candidate_department_names', lambda x: int(x.fillna('').ne('').sum())),
             reviewed_department=('reviewed_department', lambda x: ' | '.join(sorted(set(v.strip() for v in x.fillna('').astype(str) if v.strip())))),
             review_confidence=('review_confidence', lambda x: ' | '.join(sorted(set(v.strip() for v in x.fillna('').astype(str) if v.strip())))),
             review_basis=('review_basis', lambda x: ' | '.join(sorted(set(v.strip() for v in x.fillna('').astype(str) if v.strip())))),
             review_candidate_check=('review_candidate_check', lambda x: ' | '.join(sorted(set(v.strip() for v in x.fillna('').astype(str) if v.strip())))),
             agent_model=('agent_model', lambda x: ' | '.join(sorted(set(v.strip() for v in x.fillna('').astype(str) if v.strip())))),
             human_reviewer=('human_reviewer', lambda x: ' | '.join(sorted(set(v.strip() for v in x.fillna('').astype(str) if v.strip())))),
             human_confidence=('human_confidence', lambda x: ' | '.join(sorted(set(v.strip() for v in x.fillna('').astype(str) if v.strip())))),
             _review_group=('incident_id', lambda x: list(x)))
        .merge(review_rows.groupby('original_source_url').apply(article_status, include_groups=False)
               .rename('review_status').reset_index(), on='original_source_url', validate='one_to_one')
        .drop(columns=['_review_group'])
        .merge(review_rows.groupby('original_source_url').agg(
            verified_agency_name=('matched_department', lambda x: ' | '.join(sorted(set(v for v in x.fillna('').astype(str).str.strip() if v)))),
            review_note=('review_note', lambda x: ' | '.join(sorted(set(v for v in x.fillna('').astype(str).str.strip() if v))))
        ).reset_index(), on='original_source_url', validate='one_to_one')
        .sort_values(['locations', 'source_title']))
    tables['misuse_reports_joined'] = joined
    flag_rows = []
    for _, record in reports[['incident_id', 'quality_flags']].dropna(subset=['quality_flags']).iterrows():
        for flag in str(record.quality_flags).split(';'):
            if flag.strip():
                flag_rows.append(dict(incident_id=record.incident_id, quality_flag=flag.strip()))
    tables['misuse_quality_flags'] = (pd.DataFrame(flag_rows, columns=['incident_id', 'quality_flag'])
                                      .groupby('quality_flag', as_index=False).agg(incident_rows=('incident_id', 'nunique'))
                                      .sort_values('incident_rows', ascending=False))
    tables['misuse_quality_summary'] = pd.DataFrame([dict(
        incident_rows=len(reports), distinct_incident_ids=reports.incident_id.nunique(),
        duplicate_incident_ids=int(reports.incident_id.duplicated().sum()),
        first_reported_date=reports.reported_date.min(), last_reported_date=reports.reported_date.max(),
        missing_incident_type=int(reports.incident_type.isna().sum()),
        missing_camera_vendor=int(reports.camera_vendor.isna().sum()),
        missing_quality_flags=int(reports.quality_flags.isna().sum()),
        flagged_incidents=reports.quality_flags.notna().sum(),
    )])
    tables['misuse_match_summary'] = (joined.groupby(['review_status', 'roster_candidate', 'audit_candidate'], dropna=False)
                                      .size().rename('incident_rows').reset_index())
    tables['misuse_type_summary'] = (joined.groupby('incident_type', dropna=False)
                                     .agg(incident_rows=('incident_id', 'size'),
                                          roster_candidate_rows=('roster_candidate', 'sum'),
                                          audit_candidate_rows=('audit_candidate', 'sum'))
                                     .reset_index().sort_values('incident_rows', ascending=False))
    tables['misuse_location_summary'] = (joined.groupby(['state', 'location', 'candidate_status', 'candidate_department_names', 'matched_department'], dropna=False)
                                         .agg(incident_rows=('incident_id', 'size'),
                                              first_reported_date=('reported_date', 'min'),
                                              roster_matched_rows=('roster_match', 'sum'),
                                              august_search_rows=('august_search_rows', 'sum'),
                                              august_immigration_rows=('august_immigration_rows', 'sum'))
                                         .reset_index().sort_values(['incident_rows', 'location'], ascending=[False, True]))
    tables['misuse_provenance']['source_type'] = 'Investigative Journalism database'
    return reports


def misuse_findings(tables):
    total = int(tables['misuse_reports'].shape[0])
    matched = int(tables['misuse_reports_joined'].roster_match.sum())
    audit = int(tables['misuse_reports_joined'].audit_match.sum())
    candidate = int(tables['misuse_reports_joined'].candidate_department_names.fillna('').ne('').sum())
    review = tables['misuse_article_review']
    total_articles = len(review)
    candidate_articles = int(review.candidate_incident_rows.gt(0).sum())
    verified_articles = int(review.verified_agency_name.fillna('').astype(str).str.strip().ne('').sum())
    agent_accepted_articles = int(review.review_status.str.startswith('Agent recommendation accepted').sum())
    accepted_outside_candidates = int((review.review_status.str.startswith('Agent recommendation accepted') &
                                       review.review_candidate_check.str.contains('outside candidates', case=False, na=False)).sum())
    candidate_queue = review.loc[review.candidate_incident_rows.gt(0) & review.verified_agency_name.fillna('').eq('')]
    agent_reviewed_articles = int(candidate_queue.agent_model.str.contains('gpt-6-luna', na=False).sum())
    agent_recommendations = int(candidate_queue.reviewed_department.fillna('').astype(str).str.strip().ne('').sum())
    candidate_recommendations = int(candidate_queue.review_candidate_check.eq('candidate').sum())
    outside_recommendations = int(candidate_queue.review_candidate_check.str.contains('outside candidates', case=False, na=False).sum())
    unresolved_recommendations = int(candidate_queue.review_candidate_check.eq('unresolved').sum())
    pending_articles = len(candidate_queue) - agent_reviewed_articles
    no_candidate_articles = total_articles - candidate_articles
    return f'''## ALPR misuse-report database linkage

- The supplied IJ database contains **{total:,} incident records**. Each record is a reported incident, not an administrative Flock search row; it is not used as a denominator for audit activity.
- **{candidate:,}** reports have one or more department candidates. **{matched:,}** have an accepted department match that also appears in the 287(g) roster; **{audit:,}** have an accepted match in the Flock outside-audit labels.
- The database has **{total_articles:,} unique source URLs** for its 297 incident records. **{verified_articles} of {candidate_articles} candidate URLs currently have a department accepted into the analysis**; {agent_accepted_articles} were accepted under the temporary agent-confidence threshold. Of these, {agent_accepted_articles - accepted_outside_candidates} match the location-derived candidate list and {accepted_outside_candidates} name an agency outside that list. The remaining {len(candidate_queue):,} candidate URLs have recommendations below threshold or unresolved results; {agent_recommendations:,} propose a department: {candidate_recommendations:,} align with the location candidate list and {outside_recommendations:,} name an agency outside it; {unresolved_recommendations:,} remain unresolved. These confidence-based acceptances are provisional and can be revisited. The other {no_candidate_articles:,} URLs have no location candidate and remain available for a separate manual search.
- The database has no shared agency ID, so candidate links use `location` and `state`; only the populated `matched_department` field drives agency counts. Under the temporary policy, agent recommendations at or above the configured threshold are accepted without human review; these acceptances can be revisited later. The notebook preserves source text and the candidate list for review.

An empty matched department is not evidence that no corresponding agency exists. Similarity suggestions are review-only. Linked Flock search volume describes the confirmed department's audit label and does not establish that the report describes one of those searches, involved Novi, or involved a 287(g)-authorized search.
'''


ARTICLE_REVIEW_FIELDS = [
    'review_confidence', 'reviewed_department', 'review_evidence', 'review_basis',
    'proposed_summary', 'agent_model', 'review_candidate_check', 'review_scope_note',
]
HUMAN_REVIEW_FIELDS = ['human_reviewer', 'human_confidence']  # legacy columns retained for CSV compatibility
ARTICLE_RESULTS_FILE = EXPORTS_DIR / 'ij_alpr_abuse_article_review_results.csv'


def collect_audit_names():
    """Read organization labels from both Flock network exports."""
    names = set()
    for key in ('network_august', 'network_september'):
        path = DATASET_FILES[key]
        column = next((c for c in pd.read_csv(path, nrows=0, encoding='utf-8-sig').columns
                       if c.strip().casefold() == 'org name'), None)
        if column is None:
            raise ValueError(f'No organization-name column in {path}')
        values = pd.read_csv(path, usecols=[column], dtype='string', encoding='utf-8-sig')[column]
        names.update(v.strip() for v in values.dropna() if v.strip() and v.strip().casefold() != 'novi mi pd')
    return names


def build_match_file(output_path=MISUSE_MATCH_FILE):
    """Build candidate CSV while preserving human decisions and model reviews."""
    from .agreements import load_roster
    from .rigor import fingerprint
    output_path = Path(output_path)
    reports, _ = load_misuse(MISUSE_FILE)
    roster, _ = load_roster()
    candidates = match_locations(reports, roster, collect_audit_names())
    result = reports.merge(candidates, on='incident_id', validate='one_to_one')
    result['candidate_status'] = result.match_status.map({
        'Unique location candidate': 'Unique location candidate; verify article',
        'Ambiguous location candidates': 'Ambiguous candidates; verify article',
        'Unmatched': 'No exact location candidate; manual search needed',
    }).fillna('Review')
    result['candidate_department_names'] = result.candidate_names
    result['candidate_sources'] = [
        ' | '.join(label for label, present in [('287(g) roster', bool(r)), ('Flock audit label', bool(a))] if present) or None
        for r, a in zip(result.roster_candidate_names.fillna(''), result.audit_candidate_names.fillna(''))]
    result['suggested_department_names'] = result.suggested_names
    result['matched_department'] = ''
    result['review_status'] = result.candidate_status.map({
        'Unique location candidate; verify article': 'Pending article review',
        'Ambiguous candidates; verify article': 'Pending article review: ambiguous candidates',
        'No exact location candidate; manual search needed': 'No location candidate; manual search needed',
    }).fillna('Pending article review')
    result['review_note'] = ''
    for col in ARTICLE_REVIEW_FIELDS:
        result[col] = ''
    for col in HUMAN_REVIEW_FIELDS:
        result[col] = ''
    for url, (agency, note) in VERIFIED_ARTICLE_REVIEWS.items():
        mask = result.original_source_url.eq(url)
        result.loc[mask, ['matched_department', 'review_status', 'review_note']] = [agency, 'Confirmed from article', note]
    if output_path.is_file():
        prior = pd.read_csv(output_path, encoding='utf-8-sig', dtype={'incident_id': 'string'}).fillna('')
        fields = ['matched_department', 'review_status', 'review_note', *ARTICLE_REVIEW_FIELDS,
                  *HUMAN_REVIEW_FIELDS]
        for col in fields:
            if col not in prior: prior[col] = ''
        prior['_key'] = prior.incident_id.map(lambda x: str(x).removesuffix('.0'))
        result['_key'] = result.incident_id.map(lambda x: str(x).removesuffix('.0'))
        prior = prior[['_key', *fields]]
        result = result.merge(prior, on='_key', how='left', suffixes=('', '_prior'), validate='one_to_one')
        for col in fields:
            old = result[f'{col}_prior'].fillna('').astype(str).str.strip()
            keep = old.ne('')
            result.loc[keep, col] = old[keep]
        result = result.drop(columns=['_key', *[f'{col}_prior' for col in fields]])
    result = result.drop(columns=['match_status', 'match_score', 'candidate_names', 'roster_candidate_names',
                                  'audit_candidate_names', 'suggested_names'])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output_path, index=False, encoding='utf-8-sig')
    return result


def apply_article_reviews(results_path=ARTICLE_RESULTS_FILE, match_path=MISUSE_MATCH_FILE,
                          min_agent_confidence=0.90):
    """Apply confidence-qualified agent recommendations to candidate rows."""
    from .agreements import identity
    results = pd.read_csv(results_path, encoding='utf-8-sig', dtype=str).fillna('')
    required = ['original_source_url', *ARTICLE_REVIEW_FIELDS]
    if any(c not in results for c in required) or results.original_source_url.eq('').any() or results.original_source_url.duplicated().any():
        raise ValueError('Review results need one nonblank row per URL and all documented agent review fields')
    if not results.review_basis.isin({'summary', 'article', 'article unavailable', 'unresolved'}).all():
        raise ValueError('Unexpected review_basis value')
    if not results.review_candidate_check.isin({'candidate', 'outside candidates', 'unresolved'}).all():
        raise ValueError('Unexpected review_candidate_check value')
    if not results.agent_model.eq('gpt-6-luna (low)').all():
        raise ValueError('Every result must record gpt-6-luna (low)')
    agent_confidence = pd.to_numeric(results.review_confidence.replace('', pd.NA), errors='coerce')
    if agent_confidence.dropna().lt(0).any() or agent_confidence.dropna().gt(1).any():
        raise ValueError('review_confidence must be blank or between 0 and 1')
    if not 0 <= min_agent_confidence <= 1:
        raise ValueError('confidence thresholds must be between 0 and 1')

    matches = pd.read_csv(match_path, encoding='utf-8-sig', dtype=str).fillna('')
    pending = matches.candidate_department_names.str.strip().ne('') & (
        matches.matched_department.str.strip().eq('') | matches.agent_model.fillna('').eq('gpt-6-luna (low)'))
    expected = set(matches.loc[pending, 'original_source_url'])
    if set(results.original_source_url) != expected:
        raise ValueError(f'Review URL set mismatch: expected {len(expected)}, got {results.original_source_url.nunique()}')
    for field in ARTICLE_REVIEW_FIELDS:
        if field not in matches: matches[field] = ''

    # Re-evaluate prior automated acceptances when the threshold changes.
    auto_accepted = matches.review_status.str.startswith((
        'Accepted at human confidence', 'Accepted at agent confidence'))
    if auto_accepted.any():
        matches.loc[auto_accepted, 'matched_department'] = ''
        matches.loc[auto_accepted, 'review_status'] = matches.loc[auto_accepted, 'candidate_status'].map({
            'Unique location candidate; verify article': 'Pending article review',
            'Ambiguous candidates; verify article': 'Pending article review: ambiguous candidates',
            'No exact location candidate; manual search needed': 'No location candidate; manual search needed',
        }).fillna('Pending article review')
        matches.loc[auto_accepted, 'review_note'] = ''

    for row in results.to_dict('records'):
        mask = matches.original_source_url.eq(row['original_source_url'])
        candidates = [(n.strip(), s) for text, s in matches.loc[mask, ['candidate_department_names', 'state']].itertuples(index=False, name=None) for n in text.split(' | ') if n.strip()]
        departments = [n.strip() for n in row['reviewed_department'].split(' | ') if n.strip()]
        if departments and row['review_candidate_check'] == 'candidate' and not all(
            any(identity(dept, state) == identity(name, state) for name, state in candidates) for dept in departments):
            raise ValueError(f"{row['original_source_url']}: candidate label conflicts with candidate names")
        for field in ARTICLE_REVIEW_FIELDS: matches.loc[mask, field] = row[field]
        agent_score = pd.to_numeric(pd.Series([row['review_confidence']]), errors='coerce').iloc[0]
        department = row['reviewed_department'].strip()
        if pd.notna(agent_score) and agent_score >= min_agent_confidence and department:
            matches.loc[mask, 'matched_department'] = department
            matches.loc[mask, 'review_status'] = f'Accepted at agent confidence {agent_score:.2f}'
            matches.loc[mask, 'review_note'] = (
                f'Accepted by the configured agent-confidence threshold ({min_agent_confidence:.2f}); '
                f'human review can be revisited later. Agent evidence: {row["review_evidence"]}')
        elif not matches.loc[mask, 'matched_department'].str.strip().ne('').any():
            if pd.notna(agent_score):
                matches.loc[mask, 'review_status'] = f'Agent confidence below {min_agent_confidence:.2f}; human review needed'
            else:
                matches.loc[mask, 'review_status'] = 'Agent recommendation; human confirmation needed'

    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    backup_dir = CODE_DIR / 'tmp' / 'article-review-backups'
    backup_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(match_path, backup_dir / f'{Path(match_path).stem}-{stamp}.csv')
    matches.to_csv(match_path, index=False, encoding='utf-8-sig')
    results.to_csv(results_path, index=False, encoding='utf-8-sig')
    return matches


def prepare_analysis_exports(con, output_dir=EXPORTS_DIR, import_agent_reviews=True,
                             min_agent_confidence=0.90):
    """Compute misuse tables outside the notebook and export each as TSV."""
    from .agreements import load_roster
    from .analysis import export_tsv
    if import_agent_reviews and ARTICLE_RESULTS_FILE.is_file() and MISUSE_MATCH_FILE.is_file():
        apply_article_reviews(min_agent_confidence=min_agent_confidence)
    tables = {}
    tables['ice_287g_roster'], _ = load_roster()
    snapshot_path = DATASET_FILES['shared_networks']
    snapshot = pd.read_csv(snapshot_path, encoding='utf-8-sig').rename(columns={
        'Organization Name': 'organization_name',
        'Networks Shared With Me': 'networks_shared_with_me',
        "Networks I'm Sharing": 'networks_i_m_sharing',
    })
    snapshot['source_record'] = range(2, len(snapshot) + 2)
    snapshot['outgoing'] = snapshot.networks_i_m_sharing.fillna('').astype(str).str.strip().ne('')
    snapshot['incoming'] = snapshot.networks_shared_with_me.fillna('').astype(str).str.strip().ne('')
    tables['sharing_snapshot'] = snapshot
    analyze_misuse(con, tables)
    from .article_review import apply_article_corrections, apply_association_overrides
    joined = apply_association_overrides(tables['misuse_reports_joined'])
    joined = apply_article_corrections(joined)
    tables['misuse_reports_joined'] = joined
    output_dir = Path(output_dir)
    # This is the sole misuse-specific input consumed by the story notebook:
    # accepted article/department rows joined to outward-sharing agency data.
    snapshot = tables['sharing_snapshot'].copy()
    snapshot[['snapshot_state_code', 'snapshot_agency_key']] = pd.DataFrame(
        [identity(name, None) for name in snapshot.organization_name], index=snapshot.index)
    outgoing = snapshot.loc[snapshot.outgoing].copy()
    activity = tables['misuse_august_agency_activity'].rename(columns={
        'matched_state_code': 'snapshot_state_code',
        'matched_agency_key': 'snapshot_agency_key',
    })
    outgoing = outgoing.merge(activity, on=['snapshot_state_code', 'snapshot_agency_key'],
                              how='left', validate='one_to_one')
    incident_agencies = (joined.loc[joined.matched_department.fillna('').astype(str).str.strip().ne('')]
        .groupby(['matched_state_code', 'matched_agency_key'], as_index=False)
        .agg(matched_department=('matched_department', lambda x: ' | '.join(sorted(set(x.astype(str).str.strip())))),
             misuse_incident_rows=('incident_id', 'nunique'),
             misuse_source_urls=('original_source_url', 'nunique')))
    detail = outgoing.merge(incident_agencies,
        left_on=['snapshot_state_code', 'snapshot_agency_key'],
        right_on=['matched_state_code', 'matched_agency_key'], how='left', validate='one_to_one')
    # The report's agency label is a foreign-key display value from the Flock
    # sharing snapshot. Article review labels may use aliases or older names.
    has_incidents = detail.misuse_incident_rows.fillna(0).gt(0)
    detail.loc[has_incidents, 'matched_department'] = detail.loc[has_incidents, 'organization_name']
    for field in ['misuse_incident_rows', 'misuse_source_urls', 'august_search_rows', 'august_immigration_rows']:
        detail[field] = pd.to_numeric(detail[field], errors='coerce').fillna(0).astype(int)
    tables['misuse_shared_agency_detail'] = detail[[
        'source_record', 'organization_name', 'snapshot_state_code', 'snapshot_agency_key',
        'networks_shared_with_me', 'networks_i_m_sharing', 'outgoing', 'incoming',
        'matched_department', 'misuse_incident_rows', 'misuse_source_urls',
        'august_search_rows', 'august_immigration_rows']].copy()
    summaries = []
    for label, mask in [('Novi sharing outward', detail.outgoing),
                        ('Both directions', detail.outgoing & detail.incoming)]:
        group = detail.loc[mask]
        matched = group.loc[group.misuse_incident_rows.gt(0)]
        summaries.append({
            'relationship_group': label, 'snapshot_agencies': len(group),
            'agencies_with_accepted_incidents': len(matched),
            'accepted_incident_records': int(matched.misuse_incident_rows.sum()),
            'source_article_urls': int(matched.misuse_source_urls.sum()),
            'august_search_rows': int(matched.august_search_rows.sum()),
            'august_immigration_rows': int(matched.august_immigration_rows.sum()),
        })
    tables['misuse_shared_agency_summary'] = pd.DataFrame(summaries)
    accepted = joined.loc[joined.matched_department.fillna('').astype(str).str.strip().ne('')].copy()
    notebook_columns = [
        'incident_id', 'source_title', 'location', 'state', 'date_raw', 'incident_type',
        'summary', 'original_source_url', 'matched_department', 'review_status',
        'review_confidence', 'human_reviewer', 'human_confidence',
        'matched_state_code', 'matched_agency_key', 'report_source_title',
        'report_source_url', 'report_incident_type', 'report_date_display',
        'report_summary', 'report_supplementary_sources', 'correction_notes',
    ]
    accepted = accepted[notebook_columns]
    keys = detail[['snapshot_state_code', 'snapshot_agency_key', 'organization_name',
                   'outgoing', 'incoming', 'misuse_incident_rows', 'misuse_source_urls',
                   'august_search_rows', 'august_immigration_rows']]
    keys = keys.copy()
    keys['search_count_window'] = MISUSE_SEARCH_COUNT_WINDOW
    accepted = accepted.merge(keys, left_on=['matched_state_code', 'matched_agency_key'],
                              right_on=['snapshot_state_code', 'snapshot_agency_key'],
                              how='inner', validate='many_to_one')
    # Keep the report-facing agency field identical to the Flock roster label.
    accepted['matched_department'] = accepted['organization_name']
    MISUSE_NOTEBOOK_FILE.parent.mkdir(parents=True, exist_ok=True)
    accepted.to_csv(MISUSE_NOTEBOOK_FILE, index=False, encoding='utf-8-sig')
    for name, frame in tables.items():
        if name.startswith('misuse_'):
            export_tsv(frame, name + '.tsv', output_dir)
    return tables
