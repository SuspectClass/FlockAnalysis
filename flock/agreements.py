"""ICE roster provenance and conservative, state-aware agency linkage."""
from difflib import SequenceMatcher
import pandas as pd
from openpyxl import load_workbook
from .agency_names import STATES, identity, normalize_agency_name
from .config import BASE_DIR

# The ICE roster, its sources file and its aliases file are shared by every report. This is the one place that says where
# they are, and both notebooks take the path from here.
# TODO(#138): they live in the Novi report's data folder only because Novi was first; move them to a shared folder.
ROSTER = BASE_DIR / 'data' / 'novi' / 'ParticipatingAgencies10202026pm.xlsx'
# Where each roster came from and when it was downloaded is kept by hand in a CSV beside the
# workbooks, one row per workbook, and is written when a roster is downloaded:
#   source_file, download_url, landing_url, captured_utc, capture_basis
# (captured_utc is an ISO 8601 time with its offset). It is an input like the workbook, so it
# is published and pinned with it; a file's modification time is not, and a copy loses it.
SOURCES_FILE = 'ice_287g_sources.csv'
SOURCES_COLUMNS = ['source_file', 'download_url', 'landing_url', 'captured_utc', 'capture_basis']
# Match pandas.read_excel's default NA interpretation without reading the
# workbook a second time through pandas.
EXCEL_DEFAULT_NA = {
    '#N/A', '#N/A N/A', '#NA', '-1.#IND', '-1.#QNAN', '-NaN', '-nan',
    '1.#IND', '1.#QNAN', '<NA>', 'N/A', 'NA', 'NULL', 'NaN', 'None',
    'n/a', 'nan', 'null',
}


def roster_source(path):
    """The row of the sources CSV beside `path` that describes it."""
    sources = path.with_name(SOURCES_FILE)
    if not sources.exists():
        raise ValueError(f'{sources} is missing: add a row for {path.name} with {", ".join(SOURCES_COLUMNS)}')
    table = pd.read_csv(sources, dtype=str, keep_default_na=False)
    if list(table.columns) != SOURCES_COLUMNS:
        raise ValueError(f'{sources} must have the columns {", ".join(SOURCES_COLUMNS)}; it has {", ".join(table.columns)}')
    rows = table[table.source_file == path.name]
    if len(rows) != 1:
        raise ValueError(f'{sources} must have exactly one row for {path.name}; it has {len(rows)}')
    row = rows.iloc[0]
    if not all(row[column] for column in SOURCES_COLUMNS):
        raise ValueError(f'{sources}: the row for {path.name} has an empty field')
    captured = pd.Timestamp(row.captured_utc)
    if captured.tzinfo is None:
        raise ValueError(f'{sources}: captured_utc for {path.name} needs a UTC offset, e.g. 2026-10-27T02:23:23+00:00')
    return row, captured.tz_convert('UTC')


def load_287g_agencies(path=ROSTER):
    roster_source(path)  # the roster must be described in its sources file, or this fails
    # One workbook read supplies both cell values and hyperlink targets.
    wb=load_workbook(path,read_only=False,data_only=True)
    try:
        ws=wb['Sheet1']
        rows=list(ws.iter_rows())
        columns=[cell.value for cell in rows[0]]
        expected=['STATE','LAW ENFORCEMENT AGENCY','TYPE','COUNTY','SUPPORT TYPE','SIGNED','MOA','ADDENDUM']
        if columns != expected:
            raise ValueError(f'Unexpected ICE roster columns: {columns!r}')
        df=pd.DataFrame([[None if cell.data_type == 'e' or cell.value in EXCEL_DEFAULT_NA else cell.value for cell in row]
                         for row in rows[1:]],columns=columns)
        link_targets={col:[ws.cell(row=i,column=columns.index(col)+1).hyperlink.target
                           if ws.cell(row=i,column=columns.index(col)+1).hyperlink else None
                           for i in range(2,len(df)+2)] for col in ['MOA','ADDENDUM']}
    finally:
        wb.close()
    df.insert(0,'source_record',range(2,len(df)+2))
    df['signed_date']=pd.to_datetime(df.SIGNED,errors='coerce')
    df[['state_code','agency_key']]=pd.DataFrame([identity(n,s) for n,s in zip(df['LAW ENFORCEMENT AGENCY'],df.STATE)],index=df.index)
    if df.state_code.eq('').any() or df.agency_key.eq('').any():
        raise ValueError('Roster has unrecognized state or empty agency name')
    for col in ['MOA','ADDENDUM']:
        df[col.lower()+'_url']=link_targets[col]
    return df


# Flock labels that spell a roster agency differently are matched by reviewed decisions kept by hand in a CSV beside the
# roster, one row per label, so a reader can see and dispute each one (like the IJ matches). It is an input like the
# roster, so it is published and pinned with it. A label that is not listed is matched only by its normalized name; an
# unlisted spelling difference stays unmatched, with the closest roster name shown as a candidate.
ALIASES_FILE = 'ice_287g_aliases.csv'
ALIASES_COLUMNS = ['org_name', 'state_code', 'roster_agency_name', 'reviewer', 'reviewed_at', 'note']


def load_aliases(path):
    """The reviewed aliases in `path` as {Flock label: (state code, roster agency name)}."""
    if not path.exists():
        raise ValueError(f'{path} is missing: it lists the reviewed Flock labels that spell a roster agency differently, '
                         f'with the columns {", ".join(ALIASES_COLUMNS)}; a file with only the header lists none')
    table = pd.read_csv(path, dtype=str, keep_default_na=False)
    if list(table.columns) != ALIASES_COLUMNS:
        raise ValueError(f'{path} must have the columns {", ".join(ALIASES_COLUMNS)}; it has {", ".join(table.columns)}')
    for number, row in enumerate(table.itertuples(index=False), start=2):
        if not all(str(value).strip() for value in row):
            raise ValueError(f'{path}, line {number}: every field needs a value')
        if row.state_code not in STATES:
            raise ValueError(f'{path}, line {number}: {row.state_code!r} is not a state code')
        if pd.isna(pd.to_datetime(row.reviewed_at, errors='coerce', utc=True)):
            raise ValueError(f'{path}, line {number}: reviewed_at {row.reviewed_at!r} is not a date or time')
    labels = table.org_name.map(normalize_agency_name)
    if labels.duplicated().any():
        raise ValueError(f'{path} lists a label more than once: {sorted(labels[labels.duplicated()])}')
    return {label: (code, normalize_agency_name(name)) for label, code, name in zip(labels, table.state_code, table.roster_agency_name)}


def crosswalk(names, roster, aliases):
    groups={k:g for k,g in roster.groupby(['state_code','agency_key'])}
    for label,(code,roster_name) in aliases.items():
        if identity(roster_name,STATES[code]) not in groups:
            raise ValueError(f'The alias for {label!r} names {roster_name!r} ({code}), which is not on the roster')
    rows=[]
    for name in sorted(set(names)):
        state,key=identity(name)
        alias=aliases.get(normalize_agency_name(name))
        if alias:
            state,key=identity(alias[1],STATES[alias[0]])
        g=groups.get((state,key))
        row=dict(org_name=name,state_code=state,agency_key=key,match_status=('Matched reviewed alias' if alias else 'Matched normalized name') if g is not None else 'Unmatched',
                 roster_agency_names=None,roster_records=None,models=None,earliest_signed=pd.NaT,
                 candidate_name=None,candidate_score=None)
        if g is not None:
            row.update(roster_agency_names=' | '.join(sorted(set(g['LAW ENFORCEMENT AGENCY'].str.strip()))),
                       roster_records=' | '.join(map(str,g.source_record)),models=' | '.join(sorted(set(g['SUPPORT TYPE'].str.strip()))),
                       earliest_signed=g.signed_date.min())
        else:
            candidates=[(SequenceMatcher(None,key,k[1]).ratio(),g) for k,g in groups.items() if k[0]==state and state]
            if candidates:
                score,candidate=max(candidates,key=lambda t:t[0])
                row.update(candidate_name=candidate['LAW ENFORCEMENT AGENCY'].iloc[0],candidate_score=score)
        rows.append(row)
    result=pd.DataFrame(rows)
    assert result.org_name.is_unique
    return result
