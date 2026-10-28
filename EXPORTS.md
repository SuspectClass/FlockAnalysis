# Novi analysis export reference

All outputs are generated under `../exports/novi-analysis/` by
`novi_flock_data_analysis.ipynb`. The original five CSVs remain unchanged in
`../data/novi/`; split copies are excluded. Rerunning replaces generated files
with the same names. No data is published or written back to Drive.

## Common definitions

- **Primary window:** August 1–27, 2026 inclusive, using America/Detroit dates;
  SQL uses `date >= 2026-08-01 AND date < 2026-08-28`.
- **Novi primary population:** Organization Audit rows with exact
  `Org Name = 'Novi MI PD'` in the primary window.
- **Outside primary population:** August Network Audit rows in that window
  with a nonblank organization name other than the exact Novi label. Missing
  organization names fail a quality gate rather than being called outside.
- **Counting grain:** one parsed CSV search-event row. IDs are checked for
  uniqueness within each file. Counts never multiply by networks searched.
  No audit rows are silently deduplicated.
- **September supplement:** September Network Audit, Detroit dates September
  1–27 inclusive. It is not mixed with August rows. Equal duration does not
  imply equivalent weekday mix, permissions, or export coverage.
- **Full organization export:** all Novi rows in the supplied organization
  CSV, including the two observed August 28 rows. Documentation and Novi
  immigration details use this population, not just the primary window.
- **Source record:** parsed CSV record number, header = 1. Embedded newlines
  mean this is not a physical line number. `source_file` plus `source_record`
  locate original records without exposing unnecessary fields in each extract.
- **Search timestamp:** original `search_time` remains unchanged;
  `search_at_utc` is explicitly parsed UTC; `search_at_local` is a wall-clock
  Detroit timestamp without an offset; `local_date` is its calendar date.
  Event timestamps are ISO-8601 UTC and converted the same way.
- **Case status:** `Blank` = null/whitespace; `Masked` = only asterisks after
  trimming; `Populated` = anything else. Populated does not mean valid.
- **Missing values:** blank TSV cells are missing, not zero. Text IDs and case
  values should be imported as text in spreadsheets. Original text is retained;
  do not enable formula evaluation for raw text fields when importing.
- **Exact names/reasons:** grouping preserves case and whitespace. These are
  source labels, not consolidated agencies or validated offense categories.
- **Purpose vs outcome:** reason labels do not establish hits, targeting,
  federal participation, legal authority, misconduct, or downstream disclosure.

## Main tables

| File | One row represents | Selection and meaning |
|---|---|---|
| source_manifest.tsv | One input file | Byte count, SHA-256, parsed row count, Drive source link; exact input identity. |
| audit_quality.tsv | One audit file | Total rows, distinct/missing/repeated IDs, exact duplicate rows, parsing failures, invalid network counts, missing agencies/reasons, padded names, observed first/last Detroit timestamps. Repeated-ID rows count excess occurrences; exact duplicates compare original source columns. |
| matched_groups.tsv | One defined population | Primary Novi, primary outside, or unknown network organization; rows, distinct IDs, and exact organization labels. |
| daily_activity.tsv | One source / agency group / observed date | Counts for each file separately. Missing dates are not manufactured as zeros. Do not sum August and September files on August 31. |
| cross_log_reconciliation.tsv | One Novi search ID | Full outer join of primary Novi organization rows and primary network rows attributed to Novi. IDs must be unique first. Match status distinguishes one-sided IDs and identical/differing source fields. Source records locate each side. |
| reconciliation_field_differences.tsv | One compared field | Number of shared IDs and number with null-safe differing values. Comparisons include names, plates, cases, filters, reason, time, search type, scope, time frame, text prompt, moderation and organization. |
| outside_agencies.tsv | One exact outside organization label | Primary row count, percent of all outside rows, distinct exported user-name strings, immigration-reason rows. Masked user names cannot support a unique-person count. |
| agency_name_sensitivity.tsv | One primary cohort | Exact, trimmed, and lowercase-trimmed distinct-name counts, plus number of padded-name rows. No entity resolution is implied. |
| agency_name_variants.tsv | One lowercase-trimmed name with multiple originals | Original variants and row count; empty when no variants merge. |
| outside_reasons.tsv | One exact Reason value | Primary outside rows and percent of primary outside rows. Multi-offense values are not split. |
| search_types.tsv | One population / exact search-type label | Primary Novi and primary outside counts, with mobile variants retained. |
| network_scope.tsv | One primary population | Minimum, median, 90th percentile and maximum reported networks searched. These are per-search scope statistics, not counts of local cameras. |
| immigration_detail.tsv | One matching search row | Full organization-export Novi rows or primary outside rows with case-insensitive `immigration` in Reason. Population column distinguishes scopes; original reason, case, name, source location and timestamps retained. Literal civil/criminal category flags may in principle overlap; the notebook checks before plotting. |
| immigration_categories.tsv | One primary outside cohort | Immigration-substring total, literal civil/criminal counts, category overlap, distinct agencies, civil blank/masked case counts. |
| immigration_agencies.tsv | One primary outside agency with immigration reasons | Total immigration-substring rows, civil/criminal counts, blank/masked case counts across that agency's immigration rows. |
| federal_name_matches.tsv | One matching primary outside label | Case-insensitive ICE/CBP/DHS tokens or immigration, customs-and-border, homeland-security phrases. An empty result does not establish absence of indirect access. |
| federal_reason_leads.tsv | One primary outside row with a standalone ICE/CBP/DHS/HSI token | Screening leads only; ambiguous uses require review. Not a verified total of federal searches. |
| novi_documentation.tsv | One case-status / reason-structure combination | Full Novi organization export. Reason structure distinguishes blank, nonempty text after first ` - `, or no such text. Proxy only, not a policy classification. |
| novi_documentation_detail.tsv | One full-export Novi search | Source-linked fields and `has_reason_suffix` structural proxy. No adjudication of case validity or adequate explanation. |
| novi_user_summary.tsv | One exact exported Novi user-name string | Full organization export: total rows, blank cases, immigration reasons. Not a misconduct ranking or verified identity crosswalk. |
| event_quality.tsv | One event-log file | Total rows, unique/missing event IDs, parse failures, observed local timestamp endpoints. |
| event_types.tsv | One entity type / event type | All event rows. Share requests remain distinct from network-share creation. |
| share_actors.tsv | One networkShare action / recorded actor | Full event log; creates and deletes separately. Actor affiliation is not inferred. |
| share_months.tsv | One observed month / action / actor class | `Auto-approved` exact label vs named actor. No starting share balance is known; creates minus deletes is not a historical access count. |
| share_event_detail.tsv | One networkShare event | Original details retained, with first-colon parsed network name, recipient organization, and permissions for inspection. |
| settings_and_review_events.tsv | One organization, networkShareSettings, or organizationAudit event | Original details, actor, timestamps, IDs and source records; includes settings and audit-status changes. Does not prove review quality. |
| snapshot_quality.tsv | One October snapshot | Row count, exact and lowercase-trimmed organization counts, missing-name count. |
| sharing_snapshot.tsv | One original snapshot row | Original organization and both network-list cells, source record, incoming/outgoing boolean flags based on nonblank fields. Does not split multi-network lists. |
| snapshot_directions.tsv | One sharing-direction category | Organization rows with incoming, outgoing, both, or neither populated field, at snapshot date only. |
| snapshot_name_matches.tsv | One matching snapshot organization | Same explicit federal-name screening rule as above, applied independently to the later snapshot. |
| network_file_overlap.tsv | One pair of full network exports | Shared IDs, timestamp/agency/reason conflicts, and overlapping dates. No combined history is constructed or silently deduplicated. |
| network_period_comparison.tsv | One 27-day monthly window | Outside row count, exact agency labels, immigration-reason count; August and September kept separate. |
| document_claims.tsv | One selected numeric Google-document claim | Prior value, recomputed value, difference, and match status. Does not validate every sentence, agency affiliation, legal assertion, or editorial conclusion. |

## ICE 287(g) roster linkage

`ice_287g_roster.tsv` is the complete `Sheet1` dataframe from
`data/novi/ParticipatingAgencies10202026pm.xlsx`, with worksheet row numbers,
parsed `signed_date`, normalized linkage keys, and MOA/addendum hyperlinks where
present. `ice_287g_provenance.tsv` records the workbook SHA-256, byte size,
source URLs, and filesystem mtime supplied as the download capture time.

The linkage requires a state and normalized agency-name match. It standardizes
common PD/SO, department, county, township, punctuation, and Saint variants,
plus three reviewed spelling aliases. Fuzzy candidates are retained in
`ice_287g_review_candidates.tsv` and excluded from totals. Multiple 287(g)
models for one agency remain multiple roster rows but never multiply a sharing
relationship or search row.

`ice_287g_sharing_summary.tsv` counts roster matches among the October 5
snapshot, with outward sharing separated from incoming-only relationships.
`ice_287g_search_summary.tsv` counts outside network-audit rows for the August
1–27 and supplemental periods. `roster_matched` means an agency label matches
the downloaded roster; `signed_by_search`/`signed_by_snapshot` additionally
require a listed signing date on or before the observation date. The
immigration columns count rows whose exported `Reason` contains `immigration`,
case-insensitive. These are recorded relationships and purposes, not evidence
of direct ICE access, returned hits, or disclosure to ICE.

`SCHEMAS.md` lists every actual exported column and runtime data type. `queries.sql`
retains the named analysis queries. Preparation, quality checks and reconciliation
SQL are also inspectable in `flock/rigor.py`; selection queries are in
`flock/study.py`. The independent CSV recount is in `flock/independent.py`.

## Figures and narrative

PNG figures correspond to notebook figures: August daily coverage, top outside
agencies, exact reasons, immigration categories by agency, Novi documentation,
share-creation actors, snapshot directions, and equal-duration network periods.
All bar axes start at zero. The daily figure explicitly uses independent
vertical scales and shades excluded endpoint dates.

`FINDINGS.md` summarizes computed results and evidence limits. `run_manifest.json`
records execution time, date-window definitions, package versions, source-code
hashes, and the independent standard-library CSV recount. Source-file hashes are
in `source_manifest.tsv`. These are descriptive analyses of the supplied exports,
not population estimates with sampling confidence intervals.
