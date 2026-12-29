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
#     display_name: .venv
#     language: python
#     name: python3
# ---

# %% [markdown] tags=["per-city"]
# % Immigration-Related Searches of Novi's Flock Data

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# % {LOCALITY_NAME} Immigration Enforcement: Data and Methods Guide
#
# This guide accompanies the report on immigration-related searches of {LOCALITY_NAME}'s Flock data.

# %% [markdown] tags=["report_internal"]
# # Internal: Notebook Setup

# %% tags=["parameters"]
# This report has no separate commentary or reproducibility section; every report notebook takes these names.
INCLUDE_COMMENTARY = True
REPRODUCE_PUBLICATION = ''
INPUT_DIR = '../data'
OUTPUT_DIR = '../exports/novi-immigration-report'
TEMPLATE_NOTEBOOK_PATH = ''

# %% tags=["report-declaration", "report_internal"]
REPORT_STEM = 'Novi_Immigration_Enforcement'
# The matching rows in the Flock Network Audit Log's own layout, and why each one matched.
EXTRA_REPORT_FILES = ('immigration_related_rows.csv', 'immigration_related_rows_matches.csv',
                      'immigration_search_agencies.tsv')

# %% tags=["report_internal"]
from pathlib import Path

import matplotlib.pyplot as plt
import nbformat
import pandas as pd
from IPython.display import display

from flock.config import BASE_DIR, CODE_DIR, PROJECT_ROOT
from flock.db import get_db, query
from flock.delivery import write_outputs
from flock.ice_roster import (ALIASES_FILE as ROSTER_ALIASES_FILE, ROSTER as DEFAULT_ROSTER,
                              SOURCES_FILE as ROSTER_SOURCES_FILE, crosswalk, load_287g_agencies, load_aliases)
from flock.immigration import TAG_COLUMNS, read_log_header, sql_condition, tag_rows, write_log_subset
from civic_notebook_tools.provenance.input_files import InputFiles
from flock.plots import BLUE, FigureManager, style
from flock.report_display import ReportDisplay, report_markdown
from flock.report_export import InteractiveReport, data_methods_markdown, preview_deferred_markdown
from flock.rigor import prepare, quality, require_claim
from flock.sources import discover
from flock.story import notebook_markdown_template

# The folder under INPUT_DIR holding this locality's records.
LOCALITY_DIR = 'novi'
LOCALITY_NAME = 'Novi'
LOCAL_AGENCY_LABEL = 'Novi MI PD'
STUDY_TIMEZONE = 'America/Detroit'
# When the ICE list of 287(g) agreements was downloaded.
GUIDE_ICE_CAPTURE = 'October 20, 2026'
# The two windows the exports are filed under (ends are exclusive). The report covers every row in both network exports.
STUDY_START = '2026-08-01'
STUDY_END = '2026-08-28'
SUPPLEMENTAL_START = '2026-09-01'
SUPPLEMENTAL_END = '2026-09-28'

NOTEBOOK_PATH = (Path(TEMPLATE_NOTEBOOK_PATH) if TEMPLATE_NOTEBOOK_PATH
                 else CODE_DIR / 'novi_immigration_flock_data_analysis.ipynb')
interactive_report = InteractiveReport(NOTEBOOK_PATH)
report_display = ReportDisplay()
style()

INPUT_ROOT = Path(INPUT_DIR).expanduser()
if not INPUT_ROOT.is_absolute():
    INPUT_ROOT = (PROJECT_ROOT / INPUT_ROOT).resolve()
OUTPUT_ROOT = Path(OUTPUT_DIR).expanduser()
if not OUTPUT_ROOT.is_absolute():
    OUTPUT_ROOT = (PROJECT_ROOT / OUTPUT_ROOT).resolve()
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
figman = FigureManager(OUTPUT_ROOT)


def agency_bar_chart(counts, title, name, alt_text):
    """Horizontal bars of searches by agency, the largest at the top. `counts` has 'org_name' and 'searches'."""
    rows = counts.iloc[::-1]
    fig, ax = plt.subplots(figsize=(13, 0.34 * len(rows) + 1.4), layout='constrained')
    bars = ax.barh(rows.org_name, rows.searches, color=BLUE)
    ax.bar_label(bars, labels=[f'{count:,}' for count in rows.searches], padding=3)
    ax.set(title=title, xlabel='Recorded searches')
    ax.grid(axis='x', alpha=.18)
    ax.set_axisbelow(True)
    figman.render(fig, name, alt_text=alt_text)

# %% [markdown] tags=["report_internal"]
# ## Load Data

# %% tags=["report_internal"]
inputs = InputFiles(INPUT_ROOT, OUTPUT_ROOT if TEMPLATE_NOTEBOOK_PATH else None)
found_sources = discover(
    INPUT_ROOT / LOCALITY_DIR, study=(STUDY_START, STUDY_END), supplemental=(SUPPLEMENTAL_START, SUPPLEMENTAL_END))
AUDIT_SOURCES = {name: inputs.file(path.relative_to(INPUT_ROOT).as_posix()) for name, path in found_sources.items()}
NETWORK_TABLES = ('network_august', 'network_september')
audit_db_con = get_db(AUDIT_SOURCES)
prepare(audit_db_con, start=STUDY_START, end=STUDY_END, timezone=STUDY_TIMEZONE, local_agency=LOCAL_AGENCY_LABEL,
        audits=('organization_audit', *NETWORK_TABLES))
audit_quality = quality(audit_db_con, NETWORK_TABLES)
for field in ['missing_ids', 'repeated_id_rows', 'invalid_timestamps', 'unknown_agency_rows']:
    if audit_quality[field].sum():
        raise ValueError(f'Quality gate failed: {field}; inspect audit_quality before interpretation')
DEFAULT_DATA_DIR = BASE_DIR / 'data'
ICE_ROSTER_SOURCE = inputs.file(DEFAULT_ROSTER.relative_to(DEFAULT_DATA_DIR).as_posix())
inputs.file((DEFAULT_ROSTER.parent / ROSTER_SOURCES_FILE).relative_to(DEFAULT_DATA_DIR).as_posix())
ICE_ALIASES_SOURCE = inputs.file((DEFAULT_ROSTER.parent / ROSTER_ALIASES_FILE).relative_to(DEFAULT_DATA_DIR).as_posix())
ice_287g_roster = load_287g_agencies(ICE_ROSTER_SOURCE)
ice_287g_aliases = load_aliases(ICE_ALIASES_SOURCE)

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# # Sources
#
# The Flock Network Audit Logs that {LOCALITY_NAME} supplied under FOIA, covering {period_label}. Each row records one search of data on {LOCALITY_NAME}'s shared network, by an outside agency or by {LOCALITY_NAME} PD. The two exports are combined, and a search that appears in both is counted once, by its `ID`, for {search_count:,} searches in all. The logs do not show what a search returned.

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# The [ICE list of agencies with 287(g) agreements](https://www.ice.gov/file-download/download/public/209716), downloaded on {GUIDE_ICE_CAPTURE}.

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# The section on {LOCALITY_NAME} PD's searches takes the filter from the Flock Organization Audit Log, which records {LOCALITY_NAME} users' searches. The Network Audit Logs mask that field.
#
# # How searches were matched
#
# We looked only at the `Reason` field, which is what the officer typed or selected. Matching ignores case except where noted. A reason can match several categories and terms.
#
# A search is counted as immigration-related if its reason includes one of these categories, or matches a term in the first list below: {guide_category_list}. The category names are removed from the text before the terms are applied, so a category is not also counted as a term.
#
# Each entry summarizes what it matches, then gives the regular expression used, which is the exact definition. `\b` marks the edge of a word, and `(?-i:...)` makes that part match case.
#
# ## Terms that count as immigration-related
#
# {guide_tier_1_terms}
#
# ## Terms that only may be immigration-related
#
# A search that matches only these is not counted as immigration-related.
#
# {guide_tier_2_terms}
#
# ## Words not used
#
# Lower-case "ice" matched only other things, such as an operation named "ice breaker". "Alien", "BP", "removal" and "federal" on their own are too ambiguous. Human smuggling and trafficking terms are not used, because they mostly match ordinary trafficking investigations.
#
# The section "Other ICE-related searches" takes the searches in that second list that name HSI. They are not repeated under "Searches that may also be immigration-related". The offense is the text of the reason before the spaced dash.
#
# # Agencies with 287(g) agreements
#
# We matched the agencies that ran immigration-related or HSI searches to ICE's list by agency name and state, using the same reviewed spelling corrections as our main report.
#
# # Files
#
# - `immigration_related_rows.csv` holds every matching search, from both lists, as it appears in the Flock log, with the log's columns.
# - `immigration_related_rows_matches.csv` shows, for each search `id`, which category and terms matched.

# %% [markdown] tags=["report_internal"]
# ## Internal: Matching immigration-related reasons

# %% tags=["report_internal"]
# Background for the term list (web research, Dec 2026). We found no published keyword list or
# coding protocol from any outlet; the tiers below are our own judgment.
# Read in full:
# - UW Center for Human Rights, "Leaving the Door Wide Open" (Oct 2025), Washington audits sorted into
#   front door (direct federal sharing), back door (Border Patrol searches) and side door (local users
#   with immigration reasons). Example reasons: ICE, immigration, ERO, criminal alien, USBP, "HSI assist".
#   A "bp" reason turned out to mean Bellevue Police, a false positive. Vague reasons were not counted.
#   https://jsis.washington.edu/humanrights/2025/10/21/leaving-the-door-wide-open/
# - EFF, protester-surveillance analysis (Nov 2025): keyword filters over 12M+ searches; about 20% of
#   reasons were vague ("investigation", "suspect"), so explicit-only counting undercounts. Border Patrol
#   examples: "assault on agent", "18 usc 111".
#   https://www.eff.org/deeplinks/2025/11/how-cops-are-using-flock-safetys-alpr-network-surveil-protesters-and-activists
# - 404 Media, Florida wildlife officers: filtered on "immigration" labels such as
#   "Immigration (civil/administrative) - I.C.E."; the label alone does not show ICE involvement.
#   https://www.404media.co/floridas-wildlife-cops-are-searching-thousands-of-flock-cameras-for-ice/
# - Columbus, Ohio audit (ABC6): 15,577 "possible immigration-related" searches (<0.1%) using ICE,
#   Border Patrol, Homeland Security, removals, detention and federal immigration statutes; method not given.
#   https://abc6onyourside.com/news/local/audit-finds-ice-immigration-customs-enforcement-ran-zero-searches-cpd-columbus-police-flock-camera-network-25-years-ohio-traffic-searches-license-plate-reader
# Seen only in search snippets, not read: ACLU on audit logs (reasons are self-reported, no accuracy check)
# https://www.aclu.org/news/privacy-technology/police-audit-logs ; 404 Media on Danville reasons
# https://404media.co/ice-taps-into-nationwide-ai-enabled-camera-network-data-shows ; KUNC on Denver
# https://www.kunc.org/news/2025-08-10/frequent-immigration-related-searches-of-denver-flock-camera-data-revealed-in-logs ;
# The 74 on Alvin https://www.the74million.org/?p=1028296
# Not found: the Cascade PBS article, the Illinois Secretary of State audit, Flock's policy-change documentation.
# Practices they suggest: report tier 1 as the confident count and tiers 1+2 as the upper bound; sample
# each tier to measure precision; treat vague/blank reasons as a lower-bound caveat; Flock moved to required
# offense dropdowns and immigration filtering in late 2025, so counts before and after are not comparable;
# do not call a search ICE-directed from a keyword alone (the reason field is self-reported).
IMMIGRATION_CATEGORY_LABELS = ['Immigration (civil/administrative)', 'Immigration (criminal)']
# name: (tier, regex). Regexes must work in both Python re and DuckDB RE2, and ignore case except inside (?-i:).
# IMMIGRATION_TERM_MATCHES below says in words what each one matches.
IMMIGRATION_TERMS = {
    # Tier 1: nearly always immigration-related
    'ICE': ('1', r'(?-i:\bICE\b)|\bI\.\s?C\.\s?E\b'),
    'immigration': ('1', r'\bimm?ig\w*|\bimmagr\w*'),
    '287(g)': ('1', r'\b287\s*[./(\-]?\s*\(?g\)?'),
    'Immigration and Customs Enforcement': ('1', r'\bimmigration\s*(and|&)\s*customs'),
    'Homeland Security Investigations': ('1', r'\bhomeland\s+security\s+investigat\w*'),
    'ERO': ('1', r'\bERO\b|\benforcement\s+(and|&)\s+removal'),
    'Border Patrol': ('1', r'\bborder\s+patrol\b|\bUSBP\b|\bBORTAC\b'),
    'USCIS': ('1', r'\bUSCIS\b|\bcitizenship\s+(and|&)\s+immigration'),
    'Customs and Border Protection': ('1', r'\bcustoms\s+(and|&)\s+border'),
    'ICE form': ('1', r'\bI-?(200|205|213|247A?|286)\b'),
    'ICE hold/detainer': ('1', r'\bICE\s+(hold|detainer|agent|warrant)\b|\bdetainer\b'),
    'deportation': ('1', r'\bdeport\w*|\bremoval\s+(order|proceeding)'),
    'illegal alien': ('1', r'\billegal\s+(alien|immigrant|entry|re-?entry)\b|\bundocumented\b|\bcriminal\s+alien\b'),
    'immigration statute': ('1', r'\b8\s?(usc|u\.s\.c\.?)\s?(1324|1325|1326)\b'),
    # Tier 2: review before relying on. Lower-case "ice" is not a term: here it matched only other things
    # (an operation named "ice breaker", the Ice Age Trail).
    'HSI': ('2', r'\bHSI\b'),
    'CBP': ('2', r'\bCBP\b'),
    'DHS': ('2', r'\bDHS\b'),
    'Homeland Security': ('2', r'\bhomeland\b'),
    'EOIR': ('2', r'\bEOIR\b'),
    'administrative warrant': ('2', r'\badministrative\s+warrant\b'),
    'assault on federal agent': ('2', r'\b18\s?usc\s?111\b|\bassault\s+on\s+(ice|federal|border|hsi)'),
    # Human smuggling/trafficking terms are deliberately left out: in this data they match
    # thousands of ordinary trafficking and bulk-cash-smuggling reasons.
}
# What each regex above matches, in words. The guide prints these beside the regexes.
IMMIGRATION_TERM_MATCHES = {
    'ICE': '"ICE" in capitals, or "I.C.E." written with periods',
    'immigration': 'words starting "immig", "imig" or "immagr", which covers "immigration", "immigrant" and misspellings',
    '287(g)': '"287g", "287(g)", "287 g", "287-g", "287/g" and "287.g"',
    'Immigration and Customs Enforcement': '"immigration and customs" or "immigration & customs"',
    'Homeland Security Investigations': '"Homeland Security Investigation" or "Investigations", spelled out',
    'ERO': '"ERO" (ICE Enforcement and Removal Operations), or "enforcement and removal"',
    'Border Patrol': '"Border Patrol", "USBP" or "BORTAC"',
    'USCIS': '"USCIS", or "citizenship and immigration"',
    'Customs and Border Protection': '"customs and border" or "customs & border"',
    'ICE form': 'the ICE form numbers I-200, I-205, I-213, I-247, I-247A and I-286, with or without the hyphen',
    'ICE hold/detainer': '"ICE hold", "ICE detainer", "ICE agent", "ICE warrant", or "detainer" alone',
    'deportation': 'words starting "deport", or "removal order" or "removal proceeding"',
    'illegal alien': '"illegal alien", "illegal immigrant", "illegal entry", "illegal re-entry", "undocumented" '
                     'or "criminal alien"',
    'immigration statute': '8 USC 1324, 1325 or 1326, also written "U.S.C."',
    'HSI': '"HSI"',
    'CBP': '"CBP"',
    'DHS': '"DHS"',
    'Homeland Security': 'the word "homeland"',
    'EOIR': '"EOIR" (the immigration courts)',
    'administrative warrant': '"administrative warrant"',
    'assault on federal agent': '"18 USC 111", or "assault on" followed by "ICE", "federal", "border" or "HSI"',
}
assert IMMIGRATION_TERM_MATCHES.keys() == IMMIGRATION_TERMS.keys(), 'Every term needs a description, and no other'

# %% tags=["report_internal"]
log_header, log_columns = read_log_header(AUDIT_SOURCES['network_august'])
assert read_log_header(AUDIT_SOURCES['network_september']) == (log_header, log_columns), \
    'The two network audit exports no longer share one layout'
condition = sql_condition('reason', IMMIGRATION_TERMS, IMMIGRATION_CATEGORY_LABELS)
_fields = ', '.join(f'"{column}"' for column in log_columns)
_all_rows = ' UNION ALL '.join(
    f'SELECT {_fields}, source_file, source_record, agency_group, local_date, search_at_local, {rank} AS file_rank FROM {table}_typed'
    for rank, table in enumerate(NETWORK_TABLES, start=1))
# The two exports can overlap, so a search can appear in both; keep its first appearance (August export first).
audit_db_con.execute(f'''CREATE OR REPLACE TABLE network_searches AS SELECT * FROM ({_all_rows})
    QUALIFY row_number() OVER (PARTITION BY id ORDER BY file_rank, source_record) = 1''')
totals = query('''SELECT count(*) AS searches, min(local_date) AS first_date, max(local_date) AS last_date
    FROM network_searches''', audit_db_con).iloc[0]
matches = tag_rows(query(f'SELECT * FROM network_searches WHERE {condition} ORDER BY file_rank, source_record',
                         audit_db_con), IMMIGRATION_TERMS, IMMIGRATION_CATEGORY_LABELS)

# The extract keeps the Flock log's own layout. Our matching columns go in a companion file.
write_log_subset(matches, log_header, log_columns, OUTPUT_ROOT / 'immigration_related_rows.csv')
matches[['id', 'source_file', 'source_record', 'agency_group', *TAG_COLUMNS]].to_csv(
    OUTPUT_ROOT / 'immigration_related_rows_matches.csv', index=False)

# %% [markdown] tags=["report_internal"]
# ## Internal: Report figures

# %% tags=["report_internal"]
# "Immigration-related" is a recorded immigration category or a tier 1 term. A row with only tier 2 terms is counted
# separately, for review.
has_category = matches.stated_category.ne('')
immigration = matches.loc[has_category | matches.match_tier.eq('1')].copy()
unclear = matches.loc[~has_category & ~matches.match_tier.eq('1')]
names_hsi = unclear.matched_terms.str.split('; ').map(lambda terms: 'HSI' in terms)
hsi = unclear.loc[names_hsi].copy()
review_only = unclear.loc[~names_hsi]

search_count = int(totals.searches)
immigration_count = len(immigration)
category_count = int(immigration.stated_category.ne('').sum())
outside_categories = immigration.loc[immigration.agency_group.eq('Outside'), 'stated_category']
outside_civil_count = int(outside_categories.str.contains('Immigration (civil/administrative)', regex=False).sum())
outside_criminal_count = int(outside_categories.str.contains('Immigration (criminal)', regex=False).sum())
outside_term_only_count = int(outside_categories.eq('').sum())
local_count = int(immigration.agency_group.eq('Local').sum())
outside_count = int(immigration.agency_group.eq('Outside').sum())
outside_agency_count = int(immigration.loc[immigration.agency_group.eq('Outside'), 'org_name'].nunique())
review_count = len(review_only)
review_agency_count = int(review_only.org_name.nunique())
hsi_count = len(hsi)
hsi_agency_count = int(hsi.org_name.nunique())
require_claim(hsi.agency_group.eq('Outside').all() and review_only.agency_group.eq('Outside').all(),
              'only other agencies ran the HSI and possibly immigration-related searches')
# The reason starts with the offense category, before a spaced dash; the text after it can name people.
require_claim(hsi.reason.str.contains(' - ', regex=False).all(), 'every HSI search has an offense category before a dash')
hsi_offenses = hsi.reason.str.split(' - ').str[0]
hsi_drug_count = int(hsi_offenses.eq('Drugs/Narcotics').sum())


def _day(value):
    value = pd.Timestamp(value)
    return f'{value:%B} {value.day}, {value.year}'


period_label = f'{_day(totals.first_date)} through {_day(totals.last_date)}'
guide_category_list = ', '.join(f'"{label}"' for label in IMMIGRATION_CATEGORY_LABELS)

def _term_list(wanted_tier):
    return '\n'.join(f'- **{name}**: {IMMIGRATION_TERM_MATCHES[name]}. Pattern: `{pattern}`'
                     for name, (tier, pattern) in IMMIGRATION_TERMS.items() if tier == wanted_tier)


guide_tier_1_terms = _term_list('1')
guide_tier_2_terms = _term_list('2')
require_claim(immigration_count > 0, 'there are immigration-related searches')
require_claim(category_count > immigration_count / 2, 'most were labelled immigration by the searching officer')
require_claim(hsi_drug_count > hsi_count / 2, 'most HSI searches were recorded as drug cases')
local_rows = immigration.loc[immigration.agency_group.eq('Local')].sort_values('search_at_local')
require_claim(local_count > 0, 'the local department ran immigration-related searches')
require_claim(local_rows.stated_category.eq('Immigration (civil/administrative)').all(),
              'every local immigration search was recorded as civil or administrative')
require_claim(local_rows.reason.eq(local_rows.stated_category).all(), 'no local search gave more than the category')
require_claim(local_rows['case'].fillna('').str.strip().eq('').all(), 'no local search had a case number')
require_claim(local_rows.local_date.nunique() == 1, 'the local searches were all on one day')
require_claim(local_rows.total_networks_searched.nunique() == 1, 'the local searches covered the same number of networks')
local_networks = int(local_rows.total_networks_searched.iloc[0])
# The network log masks the Filters field, so it is read from the local user log.
local_log = query('SELECT id, filters FROM organization_audit_typed', audit_db_con)
local_filters = local_log.loc[local_log.id.isin(local_rows.id), 'filters'].fillna('').str.strip()
require_claim(len(local_filters) == local_count and local_filters.nunique() == 1 and local_filters.iloc[0] != '',
              'the local user log shows one filter value on every local immigration search')
local_filter = local_filters.iloc[0]

crosswalk_287g = crosswalk(pd.concat([immigration.org_name, hsi.org_name]), ice_287g_roster, ice_287g_aliases)
agencies_287g = crosswalk_287g.loc[crosswalk_287g.match_status.ne('Unmatched'),
                                   ['org_name', 'models', 'earliest_signed']].copy()
for column, rows in (('immigration_searches', immigration), ('hsi_searches', hsi)):
    agencies_287g[column] = agencies_287g.org_name.map(rows.org_name.value_counts()).fillna(0).astype(int)
agencies_287g = agencies_287g.sort_values(['immigration_searches', 'hsi_searches', 'org_name'], ascending=[False, False, True])
# The sentences count agencies that had signed by the end of the period; later signers are named after them.
signed_in_period = agencies_287g.earliest_signed.le(pd.Timestamp(totals.last_date))
signed_agencies = agencies_287g.loc[signed_in_period]
later_agencies = agencies_287g.loc[~signed_in_period]
agency_count_287g = len(signed_agencies)
immigration_agency_count_287g = int(signed_agencies.immigration_searches.gt(0).sum())
immigration_count_287g = int(signed_agencies.immigration_searches.sum())
hsi_count_287g = int(signed_agencies.hsi_searches.sum())
later_agency_count_287g = len(later_agencies)
require_claim(later_agency_count_287g == 1, 'exactly one matched agency signed its agreement after the period')
later_agency_name = later_agencies.org_name.iloc[0]
require_claim(immigration_agency_count_287g > 0, 'agencies with 287(g) agreements ran immigration-related searches')

# %% [markdown] tags=["markdown-template:executive-summary", "per-city"]
# # Summary
#
# Novi's Flock data was searched for immigration-related reasons **{immigration_count:,} times** from {period_label}. Novi PD ran {local_count:,} of these searches, and outside agencies ran {outside_count:,} ({outside_agency_count:,} agencies).
#
# For {category_count:,} of the {immigration_count:,}, the officer running the search chose an immigration category as the reason.
#
# A further {hsi_count:,} searches name HSI, the investigations arm of ICE, without saying they were about immigration. Agencies with 287(g) agreements with ICE ran {immigration_count_287g:,} of the {immigration_count:,} immigration-related searches.

# %% [markdown] tags=["markdown-template:local-searches"]
# # What did {LOCALITY_NAME} PD search for?
#
# {LOCALITY_NAME} PD ran {local_count:,} immigration-related searches, all on {local_day_label}. All were recorded as civil or administrative immigration, with no additional reason recorded and no case number. Each searched {local_networks:,} camera networks. {LOCALITY_NAME}'s own user log also records a filter of "{local_filter}" on all {local_count:,}.

# %%
local_day_label = _day(local_rows.local_date.iloc[0])
report_markdown(notebook_markdown_template('local-searches', globals(), notebook_path=NOTEBOOK_PATH), 'local-searches')
local_table = pd.DataFrame({
    'Date and time': pd.to_datetime(local_rows.search_at_local).dt.strftime('%b %-d, %Y, %-I:%M %p').to_numpy(),
    'Recorded reason': local_rows.reason.to_numpy(),
    'Additional reason': 'None recorded',
    'Networks searched': local_rows.total_networks_searched.astype(int).to_numpy(),
})
report_display.display_table(local_table, f'{LOCALITY_NAME} PD immigration-related searches, {local_day_label}',
                             name='local-immigration-searches')

# %% [markdown] tags=["markdown-template:other-agencies"]
# # What did other agencies search for?
#
# {outside_agency_count:,} other agencies ran {outside_count:,} immigration-related searches of {LOCALITY_NAME}'s data. This section also covers searches that may be about immigration, other searches for ICE, and which of these agencies have agreements with ICE.

# %%
report_markdown(notebook_markdown_template('other-agencies', globals(), notebook_path=NOTEBOOK_PATH), 'other-agencies')

# %% [markdown] tags=["markdown-template:category-summary"]
# ## What reasons were recorded?
#
# Flock offers two immigration categories. {outside_civil_count:,} of the {outside_count:,} searches were recorded as civil or administrative immigration, and {outside_criminal_count:,} as criminal immigration; a search can carry both. Another {outside_term_only_count:,} had no immigration category but named immigration enforcement in the reason text.
#
# These are the outside agencies with the most immigration-related searches of {LOCALITY_NAME}'s data.

# %%
report_markdown(notebook_markdown_template('category-summary', globals(), notebook_path=NOTEBOOK_PATH), 'category-summary')
agency_counts = (immigration.loc[immigration.agency_group.eq('Outside'), 'org_name'].value_counts()
                 .rename_axis('org_name').rename('searches').reset_index()
                 .sort_values(['searches', 'org_name'], ascending=[False, True]))
write_outputs({'immigration_search_agencies': agency_counts}, output_dir=OUTPUT_ROOT)
top_agencies = agency_counts.head(15)
agency_bar_chart(top_agencies, f'Immigration-related searches by outside agency · top {len(top_agencies)}',
                 'immigration_searches_by_agency',
                 f'Horizontal bars show immigration-related searches by outside agency, with '
                 f'{top_agencies.org_name.iloc[0]} first at {top_agencies.searches.iloc[0]:,}.')

# %% [markdown] tags=["markdown-template:review-summary"]
# ## Searches that may also be immigration-related
#
# A further {review_count:,} searches, by {review_agency_count:,} agencies, use a word or abbreviation that can refer to immigration enforcement but often does not. They are **not** included in the {immigration_count:,} above. The table shows who ran them and which words matched.

# %%
report_markdown(notebook_markdown_template('review-summary', globals(), notebook_path=NOTEBOOK_PATH), 'review-summary')
# How each term reads in the tables, where its name in the term list is not the word itself.
REVIEW_WORD_LABELS = {'Homeland Security': '"homeland"'}
review_words = review_only.assign(word=review_only.matched_terms.str.split('; ')).explode('word')
review_words['word'] = review_words.word.replace(REVIEW_WORD_LABELS)
review_agencies = (review_words.groupby('org_name')
                   .agg(searches=('id', 'nunique'), words=('word', lambda words: ', '.join(sorted(set(words)))))
                   .reset_index().sort_values(['searches', 'org_name'], ascending=[False, True]))
report_display.display_table(review_agencies.rename(columns={'org_name': 'Agency', 'searches': 'Searches', 'words': 'Words'}),
                             'Possibly immigration-related searches, by agency', name='review-by-agency')

# %% [markdown] tags=["markdown-template:hsi-summary"]
# ## Other ICE-related searches
#
# Homeland Security Investigations (HSI) is the part of ICE that investigates crimes. {hsi_count:,} searches by {hsi_agency_count:,} agencies name HSI without an immigration category or term; {hsi_drug_count:,} of them were recorded as drug cases. These are not counted as immigration-related, but they show {LOCALITY_NAME}'s data being searched for part of ICE.

# %%
report_markdown(notebook_markdown_template('hsi-summary', globals(), notebook_path=NOTEBOOK_PATH), 'hsi-summary')
hsi_agency_counts = (hsi.org_name.value_counts().rename_axis('org_name').rename('searches').reset_index()
                     .sort_values(['searches', 'org_name'], ascending=[False, True]))
agency_bar_chart(hsi_agency_counts, 'Searches naming HSI, by agency', 'hsi_searches_by_agency',
                 f'Horizontal bars show searches naming HSI by agency, with {hsi_agency_counts.org_name.iloc[0]} '
                 f'first at {hsi_agency_counts.searches.iloc[0]:,}.')

# %% [markdown] tags=["markdown-template:agreements-summary"]
# ## Which of these agencies work with ICE under 287(g)?
#
# A 287(g) agreement lets a local or state agency carry out certain immigration enforcement work for ICE. {agency_count_287g:,} of the agencies that ran the searches above had signed one by {period_end_label}. {immigration_agency_count_287g:,} of them ran immigration-related searches, {immigration_count_287g:,} in all. They also ran {hsi_count_287g:,} of the searches naming HSI. The table also lists {later_agency_name}, which signed afterwards.

# %%
period_end_label = _day(totals.last_date)
report_markdown(notebook_markdown_template('agreements-summary', globals(), notebook_path=NOTEBOOK_PATH), 'agreements-summary')
agreements_table = agencies_287g.drop(columns='models').assign(
    earliest_signed=agencies_287g.earliest_signed.dt.strftime('%b %-d, %Y'))
report_display.display_table(agreements_table.rename(columns={
    'org_name': 'Agency', 'earliest_signed': 'First signed', 'immigration_searches': 'Immigration-related searches',
    'hsi_searches': 'HSI searches'}),
    'Searching agencies with 287(g) agreements', name='agencies-287g')

# %% [markdown] tags=["report_internal"]
# # Internal: Write the report

# %% tags=["report_internal"]
executive_summary_text = notebook_markdown_template('executive-summary', globals(), notebook_path=NOTEBOOK_PATH)
preview_deferred_markdown('executive-summary', executive_summary_text)
guide_template = data_methods_markdown(nbformat.read(NOTEBOOK_PATH, as_version=4))
preview_deferred_markdown('data-methods-guide', guide_template.format_map(globals()))
display(matches.groupby(['agency_group', 'match_basis']).size().rename('rows').reset_index())
print(interactive_report.write(OUTPUT_ROOT))
