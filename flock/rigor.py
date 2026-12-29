"""Reproducible audit preparation, quality gates, and explicit analysis cohorts.

Original columns stay unchanged. Record numbers count parsed CSV records, not
physical lines (quoted multiline fields are legal). Raw rows are never deduped.
"""
import hashlib
import platform
from importlib.metadata import version
from pathlib import Path
import pandas as pd
from .agency_names import normalize_agency_name
from .db import query

TIMESTAMP_FORMAT = '%m/%d/%Y, %I:%M:%S %p UTC'


def fingerprint(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def prepare(con, *, start, end, timezone, local_agency, audits):
    """Build typed tables and explicit [start, end) local-date cohorts.

    `audits` names the audit tables to type; a locality with more exports than the usual three adds them."""
    if pd.Timestamp(start) >= pd.Timestamp(end):
        raise ValueError('start must precede exclusive end')
    if not timezone or not local_agency:
        raise ValueError('timezone and local_agency must be non-empty')
    con.execute("SET TimeZone='UTC'")
    for table in audits:
        con.execute(f'''CREATE OR REPLACE TABLE {table}_typed AS
            WITH numbered AS (SELECT *, row_number() OVER () + 1 AS source_record FROM {table}),
            parsed AS (SELECT *,
              try_strptime(search_time, '{TIMESTAMP_FORMAT}') AT TIME ZONE 'UTC' AS search_at_utc,
              try_cast(total_networks_searched AS BIGINT) AS networks_searched
              FROM numbered)
            SELECT *, timezone(?, search_at_utc) AS search_at_local,
              CAST(timezone(?, search_at_utc) AS DATE) AS local_date,
              CASE WHEN org_name IS NULL OR trim(org_name)='' THEN 'Unknown'
                   WHEN org_name=? THEN 'Local' ELSE 'Outside' END AS agency_group,
              CASE WHEN "case" IS NULL OR trim("case")='' THEN 'Blank'
                   WHEN regexp_full_match(trim("case"), '\\*+') THEN 'Masked'
                   ELSE 'Populated' END AS case_status
            FROM parsed''', [timezone, timezone, local_agency])
    for alias, table in [('local_primary','organization_audit'), ('network_primary','network_august')]:
        # Parameters are bound while materializing; not interpolated into SQL.
        con.execute(f'''CREATE OR REPLACE TABLE {alias} AS SELECT * FROM {table}_typed
            WHERE local_date >= CAST(? AS DATE) AND local_date < CAST(? AS DATE)''', [start,end])
    con.execute("CREATE OR REPLACE VIEW outside_primary AS SELECT * FROM network_primary WHERE agency_group='Outside'")
    con.execute("CREATE OR REPLACE VIEW local_searches AS SELECT * FROM local_primary WHERE agency_group='Local'")
    con.execute('''CREATE OR REPLACE TABLE events AS SELECT *,
        row_number() OVER () + 1 AS source_record,
        try_cast(timestamp AS TIMESTAMPTZ) AS event_at_utc,
        timezone(?, try_cast(timestamp AS TIMESTAMPTZ)) AS event_at_local
        FROM event_logs''', [timezone])


def require_claim(holds: bool, claim: str) -> None:
    """Stop the report when the data no longer supports a sentence its text makes by hand.

    `holds` is a condition computed from the data (for example `refused_count > 0`): true when the sentence is still
    supported. `claim` describes the sentence in words and is used only in the error message when `holds` is false,
    so whoever clones the report knows which text to rewrite. Raises ValueError; returns nothing otherwise.
    """
    if not holds:
        raise ValueError(f'The data no longer supports this statement, so the report text needs rewriting: {claim}')


def quality(con, audits):
    rows=[]
    for table in audits:
        q=query(f'''SELECT count(*) AS rows, count(DISTINCT id) AS distinct_ids,
          count(*) FILTER(WHERE id IS NULL OR trim(id)='') AS missing_ids,
          count(*) - count(DISTINCT id) - count(*) FILTER(WHERE id IS NULL) AS repeated_id_rows,
          count(*) FILTER(WHERE search_at_utc IS NULL) AS invalid_timestamps,
          count(*) FILTER(WHERE agency_group='Unknown') AS unknown_agency_rows,
          count(*) FILTER(WHERE networks_searched IS NULL OR networks_searched < 0) AS invalid_network_scope,
          min(search_at_local) AS first_local, max(search_at_local) AS last_local,
          count(*) FILTER(WHERE reason IS NULL OR trim(reason)='') AS blank_reasons,
          count(*) FILTER(WHERE org_name_as_exported != org_name) AS padded_agency_rows
          FROM {table}_typed''',con).iloc[0].to_dict()
        if q['repeated_id_rows'] or q['missing_ids']:
            # Only ambiguous IDs make an exact-row check necessary. When all
            # IDs are present and unique, identical full rows are impossible
            # because the ID is part of every source row.
            raw_cols=', '.join('"'+c+'"' for c in con.table(table).columns if c!='source_file')
            distinct_rows=query(f'SELECT count(*) AS n FROM (SELECT DISTINCT {raw_cols} FROM {table})',con).iloc[0,0]
            q['exact_duplicate_rows']=int(q['rows']-distinct_rows)
        else:
            q['exact_duplicate_rows']=0
        q['dataset']=table
        rows.append(q)
    return pd.DataFrame(rows)


def record_type(path: Path) -> str:
    """The `source_type` shown for an informational file: `markdown` for `.md`, else its extension without the dot."""
    suffix = Path(path).suffix.lower().lstrip('.')
    return 'markdown' if suffix == 'md' else suffix or 'file'


def file_row(dataset, source_type, path, rows, drive_url=''):
    """One row of the source manifest."""
    path = Path(path)
    return dict(dataset=dataset, source_type=source_type, source_file=path.name, bytes=path.stat().st_size,
                sha256=fingerprint(path), rows=rows, drive_url=drive_url)


def manifest(con, files, provenance_files=(), source_ids=None):
    """`source_ids` maps table -> Drive file ids; a locality without them passes none."""
    source_ids = {} if source_ids is None else source_ids
    rows=[]
    for table,path in files.items():
        drive_urls = [f'https://drive.google.com/file/d/{source_id}/view'
                      for source_id in source_ids.get(table, ())]
        rows.append(file_row(table, 'csv', path, con.table(table).count('*').fetchone()[0], '; '.join(drive_urls)))
    for source in provenance_files:
        source=Path(source)
        rows.append(file_row('foia_record', record_type(source), source, 1))
    return pd.DataFrame(rows)


def detail_fields(text):
    """Extract first-colon key/value pairs; retain original details separately."""
    result={}
    for line in (text or '').splitlines():
        if ': ' in line:
            key,value=line.split(': ',1)
            result[key]=value
    return result


def event_details(con):
    events=query('SELECT * FROM events ORDER BY event_at_utc, event_id',con)
    parsed=events.entity_details.map(lambda x: detail_fields(x if pd.notna(x) else ''))
    for key,new in [('Network Name','network_name'),('Receiving Organization','receiving_organization'),('Permissions','permissions')]:
        events[new]=parsed.map(lambda d:d.get(key))
    events['receiving_organization']=events.receiving_organization.map(normalize_agency_name)
    return events


def runtime_versions():
    return {'python':platform.python_version(), **{p:version(p) for p in ['pandas','duckdb','matplotlib','nbformat','openpyxl']}}
