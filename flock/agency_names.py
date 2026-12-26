"""How agency names are matched: the state table and `identity()`, the key two spellings of one agency share."""
import re

STATE_NAMES = 'AL:Alabama|AK:Alaska|AZ:Arizona|AR:Arkansas|CA:California|CO:Colorado|CT:Connecticut|DE:Delaware|FL:Florida|GA:Georgia|HI:Hawaii|ID:Idaho|IL:Illinois|IN:Indiana|IA:Iowa|KS:Kansas|KY:Kentucky|LA:Louisiana|ME:Maine|MD:Maryland|MA:Massachusetts|MI:Michigan|MN:Minnesota|MS:Mississippi|MO:Missouri|MT:Montana|NE:Nebraska|NV:Nevada|NH:New Hampshire|NJ:New Jersey|NM:New Mexico|NY:New York|NC:North Carolina|ND:North Dakota|OH:Ohio|OK:Oklahoma|OR:Oregon|PA:Pennsylvania|RI:Rhode Island|SC:South Carolina|SD:South Dakota|TN:Tennessee|TX:Texas|UT:Utah|VT:Vermont|VA:Virginia|WA:Washington|WV:West Virginia|WI:Wisconsin|WY:Wyoming|GU:Guam|MP:Northern Mariana Islands|DC:District of Columbia'
STATES = dict(x.split(':') for x in STATE_NAMES.split('|'))


def normalize_agency_name(name: str | None) -> str | None:
    """An agency name with edge whitespace removed and each run of whitespace inside it made one space.

    Flock's exports and the hand-kept agency files pad some names with spaces ("Novi MI PD " and "Novi MI PD" are one
    agency). Every loader passes agency names through this function so that they match, join and count as one name. Case,
    punctuation and spelling are left alone, so a name still reads as exported; `identity()` is what folds those for
    matching against the roster. `None` stays `None`.
    """
    return None if name is None else ' '.join(str(name).split())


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
