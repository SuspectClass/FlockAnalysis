"""Independent stdlib CSV recount, separate from DuckDB cohort calculations."""
import csv
from datetime import datetime, date
from zoneinfo import ZoneInfo
from collections import Counter
from .config import DATASET_FILES


def recount():
    results={}
    for table in ('organization_audit','network_august'):
        count=Counter()
        agencies=set()
        with DATASET_FILES[table].open(encoding='utf-8-sig',newline='') as stream:
            for raw in csv.DictReader(stream,strict=True):
                r={k.strip():v for k,v in raw.items()}
                count['all_rows']+=1
                at=datetime.strptime(r['Search Time'],'%m/%d/%Y, %I:%M:%S %p UTC').replace(tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo('America/Detroit'))
                if date(2026,8,1)<=at.date()<date(2026,8,28):
                    if r['Org Name']=='Novi MI PD':
                        count['novi_rows']+=1
                    elif r['Org Name'].strip():
                        count['outside_rows']+=1
                        agencies.add(r['Org Name'])
                        count['immigration_rows']+=int('immigration' in r['Reason'].lower())
        results[table]={**count,'outside_organizations':len(agencies)}
    return results
