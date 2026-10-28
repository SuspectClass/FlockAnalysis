from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from flock import get_db,query
from flock.rigor import prepare,quality,reconciliation
with get_db() as con:
 prepare(con)
 print(quality(con).to_string(index=False))
 print(reconciliation(con).groupby('match_status').size())
 for name in ['organization_audit','network_august','network_september']:
  print(name,query(f'SELECT agency_group, count(*) AS n FROM {name}_typed GROUP BY 1',con))
 print(query("SELECT min(event_at_local),max(event_at_local),count(*),count(DISTINCT event_id) FROM events",con))
 print(query("SELECT search_type,count(*) AS n FROM outside_primary GROUP BY 1",con))
