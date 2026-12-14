"""ICE roster provenance and conservative, state-aware agency linkage."""
from difflib import SequenceMatcher
import re
import pandas as pd
from openpyxl import load_workbook
from .config import DATA_DIR
from .rigor import fingerprint

ROSTER = DATA_DIR / 'ParticipatingAgencies10202026pm.xlsx'
# Where each roster came from and when it was downloaded is kept by hand in a CSV beside the
# workbooks, one row per workbook, and is written when a roster is downloaded:
#   source_file, download_url, landing_url, captured_utc, capture_basis
# (captured_utc is an ISO 8601 time with its offset). It is an input like the workbook, so it
# is published and pinned with it; a file's modification time is not, and a copy loses it.
SOURCES_FILE = 'ice_287g_sources.csv'
SOURCES_COLUMNS = ['source_file', 'download_url', 'landing_url', 'captured_utc', 'capture_basis']
STATE_NAMES = 'AL:Alabama|AK:Alaska|AZ:Arizona|AR:Arkansas|CA:California|CO:Colorado|CT:Connecticut|DE:Delaware|FL:Florida|GA:Georgia|HI:Hawaii|ID:Idaho|IL:Illinois|IN:Indiana|IA:Iowa|KS:Kansas|KY:Kentucky|LA:Louisiana|ME:Maine|MD:Maryland|MA:Massachusetts|MI:Michigan|MN:Minnesota|MS:Mississippi|MO:Missouri|MT:Montana|NE:Nebraska|NV:Nevada|NH:New Hampshire|NJ:New Jersey|NM:New Mexico|NY:New York|NC:North Carolina|ND:North Dakota|OH:Ohio|OK:Oklahoma|OR:Oregon|PA:Pennsylvania|RI:Rhode Island|SC:South Carolina|SD:South Dakota|TN:Tennessee|TX:Texas|UT:Utah|VT:Vermont|VA:Virginia|WA:Washington|WV:West Virginia|WI:Wisconsin|WY:Wyoming|GU:Guam|MP:Northern Mariana Islands|DC:District of Columbia'
STATES = dict(x.split(':') for x in STATE_NAMES.split('|'))
# Match pandas.read_excel's default NA interpretation without reading the
# workbook a second time through pandas.
EXCEL_DEFAULT_NA = {
    '#N/A', '#N/A N/A', '#NA', '-1.#IND', '-1.#QNAN', '-NaN', '-nan',
    '1.#IND', '1.#QNAN', '<NA>', 'N/A', 'NA', 'NULL', 'NaN', 'None',
    'n/a', 'nan', 'null',
}


def identity(name, state=None):
    """Keep jurisdiction/type; normalize spelling and common department suffixes."""
    s=str(name).strip()
    if state:
        code=next((k for k,v in STATES.items() if v.casefold()==str(state).strip().casefold()), '')
    else:
        codes=set(re.findall(r'\b(?:'+'|'.join(STATES)+r')\b', s))
        full=[k for k,v in STATES.items() if re.search(r'\b'+v+r'\b',s,re.I)]
        code=next(iter(codes)) if len(codes)==1 else (full[0] if len(set(full))==1 and not codes else '')
    if code:
        s=re.sub(r'\b'+code+r'\b',' ',s)
        s=re.sub(r'\b'+STATES[code]+r'\b',' ',s,flags=re.I)
    s=s.casefold().replace('’', "'")
    s=re.sub(r"sheriff'?s? (office|department)", 'so',s)
    s=re.sub(r'police department','pd',s)
    s=re.sub(r'department of public safety','dps',s)
    s=re.sub(r'\btwp\b','township',s)
    s=re.sub(r'\bco\.?\b','county',s)
    s=re.sub(r'\bsaint\b','st',s)
    s=re.sub(r'^(city|town|village) of\s+','',s)
    s=re.sub(r'[^a-z0-9 ]',' ',s)
    s=' '.join(s.split())
    return code,s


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


def load_roster(path=ROSTER):
    source, captured = roster_source(path)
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
    stat=path.stat()
    provenance=pd.DataFrame([dict(source_file=path.name,sheet='Sheet1',rows=len(df),bytes=stat.st_size,
        sha256=fingerprint(path),download_url=source.download_url,landing_url=source.landing_url,
        captured_utc=captured.isoformat(),
        captured_detroit=captured.tz_convert('America/Detroit').isoformat(),
        capture_basis=source.capture_basis,
        invalid_or_missing_signed_dates=int(df.signed_date.isna().sum()))])
    return df,provenance


# Reviewed spelling expansions only; potential roster misspellings remain candidates.
ALIASES = {
    'Missouri State Highway Patrol': ('MO', 'Missouri Highway Patrol'),
    'South Carolina Law Enforcement Division - SLED': ('SC', 'South Carolina Law Enforcement Division'),
    'NC - North Carolina State Bureau of Investigation (NCSBI)': ('NC', 'North Carolina State Bureau of Investigation'),
}


def crosswalk(names, roster):
    groups={k:g for k,g in roster.groupby(['state_code','agency_key'])}
    rows=[]
    for name in sorted(set(names)):
        state,key=identity(name)
        alias=ALIASES.get(name.strip())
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
