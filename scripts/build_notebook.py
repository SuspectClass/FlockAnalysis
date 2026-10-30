"""Build the story notebook from this maintained source file."""
from pathlib import Path
import argparse

import nbformat as nbf

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--replace", action="store_true", help="replace the existing notebook (its prior version remains in Git)")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
path = root / "novi_flock_data_analysis.ipynb"
if path.exists() and not args.replace:
    raise SystemExit("Notebook exists; pass --replace to rebuild it from this source.")

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text))


def c(text, tags=None):
    cell = nbf.v4.new_code_cell(text)
    if tags:
        cell.metadata["tags"] = tags
    cells.append(cell)
    return cell


md("""# Who is using Novi’s Flock system?

**Scope:** Novi Police Department audit records, August 1–27, 2026, America/Detroit. The outside-agency comparison uses network-audit records involving Novi’s shared Flock system over those same dates. Later snapshots and longer exports appear only where labeled.

This report counts recorded surveillance searches. The audit files do not show whether a search returned an image or other result, what vehicle or person was the specific target, or how information was later used. Those limits do not change that searching the shared network is surveillance.

The report has a data-only mode and an owner-commentary mode. Set the parameter below or use the documented run command in `README.md`.""")

parameter_cell = c(r'''# Set to False for a data-only report.
INCLUDE_COMMENTARY = True''', tags=["parameters"])
parameter_cell.metadata["jupyter"] = {"source_hidden": False}
c(r'''# Optional command-line override; an unset variable preserves the parameter above.
import os
if "FLOCK_INCLUDE_COMMENTARY" in os.environ:
    value = os.environ["FLOCK_INCLUDE_COMMENTARY"].strip().lower()
    if value not in {"true", "false", "1", "0", "yes", "no"}:
        raise ValueError("FLOCK_INCLUDE_COMMENTARY must be true or false")
    INCLUDE_COMMENTARY = value in {"true", "1", "yes"}
print(f"Owner commentary included: {INCLUDE_COMMENTARY}")''')

# Build the analysis data before presenting the executive summary. This cell is
# kept visually small; detailed checks and tables are in the appendix.
c(r'''from pathlib import Path
import sys
import pandas as pd
import matplotlib.pyplot as plt
from time import perf_counter
from IPython.display import display, Markdown, HTML

code_dir = Path.cwd() if (Path.cwd() / 'flock').is_dir() else Path.cwd() / 'code'
if str(code_dir) not in sys.path:
    sys.path.insert(0, str(code_dir))
from flock import get_db
from flock.db import query
from flock.config import DATA_DIR, EXPORTS_DIR
from flock.rigor import prepare, fingerprint
from flock.study import analyze, document_claims
from flock.agreements import analyze_agreements
import importlib
import flock.delivery as delivery_module
delivery_module = importlib.reload(delivery_module)
write_outputs = delivery_module.write_outputs
from flock.plots import style, bars, documentation, agreement_chart
from flock.story import (geography_tables, comparison_share_chart, daily_comparison_chart,
                         approvals_chart, search_type_chart, article_appendix)

pd.set_option('display.max_columns', 20)
pd.set_option('display.max_colwidth', 120)
style()
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

def show(name, columns=None, limit=20):
    frame = tables[name]
    display((frame[columns] if columns else frame).head(limit))
    if len(frame) > limit:
        print(f'Showing {limit:,} of {len(frame):,} rows; full table is exported as {name}.tsv.')

def figure(fig, name):
    fig.savefig(EXPORTS_DIR / (name + '.png'), bbox_inches='tight')
    plt.show()
    plt.close(fig)

_phase = perf_counter()
con = get_db()
print(f'Loaded CSV sources in {perf_counter() - _phase:,.1f}s')
_phase = perf_counter()
prepare(con)
print(f'Prepared typed audit tables in {perf_counter() - _phase:,.1f}s')
_phase = perf_counter()
tables, sql = analyze(con)
print(f'Computed source tables and quality checks in {perf_counter() - _phase:,.1f}s')
tables['document_claims'] = document_claims(tables)
analyze_agreements(con, tables)
misuse_table_names = ['misuse_reports', 'misuse_provenance', 'misuse_crosswalk', 'misuse_article_review',
    'misuse_reports_joined', 'misuse_quality_flags', 'misuse_quality_summary', 'misuse_match_summary',
    'misuse_type_summary', 'misuse_location_summary', 'misuse_shared_agency_detail',
    'misuse_shared_agency_summary', 'misuse_sharing_snapshot_coverage']
for name in misuse_table_names:
    tables[name] = pd.read_csv(EXPORTS_DIR / f'{name}.tsv', sep='\t')

tables['novi_search_types_nonimmigration'] = query("""SELECT search_type, count(*) AS rows
    FROM novi_searches WHERE NOT contains(lower(reason), 'immigration')
    GROUP BY search_type ORDER BY rows DESC, search_type""", con)
geo = geography_tables(tables['outside_agencies'])
for name, frame in zip(['agency_geography', 'agency_state_breakdown', 'michigan_agency_ranking',
                        'michigan_county_examples'], geo):
    tables[name] = frame
tables['agency_article_appendix'] = article_appendix(
    tables['misuse_reports_joined'],
    tables['misuse_shared_agency_detail'].query('outgoing')
)
policy_path = DATA_DIR / 'Novi_PD_Directive_581_Flock_Safety_Camera_System_2026-01-14.pdf'
if not policy_path.is_file():
    raise FileNotFoundError(f'Missing supplied Directive 581 PDF: {policy_path}')
policy_stat = policy_path.stat()
tables['policy_provenance'] = pd.DataFrame([{
    'source_file': policy_path.name, 'bytes': policy_stat.st_size,
    'sha256': fingerprint(policy_path), 'source_location': '../data/novi/' + policy_path.name,
    'source_basis': 'PDF supplied by the data owner; filename reflects the displayed revision date'
}])
def require_equal(label, actual, expected):
    if int(actual) != int(expected):
        raise ValueError(f'Reconciliation failed for {label}: {actual:,} != {expected:,}')

if not tables['document_claims'].status.eq('Matches').all():
    raise ValueError('Selected prior-document claims changed; inspect document_claims before narrative use.')
outside = int(tables['matched_groups'].set_index('population').loc['Outside network audit', 'rows'])
novi = int(tables['matched_groups'].set_index('population').loc['Novi organization audit', 'rows'])
primary_daily = tables['daily_activity'].loc[
    pd.to_datetime(tables['daily_activity'].local_date).between('2026-08-01', '2026-08-27')
]
require_equal('outside agency table vs outside cohort', tables['outside_agencies'].rows.sum(), outside)
require_equal('outside reason table vs outside cohort', tables['outside_reasons'].rows.sum(), outside)
require_equal('geography classification vs outside cohort', tables['agency_geography'].rows.sum(), outside)
require_equal('state groups vs outside cohort', tables['agency_state_breakdown'].search_rows.sum(), outside)
require_equal('outside daily rows vs outside cohort', primary_daily.query("source == 'August network audit' and agency_group == 'Outside'").rows.sum(), outside)
require_equal('Novi daily rows vs Novi cohort', primary_daily.query("source == 'Organization audit' and agency_group == 'Novi'").rows.sum(), novi)
require_equal('Michigan county groups vs Michigan ranking', tables['michigan_county_examples'].search_rows.sum(), tables['michigan_agency_ranking'].search_rows.sum())
expected_article_agencies = int(tables['misuse_shared_agency_summary'].set_index('relationship_group').loc['Novi sharing outward', 'agencies_with_accepted_incidents'])
require_equal('article appendix departments vs accepted outward-sharing matches', len(tables['agency_article_appendix']), expected_article_agencies)
output_dir = write_outputs(tables, sql)
print(f'Prepared {len(tables)} analysis tables and verified source fingerprints.')''')

c(r'''if INCLUDE_COMMENTARY:
    outside = int(tables['matched_groups'].set_index('population').loc['Outside network audit', 'rows'])
    novi = int(tables['matched_groups'].set_index('population').loc['Novi organization audit', 'rows'])
    outward = tables['ice_287g_sharing_summary'].set_index('population').loc['Novi sharing outward']
    misuse = tables['misuse_shared_agency_summary'].set_index('relationship_group').loc['Novi sharing outward']
    approvals = tables['share_actors']
    auto = int(approvals.loc[(approvals.event_type == 'create') & (approvals.actor == 'Auto-approved'), 'rows'].sum())
    named = int(approvals.loc[(approvals.event_type == 'create') & (approvals.actor != 'Auto-approved'), 'rows'].sum())
    imm = tables['immigration_categories'].iloc[0]
    roster = tables['ice_287g_search_summary'].set_index('period').loc['August 1–27']
    commentary = f"""## Executive summary

### Draft commentary for owner review

- In August, other agencies recorded **{outside:,} surveillance searches involving Novi’s shared Flock system**, compared with **{novi:,} searches by Novi users** in the organization audit. That is {outside/novi:,.1f} outside rows for each Novi row.
- **{int(misuse.agencies_with_accepted_incidents):,} of {int(outward.agency_rows):,} agencies** in the October 5 outward-sharing snapshot have accepted department matches to reports in the IJ database. Their searches total **{int(misuse.august_search_rows):,}** in the August network audit; those searches are not linked to the reported incidents.
- The event log attributes **{auto:,} of {auto+named:,} share creations** to automatic approval and {named:,} to a named actor. The record does not show that every named-actor event involved individual review.
- The outside audit contains **{int(imm.immigration_rows)} searches with an immigration-related reason**, including {int(roster.signed_by_search_immigration_rows)} from agencies with a rostered 287(g) agreement signed by the search date. A roster relationship does not establish that a search was done for ICE.
- My concern is that Novi is funding a surveillance network that other agencies can search to surveil Novi residents and visitors. The audit counts searches even when it cannot tell us whether any result was returned.

I would ask the Police Department to provide current sharing and approval settings, records showing who approved or removed each share, the process for reviewing outside searches, and the export-field definitions needed to assess compliance with Directive 581. I would also ask for a September organization audit so the September 3 case-number setting change can be assessed."""
    display(Markdown(commentary))
else:
    display(Markdown("**Data-only report.** The results below describe supplied Flock audit, sharing, ICE roster, and IJ database records. See Methods and FAQ for definitions and limits."))''')

md("## Introduction: what these records show")
md("""The analysis combines Novi’s organization audit, two overlapping network-audit exports, the event log, and the October 5 sharing snapshot. It also uses the downloaded ICE 287(g) agency roster, the Investigative Journalism Foundation’s ALPR abuse database, and Novi Police Directive 581. Input fingerprints and precise file names are in the appendix.

The August comparison counts one CSV search row once. A `Total Networks Searched` value describes scope and is never multiplied into search volume. The Novi organization audit captures searches by Novi users, including searches that may span other networks. The network audit captures searches involving Novi’s shared network. These are different audit populations and should not be summed as though they were all searches of Novi cameras.""")

md("## How is Novi using Flock data?")
md("### Novi-user activity · August 1–27, 2026")
c(r'''figure(daily_comparison_chart(tables['daily_activity']), 'story_daily_comparison')''')
md("The two panels share dates but use separate vertical scales so the Novi series remains readable. August 28–31 are outside this matched comparison because the Novi organization export ends on August 28; August 29–31 are not present in that export.")
c(r'''show('novi_search_types_nonimmigration', limit=20)
figure(search_type_chart(tables['novi_search_types_nonimmigration']), 'novi_search_types_nonimmigration')''')
md("This search-type view excludes Novi records whose exported reason contains “immigration.” The immigration findings, including those Novi records, appear together in the dedicated section below. Search type describes the Flock query category; it does not establish the underlying purpose or result.")
c(r'''if INCLUDE_COMMENTARY:
    n = int(tables['matched_groups'].set_index('population').loc['Novi organization audit', 'rows'])
    display(Markdown(f"""### Draft commentary

The Novi organization audit provides a coherent record of **{n:,} Novi-user searches** during the matched August period. It is useful for understanding local activity, while the shared-network audit lets us see how much activity is recorded from other agencies. The counts are credible as counts of the supplied rows; completeness and what happened after a search remain separate questions."""))''')

md("## Who else is searching Novi’s shared Flock network?")
md("### How many searches?")
c(r'''outside = int(tables['matched_groups'].set_index('population').loc['Outside network audit', 'rows'])
novi = int(tables['matched_groups'].set_index('population').loc['Novi organization audit', 'rows'])
display(Markdown(f'**{outside:,} outside-agency rows** and **{novi:,} Novi-user rows** are recorded in the August 1–27 comparison: {outside/novi:,.1f}:1. The comparison denominator is {outside+novi:,} rows across these two distinct audit populations.'))
figure(comparison_share_chart(novi, outside), 'novi_vs_outside_share')''')
md("The chart uses an exact 100% scale; Novi’s portion is very small. Labels give both counts and the denominator. An outside row records surveillance activity involving the shared network, whether or not the log shows a returned result. The logs do not identify the particular camera images or people searched.")
c(r'''if INCLUDE_COMMENTARY:
    display(Markdown("""### Draft commentary

Novi is primarily funding a surveillance network used by other agencies, including agencies based outside Michigan. My concern is that other agencies can use that network to surveil Novi residents and visitors. The search counts describe surveillance activity; they do not tell us whether a search returned a Novi camera image."""))''')

md("### Largest agencies, states, and Michigan detail")
c(r'''show('outside_agencies', ['org_name', 'rows', 'pct_of_outside_rows'], limit=15)
figure(bars(tables['outside_agencies'], 'org_name', 'rows', 'Outside agencies with the most recorded searches · August 1–27', 'Network-audit rows', limit=15), 'story_top_outside_agencies')''')
md("Agency names are the exact labels in the export. They are not resolved to parent agencies, and agency home location does not establish where a search was aimed.")
c(r'''show('agency_state_breakdown', limit=60)
unknown_agencies = int(tables['agency_state_breakdown'].loc[tables['agency_state_breakdown'].state_group.eq('Unknown / multistate / federal'), 'agency_labels'].sum())
display(Markdown(f"The state breakdown assigns labels only when a state is stated unambiguously in the agency label. It includes **{unknown_agencies} labels** in the unknown, multistate, or federal bucket. Counts are searches by agencies labeled with a state, not searches targeting that state."))''')
c(r'''show('michigan_agency_ranking', ['org_name', 'search_rows', 'county_group'], limit=25)
show('michigan_county_examples')''')
md("County detail is intentionally limited to a small explicit set of clearly Oakland County-labeled agencies. Other Michigan labels remain unclassified by county; they are not automatically treated as outside Oakland County. No county-wide comparison is inferred from this partial list.")

md("### How are agencies approved?")
c(r'''display(Markdown("""The July 22 settings event records these observed configuration values for Novi’s network:

- Automatic approval enabled for requests within **500 miles** and within **Michigan**.
- Discoverability enabled within **50 miles**, within **Michigan**, and **nationwide**.
- Automatic permissions listed as **Search, Alerts, Analytics**.

This is one captured settings state, not a history of every configuration or a statement that each current snapshot relationship was auto-approved under these rules."""))
figure(approvals_chart(tables['share_actors']), 'story_share_approvals')
show('share_actors', limit=40)
show('event_types', limit=40)''')
md("The event file covers March 30–September 28, 2026. It records 196 network-share creations: 104 by the exact actor label `Auto-approved` and 92 by a named actor. A named actor does not prove manual case-by-case review. The file records 23 delete events on the Novi network; actor names are present, but the export does not identify the initiating agency. These event counts are not a current agency count. The supplied files do not provide a complete set of share requests or denials, so no denial rate can be calculated.")
c(r'''show('settings_and_review_events', ['timestamp', 'user', 'event_type', 'entity_type', 'entity_details'], limit=30)''')
md("A September 3 organization event records Novi’s case-number setting changing from Optional to Required. It is a recorded Novi settings change; it does not establish a system-wide Flock change. There is no comparable September Novi organization audit in the supplied data to measure the change’s effect.")
c(r'''if INCLUDE_COMMENTARY:
    creates = tables['share_actors']
    auto = int(creates.loc[(creates.event_type == 'create') & (creates.actor == 'Auto-approved'), 'rows'].sum())
    total = int(creates.loc[creates.event_type == 'create', 'rows'].sum())
    display(Markdown(f"""### Draft commentary

The event log documents broad automatic-approval and discoverability settings. Of {total:,} recorded share creations, {auto:,} are attributed to automatic approval, while the other events are attributed to named actors whose review steps are not documented here. This leaves important questions about how access decisions and later removals are reviewed."""))''')

md("### Agencies with reports in the IJ ALPR abuse database")
md("The IJ database contains reported incidents, not Flock audit events. The linkage below uses only accepted department matches also present in Novi’s October 5 outward-sharing snapshot. It does not show that the reported conduct involved Novi, Novi’s cameras, or any of the searches counted here.")
c(r'''show('misuse_sharing_snapshot_coverage')
show('misuse_shared_agency_summary')
show('misuse_shared_agency_detail', ['organization_name', 'matched_department', 'misuse_incident_rows', 'misuse_source_urls', 'august_search_rows'], limit=50)
misuse = tables['misuse_shared_agency_summary'].set_index('relationship_group').loc['Novi sharing outward']
outward = tables['ice_287g_sharing_summary'].set_index('population').loc['Novi sharing outward']
outside = int(tables['matched_groups'].set_index('population').loc['Outside network audit', 'rows'])
display(Markdown(f"Among **{int(outward.agency_rows):,} outward-sharing agency labels** in the October 5 snapshot, **{int(misuse.agencies_with_accepted_incidents):,} ({misuse.agencies_with_accepted_incidents/outward.agency_rows:.1%})** have accepted IJ incident matches. Those agencies account for **{int(misuse.august_search_rows):,} of {outside:,}** August outside network-audit rows ({misuse.august_search_rows/outside:.1%}). The searches are each agency’s total recorded search volume, not searches connected to its reported incident."))''')
c(r'''if INCLUDE_COMMENTARY:
    display(Markdown("""### Draft commentary

The incident reports are a reason to ask how access is monitored, but the match does not show that any incident occurred in Novi’s system. I would ask the Police Department how it evaluates outside agencies before sharing and whether reported misuse changes an agency’s access."""))''')

md("### Immigration-related searches and ICE 287(g) relationships")
md("""Immigration-related counts are based on the stated reason field and are presented only here. “Immigration” in a reason is a declared search purpose. It does not establish a returned result, federal participation, legal authority, or that a search was directed by ICE.

The ICE roster was downloaded October 20, 2026, and is a later snapshot. Name matching is conservative and state-aware. A roster match or agreement signing date does not prove that the agreement was active for a specific search or that a particular search used 287(g) authority.""")
c(r'''show('immigration_categories')
show('immigration_agencies', limit=20)
show('federal_name_matches', limit=30)
show('federal_reason_leads', ['org_name', 'reason', 'case_status', 'source_record'], limit=20)
show('ice_287g_sharing_summary')
show('ice_287g_search_summary')
figure(agreement_chart(tables), 'story_287g_linkage')''')
md("In August, 104 outside rows explicitly contain an immigration-related reason: 38 labeled civil/administrative and 66 labeled criminal. Eighty-four of the 104 are from agencies matched to a roster entry whose listed agreement was signed on or before the search date. Separately, the 287(g) tables show agencies and search volume matched to the later roster. Unmatched and ambiguous names remain excluded rather than counted as nonparticipants. See the crosswalk and search-level records in the exports.")
c(r'''show('ice_287g_immigration_detail', ['period', 'org_name', 'reason', 'match_status', 'signed_by_search', 'source_record'], limit=30)
show('ice_287g_review_candidates', ['org_name', 'candidate_name', 'candidate_score'], limit=20)''')
md("The reported-agency match uses names and states, not an official shared identifier. The October roster may omit agencies that left before capture. A reason match is not a verified federal search. The “487(g)” wording in the original outline is corrected to **287(g)**.")
c(r'''if INCLUDE_COMMENTARY:
    imm = tables['immigration_categories'].iloc[0]
    display(Markdown(f"""### Draft commentary

The records show {int(imm.immigration_rows)} outside searches labeled with an immigration-related reason, including searches by agencies listed in the 287(g) roster. That is enough to warrant a clear public explanation of what information sharing permits and how Novi reviews these searches. The roster linkage does not establish that ICE received information or that an individual search was conducted under 287(g) authority."""))''')

md("## Novi search documentation and Directive 581")
md("""Novi Police Directive 581, *Flock Safety Camera System* ([local PDF](../data/novi/Novi_PD_Directive_581_Flock_Safety_Camera_System_2026-01-14.pdf)), displays dates July 24, 2023 and January 14, 2026. Section V.D requires an offense type, a CFS/CR number when available, and a brief reason when no such number is available. Sections V.B and VII.A allow audits; they do not by themselves establish a routine audit schedule or prove that review occurred.

Flock’s product description presents Offense Type as a required NIBRS-based dropdown and Search Reason as a separate optional field for additional detail, with a reason required when “Other” is selected. Novi’s exported `Reason` values suggest that a standardized offense type appears before the first ` - ` and free text after it. This is the best-supported inference from the product description and exported values, not a confirmed schema mapping.""")
c(r'''figure(documentation(tables), 'story_directive_documentation')
show('novi_documentation')
show('novi_documentation_detail', ['id', 'search_at_local', 'reason', 'case', 'case_status', 'has_reason_suffix', 'source_record'], limit=20)
show('novi_user_summary', limit=30)
display(tables['policy_provenance'])''')
md("The full available Novi organization export has 834 rows: 194 have blank case fields, 640 have populated fields, and none should be assumed valid without checking. Of the blank-case rows, 15 have nonempty text following the first ` - ` and 179 do not. That delimiter-based measure is only a structural proxy; it does not determine whether a CFS/CR number was available, whether the reason was adequate, or whether the directive was followed.\n\nA September 3 organization event records Novi’s case-number setting changing from Optional to Required. It is a recorded Novi settings change; it does not establish a system-wide Flock change. There is no comparable September Novi organization audit in the supplied data to measure the change’s effect.\n\nThe available records are not enough to conclude that Novi generally complies with Directive 581. They show some documentation patterns, but do not establish whether a CFS/CR was available or whether a free-text reason met the policy. The September 3 setting change is a policy-relevant event, but the supplied data have no later Novi audit with which to assess its effect.")
c(r'''if INCLUDE_COMMENTARY:
    blank = int(tables['novi_documentation_detail'].case_status.eq('Blank').sum())
    total = len(tables['novi_documentation_detail'])
    display(Markdown(f"""### Draft commentary

Blank case fields in {blank:,} of {total:,} exported Novi searches raise a documentation question under Directive 581. Because the directive makes the case number conditional on availability, and the export does not tell us whether one was available, I would ask for the underlying case/CFS linkage and the platform field definitions before calling any record a violation."""))''')

c(r'''if INCLUDE_COMMENTARY:
    display(Markdown("""## Conclusion and asks

### Draft commentary for owner review

I would ask Novi Police to provide:

1. The current sharing, discoverability, and automatic-approval settings, plus the agencies that currently have access to Novi’s network.
2. Approval, denial, and deletion records that identify which organization initiated each action and how individual review is documented.
3. The process and schedule for auditing searches by outside agencies, including how immigration-purpose searches are handled.
4. Flock’s field definitions for Offense Type, Search Reason, and Case Number in the export used by Novi, plus the CFS/CR linkage needed to assess Directive 581.
5. The September Novi organization audit, if available, to assess activity after the September 3 case-number setting change."""))''')

md("## Appendix: methods, sources, and FAQ")
md("### Scope and data checks")
md("""- Primary comparison: August 1–27, 2026, America/Detroit. Novi count comes from the organization audit; outside count comes from the August network audit.
- The organization export contains 834 Novi rows; 832 fall in the matched period. Its later-period coverage is incomplete, so August 28–31 are not inferred as zero.
- There are 821 shared Novi IDs between the organization audit and Novi-attributed network rows, plus 11 organization-only IDs. Shared IDs can differ in non-key fields; see the reconciliation tables.
- The August and September network exports overlap on August 31. They are not concatenated. The September analysis is a separate equal-duration comparison, not a causal before/after estimate.
- Exact exported agency labels are the basic counting unit. State is classified only when unambiguous label evidence exists. Oakland County examples use an explicit list in `flock/story.py`; all other Michigan labels remain county-unclassified.
- The 287(g) and IJ linkages are independent. Roster signing dates are evidence in the later roster, not proof of continuous participation.
- Confidence values are review scores under a provisional workflow, not calibrated probabilities.
- The source manifest records each CSV’s bytes, SHA-256, row count, and source URL. The directive PDF has a separate byte/hash record below.""")
c(r'''show('audit_quality', limit=20)
show('source_manifest')
show('policy_provenance')
show('cross_log_reconciliation', limit=20)
show('reconciliation_field_differences')
show('network_file_overlap')
show('document_claims', limit=30)
print('Source-quality, group-total, geography, and article-count reconciliation checks passed.')''')

md("### Frequently asked questions")
md("""**What does a network-audit row mean?** A search was recorded involving Novi’s shared Flock network. Each such search is surveillance, regardless of whether it returned a result. The supplied logs do not show results/hits or the precise person or vehicle targeted.

**Why do the Novi and outside counts use different audit files?** The organization audit describes searches run by Novi users; the network audit describes searches involving the shared network. The row totals are comparable over the selected date window, but they are not identical populations.

**Does a 287(g) roster match mean ICE searched or received data?** No. It indicates an agency name matched a roster entry, subject to the stated date and name-matching limits. It does not identify who directed a search or received information.

**Does an IJ match mean an agency misused Novi’s system?** No. It means an accepted department match to a report in the IJ database also appears in Novi’s later outward-sharing snapshot. The incident and the August searches are not linked.

**How does the exported `Reason` field likely map to Flock’s fields?** Flock describes Offense Type as a standardized required category and Search Reason as optional added detail. Novi values such as `Larceny/Theft Offenses - Parents Vehicle (possibly used for LFA)` suggest the category precedes the first ` - ` and free text follows it. This is an inference, not a confirmed export schema. The suffix count is a text-structure proxy, not a measure of adequate explanations.

**Do blank case fields prove violations of Directive 581?** No. Section V.D requires a CFS/CR number when available. The export does not establish availability, validity, or whether a reason meets the directive’s requirement.

**Can the event log tell us how many requests were denied?** No complete request/denial history is present in the supplied exports. The creation and deletion events do not provide a denial rate.""")

md("### Article list: accepted IJ incident matches in the outward-sharing snapshot")
md("The table has one row per accepted department match and includes all accepted source article URLs for those agencies. It is not evidence that an article concerns Novi or that the reported incident involved one of the August searches. The full table is also saved as `agency_article_appendix.tsv`.")
c(r'''article_table = tables['agency_article_appendix'].to_html(index=False, escape=False, render_links=False)
display(HTML('<div style="overflow-x:auto">' + article_table + '</div>'))''')

md("### Detailed exports and reproduction")
md("""`EXPORTS.md` identifies the report and article-list outputs, then groups the optional supporting files by purpose. The notebook writes analytical TSVs, figures, source fingerprints, SQL, and runtime details under `../exports/novi-analysis/`. The prepared misuse article workflow is documented in `MISUSE_ARTICLE_REVIEW.md`; the notebook imports its TSVs and does not rerun article review.

Source records are parsed CSV record numbers (header = 1), not physical line numbers. Original text, including masked fields, is preserved in detailed exports; import identifiers as text in spreadsheets. No data is published or written to Drive.""")
c(r'''con.close()
print(f"Outputs written to {output_dir}")''')

nb = nbf.v4.new_notebook(cells=cells)
nb.metadata.kernelspec = {"display_name": "Python (FlockData code .venv)", "language": "python", "name": "flockdata"}
nb.metadata.language_info = {"name": "python"}
nb.metadata["papermill"] = {"parameters": {"INCLUDE_COMMENTARY": True}}
for cell in nb.cells:
    if cell.cell_type == "code" and "figure(" in cell.source:
        cell.metadata["alt"] = "Chart values and scope are described in the adjacent notebook text and exported tables."
nbf.validate(nb)
nbf.write(nb, path)
print(f"Wrote {path} ({len(cells)} cells)")
