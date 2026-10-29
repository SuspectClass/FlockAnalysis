"""Build the analysis notebook. --replace backs up the previous notebook first."""
from pathlib import Path
from datetime import datetime
import argparse
import shutil
import nbformat as nbf

parser=argparse.ArgumentParser()
parser.add_argument('--replace',action='store_true')
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
path=root/'novi_flock_data_analysis.ipynb'
if path.exists():
    if not args.replace:
        raise SystemExit('Notebook exists; use --replace to back it up and rebuild.')
    backup=root/'tmp'/'notebook-backups'
    backup.mkdir(parents=True,exist_ok=True)
    shutil.copy2(path,backup/f'novi_flock_data_analysis_{datetime.now():%Y%m%d_%H%M%S}.ipynb')
md,code=nbf.v4.new_markdown_cell,nbf.v4.new_code_cell
cells=[]
def m(text): cells.append(md(text))
def c(text): cells.append(code(text))
m('''# Novi Flock audit analysis

Reproducible analysis of the five full local exports: organization searches, August and September network searches, administrative events, and the October sharing snapshot. This notebook follows the DeportationData workflow: reusable Python helpers, inspectable calculations, figures, and documented TSV exports.

**Primary comparison:** August 1–27, 2026, inclusive, in America/Detroit. **Supplement:** September 1–27 network activity. The [prior Google document](https://docs.google.com/document/d/1yndDCXsbwjGoai9rYCRNW-Eo-nEMuo8hhHnzxsOyH6U/edit) supplies claims to test, not ground truth.

Run all cells in order using **Python (FlockData code .venv)**. The run writes tables, figures, provenance, and a findings summary into `../exports/novi-analysis/`.''')
m('''## Setup and reproducible inputs

The study reads original CSVs without editing them. SQL tables retain raw text plus parsed UTC timestamps, Detroit dates, source filenames, and CSV record numbers. Quoted multiline fields are handled by the CSV parser. Each audit row counts once; `Total Networks Searched` is never used as a multiplier. Names and identifiers are not inferred from masked values.''')
c('''from pathlib import Path
import sys
code_dir = Path.cwd() if (Path.cwd() / 'flock').is_dir() else Path.cwd() / 'code'
if str(code_dir) not in sys.path:
    sys.path.insert(0, str(code_dir))
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
from flock import get_db, query
from flock.config import EXPORTS_DIR
from flock.rigor import prepare
from flock.study import analyze, document_claims
from flock.agreements import analyze_agreements, agreement_findings
from flock.misuse import misuse_findings
from flock.independent import recount
from flock.delivery import summary, write_outputs
from flock.plots import style, bars, daily, immigration, documentation, agreement_chart

pd.set_option('display.max_columns', 20)
pd.set_option('display.max_colwidth', 90)
pd.set_option('display.width', 140)
style()
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

def show(name, columns=None, limit=12):
    frame = tables[name]
    display((frame[columns] if columns else frame).head(limit))
    if len(frame) > limit:
        print(f'Showing {limit:,} of {len(frame):,} rows; full table is exported as {name}.tsv.')

def figure(fig, name):
    fig.savefig(EXPORTS_DIR / (name + '.png'), bbox_inches='tight')
    plt.show()
    plt.close(fig)

con = get_db()
prepare(con)  # Fixed primary window: 2026-08-01 <= Detroit date < 2026-08-28.
tables, sql = analyze(con)
tables['document_claims'] = document_claims(tables)
ice_287g_agreements = analyze_agreements(con, tables)
misuse_table_names = ['misuse_reports', 'misuse_provenance', 'misuse_crosswalk', 'misuse_article_review',
                      'misuse_reports_joined', 'misuse_quality_flags', 'misuse_quality_summary',
                      'misuse_match_summary', 'misuse_type_summary', 'misuse_location_summary',
                      'misuse_shared_agency_detail', 'misuse_shared_agency_summary',
                      'misuse_sharing_snapshot_coverage']
for name in misuse_table_names:
    tables[name] = pd.read_csv(EXPORTS_DIR / f'{name}.tsv', sep='\\t')
misuse_reports = tables['misuse_reports']
print('Loaded five CSV sources, the ICE agreement workbook, and prepared IJ misuse-report TSVs; computed study tables.')''')
m('## Summary')
c("display(Markdown(summary(tables)))")
m('''## 1. Context, counting rules, and limitations

- The primary comparison uses Novi-attributed organization-audit rows and non-Novi network-audit rows over the same Detroit dates. Unknown organization names are checked separately and stop the run if present.
- August 28 is excluded from the primary comparison because the organization export ends that afternoon; August 29–31 are absent from that export. Observed endpoints do not prove full collection coverage on earlier dates.
- Source rows and distinct IDs are both counted. Missing IDs, repeated IDs, invalid timestamps, and unknown organizations stop interpretation rather than being silently dropped. Original audit records are not deduplicated or imputed.
- The September comparison uses the same 27-day duration, but weekday mix, agency participation, sharing configuration, and export coverage may differ. It is descriptive, not a causal policy evaluation.
- Exact agency names are retained for comparability with the Google document. Trimming/case-folding are a sensitivity check, not an agency identity crosswalk.
- A recorded search does not establish a Novi-specific target, returned camera image, vehicle identity, federal involvement, legality, or subsequent use of information. The available records have no results/hits field.
- All metrics describe supplied administrative exports. Sampling confidence intervals would not account for the important uncertainty here: what the exports capture and what their fields mean.

The original directive and FOIA response records are not among these local inputs. This notebook assesses documentation patterns and recorded administrative actions; it does not independently adjudicate policy compliance.''')
m('### Source manifest and content fingerprints')
c("show('source_manifest', ['dataset', 'rows', 'bytes', 'source_file'])")
m('SHA-256 fingerprints and Drive source links are retained in `source_manifest.tsv`. These identify the exact input bytes used in the run.')
m('### Audit integrity and coverage')
c("show('audit_quality', ['dataset', 'rows', 'distinct_ids', 'missing_ids', 'repeated_id_rows', 'invalid_timestamps', 'unknown_agency_rows', 'exact_duplicate_rows'])")
c("show('audit_quality', ['dataset', 'first_local', 'last_local', 'blank_reasons', 'invalid_network_scope', 'padded_agency_rows'])")
m('### Daily activity and the incomplete organization-export endpoint')
c("figure(daily(tables), 'august_daily_coverage')")
m('The panels use different vertical scales to show within-source daily patterns. Gray shading marks August 28–31, excluded from the matched comparison. The organization line ends at its last observed date; absent later dates are not filled with zero.')
m('''## 2. Matched August comparison

The numerator and denominator below come from different log types. The ratio is a comparison of recorded row volumes, not a probability that any camera image was accessed.''')
c("show('matched_groups')\ncounts = tables['matched_groups'].set_index('population').rows\noutside = int(counts['Outside network audit'])\nnovi = int(counts['Novi organization audit'])\ndisplay(Markdown(f'**Outside-to-Novi ratio:** {outside:,} / {novi:,} = **{outside / novi:,.2f}:1**. The outside share of these two explicitly defined groups is **{outside / (outside + novi):.4%}**; their sum is not a count of camera hits.'))")
m('### Cross-log reconciliation by search ID')
c("display(tables['cross_log_reconciliation'].groupby('match_status', as_index=False).size())\nshow('reconciliation_field_differences', limit=15)")
c("display(tables['cross_log_reconciliation'].query(\"match_status == 'Organization only'\") [['id', 'organization_source_record', 'search_at_local', 'search_type', 'networks_searched']])")
m('Matching IDs agree on search time, organization, reason, type, time frame, and network scope in this run. Differences in names, license plates, case numbers, and filters are retained in the field comparison; IDs must not be treated as evidence of identical exported content. The unmatched organization rows are not assigned an exclusion cause. Adding Novi rows from both audits would double-count shared IDs.')
m('''## 3. Outside agencies, search types, and reasons

Counts below use the August 1–27 outside-agency cohort. An organization string is an exported label, not necessarily a unique legal entity. Names of individual users are not used to infer employers.''')
c("figure(bars(tables['outside_agencies'], 'org_name', 'rows', 'Top outside agencies · August 1–27, 2026', 'Recorded network-audit rows', limit=10), 'outside_agencies_top10')")
c("show('outside_agencies', ['org_name', 'rows', 'pct_of_outside_rows', 'immigration_reason_rows'], limit=10)\nshow('agency_name_sensitivity')")
c("display(Markdown(f'The top ten account for **{tables[\"outside_agencies\"].head(10).rows.sum() / outside:.2%}** of outside rows. Whitespace occurs in agency labels, but trimming and case-folding do not change the distinct-label count in this cohort. No parent-agency consolidation is assumed.'))")
m('### Search types and the scope of each search')
c("show('search_types', limit=20)\nshow('network_scope')")
m('Search types are shown exactly as exported, including mobile variants. Network scope is a per-row reported number of networks, not a count of Novi cameras or returned results; the number is never summed as search volume.')
m('### Exact reasons entered or selected by users')
c("show('outside_reasons', limit=10)\nfigure(bars(tables['outside_reasons'], 'reason', 'rows', 'Most frequent exact outside search reasons · August 1–27', 'Recorded rows; exact text grouping', limit=8), 'outside_reasons_top8')")
m('Reasons are self-reported/exported text, not independent proof of the underlying purpose. Multi-offense strings remain one group and one row; they are not exploded into additive offense counts. Long labels wrap in the chart; full reason strings remain in the TSV.')
m('''## 4. Immigration-related purposes and federal-name screening

Two distinct tests answer different questions: (1) whether Reason contains `immigration`, case-insensitive; (2) whether an agency name explicitly matches ICE/CBP/DHS tokens or expanded immigration/homeland-security phrases. Civil and criminal category flags use the literal exported category strings. A reason match does not identify who ultimately requested or received information.''')
c("show('immigration_categories')\nassert tables['immigration_categories'].iloc[0].both_categories == 0, 'Overlapping categories need a revised chart.'\nassert tables['immigration_categories'].iloc[0].immigration_rows == tables['immigration_categories'].iloc[0].civil_rows + tables['immigration_categories'].iloc[0].criminal_rows\nfigure(immigration(tables), 'immigration_reasons_by_agency')")
c("show('immigration_agencies', limit=15)\ndisplay(tables['immigration_detail'].loc[tables['immigration_detail'].population.eq('Novi full organization export'), ['id', 'name', 'search_at_local', 'reason', 'case_status', 'networks_searched']])")
m('The Novi rows above use the full available organization export; the outside rows use August 1–27. These are deliberately separate populations. Blank and masked case fields are distinguished. The chart classifies stated reasons; it does not establish camera hits, immigration actions, or unlawful searches.')
c("display(Markdown(f'Agency-name screening found **{len(tables[\"federal_name_matches\"])}** matching outside labels in the primary cohort and **{len(tables[\"snapshot_name_matches\"])}** in the sharing snapshot. There are **{len(tables[\"federal_reason_leads\"]):,}** outside rows with standalone ICE/CBP/DHS/HSI tokens in Reason; these are review leads and may include ambiguous uses, not a verified federal-search total.'))\nshow('federal_name_matches')\nshow('federal_reason_leads', ['org_name', 'reason', 'case_status', 'source_record'], limit=8)")
m('''## 5. Novi search documentation

All available Novi organization-audit rows are included here. Case status distinguishes blank, all-asterisk masked, and populated values. A populated placeholder is not validated as a real case number. The reason-text proxy asks whether nonempty text follows the first ` - ` delimiter; it is not a semantic classification of adequate explanation.''')
c("show('novi_documentation')\nfigure(documentation(tables), 'novi_documentation_patterns')")
m('The prior document describes conditional requirements under Directive 581. Without the original directive, mapping of platform inputs to CSV fields, and case availability, these patterns cannot be converted into violation counts. The September network log is not a replacement for a missing September Novi organization audit.')
m('''## 6. Sharing, settings, and review-related events

Administrative events are a different unit from searches. A share request is not a completed share; a deletion is not a verified Novi-initiated revocation. The actor field identifies a recorded name or automation label, not an independently established employer.''')
c("show('event_quality')\nshow('event_types', limit=20)\nshow('share_actors', limit=30)")
c("creates = tables['share_actors'].query(\"event_type == 'create'\").copy()\nfigure(bars(creates, 'actor', 'rows', 'Recorded network-share creations by actor', 'Creation-event rows · full supplied event-log period'), 'share_creations_by_actor')")
m('### Settings and audit-status evidence, with source record references')
c("for row in tables['settings_and_review_events'].itertuples():\n    display(Markdown(f'**{row.event_at_local} — {row.entity_type} / {row.event_type}**  \\nActor: {row.user}; CSV record: {row.source_record}; event ID: `{row.event_id}`\\n\\n```text\\n{row.entity_details}\\n```'))")
m('These records document settings and audit-status actions. They do not establish the breadth or quality of review. The two archived audit entries and enabling of Audit Assistance should be considered alongside, rather than omitted from, discussion of what oversight evidence is available. External affiliations of deletion actors are not verified here.')
m('### October 5 sharing snapshot')
c("show('snapshot_quality')\nfigure(bars(tables['snapshot_directions'], 'direction', 'organization_rows', 'Sharing directions · October 5 snapshot', 'Organization rows'), 'sharing_snapshot_directions')")
m('An outgoing relationship means the `Networks I’m Sharing` field is populated; incoming means `Networks Shared With Me` is populated. Each row counts once, even if its cell lists multiple networks. The snapshot cannot establish access on a previous search date or reconstruct historical revocations.')
m("""## 6a. Sharing and searches involving ICE 287(g) partner agencies

The dataframe `ice_287g_agreements` contains every row and original column from the supplied workbook, plus worksheet row numbers, parsed signing dates, matching keys, and extracted MOA/addendum hyperlinks. Multiple program models for an agency remain separate roster rows; they never multiply sharing or search counts.

**Sources:** [ICE workbook download](https://www.ice.gov/file-download/download/public/209716), via [ICE 287(g) page](https://www.ice.gov/identify-and-arrest/287g). The local filesystem modification time is recorded as the download capture time, as specified by the data provider; it is not a verified publication timestamp. The filename suggests October 20, whereas capture mtime is October 26. The web tool could not fetch either ICE URL; this analysis uses the local bytes, not a refreshed roster.""")
c("show('ice_287g_provenance')\ndisplay(ice_287g_agreements.head(8))\nprint(f'{len(ice_287g_agreements):,} agreement rows; {ice_287g_agreements[[\"state_code\", \"agency_key\"]].drop_duplicates().shape[0]:,} normalized agency keys.')")
m("""### Linkage and date rules

Matching requires the same state and normalized agency name. Normalization standardizes punctuation, PD/SO, department names, township, county and Saint abbreviations, and leading City/Town/Village of. It preserves police-versus-sheriff distinctions and jurisdiction words such as County and Township. Three explicit aliases expand Missouri State Highway Patrol, SLED and NCSBI. No fuzzy candidate is counted automatically. The full crosswalk preserves original labels, roster row references, models, earliest signed date, and unmatched review candidates. Exact labels remain counting units; multiple labels for the same parent agency are not silently merged. Name-only linkage is not an official agency identifier and can miss aliases or conflate identically named jurisdictions within a state.

Two measures are shown: **roster match** regardless of signing date, and **signed by observation date**, requiring at least one listed model signed on or before the search's Detroit date or October 5 snapshot date. A signing date is not proof of activation, continuity, or that the searching officer was authorized under 287(g). All models are included; a jail/warrant agreement is not assumed to authorize every field activity. The roster is a later observation, so agencies that left the program before capture may be missing.

**Sharing** means a populated outgoing field, including reciprocal relationships. Incoming-only agencies are excluded from the outward headline. **Searches** are outside-agency network-audit rows; **immigration-related** means Reason contains `immigration`, case-insensitive. 'Accepted' here means recorded in the supplied network audit, not independently verified approval, returned hits, or disclosure to ICE.""")
c("display(Markdown(agreement_findings(tables)))")
c("show('ice_287g_sharing_summary')\nshow('ice_287g_search_summary')")
m("The search periods below overlap: full August includes August 1–27, and the full September export includes August 31. Do not add these rows together. September 1–27 is the separate comparable window.")
c("figure(agreement_chart(tables), 'ice_287g_linkage')")
m("### Inspect matched agencies and immigration search records")
c("display(tables['ice_287g_sharing_detail'].query('outgoing and roster_match')[['organization_name', 'roster_agency_names', 'models', 'earliest_signed', 'signed_by_snapshot']].head(12))\nimm287 = tables['ice_287g_immigration_detail'].query(\"period == 'August 1–27'\")\ndisplay(imm287.groupby(['org_name', 'match_status', 'signed_by_search'], dropna=False).size().rename('immigration_rows').reset_index())")
c("show('ice_287g_review_candidates', ['org_name', 'candidate_name', 'candidate_score'], limit=12)")
m("Similarity scores are review aids, not probabilities. Berrien/Berrian and Loudon/Louden are unresolved spelling candidates and excluded. Harris/Harrison and other similar county names illustrate why fuzzy matches cannot be counted automatically. Full per-agency search totals, sharing detail, and immigration row IDs/reasons are exported for inspection. Sharing with a 287(g) partner creates a relationship with an agency participating in ICE's program; these records alone do not establish direct ICE access or an ICE-directed search.")
m('''## 6b. Investigative Journalism ALPR misuse reports

The IJ incident database has `location`, `state`, `summary`, `source_title`, and an article URL, but no structured agency name or shared Flock agency ID. Run `.venv/bin/python scripts/misuse_workflow.py all` from `code/` to refresh candidates and prepare the analysis TSVs. The current provisional rule accepts agent `review_confidence` at or above 0.90; run `.venv/bin/python scripts/misuse_workflow.py prepare --min-agent-confidence 0.90` to apply it. Human reviewer and confidence columns remain available for spot-checks and later reassessment. The notebook only imports the prepared TSVs.

The repeatable per-article review procedure, CSV schemas, and CLI instructions are in [MISUSE_ARTICLE_REVIEW.md](MISUSE_ARTICLE_REVIEW.md).

**Source:** [IJ database of ALPR abuse](https://ij.org/the-ij-database-of-alpr-abuse/). The notebook source is the helper-generated match CSV; its fingerprint and the raw source CSV fingerprint are recorded in `misuse_provenance.tsv`. Incident dates and source quality flags are retained as supplied; this database is not treated as a complete census or as evidence that any incident involved Novi.''')
c("show('misuse_provenance')\nshow('misuse_quality_summary')\nshow('misuse_quality_flags')\nshow('misuse_match_summary')\ndisplay(Markdown(misuse_findings(tables)))")
c("show('misuse_article_review', ['source_title', 'locations', 'candidate_names', 'review_status', 'reviewed_department', 'review_confidence', 'human_reviewer', 'human_confidence', 'review_candidate_check', 'review_basis', 'verified_agency_name', 'original_source_url', 'review_note'], limit=15)")
c("display(tables['misuse_reports_joined'].query(\"matched_department != ''\")[['incident_id', 'location', 'state', 'matched_department', 'review_status', 'review_note', 'roster_match', 'audit_match', 'august_search_rows', 'august_immigration_rows']])")
c("show('misuse_type_summary')\nshow('misuse_location_summary', limit=20)")
c("display(tables['misuse_reports_joined'].query('candidate_department_names.notna()')[['incident_id', 'location', 'state', 'reported_date', 'incident_type', 'summary', 'original_source_url', 'candidate_status', 'candidate_department_names', 'reviewed_department', 'review_confidence', 'review_basis', 'review_candidate_check', 'matched_department', 'roster_candidate', 'audit_candidate', 'august_search_rows', 'august_immigration_rows']].head(20))")
m("Unmatched reports have up to three same-state similarity suggestions in `misuse_crosswalk.tsv`. These scores only prioritize manual review; none are used as a location candidate or join. The imported article queue includes every distinct source URL so repeated incidents from one report can be checked together. The 97 candidate URLs have separate agent recommendations; the other 143 URLs have no location candidate and remain available for manual search. Unique and ambiguous location candidates are provisional until the incident narrative or linked article confirms the department.")
c("show('misuse_reports_joined', ['incident_id', 'location', 'state', 'candidate_status', 'candidate_department_names', 'suggested_department_names', 'suggested_scores', 'matched_department', 'review_status'], limit=20)")
m('The `misuse_reports_joined` table is the inspectable candidate join. `august_search_rows` and `august_immigration_rows` are Flock network-audit counts for a uniquely matching normalized location key, not counts of misuse incidents or proof that the report describes one of those searches. Candidate flags indicate a location/name match only; they do not establish that the article concerns that exact department, that the reported conduct involved a particular Flock account, or that it occurred under delegated ICE authority.')
m('''### Accepted misuse incidents among agencies in the October 5 sharing snapshot

This is an independent linkage to the sharing snapshot, not part of the 287(g) analysis. It uses only accepted `matched_department` values and joins on normalized state and agency name. August search totals are each affected agency's full outside-audit row counts, counted once per agency; they are not asserted to be searches connected to the reported incidents. Snapshot presence does not establish that a sharing relationship existed on an incident date.''')
c("show('misuse_sharing_snapshot_coverage')\nshow('misuse_shared_agency_summary')\nshow('misuse_shared_agency_detail', ['organization_name', 'networks_i_m_sharing', 'networks_shared_with_me', 'matched_department', 'misuse_incident_rows', 'misuse_source_urls', 'august_search_rows', 'august_immigration_rows'], limit=30)")
m('The summary separates all snapshot relationships, outward sharing by Novi, inward sharing with Novi, and two-way relationships. Incident counts are distinct supplied incident IDs; article counts are distinct source URLs, and search counts come from the August outside network-audit export. Department names and normalized keys are preserved in the detail TSV for checking the linkage.')
m('''## 7. September extension and overlapping exports

August and September exports overlap on August 31. The supplemental comparison avoids that overlap by comparing August 1–27 with September 1–27. The full-file overlap check is retained so later combined analyses cannot silently add both copies.''')
c("show('network_file_overlap')\nshow('network_period_comparison')\nfigure(bars(tables['network_period_comparison'], 'period', 'outside_rows', 'Outside network-audit rows · equal 27-day windows', 'Recorded rows; different months and possible sharing coverage'), 'network_period_comparison')")
c("p = tables['network_period_comparison'].set_index('period')\ndisplay(Markdown(f'September has **{p.loc[\"September 1–27\", \"outside_rows\"] / p.loc[\"August 1–27\", \"outside_rows\"] - 1:+.1%}** recorded outside rows relative to August. This is an observed difference in the supplied exports, not an estimated effect of the September settings changes.'))")
m('''## 8. Reproduction and independent validation

The table below tests selected numeric statements against values computed from the CSVs. A match does not validate an editorial or legal conclusion. A second implementation uses Python’s standard CSV parser and datetime/zoneinfo, independently of DuckDB, to recount the main August populations.''')
c("show('document_claims', limit=30)")
c('''independent = recount()
assert independent['organization_audit']['all_rows'] == len(tables['novi_documentation_detail'])
assert independent['organization_audit']['novi_rows'] == novi
assert independent['network_august']['outside_rows'] == outside
assert independent['network_august']['outside_organizations'] == len(tables['outside_agencies'])
assert independent['network_august']['immigration_rows'] == tables['immigration_categories'].iloc[0].immigration_rows
assert tables['outside_agencies'].rows.sum() == outside
assert tables['outside_reasons'].rows.sum() == outside
assert tables['sharing_snapshot'].shape[0] == tables['snapshot_directions'].organization_rows.sum()
display(pd.DataFrame(independent).T)
print('Independent primary recount and additive reconciliations passed.')''')
m('''## 9. Exports and next evidence needed

The run produces TSVs, PNG figures, `FINDINGS.md`, `queries.sql`, `SCHEMAS.md`, and `run_manifest.json`. `code/EXPORTS.md` explains populations, joins, field meanings, and selection rules. TSVs preserve original text (including masked fields); import identifiers as text in a spreadsheet. `source_record` is a parsed CSV record number with the header counted as record 1, not a physical text line.

To assess policy compliance or historical access more firmly, obtain the original policy and applicable versions, original FOIA dispositions, platform field definitions, historical sharing permissions, and a September organization audit. Search-result/hit records and downstream-disclosure records would be required to answer what information was returned or transferred.''')
c("output_dir = write_outputs(tables, sql, independent)\nprint(f'Wrote {len(tables)} TSV tables and supporting evidence to {output_dir}')")
m('## Cleanup')
c('con.close()')
nb=nbf.v4.new_notebook(cells=cells)
nb.metadata.kernelspec={'display_name':'Python (FlockData code .venv)','language':'python','name':'flockdata'}
nb.metadata.language_info={'name':'python'}
for cell in nb.cells:
    if cell.cell_type == 'code' and 'figure(' in cell.source and 'def figure' not in cell.source:
        cell.metadata['alt'] = 'Novi audit analysis figure. The adjacent notebook table and interpretation provide the values, population, and limitations.'
nbf.validate(nb)
nbf.write(nb,path)
print(f'Wrote {path} ({len(cells)} cells)')
