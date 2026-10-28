"""Novi study calculations. Every SQL query is retained for export and review."""
import pandas as pd
from .config import NOVI
from .db import query
from .rigor import quality, manifest, reconciliation, event_details

DETAIL_COLUMNS = '''id, source_file, source_record, org_name, name, search_time,
search_at_utc, search_at_local, local_date, reason, "case", case_status,
search_type, networks_searched'''


def analyze(con):
    frames={}
    sql={}
    def q(name,statement):
        sql[name]=statement.strip()
        frames[name]=query(statement,con)
        return frames[name]
    frames['source_manifest']=manifest(con)
    frames['audit_quality']=quality(con)
    frames['cross_log_reconciliation']=reconciliation(con)
    q('matched_groups', '''SELECT 'Novi organization audit' AS population, count(*) AS rows,
      count(DISTINCT id) AS distinct_ids, count(DISTINCT org_name) AS organizations FROM novi_searches
      UNION ALL SELECT 'Outside network audit', count(*),count(DISTINCT id),count(DISTINCT org_name) FROM outside_primary
      UNION ALL SELECT 'Unknown agency in network audit',count(*),count(DISTINCT id),count(DISTINCT org_name)
      FROM network_primary WHERE agency_group='Unknown' ''')
    q('daily_activity', '''SELECT 'Organization audit' AS source, agency_group, local_date,count(*) AS rows
      FROM organization_audit_typed GROUP BY 1,2,3
      UNION ALL SELECT 'August network audit',agency_group,local_date,count(*) FROM network_august_typed GROUP BY 1,2,3
      UNION ALL SELECT 'September network audit',agency_group,local_date,count(*) FROM network_september_typed GROUP BY 1,2,3
      ORDER BY source,agency_group,local_date''')
    q('outside_agencies', '''SELECT org_name,count(*) AS rows, count(*)*100.0/(SELECT count(*) FROM outside_primary) AS pct_of_outside_rows,
      count(DISTINCT name) AS distinct_exported_user_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM outside_primary GROUP BY org_name ORDER BY rows DESC,org_name''')
    q('agency_name_sensitivity', '''SELECT count(DISTINCT org_name) AS exact_names,
      count(DISTINCT trim(org_name)) AS trimmed_names,
      count(DISTINCT lower(trim(org_name))) AS casefolded_trimmed_names,
      count(*) FILTER(WHERE org_name!=trim(org_name)) AS padded_rows FROM outside_primary''')
    q('agency_name_variants', '''SELECT lower(trim(org_name)) AS normalized_name,
      count(DISTINCT org_name) AS spelling_variants, sum(1) AS rows,
      string_agg(DISTINCT org_name,' | ' ORDER BY org_name) AS original_names
      FROM outside_primary GROUP BY 1 HAVING count(DISTINCT org_name)>1 ORDER BY rows DESC''')
    q('reconciliation_field_differences', ' UNION ALL '.join(
      f'''SELECT '{col}' AS field, count(*) AS shared_ids,
      count(*) FILTER(WHERE o."{col}" IS DISTINCT FROM n."{col}") AS differing_rows
      FROM novi_searches o JOIN network_primary n USING(id) WHERE n.agency_group='Novi' '''
      for col in ['org_name','name','license_plate','reason','case','filters','search_time','search_type','total_networks_searched','time_frame','text_prompt','moderation']))
    q('network_file_overlap', '''SELECT count(*) AS shared_ids,
      count(*) FILTER(WHERE a.search_at_utc IS DISTINCT FROM b.search_at_utc) AS timestamp_conflicts,
      count(*) FILTER(WHERE a.org_name IS DISTINCT FROM b.org_name) AS agency_conflicts,
      count(*) FILTER(WHERE a.reason IS DISTINCT FROM b.reason) AS reason_conflicts,
      min(a.local_date) AS first_august_date,max(a.local_date) AS last_august_date
      FROM network_august_typed a JOIN network_september_typed b USING(id)''')
    q('network_period_comparison', '''SELECT 'August 1–27' AS period,count(*) AS outside_rows,
      count(DISTINCT org_name) AS exact_agency_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM network_august_typed WHERE local_date BETWEEN DATE '2026-08-01' AND DATE '2026-08-27' AND agency_group='Outside'
      UNION ALL SELECT 'September 1–27',count(*),count(DISTINCT org_name),count(*) FILTER(WHERE contains(lower(reason),'immigration'))
      FROM network_september_typed WHERE local_date BETWEEN DATE '2026-09-01' AND DATE '2026-09-27' AND agency_group='Outside' ''')
    q('outside_reasons', '''SELECT reason,count(*) AS rows,
      count(*)*100.0/(SELECT count(*) FROM outside_primary) AS pct_of_outside_rows
      FROM outside_primary GROUP BY reason ORDER BY rows DESC,reason''')
    q('search_types', '''SELECT 'Novi organization audit' AS population,search_type,count(*) AS rows
      FROM novi_searches GROUP BY 1,2 UNION ALL SELECT 'Outside network audit',search_type,count(*)
      FROM outside_primary GROUP BY 1,2 ORDER BY population,rows DESC''')
    q('network_scope', '''SELECT 'Novi organization audit' AS population,
      min(networks_searched) AS minimum, quantile_cont(networks_searched,.5) AS median,
      quantile_cont(networks_searched,.9) AS p90,max(networks_searched) AS maximum FROM novi_searches
      UNION ALL SELECT 'Outside network audit',min(networks_searched),quantile_cont(networks_searched,.5),
      quantile_cont(networks_searched,.9),max(networks_searched) FROM outside_primary''')
    q('immigration_detail', f'''SELECT 'Novi full organization export' AS population,{DETAIL_COLUMNS},
      contains(reason,'Immigration (civil/administrative)') AS civil_category,
      contains(reason,'Immigration (criminal)') AS criminal_category
      FROM organization_audit_typed WHERE agency_group='Novi' AND contains(lower(reason),'immigration')
      UNION ALL SELECT 'Outside August 1–27',{DETAIL_COLUMNS},
      contains(reason,'Immigration (civil/administrative)'),contains(reason,'Immigration (criminal)')
      FROM outside_primary WHERE contains(lower(reason),'immigration')
      ORDER BY population,search_at_utc,id''')
    q('immigration_agencies', '''SELECT org_name,count(*) AS immigration_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)')) AS civil_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (criminal)')) AS criminal_rows,
      count(*) FILTER(WHERE case_status='Blank') AS blank_case_rows,
      count(*) FILTER(WHERE case_status='Masked') AS masked_case_rows
      FROM outside_primary WHERE contains(lower(reason),'immigration') GROUP BY org_name ORDER BY immigration_rows DESC,org_name''')
    q('immigration_categories', '''SELECT
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)')) AS civil_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (criminal)')) AS criminal_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND contains(reason,'Immigration (criminal)')) AS both_categories,
      count(DISTINCT org_name) FILTER(WHERE contains(lower(reason),'immigration')) AS organizations,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND case_status='Blank') AS civil_blank_cases,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND case_status='Masked') AS civil_masked_cases
      FROM outside_primary''')
    # Token matches are search leads, not a determination of federal participation.
    q('federal_name_matches', '''SELECT org_name,count(*) AS rows FROM outside_primary
      WHERE regexp_matches(org_name,'(?i)(\\bICE\\b|\\bCBP\\b|\\bDHS\\b|immigration|customs and border|homeland security)')
      GROUP BY org_name ORDER BY rows DESC''')
    q('federal_reason_leads', f'''SELECT {DETAIL_COLUMNS} FROM outside_primary
      WHERE regexp_matches(reason,'(?i)(\\bICE\\b|\\bCBP\\b|\\bDHS\\b|\\bHSI\\b)') ORDER BY search_at_utc,id''')
    q('novi_documentation', '''SELECT case_status,
      CASE WHEN reason IS NULL OR trim(reason)='' THEN 'Blank reason'
           WHEN strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0
           THEN 'Has text after delimiter' ELSE 'No text after delimiter' END AS reason_structure,
      count(*) AS rows FROM organization_audit_typed WHERE agency_group='Novi'
      GROUP BY 1,2 ORDER BY 1,2''')
    q('novi_documentation_detail', f'''SELECT {DETAIL_COLUMNS},
      strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0 AS has_reason_suffix
      FROM organization_audit_typed WHERE agency_group='Novi' ORDER BY search_at_utc,id''')
    q('novi_user_summary', '''SELECT name,count(*) AS rows,
      count(*) FILTER(WHERE case_status='Blank') AS blank_case_rows,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM organization_audit_typed WHERE agency_group='Novi' GROUP BY name ORDER BY rows DESC,name''')
    q('event_quality', '''SELECT count(*) AS rows,count(DISTINCT event_id) AS distinct_ids,
      count(*) FILTER(WHERE event_id IS NULL) AS missing_ids,
      count(*) FILTER(WHERE event_at_utc IS NULL) AS invalid_timestamps,
      min(event_at_local) AS first_local,max(event_at_local) AS last_local FROM events''')
    q('event_types', '''SELECT entity_type,event_type,count(*) AS rows FROM events
      GROUP BY 1,2 ORDER BY rows DESC,entity_type,event_type''')
    q('share_actors', '''SELECT event_type,"user" AS actor,count(*) AS rows FROM events
      WHERE entity_type='networkShare' GROUP BY 1,2 ORDER BY event_type,rows DESC,actor''')
    q('share_months', '''SELECT date_trunc('month',event_at_local) AS month,event_type,
      CASE WHEN "user"='Auto-approved' THEN 'Auto-approved' ELSE 'Named actor' END AS actor_type,
      count(*) AS rows FROM events WHERE entity_type='networkShare' GROUP BY 1,2,3 ORDER BY 1,2,3''')
    events=event_details(con)
    frames['share_event_detail']=events[events.entity_type.eq('networkShare')].copy()
    frames['settings_and_review_events']=events[events.entity_type.isin(['networkShareSettings','organization','organizationAudit'])].copy()
    q('snapshot_quality', '''SELECT count(*) AS rows,count(DISTINCT organization_name) AS exact_organizations,
      count(*) FILTER(WHERE organization_name IS NULL OR trim(organization_name)='') AS missing_organizations,
      count(DISTINCT lower(trim(organization_name))) AS normalized_organizations FROM shared_networks''')
    q('sharing_snapshot', '''SELECT *, row_number() OVER ()+1 AS source_record,
      coalesce(length(trim(networks_i_m_sharing))>0,false) AS outgoing,
      coalesce(length(trim(networks_shared_with_me))>0,false) AS incoming
      FROM shared_networks ORDER BY organization_name''')
    q('snapshot_directions', '''SELECT
      CASE WHEN coalesce(length(trim(networks_i_m_sharing))>0,false) AND coalesce(length(trim(networks_shared_with_me))>0,false) THEN 'Both directions'
      WHEN coalesce(length(trim(networks_i_m_sharing))>0,false) THEN 'Novi sharing outward only'
      WHEN coalesce(length(trim(networks_shared_with_me))>0,false) THEN 'Shared with Novi only'
      ELSE 'Neither field populated' END AS direction,count(*) AS organization_rows
      FROM shared_networks GROUP BY 1 ORDER BY organization_rows DESC''')
    q('snapshot_name_matches', '''SELECT organization_name,networks_i_m_sharing,networks_shared_with_me
      FROM shared_networks WHERE regexp_matches(organization_name,
      '(?i)(\\bICE\\b|\\bCBP\\b|\\bDHS\\b|immigration|customs and border|homeland security)')''')
    # Coverage gates prevent silent cohort loss; duplicate rows remain in raw inventories.
    qa=frames['audit_quality']
    for field in ['missing_ids','repeated_id_rows','invalid_timestamps','unknown_agency_rows']:
        if qa[field].sum():
            raise ValueError(f'Quality gate failed: {field}; inspect audit_quality before interpretation')
    eq=frames['event_quality'].iloc[0]
    if eq['invalid_timestamps'] or eq['missing_ids'] or eq['rows']!=eq['distinct_ids']:
        raise ValueError('Event IDs/timestamps failed quality gate')
    return frames,sql


def document_claims(frames):
    """Prior document values are comparison targets, never computation inputs."""
    f=frames
    groups=f['matched_groups'].set_index('population')['rows']
    im=f['immigration_categories'].iloc[0]
    nd=f['novi_documentation_detail']
    actors=f['share_actors']
    rec=f['cross_log_reconciliation']
    checks=[
      ('Novi searches, August 1–27',832,int(groups['Novi organization audit'])),
      ('Outside searches, August 1–27',642360,int(groups['Outside network audit'])),
      ('Exact outside organization names',1095,len(f['outside_agencies'])),
      ('Full organization export rows',834,len(nd)),
      ('Full August network export rows',708222,int(f['audit_quality'].set_index('dataset').loc['network_august','rows'])),
      ('Shared Novi IDs',821,int(rec.match_status.str.startswith('Shared').sum())),
      ('Organization-only Novi IDs',11,int(rec.match_status.eq('Organization only').sum())),
      ('Distinct exact outside reasons',24847,len(f['outside_reasons'])),
      ('Outside immigration substring rows',104,int(im.immigration_rows)),
      ('Outside civil immigration category rows',38,int(im.civil_rows)),
      ('Outside criminal immigration category rows',66,int(im.criminal_rows)),
      ('Outside immigration organization names',12,int(im.organizations)),
      ('Outside civil immigration blank cases',26,int(im.civil_blank_cases)),
      ('Outside civil immigration masked cases',12,int(im.civil_masked_cases)),
      ('Novi exact civil immigration reason rows',3,int(nd.reason.eq('Immigration (civil/administrative)').sum())),
      ('Novi blank case fields',194,int(nd.case_status.eq('Blank').sum())),
      ('Novi populated case fields',640,int(nd.case_status.eq('Populated').sum())),
      ('Blank-case Novi rows without reason suffix proxy',179,int((nd.case_status.eq('Blank') & ~nd.has_reason_suffix).sum())),
      ('networkShare create events',196,int(actors.loc[actors.event_type.eq('create'),'rows'].sum())),
      ('Auto-approved networkShare creates',104,int(actors.loc[actors.event_type.eq('create') & actors.actor.eq('Auto-approved'),'rows'].sum())),
      ('Tim Hartland networkShare creates',92,int(actors.loc[actors.event_type.eq('create') & actors.actor.eq('Tim Hartland'),'rows'].sum())),
      ('networkShare delete events',23,int(actors.loc[actors.event_type.eq('delete'),'rows'].sum())),
      ('Top ten outside agency search rows',177237,int(f['outside_agencies'].head(10).rows.sum())),
    ]
    result=pd.DataFrame(checks,columns=['claim','document_value','recomputed_value'])
    result['difference']=result.recomputed_value-result.document_value
    result['status']=result.difference.map(lambda x:'Matches' if x==0 else 'Differs')
    return result
