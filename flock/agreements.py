"""ICE roster provenance and conservative, state-aware agency linkage."""
from datetime import datetime, timezone
from difflib import SequenceMatcher
import re
import pandas as pd
from openpyxl import load_workbook
from .config import DATA_DIR, SHARING_SNAPSHOT_DATE
from .rigor import fingerprint

ROSTER = DATA_DIR / 'ParticipatingAgencies10202026pm.xlsx'
SOURCE_URL = 'https://www.ice.gov/file-download/download/public/209716'
LANDING_URL = 'https://www.ice.gov/identify-and-arrest/287g'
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


def load_roster(path=ROSTER):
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
        sha256=fingerprint(path),download_url=SOURCE_URL,landing_url=LANDING_URL,
        captured_mtime_utc=datetime.fromtimestamp(stat.st_mtime,timezone.utc).isoformat(),
        captured_mtime_detroit=pd.Timestamp(stat.st_mtime,unit='s',tz='UTC').tz_convert('America/Detroit').isoformat(),
        capture_basis='Filesystem mtime, identified by user as download capture time; not an independently verified publication timestamp',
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


def analyze_agreements(con, tables, roster_path=ROSTER):
    roster,provenance=load_roster(roster_path)
    names=con.execute('SELECT DISTINCT org_name FROM network_august_typed UNION SELECT DISTINCT org_name FROM network_september_typed').fetchdf().org_name.tolist()
    names+=tables['sharing_snapshot'].organization_name.tolist()
    cw=crosswalk(names,roster)
    tables['ice_287g_roster']=roster
    tables['ice_287g_provenance']=provenance
    tables['ice_287g_crosswalk']=cw
    tables['ice_287g_review_candidates']=cw[cw.match_status.eq('Unmatched')].sort_values('candidate_score',ascending=False)
    snapshot=tables['sharing_snapshot'].merge(cw,left_on='organization_name',right_on='org_name',validate='one_to_one')
    snapshot['roster_match']=snapshot.match_status.ne('Unmatched')
    snapshot['signed_by_snapshot']=snapshot.roster_match & snapshot.earliest_signed.le(pd.Timestamp(SHARING_SNAPSHOT_DATE))
    tables['ice_287g_sharing_detail']=snapshot
    sharing=[]
    for label,mask in [('Novi sharing outward',snapshot.outgoing),('Both directions',snapshot.outgoing & snapshot.incoming)]:
        g=snapshot[mask]
        sharing.append(dict(population=label,agency_rows=len(g),roster_matched_agency_rows=int(g.roster_match.sum()),signed_by_snapshot_agency_rows=int(g.signed_by_snapshot.sum()),matched_pct=100*g.roster_match.mean()))
    tables['ice_287g_sharing_summary']=pd.DataFrame(sharing)
    con.register('ice_287g_crosswalk_df',cw)
    summaries=[];details=[];by_agency=[]
    periods=[('August 1–27','network_august_typed','2026-08-01','2026-08-28'),('Full August','network_august_typed','2026-08-01','2026-09-01'),('September 1–27','network_september_typed','2026-09-01','2026-09-28'),('Full September export','network_september_typed','2026-08-31','2026-09-30')]
    for label,table,start,end in periods:
        # One crosswalk row per exact Flock label; never join searches to multiple agreement models.
        df=con.execute(f'''SELECT a.id,a.org_name,a.local_date,a.reason,a.source_file,a.source_record,
            c.match_status,c.roster_agency_names,c.roster_records,c.models,c.earliest_signed
            FROM {table} a LEFT JOIN ice_287g_crosswalk_df c USING(org_name)
            WHERE a.agency_group='Outside' AND a.local_date>=CAST(? AS DATE) AND a.local_date<CAST(? AS DATE)''',[start,end]).fetchdf()
        assert df.id.is_unique and df.match_status.notna().all()
        df['roster_match']=df.match_status.ne('Unmatched')
        df['signed_by_search']=df.roster_match & df.earliest_signed.le(pd.to_datetime(df.local_date))
        df['immigration']=df.reason.str.contains('immigration',case=False,na=False)
        df['civil']=df.reason.str.contains('Immigration (civil/administrative)',regex=False,na=False)
        df['criminal']=df.reason.str.contains('Immigration (criminal)',regex=False,na=False)
        df['period']=label
        summaries.append(dict(period=label,outside_rows=len(df),roster_matched_rows=int(df.roster_match.sum()),signed_by_search_rows=int(df.signed_by_search.sum()),matched_agency_labels=df.loc[df.roster_match,'org_name'].nunique(),all_immigration_rows=int(df.immigration.sum()),roster_matched_immigration_rows=int((df.roster_match & df.immigration).sum()),signed_by_search_immigration_rows=int((df.signed_by_search & df.immigration).sum()),signed_by_search_civil_rows=int((df.signed_by_search & df.civil).sum()),signed_by_search_criminal_rows=int((df.signed_by_search & df.criminal).sum())))
        details.append(df[df.immigration].copy())
        g=df.groupby(['period','org_name'],as_index=False,dropna=False).agg(search_rows=('id','size'),roster_matched_rows=('roster_match','sum'),signed_by_search_rows=('signed_by_search','sum'),immigration_rows=('immigration','sum'))
        by_agency.append(g.merge(cw,on='org_name',validate='many_to_one'))
    tables['ice_287g_search_summary']=pd.DataFrame(summaries)
    tables['ice_287g_immigration_detail']=pd.concat(details,ignore_index=True)
    tables['ice_287g_search_agencies']=pd.concat(by_agency,ignore_index=True)
    return roster


def agreement_findings(tables):
    share=tables['ice_287g_sharing_summary'].set_index('population').loc['Novi sharing outward']
    search=tables['ice_287g_search_summary'].set_index('period').loc['August 1–27']
    return f'''## ICE 287(g) partner-agency linkage

- **{int(share.roster_matched_agency_rows):,} of {int(share.agency_rows):,} outward-sharing agency labels ({share.matched_pct:.1f}%)** in the October 5 snapshot match the downloaded ICE roster; **{int(share.signed_by_snapshot_agency_rows):,}** have a listed agreement signed on or before October 5.
- **{int(search.roster_matched_rows):,} of {int(search.outside_rows):,} outside search rows ({search.roster_matched_rows/search.outside_rows:.1%})** during August 1–27 match roster agencies. **{int(search.signed_by_search_rows):,}** have a listed agreement signed on or before the search date.
- **{int(search.signed_by_search_immigration_rows):,} of {int(search.all_immigration_rows):,} immigration-reason rows** come from matched agencies with a listed agreement signed by the search date: **{int(search.signed_by_search_civil_rows)} civil/administrative** and **{int(search.signed_by_search_criminal_rows)} criminal** category rows.

These identify sharing relationships and recorded searches involving agencies listed as ICE 287(g) partners. They do not prove that an individual search was performed under delegated ICE authority, that Novi results were returned, or that information reached ICE. The later roster and its signing dates do not establish uninterrupted historical participation. Unmatched and ambiguous names remain excluded, not classified as nonparticipants; counts may understate matches. See the notebook's linkage section and exported crosswalk for definitions and candidate review.
'''
