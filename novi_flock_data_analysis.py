# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.6
#   kernelspec:
#     display_name: Python (FlockData code .venv)
#     language: python
#     name: flockdata
# ---

# %% [markdown]
# # How is Novi's Flock System Used, and By Whom?
#
# # Introduction
# To better understand who is using Novi's Flock system and for what purpose, and what safeguards are in place, I made several FOIA requests for Novi's Flock records and their audit records (see Appendix for details).  This report presents an analysis of the data, along with my own interpretation and commentary, for August 1-27, 2026.  It also incorporates an [ICE list of agencies with 287(g) agreements](https://www.ice.gov/file-download/download/public/209716), the Institute for Justice’s [Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/), and [Novi Police Directive 581](https://public.powerdms.com/NOVI/tree/documents/3182088).
#
#
# According to the Flock user agreement, Novi owns the data collected by our Flock cameras, so requests to access this data must be allowed by Novi, and these requests and any searches are logged by Flock.  In this document we look at which agencies are allowed to search the Novi-owned Flock data, the searches they do, and the self-reported reasons for those searches.  The data we have does not tell us how many results were returned for these searches, but in analyzing the privacy implications and safeguards, the ability to search is what matters, not whether that search returns results.  Nonetheless, if Novi PD or Flock provides more detailed data, we will happily incorporate it.

# %% [markdown]
# # Document To-Do
# *Complete these items before sharing broadly*
#
# - [ ] Double-check FOIA identifiers and status
# - [ ] IJ Section
#   - [✅] Double-check IJ articles
#   - [ ] Review and finalize article export TSV format
#   - [ ] Add graph of IJ article types
#   - [ ] Add salient examples from IJ article list
# - [ ] Review policy recommendations against: https://www.aclu.org/documents/community-control-over-police-surveillance-model-bill
# - [ ] Proofread Appendices
# - [ ] Decide how to share data tables
# - [ ] Reproducible runs

# %% [markdown] tags=["report_internal"]
# # Internal: Notebook Setup
# ## Configuration Settings

# %% jupyter={"source_hidden": false} tags=["parameters"]
# Set to False for a data-only report.
INCLUDE_COMMENTARY = True
from flock.config import (
    CODE_DIR, DATASET_FILES as DEFAULT_DATASET_FILES, DERIVED_DATA_DIR, EXPORTS_DIR,
    NOVI as DEFAULT_NOVI, NOVI_NETWORK_NAME as DEFAULT_NOVI_NETWORK_NAME,
    TIMEZONE as DEFAULT_TIMEZONE,
)
from flock.agreements import ROSTER as DEFAULT_ROSTER

# Study inputs and primary local-date window. Keep source roles explicit here.
STUDY_START = '2026-08-01'
STUDY_END = '2026-08-28'  # Exclusive; includes August 1 through 27 in Detroit.
STUDY_TIMEZONE = DEFAULT_TIMEZONE
NOVI_AGENCY = DEFAULT_NOVI
NOVI_FLOCK_NETWORK = DEFAULT_NOVI_NETWORK_NAME
NOTEBOOK_PATH = CODE_DIR / 'novi_flock_data_analysis.ipynb'
AUDIT_SOURCES = dict(DEFAULT_DATASET_FILES)
ICE_ROSTER_SOURCE = DEFAULT_ROSTER
IJ_REVIEW_SOURCE = DERIVED_DATA_DIR / 'misuse_notebook_input.csv'
FOIA_REQUESTS_SOURCE = CODE_DIR / 'foia' / 'requests.md'
FOIA_RESPONSES_SOURCE = CODE_DIR / 'foia' / 'responses.md'

# %% [markdown] tags=["report_internal"]
# ## Logging Setup

# %%
import os
import logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger('novi_analysis')
logger.setLevel(logging.WARNING)  # Keep status logs out of rendered notebook and DOCX.
if "FLOCK_INCLUDE_COMMENTARY" in os.environ:
    value = os.environ["FLOCK_INCLUDE_COMMENTARY"].strip().lower()
    if value not in {"true", "false", "1", "0", "yes", "no"}:
        raise ValueError("FLOCK_INCLUDE_COMMENTARY must be true or false")
    INCLUDE_COMMENTARY = value in {"true", "1", "yes"}
logger.info('Owner commentary included: %s', INCLUDE_COMMENTARY)

# %% [markdown] tags=["report_internal"]
# ## Load Modules

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables." tags=["report_internal"]
from pathlib import Path
import sys
import subprocess
import logging
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown, HTML

code_dir = Path.cwd() if (Path.cwd() / 'flock').is_dir() else Path.cwd() / 'code'
_git_setup_check = subprocess.run(
    [sys.executable, str(code_dir / 'scripts' / 'notebook_git_setup.py'), '--check'],
    cwd=code_dir, capture_output=True, text=True, check=False
)
if _git_setup_check.returncode and _git_setup_check.stdout.strip():
    display(Markdown(_git_setup_check.stdout))
import importlib
import flock.db as db_module
db_module = importlib.reload(db_module)
get_db = db_module.get_db
query = db_module.query
from flock.config import EXPORTS_DIR
from flock.report_display import ReportDisplay
import flock.rigor as rigor_module
rigor_module = importlib.reload(rigor_module)
prepare = rigor_module.prepare
import flock.agreements as agreements_module
agreements_module = importlib.reload(agreements_module)
load_roster = agreements_module.load_roster
crosswalk = agreements_module.crosswalk
identity = agreements_module.identity
import flock.study as study_module
study_module = importlib.reload(study_module)
DETAIL_COLUMNS = study_module.DETAIL_COLUMNS
from flock.rigor import quality, manifest, reconciliation, event_details
import flock.delivery as delivery_module
delivery_module = importlib.reload(delivery_module)
write_outputs = delivery_module.write_outputs
from flock.plots import style, bars, documentation
import flock.story as story_module
story_module = importlib.reload(story_module)
from flock.story import (classify_agencies, comparison_share_chart, novi_activity_chart,
                         novi_reason_summary as summarize_novi_reasons, novi_reason_chart, approvals_chart,
                         state_charts, article_appendix, misuse_direction_summary,
                         misuse_detail_from_csv, notebook_markdown_template,
                         reconstruct_access, share_access_timeline)
MISUSE_NOTEBOOK_FILE = IJ_REVIEW_SOURCE

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger('novi_analysis')
logger.setLevel(logging.WARNING)
pd.set_option('display.max_columns', 20)
pd.set_option('display.max_colwidth', 120)
style()


# %%

report_display = ReportDisplay()

def figure(fig, name):
    fig.savefig(EXPORTS_DIR / (name + '.png'), bbox_inches='tight')
    plt.show()
    plt.close(fig)



# Retain the exact SQL alongside each section's named result for export.
sql = {}

def run_query(name, statement):
    sql[name] = statement.strip()
    return query(statement, con)



# %% [markdown] tags=["report_internal"]
# ## Load Data
#
# Save notebook text before rendering templates or exporting. The executive summary
# is resolved after its owning sections run; its final preview stays out of the report.
# Use the `report_internal` cell tag for notebook-only notes.

# %%
logger.info('Loading supplied audit sources')
con = get_db(AUDIT_SOURCES)
# Audit sources are in-memory DuckDB tables with normalized full source columns.
# For a quick source check: query('SELECT * FROM organization_audit LIMIT 5', con)
prepare(con, start=STUDY_START, end=STUDY_END,
        timezone=STUDY_TIMEZONE, novi_agency=NOVI_AGENCY)

source_manifest = manifest(con, AUDIT_SOURCES)
audit_quality = quality(con)
for field in ['missing_ids', 'repeated_id_rows', 'invalid_timestamps', 'unknown_agency_rows']:
    if audit_quality[field].sum():
        raise ValueError(f'Quality gate failed: {field}; inspect audit_quality before interpretation')

event_quality = run_query('event_quality', '''SELECT count(*) AS rows,count(DISTINCT event_id) AS distinct_ids,
      count(*) FILTER(WHERE event_id IS NULL) AS missing_ids,
      count(*) FILTER(WHERE event_at_utc IS NULL) AS invalid_timestamps,
      min(event_at_local) AS first_local,max(event_at_local) AS last_local FROM events''')
event_quality_row = event_quality.iloc[0]
if (event_quality_row.invalid_timestamps or event_quality_row.missing_ids
        or event_quality_row.rows != event_quality_row.distinct_ids):
    raise ValueError('Event IDs/timestamps failed quality gate')

ice_287g_roster, ice_287g_provenance = load_roster(ICE_ROSTER_SOURCE)
if not IJ_REVIEW_SOURCE.is_file():
    raise FileNotFoundError(f'Missing {IJ_REVIEW_SOURCE}. Run `python scripts/misuse_workflow.py prepare` from code/ first.')
misuse_articles = pd.read_csv(IJ_REVIEW_SOURCE, encoding='utf-8-sig')


# %% [markdown] tags=["report_internal"]
# ## Prepare Output Directories

# %%
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# %% [markdown] tags=["markdown-template:executive-summary"]
# # Executive summary (commentary)
#
# Novi's Flock system is primarily used as a tool for outside agencies to surveil Novi residents and visitors.  During August 1–27, outside agencies recorded {outside_agency_search_count:,} searches involving Novi’s Flock data, compared with {novi_search_count:,} searches by Novi users; **outside agencies account for {outside_agency_search_share_pct:.1%} of Novi Flock searches**.
#
# Protections for Novi's use of Flock data appear inadequate. [Novi Police Directive 581](https://public.powerdms.com/NOVI/tree/documents/3182088) is the agency's policy for using Flock, but when I requested via FOIA evidence Novi was following its own Flock policies, the agency responded it had no such evidence.  Novi's policy requires that all searches have either a case number or an explanation, but audit records show that policy was not followed consistently, with {documentation_gap_pct:.1%} of records missing both fields.
#
# Protections for sharing Novi's Flock data with other agencies appear to be even more inadequate.  We share Novi's data with {outward_sharing_agency_count:,} other agencies, with {auto_approved_share_creation_pct:.1%} approved automatically, possibly under the automatic approval rule for any agency within Michigan and/or within 500 miles. Of those agencies, {outward_agency_with_accepted_ij_incident_count:,} have at least one report of Flock misuse in the Institute for Justice (IJ) [Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/), and {outward_agency_with_ice_287g_match_count:,} have data sharing agreements with ICE, whose illegal detention of legal immigrants and citizens has been widely reported.

# %% tags=["deferred-template:executive-summary"]
# The executive summary is resolved in finalization, after its section metrics exist.


# %% [markdown]
# # How is Novi using Flock data?

# %% [markdown] tags=["markdown-template:novi-flock-usage-intro"]
# From August 1-27, records show {novi_search_count:,} Flock searches by Novi PD, between around 10 and 80 depending on the day.  Top reasons given for searches are theft (including vehicle theft), wanted persons, and property damage.

# %%
novi_documentation_detail = run_query('novi_documentation_detail', f'''SELECT {DETAIL_COLUMNS},
      strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0 AS has_reason_suffix
      FROM novi_searches ORDER BY search_at_utc,id''')

# Headline count uses the primary window; this detail is reused for safeguards.
novi_search_count = len(novi_documentation_detail)

display(Markdown(notebook_markdown_template('novi-flock-usage-intro', globals())))

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
daily_activity = run_query('daily_activity', '''SELECT 'Organization audit' AS source, agency_group, local_date,count(*) AS rows
      FROM organization_audit_typed GROUP BY 1,2,3
      UNION ALL SELECT 'August network audit',agency_group,local_date,count(*) FROM network_august_typed GROUP BY 1,2,3
      UNION ALL SELECT 'September network audit',agency_group,local_date,count(*) FROM network_september_typed GROUP BY 1,2,3
      ORDER BY source,agency_group,local_date''')

novi_daily_activity = daily_activity.loc[
    daily_activity.source.eq('Organization audit')
    & daily_activity.agency_group.eq('Novi')
].copy()
novi_daily_activity['local_date'] = pd.to_datetime(novi_daily_activity.local_date)
novi_daily_activity = novi_daily_activity.loc[
    novi_daily_activity.local_date.ge(pd.Timestamp(STUDY_START))
    & novi_daily_activity.local_date.lt(pd.Timestamp(STUDY_END))
]

figure(novi_activity_chart(novi_daily_activity), 'story_novi_activity')

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
novi_reason_summary = summarize_novi_reasons(novi_documentation_detail)

figure(novi_reason_chart(novi_reason_summary), 'novi_search_reasons')

# %% [markdown]
# # How do other agencies use Novi's Flock data?

# %% [markdown] tags=["markdown-template:comparison-share-note"]
# Outside agencies performed {outside_agency_search_count:,} searches during August 1-27 (far more than the {novi_search_count:,} Novi itself performed). {outside_agency_out_of_state_search_share_pct:.1%} of these searches came from other states, with Texas and Ohio the largest users. For the searches within Michigan, {michigan_oakland_county_search_share_pct:.1%} were from Oakland County, {michigan_statewide_agency_search_share_pct:.1%} from state-wide agencies, and {michigan_outside_oakland_county_search_share_pct:.1%} from agencies outside of Oakland County.

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
outside_agencies = run_query('outside_agencies', '''SELECT org_name,count(*) AS rows, count(*)*100.0/(SELECT count(*) FROM outside_primary) AS pct_of_outside_rows,
      count(DISTINCT name) AS distinct_exported_user_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM outside_primary GROUP BY org_name ORDER BY rows DESC,org_name''')

outside_agency_search_count = int(outside_agencies.rows.sum())
combined_recorded_search_count = outside_agency_search_count + novi_search_count
outside_agency_search_share_pct = outside_agency_search_count / combined_recorded_search_count

# Reviewed agency labels used for this report's geography classification.
OAKLAND_COUNTY_LABELS = {
    "Auburn Hills MI PD", "Beverly Hills MI PD", "Birmingham MI PD",
    "Bloomfield Twp MI PD", "MI - Bloomfield Public Safety",
    "Farmington Hills MI PD", "Farmington MI DPS",
    "Hazel Park MI PD", "Lathrup Village MI PD", "Milford MI PD",
    "Oak Park MI Dept of Public Safety", "Oakland County MI SO",
    "Pontiac MI PD", "Royal Oak MI PD", "Southfield MI PD",
    "Walled Lake MI PD", "West Bloomfield Twp MI PD", "Wixom MI PD",
    "Troy MI PD", "Madison Heights MI PD", "Fenton MI PD",
    "Waterford Township MI PD", "White Lake Twp MI PD", "Wolverine Lake MI PD",
    "Franklin-Bingham Farms MI PD",
}

MICHIGAN_STATEWIDE_LABELS = {
    "Michigan State Police", "Michigan Department of Corrections (MDOC)",
    "Michigan Department of Attorney General", "Michigan Department of Natural Resources",
}

agency_geography = classify_agencies(
    outside_agencies, oakland_labels=OAKLAND_COUNTY_LABELS,
    statewide_labels=MICHIGAN_STATEWIDE_LABELS,
)
agency_state_breakdown = (
    agency_geography.groupby('state_group', as_index=False)
    .agg(agency_labels=('org_name', 'nunique'), search_rows=('rows', 'sum'))
    .sort_values('search_rows', ascending=False)
)
agency_state_breakdown['pct_outside_rows'] = agency_state_breakdown.search_rows / outside_agency_search_count
michigan_agency_ranking = (
    agency_geography.loc[agency_geography.state_code.eq('MI')]
    .sort_values('rows', ascending=False).rename(columns={'rows': 'search_rows'})
)
michigan_county_examples = (
    michigan_agency_ranking.groupby('county_group', as_index=False)
    .agg(agency_labels=('org_name', 'nunique'), search_rows=('search_rows', 'sum'))
)
michigan_total = michigan_agency_ranking.search_rows.sum()
michigan_county_examples['pct_michigan_rows'] = (
    michigan_county_examples.search_rows / michigan_total if michigan_total else 0
)

outside_searches_per_novi_search = outside_agency_search_count / novi_search_count

# Geography shares use all outside-agency searches or all Michigan searches, as named.
state_searches = agency_state_breakdown
outside_searches_unknown_state_count = int(state_searches.loc[
    state_searches.state_group.eq('Unknown / multistate / federal'), 'search_rows'
].sum())
outside_searches_identified_state_count = int(state_searches.loc[
    ~state_searches.state_group.eq('Unknown / multistate / federal'), 'search_rows'
].sum())
outside_searches_other_state_count = int(state_searches.loc[
    ~state_searches.state_group.isin(['Unknown / multistate / federal', 'Michigan']), 'search_rows'
].sum())
outside_searches_other_state_share_pct = outside_searches_other_state_count / outside_searches_identified_state_count
outside_agency_out_of_state_search_share_pct = outside_searches_other_state_count / outside_agency_search_count
outside_agency_texas_search_count = int(state_searches.loc[
    state_searches.state_group.eq('Texas'), 'search_rows'
].sum())
outside_agency_ohio_search_count = int(state_searches.loc[
    state_searches.state_group.eq('Ohio'), 'search_rows'
].sum())

michigan_agencies = agency_geography.loc[
    agency_geography.state_code.eq('MI')
]
michigan_search_count = int(michigan_agencies.rows.sum())
michigan_group_search_counts = (
    michigan_agencies.groupby('michigan_jurisdiction_group').rows.sum()
    .reindex(['Oakland County', 'State-wide', 'Other Michigan agencies'], fill_value=0).astype(int)
)
michigan_oakland_county_search_share_pct = int(michigan_group_search_counts.get('Oakland County', 0)) / michigan_search_count
michigan_statewide_agency_search_share_pct = int(michigan_group_search_counts.get('State-wide', 0)) / michigan_search_count
# The remaining local Michigan agency labels are treated as outside Oakland County.
michigan_outside_oakland_county_search_share_pct = int(michigan_group_search_counts.get('Other Michigan agencies', 0)) / michigan_search_count

display(Markdown(notebook_markdown_template('comparison-share-note', globals())))
figure(comparison_share_chart(novi_search_count, outside_agency_search_count), 'novi_vs_outside_share')
identified_state_searches = state_searches.loc[
    ~state_searches.state_group.eq('Unknown / multistate / federal')
].sort_values('search_rows', ascending=False)
figure(state_charts(identified_state_searches, michigan_search_count,
                    outside_searches_other_state_count, outside_searches_unknown_state_count,
                    michigan_group_search_counts), 'outside_agency_states')


# %% [markdown]
# The full Michigan agency ranking is available in `michigan_agency_ranking.tsv`.

# %% [markdown]
# # How is Novi's Flock system being used for immigration enforcement?

# %% [markdown] tags=["markdown-template:novi-immigration-summary"]
# Use of Flock for immigration enforcement deserves special scrutiny because of the widely reported illegal detentions by ICE under the auspices of immigration enforcement (see e.g. [Reuters reports at least 4,400 incidents of ICE jailing people illegally](https://kelo.com/2026/02/14/courts-have-ruled-4400-times-that-ice-jailed-people-illegally-it-hasnt-stopped/) and [Politico reported that courts have ruled challenged ICE detentions were illegal 90% of the time](https://www.politico.com/news/2026/05/13/10k-rulings-ice-mandatory-detention-trump-analysis-00914195) and of Flock data being shared with ICE indirectly even when ICE sharing has not been approved (see e.g. [this article from Minnesota](https://www.startribune.com/police-search-immigration-twin-cities-flock-license-plate-cameras-ice-dhs-metro-surge/601807825)).
#
# During August 1–27, Novi's Flock data shows that Novi PD performed {novi_immigration_search_count:,} searches with an immigration-related reason, while outside agencies recorded {outside_agency_immigration_search_count:,} searches with an immigration-related reason.

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
immigration_detail = run_query('immigration_detail', f'''SELECT {DETAIL_COLUMNS},
      contains(reason,'Immigration (civil/administrative)') AS civil_category,
      contains(reason,'Immigration (criminal)') AS criminal_category
      FROM organization_audit_typed WHERE agency_group='Novi' AND contains(lower(reason),'immigration')
      UNION ALL SELECT {DETAIL_COLUMNS},
      contains(reason,'Immigration (civil/administrative)'),contains(reason,'Immigration (criminal)')
      FROM outside_primary WHERE contains(lower(reason),'immigration')
      ORDER BY search_at_utc,id''')

immigration_agencies = run_query('immigration_agencies', '''SELECT org_name,count(*) AS immigration_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)')) AS civil_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (criminal)')) AS criminal_rows,
      count(*) FILTER(WHERE case_status='Blank') AS blank_case_rows,
      count(*) FILTER(WHERE case_status='Masked') AS masked_case_rows
      FROM outside_primary WHERE contains(lower(reason),'immigration') GROUP BY org_name ORDER BY immigration_rows DESC,org_name''')

immigration_categories = run_query('immigration_categories', '''SELECT
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)')) AS civil_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (criminal)')) AS criminal_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND contains(reason,'Immigration (criminal)')) AS both_categories,
      count(DISTINCT org_name) FILTER(WHERE contains(lower(reason),'immigration')) AS organizations,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND case_status='Blank') AS civil_blank_cases,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND case_status='Masked') AS civil_masked_cases
      FROM outside_primary''')

novi_immigration_detail = immigration_detail.loc[
    immigration_detail.org_name.eq(NOVI_AGENCY)
].copy()
novi_immigration_search_count = len(novi_immigration_detail)
immigration_summary = immigration_categories.iloc[0]
outside_agency_immigration_search_count = int(immigration_summary.immigration_rows)
outside_agency_immigration_civil_search_count = int(immigration_summary.civil_rows)
outside_agency_immigration_criminal_search_count = int(immigration_summary.criminal_rows)
display(Markdown(notebook_markdown_template('novi-immigration-summary', globals())))
report_display.preview_table(
    immigration_agencies,
    'Outside agencies with immigration-related searches',
    columns=['org_name', 'immigration_rows'],
    limit=50,
    rename={'org_name': 'Outside agency', 'immigration_rows': 'Immigration-related searches'},
    export_name='immigration_agencies.tsv',
)


# %% [markdown]
# # What safeguards are in place to ensure Novi's safe use of Flock?

# %% [markdown]
# ## FOIA response
#
# In FOIA request N000469-090326, dated September 3, 2026, I requested an assortment of evidence to learn more about the safeguards in place to ensure appropriate use of Novi Flock systems.  On September 29 I received a formal response of "No Responsive Records," which I have interpreted to mean that the City has no evidence of safeguards or auditing.  You can see the full FOIA request in the appendix, but key safeguards that the City was not able to provide evidence of include:
#
# * Any internal or external audit, assessment, review, study, or evaluation from July 1, 2023 to the present concerning compliance with City policy or Flock requirements.
# * Standard account security controls, including: Individual user accounts; password requirements; multi-factor authentication; role-based or least-privilege access; account creation, modification, suspension, and termination; periodic review of user access.
# * Standard IT security controls, including: encryption in transit and at rest; physical security; network security;
# third-party security certifications or audits; access by Flock Safety employees, contractors, support personnel, subprocessors, or other third parties; and security requirements applicable to APIs or integrations with other systems.
# * Controls governing approval, modification, review, and termination of these external sharing or access relationships.
# * Any existing analysis, report, presentation, memorandum, chart, table, data compilation, or other record created, received, reviewed, or relied upon by the City of Novi or Novi Police Department evaluating the effectiveness or operational impact of Flock or other ALPR systems.
#
# In FOIA request N000433-082326, I obtained a copy of the [Novi's contract with Flock](https://www.suspectclass.com/sgifford/documents/flock-novi/novi-flock-contract-2023.pdf), which was a short click-through agreement incorporating Flock's Terms and Conditions.  For comparison I also obtained a copy of Oakland County's Flock contract, which was a 30 page document requiring that Flock meet a variety of technical and operational requirements, such as undergoing security and compliance audits.

# %% [markdown] tags=["markdown-template:documentation-requirements"]
# ## Recorded adherence to documentation requirements
# [Novi Police Directive 581, Flock Safety Camera System](https://public.powerdms.com/NOVI/tree/documents/3182088) requires that Flock users record an offense type, a case number when available, and a brief reason when no such number is available.  While that policy is often followed, analysis of Novi's Flock logs did not show either a case number or a reason for {documentation_missing_case_and_reason_search_count:,} cases ({documentation_gap_pct:.1%}), in apparent violation of our policy.

# %%
has_case = novi_documentation_detail.case_status.ne('Blank')
has_reason = novi_documentation_detail.has_reason_suffix.fillna(False).astype(bool)
documentation_groups = pd.Series('Neither', index=novi_documentation_detail.index)
documentation_groups.loc[has_case & ~has_reason] = 'Case number only'
documentation_groups.loc[~has_case & has_reason] = 'Reason text only'
documentation_groups.loc[has_case & has_reason] = 'Both fields'
documentation_counts = documentation_groups.value_counts().reindex(
    ['Both fields', 'Case number only', 'Reason text only', 'Neither'], fill_value=0)
documentation_search_count = int(documentation_counts.sum())
documentation_missing_case_and_reason_search_count = int(documentation_counts.loc['Neither'])
documentation_gap_pct = documentation_missing_case_and_reason_search_count / documentation_search_count

display(Markdown(notebook_markdown_template('documentation-requirements', globals())))
figure(documentation(documentation_counts), 'story_directive_documentation')

# %% [markdown] tags=["markdown-template:novi-safeguards-commentary"]
# ## Novi Safeguards Commentary
# Based on the above, my conclusion is that Novi is not taking seriously its stewardship of this very sensitive license plate data for Novi residents and visitors.  While having a policy in place is better than not, the City was not able to produce any evidence it is actually following that policy, and the available data appears to show that it is being ignored about 20% of the time.  Despite recent reports of an Oakland County Sheriff's Officer continuing to access Flock after his employment was terminated, Novi was not able to provide any evidence of account management policies that would prevent similar errors.  While the City is collecting data in Flock's Audit logs, there is no evidence anyone is reviewing those logs to protect against misuse.  Despite advocating for the use of this technology, the City was not able to produce any evidence that it benefits Novi residents.  In addition to no evidence of standard IT controls in place to ensure protection of these systems, the City did not require that Flock have any IT controls in place to ensure their systems are secure, allowing the city no recourse or protection from liability if Novi or Flock systems were compromised and provided broad access to this data (as has been reported with other Flock systems, see e.g. [this report from 404 Media](https://www.404media.co/flock-exposed-its-ai-powered-cameras-to-the-internet-we-tracked-ourselves/)).
#
# This lack of safeguards is the reason why oversight by the Novi City Council is needed.  The primary job of law enforcement is to enforce the law, while it is the City Council's job to balance the risks and benefits and tradeoffs between the City's various stakeholders, in this case the law enforcement benefits of improved surveillance capabilities vs. the privacy risks they create, and the possible legal risk if the data is used illegally, whether because of unaudited actions by Novi employees, illegal use of the data by other agencies Novi has authorized to access our data, or a data breach caused by inadequate security controls by the City or by Flock.

# %%
if INCLUDE_COMMENTARY:
    display(Markdown(notebook_markdown_template('novi-safeguards-commentary', globals())))

# %% [markdown]
# # What safeguards are in place to ensure other agencies use Novi's Flock system responsibly?

# %% [markdown] tags=["markdown-template:sharing-access-overview"]
# ## Which agencies have access?
# A total of {outward_sharing_agency_count:,} agencies have approved access to search Novi's Flock data, and as mentioned above these agencies used that access to perform {outside_agency_search_count:,} searches from August 1-27; {outward_agencies_added_during_event_log_period_count:,} of these were added during the period we have logs for, {share_event_log_period_label}.

# %% alt="Stacked area chart of reconstructed outward-sharing agency counts by approval pathway over the recorded event-log period."
sharing_snapshot = run_query('sharing_snapshot', '''SELECT *, row_number() OVER ()+1 AS source_record,
      coalesce(length(trim(networks_i_m_sharing))>0,false) AS outgoing,
      coalesce(length(trim(networks_shared_with_me))>0,false) AS incoming
      FROM shared_networks ORDER BY organization_name''')

outward_sharing_agency_count = int(sharing_snapshot.outgoing.astype(bool).sum())
parsed_events = event_details(con)
share_event_detail = parsed_events.loc[parsed_events.entity_type.eq('networkShare')].copy()

# Match the logged access period and newly added agencies to the outward-sharing snapshot.
share_access_events = share_event_detail.copy()
share_access_events = share_access_events.loc[
    share_access_events.entity_type.eq('networkShare')
    & share_access_events.network_name.fillna('').str.strip().eq(NOVI_FLOCK_NETWORK)
    & share_access_events.receiving_organization.notna()
    & share_access_events.receiving_organization.astype('string').str.strip().ne('')
].copy()
share_access_events['event_at_local'] = pd.to_datetime(share_access_events.event_at_local)
share_access_events['recipient_key'] = share_access_events.receiving_organization.astype('string').str.strip()
share_access_events = share_access_events.sort_values(['event_at_local', 'event_id'])

share_event_log_start = share_access_events.event_at_local.min()
share_event_log_end = share_access_events.event_at_local.max()
share_event_log_period_label = (
    f"{share_event_log_start.strftime('%B %-d')}–"
    f"{share_event_log_end.strftime('%B %-d, %Y')}"
)
final_outward_agency_names = set(
    sharing_snapshot.loc[
        sharing_snapshot.outgoing.astype(bool), 'organization_name'
    ].dropna().astype(str).str.strip()
)
# Snapshot agencies absent from events, and agencies first seen being deleted,
# are assumed to predate the event window. Their approval pathway stays unknown.
access_category_order = ['Unknown (prior to March 2026)', 'Manually Approved', 'Auto-Approved']
access_timeline, access_agency_history = reconstruct_access(
    share_access_events, final_outward_agency_names,
    auto_actor='Auto-approved', auto_label=access_category_order[2],
    named_label=access_category_order[1], preexisting_label=access_category_order[0],
    category_order=access_category_order,
)
outward_agencies_added_during_event_log_period_count = int((
    access_agency_history.first_event_type.eq('create')
    & access_agency_history.in_final_snapshot
).sum())

display(Markdown(notebook_markdown_template('sharing-access-overview', globals())))
figure(bars(outside_agencies, 'org_name', 'rows', 'Figure 4. Outside agencies with the most recorded searches', 'Network searches', limit=6), 'story_top_outside_agencies')

# %% [markdown]
# ## How are agencies approved?

# %% [markdown] tags=["markdown-template:share-approval-settings"]
# The approval data we have covers {share_event_log_period_label}, and during that time period {share_creation_event_count:,} agencies were approved for access to Novi's Flock data, with {auto_approved_share_creation_count:,} ({auto_approved_share_creation_pct:.1%}) automatically approved, and {named_actor_share_creation_count:,} manually approved (the remaining {outward_agencies_assumed_preexisting_count:,} shares happened prior to {share_event_log_start_date_label}).
#
# We can see in the event log a configured auto-approval rule on July 22, with these settings:
#
# - Automatic approval enabled for requests within **500 miles** or within **Michigan**.
# - Discoverability enabled within **50 miles**, within **Michigan**, and **nationwide**.
# - Automatic permissions listed as **Search, Alerts, Analytics**.

# %% alt="Pie chart of recorded share-creation events by actor label, with counts and shares."
AUTO_APPROVED_ACTOR = 'Auto-approved'
NAMED_ACTOR = 'Named actor'
share_actors = run_query('share_actors', '''SELECT event_type,
      CASE WHEN "user"='Auto-approved' THEN 'Auto-approved' ELSE 'Named actor' END AS actor_type,
      count(*) AS rows FROM events
      WHERE entity_type='networkShare' GROUP BY 1,2 ORDER BY event_type,rows DESC,actor_type''')

share_creation_event_count = int(share_actors.loc[share_actors.event_type.eq('create'), 'rows'].sum())
auto_approved_share_creation_count = int(share_actors.loc[
    share_actors.event_type.eq('create') & share_actors.actor_type.eq(AUTO_APPROVED_ACTOR), 'rows'
].sum())
auto_approved_share_creation_pct = auto_approved_share_creation_count / share_creation_event_count

named_actor_share_creation_count = share_creation_event_count - auto_approved_share_creation_count
outward_agencies_assumed_preexisting_count = (
    outward_sharing_agency_count - outward_agencies_added_during_event_log_period_count
)
share_event_log_start_date_label = share_event_log_start.strftime('%B %-d')

display(Markdown(notebook_markdown_template('share-approval-settings', globals())))
figure(share_access_timeline(access_timeline), 'story_share_access_timeline')
figure(approvals_chart(share_actors), 'story_share_approvals')

# %% [markdown]
# ## Novi-Approved Agencies with reports in public ALPR abuse databases

# %% [markdown] tags=["markdown-template:misuse-sharing-summary"]
# The [Institute for Justice Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) collects public reports of misuse of Flock, such as officers using Flock to [spy on romantic partners](https://www.firstalert4.com/2026/08/03/brentwood-officer-accused-using-license-plate-reader-stalk-ex-wife/), [accessing Flock after their employment ended (as in Oakland County)](https://www.cbsnews.com/detroit/news/oakland-county-sheriffs-office-investigate-flock-misuse/), or [wrongly detaining people based on Flock data](https://abc13.com/post/cypress-neighborhood-arrest-men-wrongfully-arrested-harris-county-sheriffs-office-investigation-deputies-wrong-suspects/13614720/).
#
# Of the agencies Novi has approved for sharing, {outward_agency_with_accepted_ij_incident_count:,} had at least one Flock misuse report in this database; these agencies performed
# {ij_matched_agency_search_count:,} searches.
#
# For a full list of these incidents, see “Article list: Institute for Justice Database of ALPR Abuse” in the Appendix.
#

# %%
ij_agency_activity = outside_agencies[['org_name', 'rows', 'immigration_reason_rows']].copy()
ij_agency_activity[['matched_state_code', 'matched_agency_key']] = pd.DataFrame(
    [identity(name, None) for name in ij_agency_activity.org_name], index=ij_agency_activity.index)
ij_agency_activity = (
    ij_agency_activity.groupby(['matched_state_code', 'matched_agency_key'], as_index=False)
    .agg(august_search_rows=('rows', 'sum'), august_immigration_rows=('immigration_reason_rows', 'sum'))
)
misuse_snapshot_detail = misuse_detail_from_csv(misuse_articles, sharing_snapshot, ij_agency_activity)
misuse_shared_agency_summary = misuse_direction_summary(misuse_snapshot_detail)
misuse_outward_sharing = misuse_shared_agency_summary.set_index('relationship_group').loc['Novi sharing outward']
outward_agency_with_accepted_ij_incident_count = int(misuse_outward_sharing.agencies_with_accepted_incidents)

outward_agency_with_accepted_ij_report_pct = (
    outward_agency_with_accepted_ij_incident_count / outward_sharing_agency_count
)
ij_matched_agency_search_count = int(misuse_outward_sharing.august_search_rows)
ij_matched_agency_search_share_pct = ij_matched_agency_search_count / outside_agency_search_count
display(Markdown(notebook_markdown_template('misuse-sharing-summary', globals())))


# %% [markdown]
# ## Novi-Approved Agencies listed by ICE as 287(g) partners

# %% [markdown] tags=["markdown-template:287g-network-context"]
# An ICE 287(g) agreement is an agreement that a state or local law enforcement agency will assist ICE with immigration enforcement.  There have been multiple reported incidents of agencies sharing Flock data with ICE with or without a 287(g) agreement (e.g. [this article from Minnesota](https://www.startribune.com/police-search-immigration-twin-cities-flock-license-plate-cameras-ice-dhs-metro-surge/601807825)), and of ICE engaging in illegal detentions (e.g. [Reuters reports at least 4,400 incidents of ICE jailing people illegally](https://kelo.com/2026/02/14/courts-have-ruled-4400-times-that-ice-jailed-people-illegally-it-hasnt-stopped/) and [Politico reported that courts have ruled challenged ICE detentions were illegal 90% of the time](https://www.politico.com/news/2026/05/13/10k-rulings-ice-mandatory-detention-trump-analysis-00914195).
#
# Cross-referencing an [ICE list of agencies with 287(g) agreements](https://www.ice.gov/file-download/download/public/209716) with Novi's sharing data shows that **Novi has approved {outward_agency_with_ice_287g_match_count:,} agencies with ICE 287(g) agreements to access our Flock camera data**.  These agencies used their access to perform {ice_287g_matched_outside_search_count:,} searches of Novi's Flock data during August 1–27, {ice_287g_matched_outside_immigration_search_count:,} of which were tagged as immigration-related.

# %%
# Match exact Flock labels once; one crosswalk row per source label.
ice_agency_names = query(
    'SELECT DISTINCT org_name FROM network_august_typed '
    'UNION SELECT DISTINCT org_name FROM network_september_typed', con,
).org_name.tolist()
ice_agency_names += sharing_snapshot.organization_name.tolist()
ice_287g_crosswalk = crosswalk(ice_agency_names, ice_287g_roster)
ice_287g_review_candidates = ice_287g_crosswalk.loc[
    ice_287g_crosswalk.match_status.eq('Unmatched')
].sort_values('candidate_score', ascending=False)
ice_287g_sharing_detail = sharing_snapshot.merge(
    ice_287g_crosswalk, left_on='organization_name', right_on='org_name', validate='one_to_one')
ice_287g_sharing_detail['roster_match'] = ice_287g_sharing_detail.match_status.ne('Unmatched')
ice_287g_sharing_detail['signed_by_snapshot'] = (
    ice_287g_sharing_detail.roster_match
    & ice_287g_sharing_detail.earliest_signed.le(pd.Timestamp('2026-10-05'))
)
ice_sharing_summaries = []
for label, mask in [
    ('Novi sharing outward', ice_287g_sharing_detail.outgoing),
    ('Both directions', ice_287g_sharing_detail.outgoing & ice_287g_sharing_detail.incoming),
]:
    agencies = ice_287g_sharing_detail.loc[mask]
    ice_sharing_summaries.append(dict(
        population=label, agency_rows=len(agencies),
        roster_matched_agency_rows=int(agencies.roster_match.sum()),
        signed_by_snapshot_agency_rows=int(agencies.signed_by_snapshot.sum()),
        matched_pct=100 * agencies.roster_match.mean(),
    ))
ice_287g_sharing_summary = pd.DataFrame(ice_sharing_summaries)

# The primary period follows notebook parameters; supplemental scopes stay separate.
ice_search_periods = [
    ('August 1–27', 'network_august_typed', STUDY_START, STUDY_END),
    ('Full August', 'network_august_typed', '2026-08-01', '2026-09-01'),
    ('September 1–27', 'network_september_typed', '2026-09-01', '2026-09-28'),
    ('Full September export', 'network_september_typed', '2026-08-31', '2026-09-30'),
]
con.register('ice_287g_crosswalk_df', ice_287g_crosswalk)
ice_search_summaries, ice_immigration_details, ice_search_agencies = [], [], []
outside_immigration_ids = immigration_detail.loc[
    immigration_detail.org_name.ne(NOVI_AGENCY), 'id'
]
for label, table, start, end in ice_search_periods:
    # A single row per agency prevents multiple agreement models multiplying searches.
    searches = query(f'''SELECT a.id,a.org_name,a.local_date,a.reason,a.source_file,a.source_record,
        c.match_status,c.roster_agency_names,c.roster_records,c.models,c.earliest_signed
        FROM {table} a LEFT JOIN ice_287g_crosswalk_df c USING(org_name)
        WHERE a.agency_group='Outside' AND a.local_date>=CAST(? AS DATE) AND a.local_date<CAST(? AS DATE)''',
        con, [start, end])
    if not searches.id.is_unique or not searches.match_status.notna().all():
        raise ValueError(f'ICE crosswalk changed search grain or left an unmapped label: {label}')
    searches['roster_match'] = searches.match_status.ne('Unmatched')
    searches['signed_by_search'] = (
        searches.roster_match & searches.earliest_signed.le(pd.to_datetime(searches.local_date)))
    searches['immigration'] = (
        searches.id.isin(outside_immigration_ids) if label == 'August 1–27'
        else searches.reason.str.contains('immigration', case=False, na=False)
    )
    searches['civil'] = searches.reason.str.contains('Immigration (civil/administrative)', regex=False, na=False)
    searches['criminal'] = searches.reason.str.contains('Immigration (criminal)', regex=False, na=False)
    searches['period'] = label
    ice_search_summaries.append(dict(
        period=label, outside_rows=len(searches),
        roster_matched_rows=int(searches.roster_match.sum()),
        signed_by_search_rows=int(searches.signed_by_search.sum()),
        matched_agency_labels=searches.loc[searches.roster_match, 'org_name'].nunique(),
        all_immigration_rows=int(searches.immigration.sum()),
        roster_matched_immigration_rows=int((searches.roster_match & searches.immigration).sum()),
        signed_by_search_immigration_rows=int((searches.signed_by_search & searches.immigration).sum()),
        signed_by_search_civil_rows=int((searches.signed_by_search & searches.civil).sum()),
        signed_by_search_criminal_rows=int((searches.signed_by_search & searches.criminal).sum()),
    ))
    ice_immigration_details.append(searches.loc[searches.immigration].copy())
    agency_searches = searches.groupby(['period', 'org_name'], as_index=False, dropna=False).agg(
        search_rows=('id', 'size'), roster_matched_rows=('roster_match', 'sum'),
        signed_by_search_rows=('signed_by_search', 'sum'), immigration_rows=('immigration', 'sum'))
    ice_search_agencies.append(agency_searches.merge(ice_287g_crosswalk, on='org_name', validate='many_to_one'))
ice_287g_search_summary = pd.DataFrame(ice_search_summaries)
ice_287g_immigration_detail = pd.concat(ice_immigration_details, ignore_index=True)
ice_287g_search_agencies = pd.concat(ice_search_agencies, ignore_index=True)

ice_287g_outward_sharing = ice_287g_sharing_summary.set_index('population').loc['Novi sharing outward']
outward_agency_with_ice_287g_match_count = int(ice_287g_outward_sharing.roster_matched_agency_rows)

ice_287g_searches = ice_287g_search_summary.set_index('period').loc['August 1–27']
outward_agency_with_ice_287g_match_share_pct = (
    outward_agency_with_ice_287g_match_count / outward_sharing_agency_count
)
ice_287g_matched_outside_search_count = int(ice_287g_searches.roster_matched_rows)
ice_287g_matched_outside_search_share_pct = ice_287g_matched_outside_search_count / outside_agency_search_count
ice_287g_matched_outside_immigration_search_count = int(ice_287g_searches.roster_matched_immigration_rows)
display(Markdown(notebook_markdown_template('287g-network-context', globals())))

# %% [markdown] tags=["markdown-template:external-agency-commentary"]
# ## External Agency Safeguards Commentary
# Looking at the above data, it appears that Novi is placing a very low value on the privacy of its residents and visitors, treating their license plate data as a low-value commodity, available to nearly any agency for the asking; the risks of these low standards are apparent from the {outward_agency_with_accepted_ij_incident_count:,} agencies who continue to have access to our data despite reports of Flock misuse.  Novi has policies which offer some protections for its own use of Flock, but FOIA records do not show any evidence that Novi requires agencies with access to our Flock data to have similar policies to use the data only for lawful purposes, protect the security of their systems, or ensure the integrity of their processes.  The privacy of Novi residents deserves serious protection, not an automatic approval of any agency who wants access for any purpose based only on their location.

# %%
if INCLUDE_COMMENTARY:
    display(Markdown(notebook_markdown_template('external-agency-commentary', globals())))

# %% [markdown] tags=["markdown-template:conclusion-and-asks"]
# # Conclusion and Asks (Commentary)
# While Flock may offer some public safety advantages, its privacy risks are well documented (for more information see [Privacy Protections for Flock Cameras in Novi](https://www.suspectclass.com/sgifford/takes/flock-novi/)), and having these cameras in our community requires controls to ensure the privacy of residents and visitors is protected. These privacy protections should be created by the City Council, whose role is to balance risks and benefits, set policy for risky programs, and establish oversight processes.
#
# Novi's Flock policy is a good start, but it does not offer adequate protection: It does not put in place IT controls for system security or account protection, define consequences for misuse of data, or specify how hotlists should be managed safely. Further, it was developed without public input, should be a formal policy adopted by the City Council, and needs a process for external audits of Flock usage to ensure compliance with policy, similar to the external audits of the City’s financial records.
#
# We should hold the same high bar for other agencies we share our data with.  Before approving a share request, we should ensure that agencies have policies offering protections for our data equivalent to or better than our own, review their external audits of compliance with their policies, and have a formal agreement that they accept liability for any unintended disclosure of Novi data via their systems.
#
# My asks for the Novi City Council are:
#
# * Immediately discontinue sharing Flock data with agencies with evidence of Flock misuse or 287(g) ICE agreements
# * Create a Flock data sharing policy requiring evidence that an agency has data protections equivalent to or stronger than our own and accepts liability before sharing data with them
# * Discontinue sharing with agencies that don't meet these requirements within 30 days
# * Perform an internal audit of compliance with the current policy within 30 days
# * Update Novi's own Flock policy to address gaps, such as lack of IT and account controls, lack of consequences for misuse, and lack of hotlist management requirements
# * Get public input on these policies, in particular from groups who could be impacted by the privacy implications, such as domestic violence survivors and immigrants
# * Elevate this from a department policy to a formal city policy, debated and adopted by the City Council
# * Require external audits of Flock policy compliance, similar to our financial audits
#

# %%
if INCLUDE_COMMENTARY:
    display(Markdown(notebook_markdown_template('conclusion-and-asks', globals())))

# %% [markdown]
# # Appendix: methods, sources, and FAQ

# %% [markdown]
# ## Scope and sources

# %% [markdown]
# - Primary comparison: August 1–27, 2026, America/Detroit. Novi’s count comes from the organization audit; the outside count comes from the August network audit.
# - The organization export contains 834 Novi searches; 832 are dated within the matched window. Two August 28 searches fall outside that comparison.
# - The August and September network exports overlap on August 31 and are not concatenated. The report uses September records only for separately labeled settings and event evidence.
# - Agency state is classified only when unambiguous evidence appears in the exported label. Oakland County examples use an explicit reviewed list in `flock/story.py`; other Michigan labels remain county-unclassified.
# - The October 5 sharing snapshot and August search audit are separate populations. The ICE file was downloaded October 20; August search counts use all agency-name matches to that file, without a signing-date filter.
#

# %% [markdown]
# ## Frequently asked questions

# %% [markdown]
# **What does a network-audit entry mean?** It records a search involving Novi’s shared Flock system. Searching the shared network is surveillance whether or not the log records a returned result. The supplied logs do not show results or identify the specific person or vehicle targeted.
#
# **Why do the Novi and outside counts use different audit files?** The organization audit records searches by Novi users; the network audit records searches by other agencies involving Novi’s shared system. The counts use the same dates but describe different audit populations.
#
# **Why does the August 287(g) search count use the full downloaded agency list?** The downloaded ICE file is dated October 20, 2026. We matched August agency labels against the full file and counted all matches, without filtering by the signing date shown for an entry. This reports searches by agencies on the later list; it does not establish that an agreement was active on each search date. The October 5 sharing-snapshot count is a separate population.
#
# **Does a match to the ICE agency list mean ICE searched or received data?** No. It means an agency label matched an entry using conservative, state-aware name matching. The audit does not identify who directed a search or received information.
#
# **Does an IJ match mean an agency misused Novi’s system?** No. It means an accepted agency match to a reported ALPR incident also appears in Novi’s later outward-sharing snapshot. The incident is not linked to a search of Novi’s shared system, and some reports postdate the search window.
#
# **How does the exported `Reason` field likely map to Flock’s fields?** Flock’s [product description](https://www.flocksafety.com/blog/offense-type-dropdown-a-simpler-more-accurate-audit) presents Offense Type as a standardized required category and Search Reason as separate added detail. Novi values such as `Larceny/Theft Offenses - Parents Vehicle (possibly used for LFA)` suggest the category precedes the first ` - ` and free text follows it. This is an inference, not a confirmed export schema. The suffix count is a text-structure proxy, not a measure of adequate explanations.
#
# **Do blank case fields prove violations of Directive 581?** A blank case field alone does not: the directive calls for a CFS/CR number when available and a brief reason when one is not. The more significant finding is that 179 searches have neither a case field nor added reason text. Under the inferred field mapping, those searches appear not to meet the documentation requirement. A populated field does not by itself establish that a search was adequately documented or justified.
#
# **What automatic approval rule did Novi’s Flock settings record?** The July 22 event records these automatic-approval settings verbatim:
#
# > Automatically Approve Requests By Radius: Enabled within 500 miles
# > Automatically Approve Requests Within My State: Enabled
#
# The event records the setting values; it does not show a complete request-by-request approval history.
#
# **Can the event log tell us how many sharing requests were denied?** No. The supplied exports do not provide a complete request or denial history, so no denial rate can be calculated.

# %% [markdown]
# ## Agencies classified as Oakland County

# %% [markdown]
# This is the explicit list of agency labels classified as Oakland County in the Michigan breakdown. The classification reflects reviewed city, township, and village locations; unlisted Michigan agencies remain county-unclassified.

# %%
oakland_agency_list = agency_geography.query("county_group == 'Oakland County: reviewed example'").sort_values('org_name')
report_display.display_table(
    oakland_agency_list[['org_name', 'rows']].rename(
        columns={'org_name': 'Agency label', 'rows': 'Recorded searches'}
    ).reset_index(drop=True),
    'Agency labels classified as Oakland County',
)

# %% [markdown]
# The full [agency state breakdown](agency_state_breakdown.tsv) and [Michigan agency ranking](michigan_agency_ranking.tsv) remain available in the exported data.

# %% [markdown]
# ## Article list: Institute for Justice Database of ALPR Abuse

# %% [markdown]
# The [Institute for Justice (IJ) Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) catalogs reported ALPR incidents identified from media reports and public records. This section contains the subset of IJ articles with a "fuzzy match" against the agencies Novi is sharing Flock data with.

# %%
agency_article_appendix = article_appendix(misuse_articles, misuse_snapshot_detail)

import html
import re

article_bullets = []
for article_row in agency_article_appendix.itertuples(index=False):
    department = article_row.matched_department
    searches = int(article_row.august_search_rows)
    fragments = str(article_row.article_titles_urls_and_review).split('<br>')
    for fragment in fragments:
        match = re.search(r'<a href="(.*?)">(.*?)</a>(?: — (.*))?$', fragment)
        if not match:
            article_bullets.append(
                f"- **{department}** — [Article details unavailable]({html.unescape(fragment)}) "
                f"({int(article_row.incident_count):,} incidents, {searches:,} Novi searches)"
            )
            continue

        url, title, detail = match.groups()
        url = html.unescape(url)
        title = html.unescape(title)
        detail = html.unescape(detail or '').strip()
        supplementary = re.findall(
            r'<a class="supplementary-source" href="(.*?)">(.*?)</a>', detail)
        detail = re.sub(r'\s*<a class="supplementary-source" href=".*?</a>', '', detail).strip()
        incident_detail, separator, brief_description = detail.partition(' — ')
        incident_parts = [part.strip() for part in incident_detail.split(' · ') if part.strip()]
        incident_count = 1
        if incident_parts and re.fullmatch(r'\d+ reported incidents?', incident_parts[0]):
            incident_count = int(re.match(r'\d+', incident_parts.pop(0)).group())
        category = incident_parts[0] if incident_parts else 'Category not specified'
        month_year = incident_parts[1] if len(incident_parts) > 1 else 'Date not specified'
        brief_description = brief_description.strip() if separator else title
        brief_description = brief_description or title
        brief_description = brief_description.replace('[', r'\[').replace(']', r'\]')
        bullet = (
            f"- **{department}** — {month_year}, {category} "
            f"[{brief_description}]({url}) "
            f"({incident_count:,} {'incident' if incident_count == 1 else 'incidents'}, "
            f"{searches:,} Novi searches)"
        )
        for supplementary_url, supplementary_text in supplementary:
            bullet += f" ([{html.unescape(supplementary_text)}]({html.unescape(supplementary_url)}))"
        article_bullets.append(bullet)
display(Markdown(chr(10).join(article_bullets)))


# %% [markdown]
# ## FOIA requests
#
# The following request text and recorded response or status information are transcribed from the [FOIA tracking document](https://docs.google.com/document/d/13OIKJsUKPPOreV17hzUSDyuOBFsEEm8vGT1KRYQHR_s/edit?tab=t.oj8s9ey5h6dd#heading=h.j4z0izg4174d).

# %%
import re


def _parse_markdown_sections(markdown_text):
    """Return (heading, body) pairs for level-two Markdown sections.

    Text before the first ``## `` heading is ignored; each section body runs
    until the next level-two heading or the end of the input.
    """
    sections = []
    current_title = None
    current_lines = []
    for line in markdown_text.splitlines():
        if line.startswith('## '):
            if current_title is not None:
                sections.append((current_title, '\n'.join(current_lines).strip()))
            current_title = line[3:].strip()
            current_lines = []
        elif current_title is not None:
            current_lines.append(line)
    if current_title is not None:
        sections.append((current_title, '\n'.join(current_lines).strip()))
    return sections


foia_requests_text = FOIA_REQUESTS_SOURCE.read_text(encoding='utf-8')
foia_responses_text = FOIA_RESPONSES_SOURCE.read_text(encoding='utf-8')
foia_requests = _parse_markdown_sections(foia_requests_text)
foia_responses = _parse_markdown_sections(foia_responses_text)
response_by_title = dict(foia_responses)
foia_appendix_sections = []
for title, content in foia_requests:
    metadata, request_text = content.split('### Request text', 1)
    response_text = response_by_title[title].split('### Response and status', 1)[1].strip()
    metadata = metadata.replace('Reference:', '**Reference:**').replace('Request date:', '**Request date:**')
    foia_appendix_sections.append(
        f"### {title}\n\n{metadata.strip()}\n\n#### Request text\n\n{request_text.strip()}"
        f"\n\n#### Response and status\n\n{response_text}"
    )
display(Markdown('\n\n'.join(foia_appendix_sections)))

# %% [markdown] tags=["report_internal"]
# # Internal: Supporting audit tables
#
# Supporting exports use the materialized inputs; they do not add report sections.

# %% tags=["report_internal"]
cross_log_reconciliation = reconciliation(con)
matched_groups = run_query('matched_groups', '''SELECT 'Novi organization audit' AS population, count(*) AS rows,
      count(DISTINCT id) AS distinct_ids, count(DISTINCT org_name) AS organizations FROM novi_searches
      UNION ALL SELECT 'Outside network audit', count(*),count(DISTINCT id),count(DISTINCT org_name) FROM outside_primary
      UNION ALL SELECT 'Unknown agency in network audit',count(*),count(DISTINCT id),count(DISTINCT org_name)
      FROM network_primary WHERE agency_group='Unknown' ''')

agency_name_sensitivity = run_query('agency_name_sensitivity', '''SELECT count(DISTINCT org_name) AS exact_names,
      count(DISTINCT trim(org_name)) AS trimmed_names,
      count(DISTINCT lower(trim(org_name))) AS casefolded_trimmed_names,
      count(*) FILTER(WHERE org_name!=trim(org_name)) AS padded_rows FROM outside_primary''')

agency_name_variants = run_query('agency_name_variants', '''SELECT lower(trim(org_name)) AS normalized_name,
      count(DISTINCT org_name) AS spelling_variants, sum(1) AS rows,
      string_agg(DISTINCT org_name,' | ' ORDER BY org_name) AS original_names
      FROM outside_primary GROUP BY 1 HAVING count(DISTINCT org_name)>1 ORDER BY rows DESC''')

reconciliation_field_differences = run_query('reconciliation_field_differences', ' UNION ALL '.join(
      f'''SELECT '{col}' AS field, count(*) AS shared_ids,
      count(*) FILTER(WHERE o."{col}" IS DISTINCT FROM n."{col}") AS differing_rows
      FROM novi_searches o JOIN network_primary n USING(id) WHERE n.agency_group='Novi' '''
      for col in ['org_name','name','license_plate','reason','case','filters','search_time','search_type','total_networks_searched','time_frame','text_prompt','moderation']))

network_file_overlap = run_query('network_file_overlap', '''SELECT count(*) AS shared_ids,
      count(*) FILTER(WHERE a.search_at_utc IS DISTINCT FROM b.search_at_utc) AS timestamp_conflicts,
      count(*) FILTER(WHERE a.org_name IS DISTINCT FROM b.org_name) AS agency_conflicts,
      count(*) FILTER(WHERE a.reason IS DISTINCT FROM b.reason) AS reason_conflicts,
      min(a.local_date) AS first_august_date,max(a.local_date) AS last_august_date
      FROM network_august_typed a JOIN network_september_typed b USING(id)''')

network_period_comparison = run_query('network_period_comparison', '''SELECT 'August 1–27' AS period,count(*) AS outside_rows,
      count(DISTINCT org_name) AS exact_agency_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM network_august_typed WHERE local_date BETWEEN DATE '2026-08-01' AND DATE '2026-08-27' AND agency_group='Outside'
      UNION ALL SELECT 'September 1–27',count(*),count(DISTINCT org_name),count(*) FILTER(WHERE contains(lower(reason),'immigration'))
      FROM network_september_typed WHERE local_date BETWEEN DATE '2026-09-01' AND DATE '2026-09-27' AND agency_group='Outside' ''')

outside_reasons = run_query('outside_reasons', '''SELECT reason,count(*) AS rows,
      count(*)*100.0/(SELECT count(*) FROM outside_primary) AS pct_of_outside_rows
      FROM outside_primary GROUP BY reason ORDER BY rows DESC,reason''')

search_types = run_query('search_types', '''SELECT 'Novi organization audit' AS population,search_type,count(*) AS rows
      FROM novi_searches GROUP BY 1,2 UNION ALL SELECT 'Outside network audit',search_type,count(*)
      FROM outside_primary GROUP BY 1,2 ORDER BY population,rows DESC''')

network_scope = run_query('network_scope', '''SELECT 'Novi organization audit' AS population,
      min(networks_searched) AS minimum, quantile_cont(networks_searched,.5) AS median,
      quantile_cont(networks_searched,.9) AS p90,max(networks_searched) AS maximum FROM novi_searches
      UNION ALL SELECT 'Outside network audit',min(networks_searched),quantile_cont(networks_searched,.5),
      quantile_cont(networks_searched,.9),max(networks_searched) FROM outside_primary''')

federal_name_matches = run_query('federal_name_matches', '''SELECT org_name,count(*) AS rows FROM outside_primary
      WHERE regexp_matches(org_name,'(?i)(\\bICE\\b|\\bCBP\\b|\\bDHS\\b|immigration|customs and border|homeland security)')
      GROUP BY org_name ORDER BY rows DESC''')

federal_reason_leads = run_query('federal_reason_leads', f'''SELECT {DETAIL_COLUMNS} FROM outside_primary
      WHERE regexp_matches(reason,'(?i)(\\bICE\\b|\\bCBP\\b|\\bDHS\\b|\\bHSI\\b)') ORDER BY search_at_utc,id''')

novi_documentation = run_query('novi_documentation', '''SELECT case_status,
      CASE WHEN reason IS NULL OR trim(reason)='' THEN 'Blank reason'
           WHEN strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0
           THEN 'Has text after delimiter' ELSE 'No text after delimiter' END AS reason_structure,
      count(*) AS rows FROM novi_searches
      GROUP BY 1,2 ORDER BY 1,2''')

novi_user_summary = run_query('novi_user_summary', '''SELECT name,count(*) AS rows,
      count(*) FILTER(WHERE case_status='Blank') AS blank_case_rows,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM organization_audit_typed WHERE agency_group='Novi' GROUP BY name ORDER BY rows DESC,name''')

event_types = run_query('event_types', '''SELECT entity_type,event_type,count(*) AS rows FROM events
      GROUP BY 1,2 ORDER BY rows DESC,entity_type,event_type''')

share_months = run_query('share_months', '''SELECT date_trunc('month',event_at_local) AS month,event_type,
      CASE WHEN "user"='Auto-approved' THEN 'Auto-approved' ELSE 'Named actor' END AS actor_type,
      count(*) AS rows FROM events WHERE entity_type='networkShare' GROUP BY 1,2,3 ORDER BY 1,2,3''')

snapshot_quality = run_query('snapshot_quality', '''SELECT count(*) AS rows,count(DISTINCT organization_name) AS exact_organizations,
      count(*) FILTER(WHERE organization_name IS NULL OR trim(organization_name)='') AS missing_organizations,
      count(DISTINCT lower(trim(organization_name))) AS normalized_organizations FROM shared_networks''')

snapshot_directions = run_query('snapshot_directions', '''SELECT
      CASE WHEN coalesce(length(trim(networks_i_m_sharing))>0,false) AND coalesce(length(trim(networks_shared_with_me))>0,false) THEN 'Both directions'
      WHEN coalesce(length(trim(networks_i_m_sharing))>0,false) THEN 'Novi sharing outward only'
      WHEN coalesce(length(trim(networks_shared_with_me))>0,false) THEN 'Shared with Novi only'
      ELSE 'Neither field populated' END AS direction,count(*) AS organization_rows
      FROM shared_networks GROUP BY 1 ORDER BY organization_rows DESC''')

snapshot_name_matches = run_query('snapshot_name_matches', '''SELECT organization_name,networks_i_m_sharing,networks_shared_with_me
      FROM shared_networks WHERE regexp_matches(organization_name,
      '(?i)(\\bICE\\b|\\bCBP\\b|\\bDHS\\b|immigration|customs and border|homeland security)')''')

settings_and_review_events = parsed_events.loc[
    parsed_events.entity_type.isin(['networkShareSettings', 'organization', 'organizationAudit'])
].copy()


# %% [markdown] tags=["report_internal"]
# # Internal: Write final report

# %% tags=["report_internal"]
export_tables = {
    'source_manifest': source_manifest,
    'audit_quality': audit_quality,
    'cross_log_reconciliation': cross_log_reconciliation,
    'reconciliation_field_differences': reconciliation_field_differences,
    'network_file_overlap': network_file_overlap,
    'outside_agencies': outside_agencies,
    'outside_reasons': outside_reasons,
    'search_types': search_types,
    'immigration_agencies': immigration_agencies,
    'immigration_categories': immigration_categories,
    'federal_name_matches': federal_name_matches,
    'novi_documentation': novi_documentation,
    'novi_user_summary': novi_user_summary,
    'event_quality': event_quality,
    'event_types': event_types,
    'share_actors': share_actors,
    'sharing_snapshot': sharing_snapshot,
    'snapshot_directions': snapshot_directions,
    'ice_287g_provenance': ice_287g_provenance,
    'ice_287g_crosswalk': ice_287g_crosswalk,
    'ice_287g_sharing_detail': ice_287g_sharing_detail,
    'ice_287g_sharing_summary': ice_287g_sharing_summary,
    'ice_287g_search_summary': ice_287g_search_summary,
    'ice_287g_search_agencies': ice_287g_search_agencies,
    'misuse_shared_agency_summary': misuse_shared_agency_summary,
    'agency_article_appendix': agency_article_appendix,
    'agency_geography': agency_geography,
    'agency_state_breakdown': agency_state_breakdown,
    'michigan_agency_ranking': michigan_agency_ranking,
    'michigan_county_examples': michigan_county_examples,
    'novi_reason_summary': novi_reason_summary,
}

output_dir = write_outputs(export_tables, sql)
con.close()
logger.info('Analysis outputs written to %s', output_dir)

# %% tags=["report_internal"]
from flock.report_export import preview_deferred_markdown, write_report

executive_summary_text = (
    notebook_markdown_template('executive-summary', globals(), notebook_path=NOTEBOOK_PATH)
    if INCLUDE_COMMENTARY else ''
)
preview_deferred_markdown('executive-summary', executive_summary_text)
_report_paths = write_report(
    NOTEBOOK_PATH, EXPORTS_DIR,
    deferred_markdown={'executive-summary': executive_summary_text},
)

