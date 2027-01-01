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
# % Who Is Using Saginaw Township's Flock Data?
#
# # Introduction
# To better understand who is using Saginaw Township's Flock system and why, and what safeguards are in place, we made several FOIA requests for Saginaw Township's Flock usage, search, and audit records.  We filed the requests through [MuckRock](https://www.muckrock.com/), a site that files and publishes public-records requests, and each request below links to its MuckRock page, where the Township's responses are posted.  This report presents an analysis of that data, along with our own interpretation and commentary. The records show that Saginaw Township stopped sharing its Flock data with other agencies partway through the period, so the report covers what changed first, and then how the data was used before.  It also incorporates an [ICE list of agencies with 287(g) agreements](https://www.ice.gov/file-download/download/public/209716), and the Institute for Justice’s [Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/).
#
#
# According to Flock's Terms and Conditions, which the Township's agreement with Flock incorporates, Saginaw Township owns the data collected by its Flock cameras, so requests to access this data must be allowed by Saginaw Township, and these requests and any searches are logged by Flock.
#
# In this document we look at which agencies have been allowed to search the Saginaw Township-owned Flock data, the searches they did, and the self-reported reasons for those searches.  The data we have does not tell us how many results were returned for these searches, but in analyzing the privacy implications and safeguards, the ability to search is what matters, not whether that search returns results.  Nonetheless, if Saginaw Township PD or Flock provides more detailed data, we will happily incorporate it.

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# % {LOCALITY_NAME} Flock Data and Methods Guide
#
# This guide accompanies *Who Is Using {LOCALITY_NAME}'s Flock Data?* It explains how we turned the records {LOCALITY_NAME} supplied and the public sources we reviewed into the counts, comparisons, and charts in the report. Appendix A describes what each input contains and defines the fields used across the analyses.

# %% [markdown] tags=["report_internal"]
# # Internal: Notebook Setup
# ## Configuration Settings

# %% jupyter={"source_hidden": false} tags=["parameters"]
# Set to False for a data-only report.
INCLUDE_COMMENTARY = True
# What the guide tells readers to reproduce (a Drive id or a URL); empty leaves the section out.
REPRODUCE_PUBLICATION = ''
INPUT_DIR = '../data'
OUTPUT_DIR = '../exports/saginaw-twp-analysis'
TEMPLATE_NOTEBOOK_PATH = ''

# %% [markdown] tags=["report_internal", "per-city"]
# ## Saginaw Township input files
#
# What the response contained, for whoever prepares or refreshes these files (the general steps are in the README, under
# "Preparing a city's input files"):
#
# - Monthly Flock audit exports for August, September and October 2026 (Organization and Network Audit Logs), the
#   SharedNetworks snapshot and the Event Log. Most came as PDFs printed from Flock's CSV exports, so they were rebuilt
#   as CSVs with `pdflock` and redacted before they were copied into `../data/saginaw-twp/`; the August Network Audit
#   Log came as a CSV. An xlsx re-send of the audit exports followed.
# - The Flock policy and agreement, and the request and response correspondence, which the notebook does not read as data:
#   the correspondence is in `foia-other/`.

# %% tags=["report-declaration", "report_internal"]
# What this report says about its own files; read without running the notebook (flock/report_contract.py).
# REPORT_STEM names the .md, the .docx and the image folder.
REPORT_STEM = 'Saginaw_Twp_Flock_Analysis'
# Files the report writes besides those and SCHEMAS.md.
EXTRA_REPORT_FILES = ()
# Named report_markdown outputs with no template cell behind them: the report needs the first, may have the second.
# A template cell is itself an output unless it is tagged `optional` (or `commentary`, which the data-only report omits).
# No agency shares with this locality's network now, so the article appendix (incidents at agencies it shares with) may be empty.
REQUIRED_OUTPUTS = ('article-appendix',)
OPTIONAL_OUTPUTS = ('immigration-agencies-note',)

# %% tags=["report_internal"]
# Reload locally edited modules automatically during interactive notebook work.
# %load_ext autoreload
# %autoreload 2

# %% tags=["report_internal"]
from flock.config import BASE_DIR, CODE_DIR, PROJECT_ROOT, SUPPLEMENTAL_AGENCY_DATA
from flock.ice_roster import ALIASES_FILE as ROSTER_ALIASES_FILE, ROSTER as DEFAULT_ROSTER, SOURCES_FILE as ROSTER_SOURCES_FILE
from civic_notebook_tools.provenance.input_files import InputFiles
from flock.sources import discover, extra_audits, period, window_label

# Study inputs and primary local-date window. Keep source roles explicit here.
from datetime import date, timedelta

# The folder under INPUT_DIR holding this locality's records (its FOIA exports, IJ files and clippings). FOIA files that
# are not read as data (the request and response text) go in its `foia-other/` folder, which the run records as inputs.
LOCALITY_DIR = 'saginaw-twp'
# The folder under INPUT_DIR holding the IJ misuse files (`ij/`). They are national, not one locality's, so they could move
# out of the locality folder.
IJ_DATA_DIR = 'saginaw-twp'
# The last day on which another agency searched Saginaw Township's Flock data, and the day its network shares were removed.
# A cell below checks this against the searches, so it fails if the data says otherwise.
SHARING_END_DATE = '2026-08-17'
# The date as the report writes it.
SHARING_END_LABEL = f'{date.fromisoformat(SHARING_END_DATE):%B} {date.fromisoformat(SHARING_END_DATE).day}'
# The "before" window runs from the start of the search data to the sharing end date; the report treats what follows
# separately, because sharing was so different.
NETWORK_SHARING_ACTIVE_START = '2026-08-01'
NETWORK_SHARING_ACTIVE_END = (date.fromisoformat(SHARING_END_DATE) + timedelta(days=1)).isoformat()  # Exclusive; includes the sharing end date.
SUPPLEMENTAL_START = '2026-09-01'
SUPPLEMENTAL_END = '2026-10-01'  # Exclusive; includes September 1 through 30.
# The supplemental Network Audit export as the locality received it, which may reach beyond the supplemental period.
SUPPLEMENTAL_EXPORT_START = '2026-09-01'
SUPPLEMENTAL_EXPORT_END = '2026-10-01'  # Exclusive
STUDY_TIMEZONE = 'America/Detroit'
LOCAL_AGENCY_LABEL = 'Saginaw Township MI PD'
LOCALITY_NAME = 'Saginaw Township'
LOCAL_FLOCK_NETWORK_NAME = 'Saginaw Township MI PD'
# The date of the sharing snapshot: the day the locality answered the request (the export itself carries no date).
SHARING_SNAPSHOT_DATE = '2026-12-18'
HOME_STATE = 'Michigan'
HOME_COUNTY = 'Saginaw County'
LOCAL_POLICE_DEPARTMENT_NAME = 'Saginaw Township Police Department'
# The Township's responses came through MuckRock. One request covered the audits, the Shared Networks export and the Event Log.
# These are markdown links, so the report and guide name each request and link to its MuckRock page.
GUIDE_AUDIT_FOIA = '[the Nov 30 FOIA request to Saginaw Twp. PD for audit records](https://www.muckrock.com/foi/saginaw-17164/flock-audit-2026-08-01-to-2026-10-31-228290/)'
GUIDE_SHARING_FOIA = GUIDE_AUDIT_FOIA
GUIDE_EVENT_FOIA = GUIDE_AUDIT_FOIA
GUIDE_CONTRACT_FOIA = '[the Nov 30 FOIA request to Saginaw Twp. PD for policies and agreements](https://www.muckrock.com/foi/saginaw-17164/flock-policies-228291/)'
GUIDE_NETWORK_PARTS = 'August 1–31, 2026'
GUIDE_ICE_CAPTURE = 'October 20, 2026'
GUIDE_IJ_CAPTURE = 'October 27, 2026'
GUIDE_SHARING_DATE = date.fromisoformat(SHARING_SNAPSHOT_DATE).strftime('%B %-d, %Y')
# Automated runs supply the materialized source; interactive runs use the saved notebook.
from pathlib import Path
NOTEBOOK_PATH = Path(TEMPLATE_NOTEBOOK_PATH) if TEMPLATE_NOTEBOOK_PATH else CODE_DIR / 'saginaw_twp_flock_data_analysis.ipynb'

from flock.report_export import InteractiveReport

interactive_report = InteractiveReport(NOTEBOOK_PATH)  # the report is written from what this run displays: see the cell that writes it
IJ_REPORTS_START_MONTH = '2024-01'
IJ_REPORTS_END_MONTH = '2026-09'

# %% tags=["report_internal"]
# The Data and Methods Guide's "Reproducibility check" section. It is written only when the run was given the
# publication to point at (REPRODUCE_PUBLICATION: a Google Drive id or a file URL), and names the script by a tag,
# so the guide's text does not change from one commit to the next.
from flock.storage.bootstrap import command as reproduce_command

GUIDE_REPRODUCE_REF = 'reproduce-v1'
GUIDE_REPRODUCE_SECTION = (
    '## Reproducibility check\n\n'
    'Anyone can rerun this report from the code and data it was made from and check that the new outputs match '
    'the published ones. Once the [prerequisites]'
    '(https://github.com/SuspectClass/FlockAnalysis#prerequisites) are installed, run this in a terminal:\n\n'
    f'```\n{reproduce_command(GUIDE_REPRODUCE_REF, REPRODUCE_PUBLICATION)}\n```\n\n'
    'It downloads the published report, the exact code that produced it and the input data, installs the '
    'code\'s locked environment, reruns the analysis and compares the results. It ends by saying whether the '
    'outputs are identical.'
    if REPRODUCE_PUBLICATION else ''
)

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# {GUIDE_REPRODUCE_SECTION}

# %%
from pathlib import Path

INPUT_ROOT = Path(INPUT_DIR).expanduser()
if not INPUT_ROOT.is_absolute():
    INPUT_ROOT = (PROJECT_ROOT / INPUT_ROOT).resolve()
OUTPUT_ROOT = Path(OUTPUT_DIR).expanduser()
if not OUTPUT_ROOT.is_absolute():
    OUTPUT_ROOT = (PROJECT_ROOT / OUTPUT_ROOT).resolve()
EXPORTS_DIR = OUTPUT_ROOT
DEFAULT_DATA_DIR = BASE_DIR / 'data'
# Every input is read through `inputs`: an automated run records each file it asks for (and its hash) in the
# run's manifest. Files used by the whole report are asked for here; the rest where a section first uses them.
inputs = InputFiles(INPUT_ROOT, OUTPUT_ROOT if TEMPLATE_NOTEBOOK_PATH else None)
# `discover` finds the locality's files by their Flock names and the study windows above; if a window matches no
# file, or two, it stops and says which.
_found_sources = discover(
    INPUT_ROOT / LOCALITY_DIR, study=(NETWORK_SHARING_ACTIVE_START, NETWORK_SHARING_ACTIVE_END), supplemental=(SUPPLEMENTAL_START, SUPPLEMENTAL_END))
# Audit exports beyond those two windows (the October exports) are read too, under names that give their role and month.
_found_sources.update(extra_audits(INPUT_ROOT / LOCALITY_DIR, _found_sources.values()))
AUDIT_SOURCES = {name: inputs.file(path.relative_to(INPUT_ROOT).as_posix()) for name, path in _found_sources.items()}
AUDIT_TABLES = tuple(name for name in AUDIT_SOURCES if name not in ('shared_networks', 'event_logs'))
# The export windows the guide names, read from the dates in the file names.
GUIDE_ORG_EXPORT_WINDOW = window_label(*period(_found_sources['organization_audit']))
GUIDE_SUPPLEMENTAL_EXPORT_WINDOW = window_label(*period(_found_sources['network_september']))
# Google Drive ids of the locality's FOIA exports, by table, for the run's source manifest (none for this locality).
LOCAL_SOURCE_IDS: dict[str, tuple[str, ...]] = {}
# Every file in the locality's `foia-other/` folder is recorded; a locality without such files records none.
try:
    FOIA_RECORD_FILES = tuple(inputs.files(f'{LOCALITY_DIR}/foia-other/*'))
except FileNotFoundError:
    FOIA_RECORD_FILES = ()

_study_start_date = date.fromisoformat(NETWORK_SHARING_ACTIVE_START)
_study_end_date = date.fromisoformat(NETWORK_SHARING_ACTIVE_END) - timedelta(days=1)
NETWORK_SHARING_ACTIVE_PERIOD_LABEL = (
    f'{_study_start_date:%B} {_study_start_date.day}-{_study_end_date.day}'
    if (_study_start_date.year, _study_start_date.month) == (_study_end_date.year, _study_end_date.month)
    else f'{_study_start_date:%B} {_study_start_date.day}-{_study_end_date:%B} {_study_end_date.day}, {_study_end_date.year}'
)
_supplemental_start_date = date.fromisoformat(SUPPLEMENTAL_START)
_supplemental_end_date = date.fromisoformat(SUPPLEMENTAL_END) - timedelta(days=1)
SUPPLEMENTAL_PERIOD_LABEL = f'{_supplemental_start_date:%B} {_supplemental_start_date.day}-{_supplemental_end_date.day}'
# The same periods as table labels, with en dashes.
NETWORK_SHARING_ACTIVE_PERIOD_RANGE = NETWORK_SHARING_ACTIVE_PERIOD_LABEL.replace('-', '–')
SUPPLEMENTAL_PERIOD_RANGE = SUPPLEMENTAL_PERIOD_LABEL.replace('-', '–')
STUDY_YEAR = _study_end_date.year
# The whole calendar month of the study period.
STUDY_MONTH_START = _study_start_date.replace(day=1).isoformat()
STUDY_MONTH_END = (_study_start_date.replace(day=28) + timedelta(days=4)).replace(day=1).isoformat()  # Exclusive

# %% [markdown] tags=["report_internal"]
# ## Logging Setup

# %%
import logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger('saginaw_twp_analysis')
logger.setLevel(logging.WARNING)  # Keep status logs out of rendered notebook and DOCX.
logger.info('Owner commentary included: %s', INCLUDE_COMMENTARY)

# %% [markdown] tags=["report_internal"]
# ## Load Modules

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables." tags=["report_internal"]
from pathlib import Path
import sys
import subprocess
import logging
import re
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import StrMethodFormatter
from IPython.display import display, Markdown

code_dir = Path.cwd() if (Path.cwd() / 'flock').is_dir() else Path.cwd() / 'code'
_git_setup_check = subprocess.run(
    [sys.executable, str(code_dir / 'scripts' / 'notebook_git_setup.py'), '--check'],
    cwd=code_dir, capture_output=True, text=True, check=False
)
if _git_setup_check.returncode and _git_setup_check.stdout.strip():
    display(Markdown(_git_setup_check.stdout))
from flock.db import get_db, query
from flock.report_display import ReportDisplay, report_markdown
from flock.agency_names import identity
from flock.ice_roster import load_287g_agencies, load_aliases, crosswalk
from flock.rigor import prepare, quality, manifest, require_claim, event_details, detail_fields
from flock.study import DETAIL_COLUMNS
from flock.delivery import write_outputs
from flock.plots import BLUE, GOLD, GRAY, FigureManager, style
from flock.story import (classify_agencies, local_reason_summary as summarize_local_reasons, format_percent_without_rounding_to_0_or_100,
                         article_records, misuse_detail_from_csv, misuse_direction_summary, notebook_markdown_template)
from flock.ij_matches import load_ij_matches
from flock.misuse import incident_type_label, incident_type_labels, load_ij_misuse_incidents

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger('saginaw_twp_analysis')
logger.setLevel(logging.WARNING)
pd.set_option('display.max_columns', 20)
pd.set_option('display.max_colwidth', 120)
style()
figman = FigureManager(EXPORTS_DIR)


# %%

report_display = ReportDisplay()

# %% [markdown] tags=["report_internal"]
# ## Load Data

# %% [markdown] tags=["data-methods-guide", "per-city", "data-methods-source", "report_internal"]
# # Data Collection & Preparation
#
# ## Sources
#
# - **{LOCALITY_NAME} FOIA records.** We filed both requests through [MuckRock](https://www.muckrock.com/), a site that files and publishes public-records requests; each link below goes to the request's MuckRock page. The Flock Organization and Network Audit Logs, the SharedNetworks Snapshot, and the Flock Event Log all came from {GUIDE_AUDIT_FOIA}. The Flock agreement and policy came from {GUIDE_CONTRACT_FOIA}.
# - **{LOCAL_POLICE_DEPARTMENT_NAME} policy and agreement.** The Flock policy (Policy and Procedure 50A, effective April 27, 2026 and revised September 28, 2026) and the order form with Flock (signed May 2026) came with {GUIDE_CONTRACT_FOIA}. The order form incorporates Flock's online Terms and Conditions, which the response did not include. We used the copy on [Flock's Web site](https://www.flocksafety.com/legal/terms-and-conditions), which we assume is the version that applies; it is the same document we used for our report on Novi.
# - **Institute for Justice Database of ALPR Abuse.** We used the database and the articles it cites. [Institute for Justice database](https://ij.org/the-ij-database-of-alpr-abuse/)
# - **ICE 287(g) Participating Agencies.** We used ICE’s published list of agencies with 287(g) agreements. [ICE workbook](https://www.ice.gov/file-download/download/public/209716)
#
# ## Time periods
#
# The report splits the records at {SHARING_END_LABEL}, the last day another agency searched {LOCALITY_NAME}'s Flock data. The *before* period runs from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, starting with the first day of the search records. The *since* period runs from {NETWORK_SHARING_ENDED_PERIOD_LABEL}, ending with the last day the search records cover.
#
# We set the cutoff from the network audit, where the last search by another agency falls on {SHARING_END_LABEL}, and the notebook stops with an error if that day changes. The event log shows the network shares removed on the same day. We assign each search to a period by its {STUDY_TIMEZONE} local date, converted from the UTC timestamps in the exports.
#
# The searches and agencies in the sections on how {LOCALITY_NAME} and other agencies used the data cover the before period only. The since period is used in "What changed", which compares the two periods: the searches by other agencies after the cutoff, the {LOCALITY_NAME} searches before and after it, and the shared-networks list.
#
# ## Data Files & Preparation
#
# Appendix A provides additional field definitions.
#
# ### Flock Organization Audit Log
#
# The monthly exports for {GUIDE_EXPORT_MONTHS} come from the {LOCALITY_NAME} FOIA records. Each row records a search by a {LOCALITY_NAME} user. We removed personally identifiable information from the copy used for analysis.
#
# - `Org Name` identifies the searching organization.
# - `Search Time` is the recorded UTC timestamp.
# - `ID` identifies the search.
# - `Reason` is the recorded reason text. The export came without a definition of the field’s structure, but from the pattern of the entries we inferred that it starts with a category and can include additional text after a spaced dash.
# - `Case #` records the case reference. A blank field has no recorded entry, and asterisks indicate a masked value.
#
# ### Flock Network Audit Log
#
# The monthly exports for {GUIDE_EXPORT_MONTHS} come from the {LOCALITY_NAME} FOIA records. Only the August export lists searches by other agencies, so we used it to count outside-agency searches in the before period. The September and October exports list only searches by {LOCAL_POLICE_DEPARTMENT_NAME}; we used them to check that no other agency searched in the since period. We removed personally identifiable information from the copies used for analysis.
#
# Each row records a search involving {LOCALITY_NAME}’s shared network. The export provides no search results.
#
# - `Org Name` identifies the agency that ran the search.
# - `ID`, `Search Time`, and `Reason` have the same meanings as in the [Flock Organization Audit Log](#flock-organization-audit-log).
# - `Total Networks Searched` gives the scope of the search. Each row contributes one search, regardless of that value.
#
# ### SharedNetworks Snapshot
#
# The snapshot comes from the {LOCALITY_NAME} FOIA records. Each row describes a sharing relationship as of {GUIDE_SHARING_DATE}.
#
# - `Organization Name` identifies the agency.
# - `Networks I'm Sharing` is populated when {LOCALITY_NAME} shared with the agency.
# - `Networks Shared With Me` is populated when the agency shared with {LOCALITY_NAME}. Both fields can be populated.
#
# ### Flock Event Log
#
# This log comes from the {LOCALITY_NAME} FOIA records. Each row records an action in the Flock system, such as creating or deleting a network share, updating a user account or role, editing a hotlist, or creating a data export. Camera captures and user searches are separate types of records. [Flock’s description of captures and search audits](https://www.flocksafety.com/blog/how-flock-license-plate-reader-cameras-work-what-they-capture-what-they-dont-and-the-guardrails-around-their-use)
#
# - `Timestamp` and `Event Id` establish the order of events.
# - `Event Type` gives the action, such as create or delete.
# - `Entity Type` identifies what the action affected, such as a network share.
# - `User` identifies the recorded actor, including the system label `Auto-approved`.
# - `Entity Details` can identify the network, recipient, and settings or permissions affected.

# %%
logger.info('Loading supplied audit sources')
audit_db_con = get_db(AUDIT_SOURCES)
# Audit sources are in-memory DuckDB tables with normalized full source columns.
# For a quick source check: query('SELECT * FROM organization_audit LIMIT 5', audit_db_con)
prepare(audit_db_con, start=NETWORK_SHARING_ACTIVE_START, end=NETWORK_SHARING_ACTIVE_END,
        timezone=STUDY_TIMEZONE, local_agency=LOCAL_AGENCY_LABEL, audits=AUDIT_TABLES)

source_manifest = manifest(audit_db_con, AUDIT_SOURCES, provenance_files=FOIA_RECORD_FILES, source_ids=LOCAL_SOURCE_IDS)

# %% tags=["report_internal"]
# Every search in every export, for the whole period of the data, not just the "before" window.
for _kind, _view in (('network', 'all_network_searches'), ('organization', 'all_organization_searches')):
    audit_db_con.execute(f'CREATE OR REPLACE VIEW {_view} AS ' + ' UNION ALL BY NAME '.join(
        f'SELECT * FROM {table}_typed' for table in AUDIT_TABLES if table.startswith(_kind)))
_search_span = query('''SELECT min(local_date) AS first_date, max(local_date) AS last_date FROM all_network_searches''', audit_db_con).iloc[0]
DATA_FIRST_DATE, DATA_LAST_DATE = _search_span.first_date, _search_span.last_date
GUIDE_EXPORT_MONTHS = f'{pd.Timestamp(DATA_FIRST_DATE):%B}–{pd.Timestamp(DATA_LAST_DATE):%B %Y}'
_last_outside = query("SELECT max(local_date) AS last_date FROM all_network_searches WHERE agency_group='Outside'", audit_db_con).last_date.iloc[0]


def _day_label(first, last):
    first, last = pd.Timestamp(first), pd.Timestamp(last)
    if first.date() == last.date():
        return f'{first:%B} {first.day}'
    return f'{first:%B} {first.day}–{last.day}' if first.month == last.month else f'{first:%B} {first.day}–{last:%B} {last.day}'


# The "since" period starts the day after the sharing end date and ends with the last day the search records cover.
NETWORK_SHARING_ENDED_START = (date.fromisoformat(SHARING_END_DATE) + timedelta(days=1)).isoformat()
NETWORK_SHARING_ENDED_PERIOD_LABEL = _day_label(NETWORK_SHARING_ENDED_START, DATA_LAST_DATE).replace('–', ' to ') if pd.Timestamp(NETWORK_SHARING_ENDED_START).month != pd.Timestamp(DATA_LAST_DATE).month else _day_label(NETWORK_SHARING_ENDED_START, DATA_LAST_DATE)
require_claim(str(_last_outside)[:10] == SHARING_END_DATE,
              f'SHARING_END_DATE is {SHARING_END_DATE} (the last day another agency searched), but the last such search is on {_last_outside}')

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# ### ICE 287(g) Participating Agencies
#
# The [ICE roster workbook](https://www.ice.gov/file-download/download/public/209716) we downloaded on {GUIDE_ICE_CAPTURE} lists law enforcement agencies and their agreements. We use agency name and state to identify matches. A single agency can have multiple agreements, each with its own recorded signing date.

# %%
ICE_ROSTER_SOURCE = inputs.file(DEFAULT_ROSTER.relative_to(DEFAULT_DATA_DIR).as_posix())
inputs.file((DEFAULT_ROSTER.parent / ROSTER_SOURCES_FILE).relative_to(DEFAULT_DATA_DIR).as_posix())  # load_287g_agencies also reads the roster's capture record
ice_287g_roster = load_287g_agencies(ICE_ROSTER_SOURCE)
ICE_ALIASES_SOURCE = inputs.file((DEFAULT_ROSTER.parent / ROSTER_ALIASES_FILE).relative_to(DEFAULT_DATA_DIR).as_posix())
ice_287g_aliases = load_aliases(ICE_ALIASES_SOURCE)

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# ### Institute for Justice Database of ALPR Abuse
#
# The {GUIDE_IJ_CAPTURE} extract of the [Institute for Justice Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) contains one row per reported incident. We use the incident ID, date, and type to summarize the database and the summaries and linked articles to understand individual incidents.

# %%
IJ_SOURCE = inputs.file(f'{IJ_DATA_DIR}/ij/ij_alpr_abuse.csv')
ij_all_incidents = load_ij_misuse_incidents(IJ_SOURCE)

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# We used AI tools to suggest matches between agencies in the linked articles and the agencies that searched {LOCALITY_NAME}’s Flock data (the “How did other agencies use {LOCALITY_NAME}'s Flock data when it was shared?” section). A person reviewed every article with several possible agencies and every suggestion below a confidence cutoff of 90%. Suggestions at or above the cutoff that no person reviewed were accepted as the AI tool made them, so they are agent matches, not manually reviewed ones. Where we recorded a manual decision, it took precedence. We also recorded corrections where the source article clarified or contradicted the database entry. Appendix B lists the substantive edits in the manual corrections.

# %%
try:
    IJ_MATCHES_SOURCE = inputs.file(f'{IJ_DATA_DIR}/ij/ij_flock_matches.csv')
    IJ_CORRECTIONS_SOURCE = inputs.file(f'{IJ_DATA_DIR}/ij/ij_corrections.csv')
except FileNotFoundError as error:
    raise FileNotFoundError(f'{error}. Run `poetry run poe ij export --data-dir ../data/{IJ_DATA_DIR}` from code/ first (see MISUSE_ARTICLE_REVIEW.md).') from error
misuse_articles = load_ij_matches(IJ_SOURCE, IJ_MATCHES_SOURCE, IJ_CORRECTIONS_SOURCE)

# %% [markdown] tags=["report_internal"]
# ## Data Quality Check

# %%
audit_quality = quality(audit_db_con, AUDIT_TABLES)
for field in ['missing_ids', 'repeated_id_rows', 'invalid_timestamps', 'unknown_agency_rows']:
    if audit_quality[field].sum():
        raise ValueError(f'Quality gate failed: {field}; inspect audit_quality before interpretation')

event_quality = query('''SELECT count(*) AS rows,count(DISTINCT event_id) AS distinct_ids,
      count(*) FILTER(WHERE event_id IS NULL) AS missing_ids,
      count(*) FILTER(WHERE event_at_utc IS NULL) AS invalid_timestamps,
      min(event_at_local) AS first_local,max(event_at_local) AS last_local FROM events''', audit_db_con)
event_quality_row = event_quality.iloc[0]
if (event_quality_row.invalid_timestamps or event_quality_row.missing_ids
        or event_quality_row.rows != event_quality_row.distinct_ids):
    raise ValueError('Event IDs/timestamps failed quality gate')

# %% [markdown] tags=["report_internal"]
# ## Prepare Output Directories

# %%
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# %% [markdown] tags=["markdown-template:executive-summary", "per-city"]
# # Executive summary
#
# On {SHARING_END_LABEL}, {LOCALITY_NAME} stopped sharing its Flock data with other agencies. The last search by another agency came the same afternoon, and the records show none from then until {DATA_LAST_LABEL}. {ALL_SHARES_REMOVED_SENTENCE} The Department told us it removed access from external agencies because Flock's system did not require a case number for other agencies' searches.
#
# Prior to that, {LOCALITY_NAME}'s Flock system was primarily a tool for outside agencies to search {LOCALITY_NAME}'s data.  From {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, {OUTSIDE_AGENCIES_BEFORE:,} outside agencies performed {outside_agency_search_count:,} searches involving {LOCALITY_NAME}’s Flock data, compared with {local_search_count:,} searches by {LOCALITY_NAME} PD; **outside agencies accounted for {outside_agency_search_share_pct:.1%} of {LOCALITY_NAME} Flock searches**. {SHARING_CHECKS_SENTENCE}
#
# The Township's own use of the system is governed by Saginaw Township Police Policy and Procedure 50A. It limits use to investigating misdemeanors and felonies or a specific threat to someone's well-being, requires a case number and a written justification for each search, keeps data for at most 30 days, and calls for quarterly audits by the Administrative Lieutenant. The sections below compare the records with these requirements.

# %%
# The executive summary is resolved in finalization, after its section metrics exist.

# %% [markdown] tags=["markdown-template:sharing-change-heading"]
# # What changed on {SHARING_END_LABEL}

# %%
report_markdown(notebook_markdown_template('sharing-change-heading', globals(), notebook_path=NOTEBOOK_PATH), 'sharing-change-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: What changed: calculations

# %% tags=["report_internal"]
# The sharing change as the records show it: the share events, the searches before and after, and the shared-networks snapshot.
daily_activity = query('''SELECT 'Organization audit' AS source, agency_group, local_date,count(*) AS rows
      FROM all_organization_searches GROUP BY 1,2,3
      UNION ALL SELECT 'Network audit',agency_group,local_date,count(*) FROM all_network_searches GROUP BY 1,2,3
      ORDER BY source,agency_group,local_date''', audit_db_con)

sharing_events = query('''SELECT event_type, count(*) AS events, min(event_at_local) AS first_at, max(event_at_local) AS last_at
      FROM events WHERE entity_type='networkShare' GROUP BY 1''', audit_db_con).set_index('event_type')


SHARES_CREATED_COUNT = int(sharing_events.events.get('create', 0))
SHARES_REMOVED_COUNT = int(sharing_events.events.get('delete', 0))
require_claim(bool(SHARES_CREATED_COUNT and SHARES_REMOVED_COUNT),
              f'the event log has networkShare create and delete events; it has {list(sharing_events.index)}')
SHARES_CREATED_DATE_LABEL = _day_label(sharing_events.first_at['create'], sharing_events.last_at['create'])
SHARES_REMOVED_DATE_LABEL = _day_label(sharing_events.first_at['delete'], sharing_events.last_at['delete'])
share_removals = query('''SELECT event_at_local, "user" AS actor FROM events
      WHERE entity_type='networkShare' AND event_type='delete' ''', audit_db_con)
SHARES_REMOVED_FIRST_TIME = f'{share_removals.event_at_local.min():%-I:%M %p}'
SHARES_REMOVED_LAST_TIME = f'{share_removals.event_at_local.max():%-I:%M %p}'
_remover_count = share_removals.actor.nunique()
SHARES_REMOVED_ACTOR_PHRASE = 'a single administrator account' if _remover_count == 1 else f'{_remover_count} administrator accounts'

# Which agencies each share was for: the event log's details name the network, the receiving organization and the permissions.
_share_events = event_details(audit_db_con)
_share_events = _share_events[_share_events.entity_type.eq('networkShare')].copy()
_share_events['receiving_organization'] = _share_events.receiving_organization.str.strip()  # some event details are padded with spaces
require_claim(set(_share_events.network_name.dropna()) == {LOCAL_FLOCK_NETWORK_NAME},
              f'every network share is for {LOCAL_FLOCK_NETWORK_NAME}; the log also names {sorted(set(_share_events.network_name.dropna()) - {LOCAL_FLOCK_NETWORK_NAME})}')
_created_for = set(_share_events[_share_events.event_type.eq('create')].receiving_organization.dropna())
_removed_for = set(_share_events[_share_events.event_type.eq('delete')].receiving_organization.dropna())
require_claim(not (_removed_for - _created_for),
              f'every removed share was created in the log; removals without a creation: {sorted(_removed_for - _created_for)}')
SHARES_CREATED_AGENCY_COUNT = len(_created_for)
SHARES_REMOVED_AGENCY_COUNT = len(_removed_for)
_not_removed = sorted(_created_for - _removed_for)
SHARES_NOT_REMOVED_COUNT = len(_not_removed)
SHARES_NOT_REMOVED_LIST = ' and '.join(_not_removed) if len(_not_removed) < 3 else ', '.join(_not_removed[:-1]) + ', and ' + _not_removed[-1]
_searches_by_agency = query('SELECT org_name, count(*) AS n FROM all_network_searches GROUP BY 1', audit_db_con)
NOT_REMOVED_AGENCY_SEARCH_COUNT = int(_searches_by_agency[_searches_by_agency.org_name.isin(_not_removed)].n.sum())
require_claim(NOT_REMOVED_AGENCY_SEARCH_COUNT == 0,
              f'the agencies with no removal in the log did not search ({NOT_REMOVED_AGENCY_SEARCH_COUNT:,} searches)')

# The share requests choose agencies in bulk, by distance or by state, rather than one at a time.
_requests = query('''SELECT event_at_local, entity_details FROM events
      WHERE entity_type='shareRequest' AND event_type='create' ORDER BY event_at_local''', audit_db_con)
_request_fields = [detail_fields(text or '') for text in _requests.entity_details]
SHARE_REQUEST_COUNT = len(_requests)
SHARE_REQUEST_DATE_LABEL = _day_label(_requests.event_at_local.min(), _requests.event_at_local.max()) if SHARE_REQUEST_COUNT else ''
_radii = [f['Radius (miles)'] for f in _request_fields if f.get('Network Selection Mode') == 'Radius']
_states = sorted({f['State'] for f in _request_fields if f.get('Network Selection Mode') == 'Outside My State' and f.get('State')})
_request_parts = ([f"{len(_radii)} for agencies within {' and '.join(_radii)} miles"] if _radii else []) + (
    [f"{len(_states)} for agencies in {', '.join(_states[:-1])}{', and ' if len(_states) > 2 else ' and '}{_states[-1]} (the log's “Outside My State” selection)"] if len(_states) > 1 else [])
SHARE_REQUEST_PHRASE = '; '.join(_request_parts)
SHARE_REQUEST_PERMISSIONS = ' and '.join(sorted({f.get('Permissions', '') for f in _request_fields if f.get('Permissions')}))

SNAPSHOT_OUTWARD_COUNT = int(query("SELECT count(*) AS n FROM shared_networks WHERE length(trim(coalesce(networks_i_m_sharing, ''))) > 0",
                                   audit_db_con).n.iloc[0])
require_claim(SNAPSHOT_OUTWARD_COUNT == 0,
              f'the shared-networks list shows no external agencies; it shows {SNAPSHOT_OUTWARD_COUNT}')
ALL_SHARES_REMOVED_SENTENCE = (
    f'All shares were removed on {SHARES_REMOVED_DATE_LABEL}: the event log records {SHARES_REMOVED_COUNT:,} removals, '
    f'and the {SHARING_SNAPSHOT_DATE} list shows no external agencies.')

_last_outside_at = pd.Timestamp(query("SELECT max(search_at_local) AS t FROM all_network_searches WHERE agency_group='Outside'",
                                      audit_db_con).t.iloc[0])
LAST_OUTSIDE_SEARCH_TIME = f'{_last_outside_at:%-I:%M %p}'
LAST_OUTSIDE_SEARCH_LABEL = _day_label(_last_outside_at, _last_outside_at)
DATA_LAST_LABEL = _day_label(DATA_LAST_DATE, DATA_LAST_DATE)


def _count(view, group, when, distinct_agencies=False):
    column = 'count(DISTINCT org_name)' if distinct_agencies else 'count(*)'
    return int(query(f"SELECT {column} AS n FROM {view} WHERE agency_group='{group}' AND local_date {when} DATE '{SHARING_END_DATE}'",
                     audit_db_con).n.iloc[0])


OUTSIDE_SEARCHES_BEFORE = _count('all_network_searches', 'Outside', '<=')
OUTSIDE_AGENCIES_BEFORE = _count('all_network_searches', 'Outside', '<=', distinct_agencies=True)
# PP 50A asks for a case number on every search; the network audit shows which outside searches had none.
OUTSIDE_NO_CASE_COUNT = int(query(f"""SELECT count(*) AS n FROM all_network_searches
      WHERE agency_group='Outside' AND case_status='Blank' AND local_date <= DATE '{SHARING_END_DATE}'""", audit_db_con).n.iloc[0])
OUTSIDE_NO_CASE_PCT = OUTSIDE_NO_CASE_COUNT / OUTSIDE_SEARCHES_BEFORE

# %% [markdown] tags=["markdown-template:sharing-change-summary"]
# On {SHARING_END_LABEL}, {LOCALITY_NAME} stopped sharing its Flock data with other agencies. The Department told us it did so because Flock's system did not require a case number for other agencies' searches.
#
# **What the records show.** The administrative event log records {SHARES_CREATED_COUNT:,} network shares created ({SHARES_CREATED_DATE_LABEL}) and {SHARES_REMOVED_COUNT:,} removed. All of the removals are on {SHARES_REMOVED_DATE_LABEL}, between {SHARES_REMOVED_FIRST_TIME} and {SHARES_REMOVED_LAST_TIME}, by {SHARES_REMOVED_ACTOR_PHRASE}. The last search of {LOCALITY_NAME}'s data by another agency is at {LAST_OUTSIDE_SEARCH_TIME} that day. Before then, other agencies searched every day the search records cover: {OUTSIDE_SEARCHES_BEFORE:,} searches by {OUTSIDE_AGENCIES_BEFORE:,} agencies from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}. {ALL_SHARES_REMOVED_SENTENCE} The event log names the receiving agency for each share. It records {SHARES_CREATED_COUNT:,} shares created for {SHARES_CREATED_AGENCY_COUNT:,} agencies and removals for {SHARES_REMOVED_AGENCY_COUNT:,} of them. {SHARES_NOT_REMOVED_COUNT} agencies, {SHARES_NOT_REMOVED_LIST}, have no removal in the log, although the {SHARING_SNAPSHOT_DATE} list shows no external agencies, so the log does not explain if or how their access ended.

# %%
report_markdown(notebook_markdown_template('sharing-change-summary', globals(), notebook_path=NOTEBOOK_PATH), 'sharing-change-summary')

# %% alt="Two stacked daily charts for the whole period of the search data: searches by other agencies, which stop on one date, and searches by local users, which continue."
# The cutoff is read from the data (the last day with an outside-agency search). It is Saginaw's finding;
# generalize or drop this chart when another locality has no cutoff.
outside_daily_activity = daily_activity.loc[
    daily_activity.source.eq('Network audit') & daily_activity.agency_group.eq('Outside')
].copy()
outside_daily_activity['local_date'] = pd.to_datetime(outside_daily_activity.local_date)
outside_daily_activity = outside_daily_activity.set_index('local_date').rows
# The whole period of the search data, so the days after the cutoff show too.
study_days = pd.date_range(DATA_FIRST_DATE, DATA_LAST_DATE)
outside_daily_activity = outside_daily_activity.reindex(study_days, fill_value=0)
local_daily_activity = daily_activity.loc[
    daily_activity.source.eq('Organization audit') & daily_activity.agency_group.eq('Local')
].assign(local_date=lambda frame: pd.to_datetime(frame.local_date)).set_index('local_date').rows.reindex(study_days, fill_value=0)
last_outside_search_date = outside_daily_activity[outside_daily_activity.gt(0)].index.max()

fig, (ax_outside, ax_local) = plt.subplots(2, 1, figsize=(11, 7), sharex=True, layout='constrained')
ax_outside.bar(study_days, outside_daily_activity.values, color=BLUE, width=.8)
ax_local.bar(study_days, local_daily_activity.values, color=GOLD, width=.8)
for ax_panel in (ax_outside, ax_local):
    ax_panel.axvline(last_outside_search_date + pd.Timedelta(hours=12), color='#b00020', linestyle='--', linewidth=1.5)
    ax_panel.grid(axis='y', alpha=.2)
    ax_panel.set_axisbelow(True)
    ax_panel.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
ax_outside.set(title=f'Searches of {LOCALITY_NAME} data by other agencies', ylabel='Recorded searches')
ax_local.set(title=f'Searches by {LOCALITY_NAME} users', ylabel='Recorded searches')
ax_outside.annotate(
    f'Last search by another agency: {last_outside_search_date:%B} {last_outside_search_date.day}\n'
    f'None recorded from {(last_outside_search_date + pd.Timedelta(days=1)):%B} {(last_outside_search_date + pd.Timedelta(days=1)).day} on',
    xy=(last_outside_search_date + pd.Timedelta(hours=12), outside_daily_activity.max() * .9),
    xytext=(10, 0), textcoords='offset points', color='#b00020', fontweight='bold', va='center',
)
ax_local.set_xlim(study_days[0] - pd.Timedelta(days=.6), study_days[-1] + pd.Timedelta(days=.6))
ax_local.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=1))
ax_local.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
ax_local.set_xlabel(f'{STUDY_TIMEZONE} date')
figman.render(fig, 'sharing_cutoff_daily_searches',
              alt_text=f'Two stacked daily bar charts for {study_days[0]:%B} {study_days[0].day} to {study_days[-1]:%B} {study_days[-1].day}: searches by other agencies run in the thousands per day, then stop after {last_outside_search_date:%B} {last_outside_search_date.day}, while searches by local users continue at a lower rate.')

# %% [markdown] tags=["markdown-template:before-sharing-ended", "data-methods-guide"]
# # How was {LOCALITY_NAME}'s Flock data used before {SHARING_END_LABEL}?

# %%
report_markdown(notebook_markdown_template('before-sharing-ended', globals(), notebook_path=NOTEBOOK_PATH), 'before-sharing-ended')

# %% [markdown] tags=["markdown-template:local-use-heading", "data-methods-guide"]
# ## How did {LOCALITY_NAME} use Flock data?

# %%
report_markdown(notebook_markdown_template('local-use-heading', globals(), notebook_path=NOTEBOOK_PATH), 'local-use-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: Usage by local users: calculations

# %%
local_documentation_detail = query(f'''SELECT {DETAIL_COLUMNS},
      strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0 AS has_reason_suffix
      FROM local_searches ORDER BY search_at_utc,id''', audit_db_con)

# Headline count uses the primary window; this detail is reused for safeguards.
local_search_count = len(local_documentation_detail)

# %% [markdown] tags=["markdown-template:flock-usage-intro"]
# From {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, records show {local_search_count:,} Flock searches by {LOCALITY_NAME} PD, between around 10 and 80 depending on the day.  Top reasons given for searches were theft (including vehicle theft), wanted persons, and property damage.

# %%
report_markdown(notebook_markdown_template('flock-usage-intro', globals(), notebook_path=NOTEBOOK_PATH), 'flock-usage-intro')

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
local_daily_activity = daily_activity.loc[
    daily_activity.source.eq('Organization audit')
    & daily_activity.agency_group.eq('Local')
].copy()
local_daily_activity['local_date'] = pd.to_datetime(local_daily_activity.local_date)
local_daily_activity = local_daily_activity.loc[
    local_daily_activity.local_date.ge(pd.Timestamp(NETWORK_SHARING_ACTIVE_START))
    & local_daily_activity.local_date.lt(pd.Timestamp(NETWORK_SHARING_ACTIVE_END))
]

fig, ax = plt.subplots(figsize=(11, 4.8), layout='constrained')
ax.plot(local_daily_activity.local_date, local_daily_activity.rows, color=GOLD, marker='o', markersize=3)
ax.set(
    title=f"Daily searches recorded by {LOCALITY_NAME} users · {NETWORK_SHARING_ACTIVE_PERIOD_RANGE}",
    ylabel='Recorded searches',
    ylim=(0, None),
)
ax.grid(axis='y', alpha=.2)
ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
ax.set_xlim(pd.Timestamp(NETWORK_SHARING_ACTIVE_START), pd.Timestamp(NETWORK_SHARING_ACTIVE_END) - pd.Timedelta(days=1))
ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
ax.set_xlabel(f'{STUDY_TIMEZONE} date')
figman.render(fig, 'local_daily_activity',
              alt_text=f'Line chart of daily recorded {LOCALITY_NAME}-user searches in the primary local-date window.')

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
local_reason_summary = summarize_local_reasons(local_documentation_detail)

local_reason_chart_data = local_reason_summary.sort_values('searches', ascending=True)
fig, ax = plt.subplots(figsize=(11, max(3, .44 * len(local_reason_chart_data) + 1.6)), layout='constrained')
local_reason_bars = ax.barh(
    local_reason_chart_data.reason_category,
    local_reason_chart_data.searches,
    color=BLUE,
)
ax.bar_label(local_reason_bars, labels=[f'{count:,}' for count in local_reason_chart_data.searches], padding=4)
ax.set(title=f'Most common recorded {LOCALITY_NAME} search reasons', xlabel='Recorded searches')
ax.grid(axis='x', alpha=.18)
ax.set_axisbelow(True)
figman.render(fig, 'local_search_reasons',
              alt_text=f'Horizontal bars showing recorded {LOCALITY_NAME}-user searches by reported reason category.')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# We used the [Flock Organization Audit Log](#flock-organization-audit-log) for the {LOCAL_POLICE_DEPARTMENT_NAME} search totals.
#
# We converted the recorded search timestamps from UTC to local time ({STUDY_TIMEZONE}), then selected entries labeled `{LOCAL_AGENCY_LABEL}` during the before period ({NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, inclusive). We used the same dates for the outside-agency comparison so both counts cover the same period. We counted each qualifying audit row as one recorded search, regardless of how many networks it queried. Grouping those rows by local calendar date produced the daily activity chart.
#
# For the search-reason chart, we grouped the same rows by the category recorded at the start of the `Reason` field. Where the entry contained a spaced dash (` - `), we treated the text before the first spaced dash as the category and the rest as additional detail. This reflects the pattern in the export. We omitted blank categories from the reason chart and kept those searches in the overall count. The chart shows the ten most frequent categories and includes any recorded immigration-related categories that fall outside the top ten.
#
# These calculations describe how often {LOCALITY_NAME} users searched and what reasons they recorded. The audit records the search activity and provides no search results.

# %% [markdown] tags=["markdown-template:agency-use-heading", "data-methods-guide"]
# ## How did other agencies use {LOCALITY_NAME}'s Flock data when it was shared?

# %%
report_markdown(notebook_markdown_template('agency-use-heading', globals(), notebook_path=NOTEBOOK_PATH), 'agency-use-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: Usage by other agencies: calculations

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
outside_agencies = query('''SELECT org_name,count(*) AS rows, count(*)*100.0/(SELECT count(*) FROM outside_primary) AS pct_of_outside_rows,
      count(DISTINCT name) AS distinct_exported_user_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM outside_primary GROUP BY org_name ORDER BY rows DESC,org_name''', audit_db_con)

outside_agency_search_count = int(outside_agencies.rows.sum())
study_period_label = NETWORK_SHARING_ACTIVE_PERIOD_LABEL
combined_recorded_search_count = outside_agency_search_count + local_search_count
outside_agency_search_share_pct = outside_agency_search_count / combined_recorded_search_count


# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# ### Agency geography lookup
#
# We manually reviewed the {HOME_STATE} agencies in the Flock audit to identify which belonged in the {HOME_COUNTY} group and which had statewide jurisdiction. We recorded those assignments using the department names as they appear in Flock. For other agencies, we looked for an unambiguous state name or abbreviation in the Flock label. When we could not resolve a state, the searches stayed in the overall outside-agency count and were omitted from the state and county percentages. The “How did other agencies use {LOCALITY_NAME}'s Flock data when it was shared?” section explains how we counted searches by {HOME_STATE} agencies outside the {HOME_COUNTY} group.

# %%
SUPPLEMENTAL_AGENCY_SOURCE = inputs.file(SUPPLEMENTAL_AGENCY_DATA.relative_to(DEFAULT_DATA_DIR).as_posix())
supplemental_agency_data = pd.read_csv(
    SUPPLEMENTAL_AGENCY_SOURCE, dtype=str, keep_default_na=False)
agency_geography = classify_agencies(outside_agencies, supplemental_agency_data, home_county=HOME_COUNTY.removesuffix(' County'))
HOME_COUNTY_GROUP = f'{HOME_COUNTY}: reviewed'  # the county_group classify_agencies gives the home county's agencies
agency_state_breakdown = (
    agency_geography.groupby('state_group', as_index=False)
    .agg(agency_labels=('org_name', 'nunique'), search_rows=('rows', 'sum'))
    .sort_values('search_rows', ascending=False)
)
agency_state_breakdown['pct_outside_rows'] = agency_state_breakdown.search_rows / outside_agency_search_count
# The exported agency table: the outside-agency counts with each agency's state and county classification.
outside_agencies_classified = outside_agencies.merge(
    agency_geography.drop(columns='rows'), on='org_name', how='left', validate='one_to_one')
outside_searches_per_local_search = outside_agency_search_count / local_search_count

# State and county shares use outside-agency searches with an identified state.
# TODO: Manual review found no Michigan agencies among these unresolved labels.
# Include their searches in both outside-area numerators and the denominator
# without requiring a specific state assignment.
state_searches = agency_state_breakdown
guide_unknown_state_labels = int(state_searches.loc[
    state_searches.state_group.eq('Unknown / multistate / federal'), 'agency_labels'
].sum())
identified_state_search_count = int(state_searches.loc[
    ~state_searches.state_group.eq('Unknown / multistate / federal'), 'search_rows'
].sum())
outside_searches_other_state_count = int(state_searches.loc[
    ~state_searches.state_group.isin(['Unknown / multistate / federal', HOME_STATE]), 'search_rows'
].sum())
identified_state_searches = state_searches.loc[
    ~state_searches.state_group.eq('Unknown / multistate / federal')
].sort_values('search_rows', ascending=False)
identified_searches_by_state = identified_state_searches.set_index('state_group').search_rows
top_search_state = str(identified_state_searches.iloc[0].state_group)
top_search_count = int(identified_searches_by_state.loc[top_search_state])
home_state_search_count = int(identified_searches_by_state.get(HOME_STATE, 0))
states_above_home = identified_state_searches.loc[
    identified_state_searches.search_rows.gt(home_state_search_count)
]
has_state_above_home = home_state_search_count > 0 and not states_above_home.empty
if has_state_above_home:
    state_above_home = str(states_above_home.iloc[0].state_group)
    state_above_home_count = int(identified_searches_by_state.loc[state_above_home])
    state_above_home_pct_more = state_above_home_count / home_state_search_count - 1
    other_top_states = identified_state_searches.loc[
        ~identified_state_searches.state_group.isin([HOME_STATE, state_above_home]), 'state_group'
    ].head(4).tolist()

michigan_agencies = agency_geography.loc[
    agency_geography.state_code.eq('MI')
]
michigan_search_count = int(michigan_agencies.rows.sum())
home_county_search_count = int(agency_geography.loc[
    agency_geography.county_group.eq(HOME_COUNTY_GROUP), 'rows'
].sum())
outside_home_county_identified_search_count = identified_state_search_count - home_county_search_count
outside_home_county_identified_search_share_pct = (
    outside_home_county_identified_search_count / identified_state_search_count
)
outside_michigan_identified_search_share_pct = (
    outside_searches_other_state_count / identified_state_search_count
)
# Everything that quotes these shares uses these strings, so the text, the pie titles and the alt text always agree.
# `format_percent_without_rounding_to_0_or_100` adds decimals when a fraction is within a hair of 100%, so it never prints as "100%".
# The county share is so close to 100% that two decimals say more than one, so this label asks for at least two.
OUTSIDE_HOME_COUNTY_SHARE_LABEL = format_percent_without_rounding_to_0_or_100(outside_home_county_identified_search_share_pct, min_decimals=2)
OUTSIDE_MICHIGAN_SHARE_LABEL = format_percent_without_rounding_to_0_or_100(outside_michigan_identified_search_share_pct)

# %%
# How the home agency's own searches compare with the individual agencies that searched its data in the same period.
outside_agency_count = len(outside_agencies)
agencies_above_local = outside_agencies.loc[outside_agencies.rows.gt(local_search_count)]
agencies_above_local_count = len(agencies_above_local)
has_agency_above_local = local_search_count > 0 and agencies_above_local_count > 0
if has_agency_above_local:
    top_agency_name = str(outside_agencies.iloc[0].org_name)
    top_agency_search_count = int(outside_agencies.iloc[0].rows)
    top_agency_times_local = top_agency_search_count / local_search_count

# %% [markdown] tags=["markdown-template:comparison-share-note"]
# While network sharing was active, outside agencies performed {outside_agency_search_count:,} searches during {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, accounting for {outside_agency_search_share_pct:.1%} of all recorded searches, and making about {outside_searches_per_local_search:,.0f} times as many as the {local_search_count:,} searches as {LOCALITY_NAME} PD.


# %%
report_markdown(notebook_markdown_template('comparison-share-note', globals(), notebook_path=NOTEBOOK_PATH), 'comparison-share-note')

# %%
local_search_share_pct = local_search_count / combined_recorded_search_count
fig, ax = plt.subplots(figsize=(8, 5.2), layout='constrained')
share_wedges, _ = ax.pie(
    [local_search_count, outside_agency_search_count],
    startangle=90,
    colors=[GOLD, BLUE],
    wedgeprops={'edgecolor': 'white', 'linewidth': 1},
)
ax.set_title(
    f"Share of recorded searches in the matched {pd.Timestamp(NETWORK_SHARING_ACTIVE_START):%B} comparison"
)
ax.legend(
    share_wedges,
    [
        f'{LOCALITY_NAME} users: {local_search_count:,} ({local_search_share_pct:.3%})',
        f'Other agencies: {outside_agency_search_count:,} ({outside_agency_search_share_pct:.3%})',
    ],
    loc='lower center', bbox_to_anchor=(.5, -.08), frameon=False,
)
ax.text(
    0, 0, f'{combined_recorded_search_count:,}\nrecorded searches',
    ha='center', va='center', fontsize=12, fontweight='bold',
)
ax.annotate(
    f'{LOCALITY_NAME} slice is too small to see at this scale',
    xy=(.02, .05), xytext=(-1.2, .65),
    arrowprops={'arrowstyle': '->', 'color': GOLD},
    color=GOLD, fontweight='bold',
)
figman.render(fig, 'local_vs_outside_searches',
              alt_text=f'Comparison of recorded {LOCALITY_NAME}-user and outside-agency searches in the matched primary window.')

# %% [markdown] tags=["markdown-template:agency-geography-summary"]
#
# {OUTSIDE_HOME_COUNTY_SHARE_LABEL} of searches were from agencies outside of {HOME_COUNTY}, and {OUTSIDE_MICHIGAN_SHARE_LABEL} were from outside of {HOME_STATE}.

# %%
report_markdown(notebook_markdown_template('agency-geography-summary', globals(), notebook_path=NOTEBOOK_PATH), 'agency-geography-summary')

# %%
def draw_agency_geography_pie(
    ax, outside_count, outside_label, local_count, local_label, outside_share, title, share_label,
    *, title_size=14, legend_size=10,
):
    """Draw one independently titled pie using the identified-state denominator."""
    wedges, _ = ax.pie(
        [outside_count, local_count], startangle=90, colors=[BLUE, GOLD],
        wedgeprops={'edgecolor': 'white', 'linewidth': 1},
    )
    ax.set_title(f'{share_label} {title}', fontweight='bold', fontsize=title_size)
    ax.legend(
        wedges,
        [
            f'{outside_label}: {outside_count:,} ({outside_share:.1%})',
            f'{local_label}: {local_count:,} ({local_count / identified_state_search_count:.1%})',
        ],
        loc='upper center', bbox_to_anchor=(.5, -.04), frameon=False, fontsize=legend_size,
    )
    ax.set_aspect('equal')


geography_pies = [
    (
        'agency_searches_outside_home_county',
        outside_home_county_identified_search_count, f'Outside {HOME_COUNTY}',
        home_county_search_count, HOME_COUNTY,
        outside_home_county_identified_search_share_pct, f'outside {HOME_COUNTY}', OUTSIDE_HOME_COUNTY_SHARE_LABEL,
    ),
    (
        'agency_searches_outside_home_state',
        outside_searches_other_state_count, f'Outside {HOME_STATE}',
        michigan_search_count, HOME_STATE,
        outside_michigan_identified_search_share_pct, f'outside {HOME_STATE}', OUTSIDE_MICHIGAN_SHARE_LABEL,
    ),
]
for name, outside_count, outside_label, local_count, local_label, share, title, share_label in geography_pies:
    standalone_fig, standalone_ax = plt.subplots(figsize=(6.6, 5), layout='constrained')
    draw_agency_geography_pie(
        standalone_ax, outside_count, outside_label, local_count, local_label, share, title, share_label,
    )
    figman.save_unnumbered(standalone_fig, name, bbox_inches=None)

# The report shows both pies in one image, with a centered caption below them.
fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.7), layout='constrained')
for ax, chart in zip(axes, geography_pies):
    _, outside_count, outside_label, local_count, local_label, share, title, share_label = chart
    draw_agency_geography_pie(
        ax, outside_count, outside_label, local_count, local_label, share, title, share_label,
        title_size=11, legend_size=7.5,
    )
fig.supxlabel('Agency home location', fontsize=11, fontstyle='italic')
figman.render(
    fig, 'agency_searches_by_home_location', numbered=False,
    alt_text=f'Two pie charts of searches by agency home location: {OUTSIDE_HOME_COUNTY_SHARE_LABEL} outside {HOME_COUNTY} and {OUTSIDE_MICHIGAN_SHARE_LABEL} outside {HOME_STATE}.')

# %% [markdown] tags=["markdown-template:agency-state-summary", "optional"]
# {HOME_STATE} was not even the top searcher of {LOCALITY_NAME}'s Flock data; {state_above_home} performed {state_above_home_count:,} searches, {state_above_home_pct_more:.0%} more than {HOME_STATE}'s {home_state_search_count:,}. Other top states include {other_top_states[0]}, {other_top_states[1]}, {other_top_states[2]}, and {other_top_states[3]}.

# %%
if has_state_above_home:
    report_markdown(notebook_markdown_template('agency-state-summary', globals(), notebook_path=NOTEBOOK_PATH), 'agency-state-summary')

# %%
top_identified_states = identified_state_searches.head(12).sort_values('search_rows')
fig, ax = plt.subplots(figsize=(13, 5.2), layout='constrained')
state_bars = ax.barh(top_identified_states.state_group, top_identified_states.search_rows, color=BLUE)
ax.bar_label(state_bars, labels=[f'{count:,}' for count in top_identified_states.search_rows], padding=3)
ax.set(
    title='Outside-agency searches by agency home state · top 12',
    xlabel='Recorded searches',
)
ax.grid(axis='x', alpha=.18)
ax.set_axisbelow(True)
figman.render(fig, 'outside_agency_searches_by_state',
              alt_text=f'Horizontal bars show outside-agency searches by identified agency home state, with {top_identified_states.state_group.iloc[-1]} first; agency home location is not search location.')


# %% [markdown] tags=["markdown-template:agency-volume-comparison", "optional"]
# {agencies_above_local_count:,} of the {outside_agency_count:,} outside agencies searched {LOCALITY_NAME}'s Flock data more often than {LOCALITY_NAME} PD did ({local_search_count:,} searches). {top_agency_name} searched the most, {top_agency_search_count:,} times, about {top_agency_times_local:,.0f} times as often as {LOCALITY_NAME} PD.

# %%
if has_agency_above_local:
    report_markdown(notebook_markdown_template('agency-volume-comparison', globals(), notebook_path=NOTEBOOK_PATH), 'agency-volume-comparison')

# %%
top_outside_agencies = outside_agencies.head(12)[['org_name', 'rows']]
agency_volume_chart_data = pd.concat([
    top_outside_agencies,
    pd.DataFrame({'org_name': [f'{LOCALITY_NAME} PD'], 'rows': [local_search_count]}),
]).sort_values('rows')
agency_volume_colors = [GOLD if name == f'{LOCALITY_NAME} PD' else BLUE for name in agency_volume_chart_data.org_name]
fig, ax = plt.subplots(figsize=(13, 5.6), layout='constrained')
agency_volume_bars = ax.barh(agency_volume_chart_data.org_name, agency_volume_chart_data.rows, color=agency_volume_colors)
ax.bar_label(agency_volume_bars, labels=[f'{count:,}' for count in agency_volume_chart_data.rows], padding=3)
ax.set(
    title=f'Searches of {LOCALITY_NAME}\'s Flock data by agency · top 12 outside agencies and {LOCALITY_NAME} PD',
    xlabel='Recorded searches',
)
ax.grid(axis='x', alpha=.18)
ax.set_axisbelow(True)
figman.render(fig, 'searches_by_agency',
              alt_text=f'Horizontal bars show searches of {LOCALITY_NAME}\'s Flock data by the {len(top_outside_agencies)} outside agencies that searched most, with {top_outside_agencies.org_name.iloc[0]} first, next to the {local_search_count:,} searches by {LOCALITY_NAME} PD.')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# For the comparison by agency, we counted outside searches by the organization label Flock supplied, over the same window as the other comparisons in this section, and compared each agency's count with the {local_search_count:,} searches by {LOCALITY_NAME} PD. The chart shows the twelve outside agencies with the most searches and {LOCALITY_NAME} PD for comparison. Agency labels are shown as Flock recorded them.

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# We used the main export of the [Flock Network Audit Log](#flock-network-audit-log) and applied the same local-date window as in the “How did {LOCALITY_NAME} use Flock data?” section. We counted rows with a nonblank organization label other than `{LOCAL_AGENCY_LABEL}` as outside searches. We used search IDs to check whether the same search appeared in both logs. We took local searches from the Flock Organization Audit Log and counted only outside-agency searches from the Flock Network Audit Log. The outside share is the outside count divided by the sum of the {LOCALITY_NAME} and outside counts. The search ratio is the outside count divided by the {LOCALITY_NAME} count.
#
# For the geographic comparisons, we grouped searches by the organization label Flock supplied. We used the [Agency geography lookup](#agency-geography-lookup) where available and otherwise inferred the state from the agency label when possible. The classification describes the agency’s home jurisdiction. We manually classified agencies identified as being in {HOME_STATE} and counted searches by those we verified as being in {HOME_COUNTY}. Both geography percentages use outside searches with an identified state as the denominator. {guide_unknown_state_labels:,} agencies were omitted from these percentages because our parser could not identify their state. The outside-county numerator is that denominator minus the reviewed {HOME_COUNTY} total, so statewide {HOME_STATE} agencies contribute to the outside-county share.

# %% [markdown]
#
# %% [markdown] tags=["markdown-template:misuse-agencies-heading", "data-methods-guide"]
# ## Which agencies that searched {LOCALITY_NAME}'s Flock data have public reports of misuse?

# %%
report_markdown(notebook_markdown_template('misuse-agencies-heading', globals(), notebook_path=NOTEBOOK_PATH), 'misuse-agencies-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: Agencies with misuse reports: calculations

# %%
sharing_snapshot = query('''SELECT *, row_number() OVER ()+1 AS source_record,
      coalesce(length(trim(networks_i_m_sharing))>0,false) AS outgoing,
      coalesce(length(trim(networks_shared_with_me))>0,false) AS incoming
      FROM shared_networks ORDER BY organization_name''', audit_db_con)

# The agencies that had access are the ones that searched. The records do not say who else was approved.
searching_agency_count = len(outside_agencies)


# %%
ij_agency_activity = outside_agencies[['org_name', 'rows', 'immigration_reason_rows']].copy()
ij_agency_activity[['matched_state_code', 'matched_agency_key']] = pd.DataFrame(
    [identity(name, None) for name in ij_agency_activity.org_name], index=ij_agency_activity.index)
ij_agency_activity = (
    ij_agency_activity.groupby(['matched_state_code', 'matched_agency_key'], as_index=False)
    .agg(august_search_rows=('rows', 'sum'), august_immigration_rows=('immigration_reason_rows', 'sum'))
)
# One row per agency identity among the agencies that searched; labels of one identity are joined so each is matched.
searching_agency_identities = pd.DataFrame(
    [(*identity(name, None), name) for name in outside_agencies.org_name],
    columns=['snapshot_state_code', 'snapshot_agency_key', 'organization_name'],
).groupby(['snapshot_state_code', 'snapshot_agency_key'], as_index=False).agg(
    organization_name=('organization_name', lambda names: ' | '.join(sorted(set(names)))))
searching_agency_identities['outgoing'] = True
searching_agency_identities['incoming'] = False
misuse_snapshot_detail = misuse_detail_from_csv(misuse_articles, searching_agency_identities, ij_agency_activity)
misuse_shared_agency_summary = misuse_direction_summary(misuse_snapshot_detail, LOCALITY_NAME)
misuse_outward_sharing = misuse_shared_agency_summary.set_index('relationship_group').loc[f'{LOCALITY_NAME} sharing outward']
searching_agency_with_ij_report_count = int(misuse_outward_sharing.agencies_with_accepted_incidents)

ij_searching_agency_agencies = set(
    misuse_snapshot_detail.loc[
        misuse_snapshot_detail.outgoing.astype(bool)
        & pd.to_numeric(misuse_snapshot_detail.misuse_incident_rows, errors='coerce').fillna(0).gt(0),
        'organization_name',
    ].dropna().astype(str).str.strip()
)
ij_searching_agency_incidents = misuse_articles.loc[
    misuse_articles.matched_department.fillna('').astype(str).str.strip().isin(ij_searching_agency_agencies)
].drop_duplicates('incident_id').copy()
ij_searching_agency_incidents['incident_type'] = (
    ij_searching_agency_incidents.report_incident_type.fillna(ij_searching_agency_incidents.incident_type)
    .fillna('Not specified').replace('', 'Not specified')
    .replace({
        'Error': 'Misidentification',
        'Other Misuse': 'Other / Not Specified',
        'Not specified': 'Other / Not Specified',
    })
)
ij_searching_agency_type_counts = ij_searching_agency_incidents.incident_type.value_counts()
require_claim(not ij_searching_agency_type_counts.empty, 'some IJ incident matches an agency that searched')
ij_searching_agency_incident_count = int(ij_searching_agency_type_counts.sum())

searching_agency_with_ij_report_pct = (
    searching_agency_with_ij_report_count / searching_agency_count
)
ij_matched_agency_search_count = int(misuse_outward_sharing.august_search_rows)
ij_matched_agency_search_share_pct = ij_matched_agency_search_count / outside_agency_search_count
IJ_PERIOD_LABEL = f'{NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, {_study_end_date.year}'


def _agency_search_count(label):
    # Searches of this Township's network by one agency, by its exact Flock label (other agencies with similar names are separate).
    count = int(outside_agencies.loc[outside_agencies.org_name.str.strip().eq(label), 'rows'].sum())
    require_claim(count > 0, f'{label} searched the Township\'s data (the examples in the misuse summary name it)')
    return count


MATTESON_SEARCH_COUNT = _agency_search_count('Matteson IL PD')
KENOSHA_COUNTY_SEARCH_COUNT = _agency_search_count('Kenosha County WI SO')
SAVANNAH_SEARCH_COUNT = _agency_search_count('Savannah PD - GA')
AKRON_SEARCH_COUNT = _agency_search_count('Akron OH PD')
CREVE_COEUR_SEARCH_COUNT = _agency_search_count('Creve Coeur IL PD')
JOHNSON_COUNTY_TX_SEARCH_COUNT = _agency_search_count('Johnson County TX SO')

# %% [markdown] tags=["markdown-template:misuse-sharing-summary", "per-city"]
# The [Institute for Justice Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) collects public reports of misuse or failures of Flock, such as officers using Flock to [spy on romantic partners](https://www.firstalert4.com/2026/08/03/brentwood-officer-accused-using-license-plate-reader-stalk-ex-wife/), [accessing Flock after their employment ended (as in Oakland County)](https://www.cbsnews.com/detroit/news/oakland-county-sheriffs-office-investigate-flock-misuse/), or [wrongly detaining people based on Flock data](https://abc13.com/post/cypress-neighborhood-arrest-men-wrongfully-arrested-harris-county-sheriffs-office-investigation-deputies-wrong-suspects/13614720/). Of the agencies that searched {LOCALITY_NAME}’s Flock data from {IJ_PERIOD_LABEL}, {searching_agency_with_ij_report_count:,} had at least one Flock misuse or failure report in this database. Those reports cover {ij_searching_agency_incident_count:,} distinct incidents nationwide. We describe misuse across the country below in “How has Flock data been misused throughout the country?”
#
# During those dates the matched agencies performed {ij_matched_agency_search_count:,} searches of {LOCALITY_NAME}’s data.
#
# The chart below shows distinct IJ incidents associated with those agencies, grouped by the reviewed incident type. An incident associated with more than one agency is counted once.
#
# Some additional examples from agencies that searched {LOCALITY_NAME}’s data ({IJ_PERIOD_LABEL}):
#
# - **Matteson IL PD** ({MATTESON_SEARCH_COUNT:,} searches of {LOCALITY_NAME}’s data) — [Internal documents obtained by StopFlock](https://stopflock.org/foias/matteson-internal-investigation.pdf) indicate that Officer Jaila Cole-Clark ran hundreds of Flock searches involving a former domestic partner and that person's new partner; she resigned during the investigation.
# - **Kenosha County WI SO** ({KENOSHA_COUNTY_SEARCH_COUNT:,} searches of {LOCALITY_NAME}’s data) — The sheriff’s office said an internal investigation found that Deputy Frank McGrath allegedly used Flock to track a coworker for personal reasons. The criminal complaint says he searched the coworker’s plate without official cause and also monitored their live squad-car GPS and body-camera locations; prosecutors charged him with two felony counts. ([FOX6 Milwaukee](https://www.fox6now.com/news/flock-misuse-former-kenosha-county-sheriffs-deputy-charged.amp))
# - Savannah GA PD ({SAVANNAH_SEARCH_COUNT:,} searches of {LOCALITY_NAME}’s data) — According to [WJCL](https://www.wjcl.com/article/savannah-police-officer-ice-agent-flock-access/74135816), a Savannah officer gave her husband, a federal ICE agent, her Flock login. An internal audit flagged 983 searches covering 97 plates from six states between January and July 2026. The department fired her for sharing her credentials, effective September 26, 2026. The husband told investigators the searches were for people with active ICE warrants and denied personal use; the article reports no criminal charges.
# - Akron OH PD ({AKRON_SEARCH_COUNT:,} searches of {LOCALITY_NAME}’s data) — [Signal Akron reported](https://signalakron.org/akron-flock-cameras-part-of-controversial-nationwide-network/) that in 2025 an Akron police analyst and an officer searched Flock for the car of a prominent critic of the department, giving “activist recording” as the reason for one search. The department's internal investigation found the searches were not retaliatory but broke policy because the stated reasons were too vague, and the city's independent police auditor agreed the searches did not identify a crime or public-safety purpose. The article reports no discipline.
# - Creve Coeur IL PD ({CREVE_COEUR_SEARCH_COUNT:,} searches of {LOCALITY_NAME}’s data) — [WCBU reported](https://www.wcbu.org/local-news/2026-09-12/creve-coeur-police-in-state-of-chaos-as-former-chief-investigated-for-misconduct) that the village accepted its police chief's resignation on August 21, 2026, without explaining why. Court filings in his ex-wife's request for an order of protection allege that he used the village's Flock cameras to track her while he was chief and told other officers to do the same. The Illinois State Police confirmed an active investigation; the article reports no charges, and the allegations are unproven.
# - Johnson County TX SO ({JOHNSON_COUNTY_TX_SEARCH_COUNT:,} searches of {LOCALITY_NAME}’s data) — [404 Media reported](https://www.404media.co/a-texas-cop-searched-license-plate-cameras-nationwide-for-a-woman-who-got-an-abortion/) in May 2025 that Texas authorities searched more than 83,000 license plate reader cameras nationwide, including in states where abortion is legal, for a woman the sheriff said had self-administered an abortion; the sheriff said her family was worried for her safety. The Institute for Justice database attributes the search to an officer of the Johnson County Sheriff's Office. We could read only the free preview of the article, so we have not confirmed the agency from the article itself.
#
#
# For a full list of these incidents, see “Article list: Institute for Justice Database of ALPR Abuse” in the Appendix.
#

# %%
report_markdown(notebook_markdown_template('misuse-sharing-summary', globals(), notebook_path=NOTEBOOK_PATH), 'misuse-sharing-summary')

# %% alt="Pie chart of distinct IJ incidents associated with agencies that searched the locality's Flock data, grouped by incident type."
# One color per incident type, shared with the pie chart in "How has Flock data been misused?".
ij_report_type_colors = [BLUE, GOLD, '#6E9D75', '#A65D5D', GRAY, '#8A6FB0']
ij_searching_agency_total = ij_searching_agency_incident_count
fig, ax = plt.subplots(figsize=(8.4, 5.2), layout='constrained')
ij_searching_agency_wedges, _ = ax.pie(
    ij_searching_agency_type_counts,
    startangle=90,
    colors=[ij_report_type_colors[index % len(ij_report_type_colors)]
            for index in range(len(ij_searching_agency_type_counts))],
    wedgeprops={'edgecolor': 'white', 'linewidth': 1},
)
ij_searching_agency_legend = [
    f'{name}: {int(count):,} ({int(count) / ij_searching_agency_total:.1%})'
    for name, count in ij_searching_agency_type_counts.items()
]
ax.legend(
    ij_searching_agency_wedges, ij_searching_agency_legend, title='Report Type',
    loc='center left', bbox_to_anchor=(1, 0.5), frameon=False,
)
ax.set_title(
    f'Types of Flock Misuse by Agencies That Searched {LOCALITY_NAME} Flock Data'
)
ax.set_aspect('equal')
figman.render(fig, 'ij_searching_agency_report_types',
              alt_text=f'Pie chart of distinct IJ incidents associated with agencies that searched {LOCALITY_NAME}’s Flock data, grouped by incident type, with counts and percentages in the legend.')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ### Reported ALPR misuse or failures
#
# We used the agency matches prepared from the [Institute for Justice Database of ALPR Abuse](#institute-for-justice-database-of-alpr-abuse) to identify which of the agencies that searched {LOCALITY_NAME}’s Flock data (the “How did other agencies use {LOCALITY_NAME}'s Flock data when it was shared?” section) were associated with reports in the Institute for Justice database. We counted each linked agency once and each distinct Institute for Justice incident once, even when an incident involved several agencies.
#
# To measure how often those agencies used {LOCALITY_NAME}’s network, we selected outside searches in the before period by the matched agencies and counted their search rows. We matched the agency using its state and standardized name. State helps distinguish agencies in different states that have the same name. The incidents can fall outside the before period.

# %% [markdown] tags=["markdown-template:immigration-use-heading", "data-methods-guide"]
# ## How was {LOCALITY_NAME}'s Flock system used for immigration enforcement?

# %%
report_markdown(notebook_markdown_template('immigration-use-heading', globals(), notebook_path=NOTEBOOK_PATH), 'immigration-use-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: Immigration-related searches: calculations

# %%
immigration_detail = query(f'''SELECT {DETAIL_COLUMNS},
      contains(reason,'Immigration (civil/administrative)') AS civil_category,
      contains(reason,'Immigration (criminal)') AS criminal_category
      FROM organization_audit_typed WHERE agency_group='Local' AND contains(lower(reason),'immigration')
      UNION ALL SELECT {DETAIL_COLUMNS},
      contains(reason,'Immigration (civil/administrative)'),contains(reason,'Immigration (criminal)')
      FROM outside_primary WHERE contains(lower(reason),'immigration')
      ORDER BY search_at_utc,id''', audit_db_con)

immigration_agencies = query('''SELECT org_name,count(*) AS immigration_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)')) AS civil_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (criminal)')) AS criminal_rows,
      count(*) FILTER(WHERE case_status='Blank') AS blank_case_rows,
      count(*) FILTER(WHERE case_status='Masked') AS masked_case_rows
      FROM outside_primary WHERE contains(lower(reason),'immigration') GROUP BY org_name ORDER BY immigration_rows DESC,org_name''', audit_db_con)

immigration_categories = query('''SELECT
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)')) AS civil_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (criminal)')) AS criminal_rows,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND contains(reason,'Immigration (criminal)')) AS both_categories,
      count(DISTINCT org_name) FILTER(WHERE contains(lower(reason),'immigration')) AS organizations,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND case_status='Blank') AS civil_blank_cases,
      count(*) FILTER(WHERE contains(reason,'Immigration (civil/administrative)') AND case_status='Masked') AS civil_masked_cases
      FROM outside_primary''', audit_db_con)

local_immigration_detail = immigration_detail.loc[
    immigration_detail.org_name.eq(LOCAL_AGENCY_LABEL)
].copy()
local_immigration_search_count = len(local_immigration_detail)
immigration_summary = immigration_categories.iloc[0]
outside_agency_immigration_search_count = int(immigration_summary.immigration_rows)

# %% [markdown] tags=["markdown-template:immigration-summary"]
# Use of Flock for immigration enforcement deserves special scrutiny because of the widely reported illegal detentions by ICE under the auspices of immigration enforcement (see e.g. [Reuters reports at least 4,400 incidents of ICE jailing people illegally](https://kelo.com/2026/02/14/courts-have-ruled-4400-times-that-ice-jailed-people-illegally-it-hasnt-stopped/) and [Politico reported that courts have ruled challenged ICE detentions were illegal 90% of the time](https://www.politico.com/news/2026/05/13/10k-rulings-ice-mandatory-detention-trump-analysis-00914195) and of Flock data being shared with ICE indirectly even when ICE sharing has not been approved (see e.g. [this article from Minnesota](https://www.startribune.com/police-search-immigration-twin-cities-flock-license-plate-cameras-ice-dhs-metro-surge/601807825)).
#
# While sharing was active from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, {LOCALITY_NAME}'s Flock data shows that {LOCALITY_NAME} PD performed {local_immigration_search_count:,} searches with an immigration-related reason, and outside agencies recorded {outside_agency_immigration_search_count:,} searches with an immigration-related reason.

# %%
report_markdown(notebook_markdown_template('immigration-summary', globals(), notebook_path=NOTEBOOK_PATH), 'immigration-summary')

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
if outside_agency_immigration_search_count > 0:
    report_display.preview_table(
        immigration_agencies,
        'Outside agencies with immigration-related searches',
        columns=['org_name', 'immigration_rows'],
        limit=50,
        rename={'org_name': 'Outside agency', 'immigration_rows': 'Immigration-related searches'},
        export_name='immigration_agencies.tsv',
        name='immigration-agencies',
    )

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# We flagged records whose `Reason` contained “immigration,” ignoring case. We used the before-period rows for outside agencies. The {LOCALITY_NAME} immigration check scanned the supplied [Flock Organization Audit Log](#flock-organization-audit-log). For the civil and criminal breakdown, we looked for the specific recorded labels “Immigration (civil/administrative)” and “Immigration (criminal).” A row can match both labels, and a row containing “immigration” can match neither. These counts measure what users recorded as their reason.

# %% [markdown] tags=["markdown-template:agencies-287g-heading", "data-methods-guide"]
# ### Which agencies that searched {LOCALITY_NAME}'s Flock data are ICE 287(g) partners?

# %%
report_markdown(notebook_markdown_template('agencies-287g-heading', globals(), notebook_path=NOTEBOOK_PATH), 'agencies-287g-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: ICE 287(g) agencies: calculations

# %%
# Match exact Flock labels once; one crosswalk row per source label.
ice_agency_names = query(
    'SELECT DISTINCT org_name FROM network_august_typed '
    'UNION SELECT DISTINCT org_name FROM network_september_typed', audit_db_con,
).org_name.tolist()
ice_agency_names += sharing_snapshot.organization_name.tolist()
ice_287g_crosswalk = crosswalk(ice_agency_names, ice_287g_roster, ice_287g_aliases)
ice_287g_sharing_detail = sharing_snapshot.merge(
    ice_287g_crosswalk, left_on='organization_name', right_on='org_name', validate='one_to_one')
ice_287g_sharing_detail['roster_match'] = ice_287g_sharing_detail.match_status.ne('Unmatched')
ice_287g_sharing_detail['signed_by_snapshot'] = (
    ice_287g_sharing_detail.roster_match
    & ice_287g_sharing_detail.earliest_signed.le(pd.Timestamp(SHARING_SNAPSHOT_DATE))
)
# The primary period follows notebook parameters; supplemental scopes stay separate.
ice_search_periods = [
    (NETWORK_SHARING_ACTIVE_PERIOD_RANGE, 'network_august_typed', NETWORK_SHARING_ACTIVE_START, NETWORK_SHARING_ACTIVE_END),
    ('Full August', 'network_august_typed', STUDY_MONTH_START, STUDY_MONTH_END),
    (SUPPLEMENTAL_PERIOD_RANGE, 'network_september_typed', SUPPLEMENTAL_START, SUPPLEMENTAL_END),
    ('Full September export', 'network_september_typed', SUPPLEMENTAL_EXPORT_START, SUPPLEMENTAL_EXPORT_END),
]
audit_db_con.register('ice_287g_crosswalk_df', ice_287g_crosswalk)
ice_search_summaries, ice_search_agencies = [], []
outside_immigration_ids = immigration_detail.loc[
    immigration_detail.org_name.ne(LOCAL_AGENCY_LABEL), 'id'
]
for label, table, start, end in ice_search_periods:
    # A single row per agency prevents multiple agreement models multiplying searches.
    searches = query(f'''SELECT a.id,a.org_name,a.local_date,a.reason,a.source_file,a.source_record,
        c.match_status,c.roster_agency_names,c.roster_records,c.models,c.earliest_signed
        FROM {table} a LEFT JOIN ice_287g_crosswalk_df c USING(org_name)
        WHERE a.agency_group='Outside' AND a.local_date>=CAST(? AS DATE) AND a.local_date<CAST(? AS DATE)''',
        audit_db_con, [start, end])
    if not searches.id.is_unique or not searches.match_status.notna().all():
        raise ValueError(f'ICE crosswalk changed search grain or left an unmapped label: {label}')
    searches['roster_match'] = searches.match_status.ne('Unmatched')
    searches['signed_by_search'] = (
        searches.roster_match & searches.earliest_signed.le(pd.to_datetime(searches.local_date)))
    searches['immigration'] = (
        searches.id.isin(outside_immigration_ids) if label == NETWORK_SHARING_ACTIVE_PERIOD_RANGE
        else searches.reason.str.contains('immigration', case=False, na=False)
    )
    searches['civil'] = searches.reason.str.contains('Immigration (civil/administrative)', regex=False, na=False)
    searches['criminal'] = searches.reason.str.contains('Immigration (criminal)', regex=False, na=False)
    searches['signed_by_search_immigration'] = searches.signed_by_search & searches.immigration
    searches['signed_by_search_civil'] = searches.signed_by_search & searches.civil
    searches['signed_by_search_criminal'] = searches.signed_by_search & searches.criminal
    searches['period'] = label
    ice_search_summaries.append(dict(
        period=label, outside_rows=len(searches),
        roster_matched_rows=int(searches.roster_match.sum()),
        signed_by_search_rows=int(searches.signed_by_search.sum()),
        matched_agency_labels=searches.loc[searches.roster_match, 'org_name'].nunique(),
        all_immigration_rows=int(searches.immigration.sum()),
        roster_matched_immigration_rows=int((searches.roster_match & searches.immigration).sum()),
        signed_by_search_immigration_rows=int(searches.signed_by_search_immigration.sum()),
        signed_by_search_civil_rows=int(searches.signed_by_search_civil.sum()),
        signed_by_search_criminal_rows=int(searches.signed_by_search_criminal.sum()),
    ))
    agency_searches = searches.groupby(['period', 'org_name'], as_index=False, dropna=False).agg(
        search_rows=('id', 'size'), roster_matched_rows=('roster_match', 'sum'),
        signed_by_search_rows=('signed_by_search', 'sum'), immigration_rows=('immigration', 'sum'),
        signed_by_search_immigration_rows=('signed_by_search_immigration', 'sum'),
        signed_by_search_civil_rows=('signed_by_search_civil', 'sum'),
        signed_by_search_criminal_rows=('signed_by_search_criminal', 'sum'))
    ice_search_agencies.append(agency_searches.merge(ice_287g_crosswalk, on='org_name', validate='many_to_one'))
ice_287g_search_summary = pd.DataFrame(ice_search_summaries)
ice_287g_search_agencies = pd.concat(ice_search_agencies, ignore_index=True)

# The exported table: one row per Flock label, with its roster match, its primary-period searches and its sharing.
ice_287g_search_columns = [
    'search_rows', 'signed_by_search_rows', 'immigration_rows', 'signed_by_search_immigration_rows',
    'signed_by_search_civil_rows', 'signed_by_search_criminal_rows']
ice_287g_agencies = (
    ice_287g_crosswalk
    .merge(
        ice_287g_search_agencies.loc[ice_287g_search_agencies.period.eq(NETWORK_SHARING_ACTIVE_PERIOD_RANGE), ['org_name', *ice_287g_search_columns]],
        on='org_name', how='left', validate='one_to_one')
    .merge(
        ice_287g_sharing_detail[['org_name', 'outgoing', 'incoming', 'signed_by_snapshot']]
        .rename(columns={'outgoing': 'shared_outward', 'incoming': 'shared_inward'}),
        on='org_name', how='left', validate='one_to_one')
)
ice_287g_agencies[ice_287g_search_columns] = ice_287g_agencies[ice_287g_search_columns].fillna(0).astype(int)
for flag in ['shared_outward', 'shared_inward', 'signed_by_snapshot']:
    ice_287g_agencies[flag] = ice_287g_agencies[flag].fillna(False).astype(bool)

ice_287g_searches = ice_287g_search_summary.set_index('period').loc[NETWORK_SHARING_ACTIVE_PERIOD_RANGE]
ice_287g_matched_agency_count = int(ice_287g_searches.matched_agency_labels)
ice_287g_matched_outside_search_count = int(ice_287g_searches.roster_matched_rows)
ice_287g_matched_outside_immigration_search_count = int(ice_287g_searches.roster_matched_immigration_rows)

# %% [markdown] tags=["markdown-template:287g-network-context"]
# An ICE 287(g) agreement is an agreement that a state or local law enforcement agency will assist ICE with immigration enforcement.  There have been multiple reported incidents of agencies sharing Flock data with ICE with or without a 287(g) agreement (e.g. [this article from Minnesota](https://www.startribune.com/police-search-immigration-twin-cities-flock-license-plate-cameras-ice-dhs-metro-surge/601807825)), and of ICE engaging in illegal detentions (e.g. [Reuters reports at least 4,400 incidents of ICE jailing people illegally](https://kelo.com/2026/02/14/courts-have-ruled-4400-times-that-ice-jailed-people-illegally-it-hasnt-stopped/) and [Politico reported that courts have ruled challenged ICE detentions were illegal 90% of the time](https://www.politico.com/news/2026/05/13/10k-rulings-ice-mandatory-detention-trump-analysis-00914195).
#
# Cross-referencing an [ICE list of agencies with 287(g) agreements](https://www.ice.gov/file-download/download/public/209716) with the agencies that searched {LOCALITY_NAME}'s Flock data shows that **agencies with ICE 287(g) agreements performed {ice_287g_matched_outside_search_count:,} searches of {LOCALITY_NAME}'s Flock data** during {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, {ice_287g_matched_outside_immigration_search_count:,} of which were tagged as immigration-related.  {ice_287g_matched_agency_count:,} of the agencies that searched have ICE 287(g) agreements.

# %%
report_markdown(notebook_markdown_template('287g-network-context', globals(), notebook_path=NOTEBOOK_PATH), '287g-network-context')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# We separately compared Flock agency labels with the {GUIDE_ICE_CAPTURE} [ICE 287(g) Participating Agencies](#ice-287g-participating-agencies). We standardized punctuation and common abbreviations, such as “Police Department” and “PD,” and matched only within the same state. We also manually matched 3 agencies with slightly different names in Flock and ICE data. We combined multiple agreement entries for the same agency before linking to searches so each search row could contribute only once.
#
# We applied that match to the outward-sharing snapshot for the agency count and to the outside searches in the before period for the search count. The immigration-related subset uses the reason rule in the “How was {LOCALITY_NAME}'s Flock system used for immigration enforcement?” section. The reported match uses the full downloaded roster, including agreements signed after the search window. It measures activity by agencies appearing on that roster. The signing dates support separate comparisons when timing matters.

# %% [markdown] tags=["markdown-template:since-heading", "data-methods-guide"]
# # How has {LOCALITY_NAME}'s Flock data been used since {SHARING_END_LABEL}?

# %%
report_markdown(notebook_markdown_template('since-heading', globals(), notebook_path=NOTEBOOK_PATH), 'since-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: Since sharing ended: calculations

# %% tags=["report_internal"]
# The searches and the shared-networks snapshot since sharing ended.
OUTSIDE_SEARCHES_AFTER = _count('all_network_searches', 'Outside', '>')
LOCAL_SEARCHES_BEFORE = _count('all_organization_searches', 'Local', '<=')
LOCAL_SEARCHES_AFTER = _count('all_organization_searches', 'Local', '>')
_days_before = (pd.Timestamp(SHARING_END_DATE) - pd.Timestamp(DATA_FIRST_DATE)).days + 1
_days_after = (pd.Timestamp(DATA_LAST_DATE) - pd.Timestamp(SHARING_END_DATE)).days
LOCAL_PER_DAY_BEFORE = LOCAL_SEARCHES_BEFORE / _days_before
LOCAL_PER_DAY_AFTER = LOCAL_SEARCHES_AFTER / _days_after

# %% tags=["report_internal"]
# The Township's own searches since sharing ended, checked with the same case-number and reason rule as the "before" sections.
_local_after = query(f'''SELECT {DETAIL_COLUMNS},
      strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0 AS has_reason_suffix
      FROM all_organization_searches
      WHERE agency_group='Local' AND local_date > DATE '{SHARING_END_DATE}' ORDER BY search_at_utc,id''', audit_db_con)
require_claim(len(_local_after) == LOCAL_SEARCHES_AFTER,
              f'the detail query returns every one of the {LOCAL_SEARCHES_AFTER} searches by {LOCAL_AGENCY_LABEL} since sharing ended; it returns {len(_local_after)}')
_after_has_case = _local_after.case_status.ne('Blank')
_after_has_reason = _local_after.has_reason_suffix.fillna(False).astype(bool)
LOCAL_AFTER_NO_CASE_OR_REASON_COUNT = int((~_after_has_case & ~_after_has_reason).sum())
LOCAL_AFTER_DOCUMENTATION_SENTENCE = (
    'Every one of these searches has a case number or a reason.' if not LOCAL_AFTER_NO_CASE_OR_REASON_COUNT
    else f'{LOCAL_AFTER_NO_CASE_OR_REASON_COUNT:,} of these searches have neither a case number nor a reason.')
_after_top_reasons = [str(reason).lower() for reason in
                      _local_after.reason.str.split(' - ', n=1).str[0].str.strip().value_counts().head(3).index]
LOCAL_AFTER_TOP_REASONS = (_after_top_reasons[0] if len(_after_top_reasons) == 1
                           else ', '.join(_after_top_reasons[:-1]) + f' and {_after_top_reasons[-1]}')

# %% [markdown] tags=["markdown-template:since-township"]
# ## How did {LOCALITY_NAME} use it?
#
# From {NETWORK_SHARING_ENDED_PERIOD_LABEL}, {LOCALITY_NAME}'s own users made {LOCAL_SEARCHES_AFTER:,} searches, about {LOCAL_PER_DAY_AFTER:.1f} a day, compared with {LOCAL_PER_DAY_BEFORE:.1f} a day before {SHARING_END_LABEL}.
#
# The most common recorded reasons were {LOCAL_AFTER_TOP_REASONS}. {LOCAL_AFTER_DOCUMENTATION_SENTENCE}

# %%
report_markdown(notebook_markdown_template('since-township', globals(), notebook_path=NOTEBOOK_PATH), 'since-township')

# %% [markdown] tags=["markdown-template:since-agencies"]
# ## How did other agencies use it?
#
# From {NETWORK_SHARING_ENDED_PERIOD_LABEL}, the list of shared networks printed {GUIDE_SHARING_DATE} shows {SNAPSHOT_OUTWARD_COUNT:,} external agencies with the ability to search {LOCALITY_NAME}'s Flock data.  As a result, the network audit records {OUTSIDE_SEARCHES_AFTER:,} searches by other agencies. 
#
# Since no other agency searched, so there are no searches to count by state or county, and no agency with reports in the Institute for Justice database or on the ICE 287(g) list searched or with an immigration-related search reason.  
#
# There are limits to what we can say:
#
# - The search records end on {DATA_LAST_LABEL}, and the shared-networks list was printed {GUIDE_SHARING_DATE}. Though the data shows no actual searches by agencies were performed, it does not show which agencies may have had access in the meantime
# - The data shows {SHARES_CREATED_AGENCY_COUNT:,} agencies added, but only {SHARES_REMOVED_AGENCY_COUNT:,} agencies removed on {SHARES_REMOVED_DATE_LABEL}.  The {SHARES_NOT_REMOVED_COUNT} remaining agencies, {SHARES_NOT_REMOVED_LIST}, didn't appear to search but may have had access and may still have access.

# %%
report_markdown(notebook_markdown_template('since-agencies', globals(), notebook_path=NOTEBOOK_PATH), 'since-agencies')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# For {NETWORK_SHARING_ENDED_PERIOD_LABEL}, we counted searches by `{LOCAL_AGENCY_LABEL}` in the [Flock Organization Audit Log](#flock-organization-audit-log) and searches by every other agency in the [Flock Network Audit Log](#flock-network-audit-log), using the same local-date conversion as for the earlier period. We checked the {LOCALITY_NAME} searches with the same case-number and reason rule as before. The most common reasons are the categories recorded at the start of that field. The statements about shared networks come from the [SharedNetworks Snapshot](#sharednetworks-snapshot) and the [Flock Event Log](#flock-event-log).

# %% [markdown] tags=["markdown-template:whats-next"]
# # What will change in 2027?
#
# The Department has told us that {LOCALITY_NAME} expects to resume sharing its Flock data with other agencies in January 2027. It removed access from external agencies because the system did not require a case number, and  {LOCALITY_NAME} reports that Flock will allow requiring one for every agency's searches starting in January.
#
# What we do not yet know:
#
# - Which agencies will be allowed to search, and who approves them. The policy says outside agencies may be given search access with the Chief's approval, and that federal agencies are not allowed.
# - How the policy requiring a written justification as well as a case number will be enforced
# - Whether the quarterly audits the policy calls for will be done, and whether their results will be public.
#

# %%
report_markdown(notebook_markdown_template('whats-next', globals(), notebook_path=NOTEBOOK_PATH), 'whats-next')

# %% [markdown] tags=["per-city"]
# # Policies and Agreements
#
# Protecting Saginaw Township residents' license plate data requires rules for how police use the system, requirements for how Flock protects the data, and a process for checking that both are followed.

# %% [markdown] tags=["per-city", "markdown-template:saginaw-policies"]
# ## Saginaw Township's policies
#
# Saginaw Township Police Policy and Procedure 50A, "Automated License Plate and Vehicle Recognition Reader" (effective April 27, 2026, revised September 28, 2026), came with the Township's response to {GUIDE_CONTRACT_FOIA}. It covers:
#
# - **Allowed and prohibited uses (III, VII).** Officers may use the system to investigate misdemeanors or felonies, or when there is a specific threat to someone's well-being. The examples are stolen or wanted vehicles, stolen plates, missing persons, active warrants, suspect interdiction and stolen property recovery. Harassment or intimidation, use based on a protected characteristic, personal use, use that infringes First Amendment rights, and general surveillance are prohibited, and violations can bring criminal prosecution, civil liability and discipline up to termination.
# - **Case number and justification (IV.C.3).** Adding a plate to a hot list or doing a search requires a case number and an articulated justification. In an emergency where delay could endanger lives, and with a supervisor's approval, a plate may be entered or a search run without a case number.
# - **Acting on an alert (IV.C.5).** An alert alone is not a basis for police action. Officers must confirm the plate is still of interest and visually verify the plate and vehicle before a stop, and need reasonable suspicion or probable cause to stop the driver.
# - **Sharing with other agencies (IV.C.6).** The data is for official use only. Outside agencies may request specific queries, and only matching returns are shared. Federal agencies are not allowed search access and are handled like other outside requests. Trained Township staff may search for outside agencies, entering the requesting agency's name, its case number and the incident type as the reason. Outside agencies in the Flock network "may be allowed search access" for legitimate law enforcement purposes with the approval of the Chief of Police or a designee. Sharing with third parties, including private litigants, is prohibited except as the law requires.
# - **Retention (IV.C.6.e, V).** Data is kept for at most 30 days, unless it is or may become evidence, in which case it moves to the department's evidence storage.
# - **Audits and accountability (VI).** The Administrative Lieutenant conducts quarterly audits: a random sample of searches with a review of the justification entries, a review of suspicious uses flagged by Flock's AI monitoring, and a review of who has access. Results are recorded in a system called Guardian Tracking. Violations, including non-compliant searches by outside agencies, are documented and sent to the Chief. The department's Web page must link to Flock's public transparency portal.
# - **Administration and training (III.D, IV.B, VIII).** Flock manages installation, maintenance, and data retention and access. The Chief and the Patrol, Administrative and Investigations Lieutenants have administrative oversight, and officers must complete training before using the system.
#
# We have not independently verified the audit results the policy calls for.

# %%
report_markdown(notebook_markdown_template('saginaw-policies', globals(), notebook_path=NOTEBOOK_PATH), 'saginaw-policies')

# %% [markdown] tags=["markdown-template:saginaw-agreements"]
# ## Agreements with Flock
#
# The Township's response to {GUIDE_CONTRACT_FOIA} included a five-page order form with Flock, signed in late May 2026. It sets a 24-month initial term that renews automatically for 24 months unless either side gives notice 30 days before the term ends, and a 30-day retention period. The contract total is $245,100: $137,100 in the first year, including $29,100 in one-time installation fees, and $108,000 for the second year, which is also the annual recurring amount. It covers 34 cameras in two phases, 31 Flock LPR cameras and 3 solar long-range cameras. Its features include unlimited users and custom hotlists, state and nationwide lookup of other agencies' data, access to community and law enforcement networks, vehicle fingerprint search, real-time NCIC alerts, and analytics and audit tools.
#
# The order form is short. By signing, the customer agrees to Flock's online [Terms and Conditions](https://www.flocksafety.com/legal/terms-and-conditions), which the response did not include. We read the copy on Flock's Web site, which we assume is the version that applies. In what we received, the Township has no security, audit, inspection or breach-notification terms of its own.
#
# ### InfoSec assessment and notification clause
#
# Flock's Terms incorporate a [Customer InfoSec Addendum](https://www.flocksafety.com/legal/customer-infosec-addendum) with some limited safeguards. Section 8.2 promises that:
#
# > Flock will promptly investigate all reported or detected security issues and assess the impact. If a confirmed incident affects Customer Data, Flock will notify Customer within the timeframe required by Applicable Law, and in any event within seventy-two (72) hours, at the email address provided by Customer for reporting security incidents.
#
# This gives the Township a way to learn whether its data was involved in a security incident, but only for a confirmed incident that affects the Township's data.

# %%
report_markdown(notebook_markdown_template('saginaw-agreements', globals(), notebook_path=NOTEBOOK_PATH), 'saginaw-agreements')

# %% [markdown] tags=["report_internal"]
# ## Internal: Documentation adherence: calculation

# %%
has_case = local_documentation_detail.case_status.ne('Blank')
has_reason = local_documentation_detail.has_reason_suffix.fillna(False).astype(bool)
documentation_groups = pd.Series('Neither', index=local_documentation_detail.index)
documentation_groups.loc[has_case & ~has_reason] = 'Case number only'
documentation_groups.loc[~has_case & has_reason] = 'Reason text only'
documentation_groups.loc[has_case & has_reason] = 'Both fields'
documentation_counts = documentation_groups.value_counts().reindex(
    ['Both fields', 'Case number only', 'Reason text only', 'Neither'], fill_value=0)
documentation_search_count = int(documentation_counts.sum())
documentation_missing_case_and_reason_search_count = int(documentation_counts.loc['Neither'])
documentation_gap_pct = documentation_missing_case_and_reason_search_count / documentation_search_count

# %% [markdown] tags=["markdown-template:documentation-requirements"]
# ## Recorded adherence to documentation requirements
# We checked each search by {LOCALITY_NAME} PD for a case number or a reason. Analysis of {LOCALITY_NAME}'s Flock logs did not show either a case number or a reason for {documentation_missing_case_and_reason_search_count:,} searches ({documentation_gap_pct:.1%}).
#
# Section IV.C.3 of the Township's policy (PP 50A) requires a case number and an articulated justification for each search, except in emergencies with a supervisor's approval. Before {SHARING_END_LABEL}, {OUTSIDE_NO_CASE_COUNT:,} of the {OUTSIDE_SEARCHES_BEFORE:,} searches by other agencies ({OUTSIDE_NO_CASE_PCT:.1%}) have no case number in the network audit, although every one has a reason. The Department told us the system did not require a case number, and that Flock will require one from every agency starting in January. For searches that outside agencies ask Township staff to run, the policy has its own rule: staff enter the requesting agency, its case number and the incident type, and non-compliant outside searches are to be documented and sent to the Chief.

# %%
report_markdown(notebook_markdown_template('documentation-requirements', globals(), notebook_path=NOTEBOOK_PATH), 'documentation-requirements')

# %%
documentation_chart_total = int(documentation_counts.sum())
documentation_chart_colors = ['#27658A', '#6B9E78', '#D6A84B', '#B84A4A']
fig, ax = plt.subplots(figsize=(8.5, 5.2), layout='constrained')
documentation_wedges, _, _ = ax.pie(
    documentation_counts.values,
    startangle=90,
    counterclock=False,
    colors=documentation_chart_colors,
    autopct=lambda pct: f'{pct:.1f}%\n({int(round(pct * documentation_chart_total / 100)):,})',
    pctdistance=.68,
    wedgeprops={'edgecolor': 'white', 'linewidth': 1.5},
    textprops={'fontsize': 10},
)
ax.legend(
    documentation_wedges,
    [f'{label}: {count:,}' for label, count in documentation_counts.items()],
    title='Recorded documentation',
    loc='center left', bbox_to_anchor=(1, .5), frameon=False,
)
ax.set_title(
    f'{LOCALITY_NAME} searches by case field and reason text · '
    f'{documentation_chart_total:,} recorded searches'
)
ax.set_aspect('equal')
figman.render(fig, 'local_documentation',
              alt_text=f'Recorded {LOCALITY_NAME} searches grouped by whether a case number or reason was present.')

# %%
# Outside searches per day while sharing was active, to the nearest hundred.
OUTSIDE_SEARCHES_PER_DAY = int(round(OUTSIDE_SEARCHES_BEFORE / (date.fromisoformat(NETWORK_SHARING_ACTIVE_END) - date.fromisoformat(NETWORK_SHARING_ACTIVE_START)).days, -2))

# %% [markdown] tags=["markdown-template:required-reasons"]
# ## Does requiring a reason help?
#
# {LOCALITY_NAME}'s policy requires a case number and an articulated justification for every search, and {LOCALITY_NAME} reports that Flock will require a case number from every agency starting in January. Both rules assume that someone asked for a reason will give a true and useful one. Recent reporting shows that a required field can be filled in without telling anyone anything, by anyone searching Flock data, whether {LOCALITY_NAME} PD or an outside agency.  Some recent examples from the press:
#
# - **Case numbers that are not case numbers.** A [USA TODAY analysis](https://www.aol.com/articles/thousands-cops-searched-flock-under-100148000.html) of more than 22 million Flock searches found that of about 4 million searches with a case number, more than 780,000, nearly one in five, had a clearly invalid one: `0`, `1`, `12345`, `99999`, or words like "lookup" and "investigation". Houston Police, Norfolk (Virginia) Police, Aurora (Illinois) Police and the Colorado State Patrol each had more than half of their searches flagged. The reporters say their count is almost certainly an undercount.
# - **Reasons that explain nothing.** [404 Media reported](https://www.404media.co/just-because-cops-explain-why-they-searched-thousands-of-flock-cameras/) an Electronic Frontier Foundation analysis finding officers in more than 30 cities who entered "because" or a variation as their reason, including "BECAUSE I SAID SO" in Callaway County, Missouri. [Earlier](https://www.404media.co/cops-search-thousands-of-flock-cameras-for-reasons-of-lmao-idk-hehe-and-asdfg/), it reported that an officer with the Lake County, Indiana Sheriff's Department searched more than 19,000 cameras in 1,558 cities and towns with the reason "LMAO".
# - **A reason that was not the real one.** [The New Bedford Light reported](https://newbedfordlight.org/fairhaven-westport-police-officers-entered-false-vague-reasons-for-flock-searches/) that a Fairhaven, Massachusetts officer entered only "welfare check" as the reason for more than 750 searches between January and August. The police chief said the officer did it to protect the integrity of his narcotics investigations from public sites that publish Flock search data.
# - **Instructions to be vague.** [404 Media reported](https://www.404media.co/police-told-to-be-as-vague-as-permissible-about-why-they-use-flock/) that a Houston-area police intelligence center that includes members of the FBI and ICE told police to "be as vague as permissible" about why they use Flock, so as not to leak sensitive information through public records requests.
#
# A required reason shows only that a field was filled in, while knowing whether a search was justified depends on checking the entry against what the officer was actually doing.  On its own, no: it only works if every entry is audited.
#
# Preventing bogus reasons from internal users requires careful auditing, with consequences for noncompliance.  Preventing them from outside agencies requires applying that same auditing to every search on the network ({OUTSIDE_SEARCHES_BEFORE:,} for {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, about {OUTSIDE_SEARCHES_PER_DAY:,} a day), with consequences such as removing access to the network and informing the public.

# %%
report_markdown(notebook_markdown_template('required-reasons', globals(), notebook_path=NOTEBOOK_PATH), 'required-reasons')

# %%
# The paragraph below says the export hides case numbers and has no written explanation to check. Fail if the data says otherwise.
_outside_before_rows = f"agency_group='Outside' AND local_date <= DATE '{SHARING_END_DATE}'"
_outside_populated_case_rows = int(query(f"SELECT count(*) AS n FROM all_network_searches WHERE {_outside_before_rows} AND case_status='Populated'", audit_db_con).n.iloc[0])
_outside_reason_explanation_rows = int(query(f"SELECT count(*) AS n FROM all_network_searches WHERE {_outside_before_rows} AND strpos(reason,' - ')>0", audit_db_con).n.iloc[0])
if _outside_populated_case_rows or _outside_reason_explanation_rows:
    raise AssertionError(f'The case numbers are no longer all hidden or blank ({_outside_populated_case_rows:,} populated), or reasons now carry added text ({_outside_reason_explanation_rows:,}); rewrite the "required-reasons-redaction" cell.')

# %% [markdown] tags=["markdown-template:required-reasons-redaction"]
# The Flock data in {LOCALITY_NAME} PD's FOIA response hid case numbers and has no written reasons, so we cannot tell how this problem impacts us locally.  We recommend doing this analysis before re-enabling sharing, or providing the unredacted data so we can do the analysis for them.

# %%
report_markdown(notebook_markdown_template('required-reasons-redaction', globals(), notebook_path=NOTEBOOK_PATH), 'required-reasons-redaction')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# # Policies, agreements, and recorded documentation
#
# We read the department's Flock policy (PP 50A) and the order form with Flock, both received in {GUIDE_CONTRACT_FOIA}, and summarized what they say. The order form is a scan of images, so we read its pages by eye. We took Flock's Terms and Conditions and Customer InfoSec Addendum from Flock's Web site, because the response did not include them. We compared the policy's requirements with the audit logs and the event log: the case-number requirement against the case field of each search, and the sharing provisions against the share requests and shares in the event log.
#
# We checked each local search row from the “How did {LOCALITY_NAME} use Flock data?” section for a case entry or an added explanation in the reason field. We classified each row according to whether the case field was nonblank and whether the reason contained nonblank text after the first spaced dash. Masked case values counted as present. The “documentation gap” percentage is the number of searches with neither a case entry nor additional reason text divided by all searches in that {LOCALITY_NAME} cohort. This measures what is visible in the export.

# %% [markdown] tags=["markdown-template:township-statements"]
# ## What the Township has said publicly
#
# These are the Township's own public statements, as reported by the news media. We take them at face value but not as the whole story, and set them beside what the records show.
#
# - On May 29, 2026, [WNEM reported](https://www.wnem.com/2026/05/29/saginaw-township-approves-flock-camera-system/) that the Township's board of trustees had approved 34 Flock cameras. It quoted Police Chief Scott Malace: "We're not going to share data with anybody that doesn't have a criminal case, that they're looking for information," and "We're going to have quarterly audits." The article does not say which agencies could search. The audit records show {OUTSIDE_AGENCIES_BEFORE:,} other agencies performing {OUTSIDE_SEARCHES_BEFORE:,} searches of {LOCALITY_NAME}'s data from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}; we have not assessed whether each had a criminal case.
# - On August 24, 2026, [WNEM reported](https://www.wnem.com/2026/08/24/new-portal-shows-how-saginaw-twp-police-use-flock-safety-cameras/) that the department had launched a [public Flock transparency portal](https://transparency.flocksafety.com/saginaw-township-mi-pd) showing when searches were conducted, the type of offense they were tied to, and how many cameras were searched. The article does not mention sharing with other agencies. In the event log, the network shares were removed on {SHARES_REMOVED_DATE_LABEL}.
#
# We found no public statement, press release or meeting minutes from the Township saying that it ended or changed its sharing; township board minutes were not searched directly. The Department's explanation, which it gave us directly, is in “What will change in 2027?”

# %%
report_markdown(notebook_markdown_template('township-statements', globals(), notebook_path=NOTEBOOK_PATH), 'township-statements')

# %% [markdown] tags=["markdown-template:misuse-heading", "data-methods-guide"]
# # How has Flock data been misused throughout the country?

# %%
report_markdown(notebook_markdown_template('misuse-heading', globals(), notebook_path=NOTEBOOK_PATH), 'misuse-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: Misuse reports: calculations

# %%
ij_overlay_corrections = (misuse_articles[
    ['incident_id', 'report_incident_type', 'report_date_display']
].drop_duplicates('incident_id', keep='last'))
ij_all_incidents = ij_all_incidents.merge(ij_overlay_corrections, on='incident_id', how='left', validate='one_to_one')
ij_all_incidents['incident_type'] = incident_type_labels(ij_all_incidents.report_incident_type, ij_all_incidents.incident_type)
ij_all_incident_dates = pd.to_datetime(ij_all_incidents.date_raw, errors='coerce')
ij_overlay_corrected_dates = pd.to_datetime(ij_all_incidents.report_date_display, errors='coerce')
ij_all_incidents['date_raw'] = ij_overlay_corrected_dates.fillna(ij_all_incident_dates)
ij_all_date_start = ij_all_incidents.date_raw.min()
ij_all_date_end = ij_all_incidents.date_raw.max()
ij_all_incident_count = len(ij_all_incidents)
ij_missing_date_count = int(ij_all_incidents.date_raw.isna().sum())
ij_all_report_type_count = ij_all_incidents.incident_type.nunique()
ij_incident_counts_by_type = ij_all_incidents.incident_type.value_counts().to_dict()
ij_stalking_count = ij_incident_counts_by_type.get('Stalking', 0)
ij_misidentification_count = ij_incident_counts_by_type.get('Misidentification', 0)
ij_non_law_enforcement_use_count = ij_incident_counts_by_type.get('Non Law-Enforcement Use', 0)
ij_other_or_unspecified_count = ij_incident_counts_by_type.get('Other / Not Specified', 0)
ij_all_date_range_label = f'{ij_all_date_start:%B %Y}–{ij_all_date_end:%B %Y}'
ij_chart_date_start_label = pd.Period(IJ_REPORTS_START_MONTH, freq='M').to_timestamp().strftime('%B %Y')
ij_chart_date_end_label = pd.Period(IJ_REPORTS_END_MONTH, freq='M').to_timestamp().strftime('%B %Y')
ij_excluded_partial_month_label = 'October 2026'

# %% [markdown] tags=["markdown-template:ij-risks-summary"]
# The [Institute for Justice (IJ) Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) records publicly reported incidents involving misuse or failures of automated license plate reader systems like Flock.
#
# Between **{ij_all_date_range_label}**, IJ reported **{ij_all_incident_count:,} ALPR misuse or failure incidents** in the US.
#
# Some reported cases were uncovered through agencies’ own audits. In others, journalists examining search data identified suspicious patterns and prompted agencies to investigate, exposing gaps in routine oversight.
#
# IJ groups these reports into {ij_all_report_type_count} types:
#
# ## Stalking
# An officer used an ALPR system to track a current, former, or prospective romantic partner, a romantic rival, or a family member.
#
# **{ij_stalking_count:,} incidents nationwide**, including:
#
# - **Lufkin TX PD** — [Lufkin Daily News reported that](https://lufkindailynews.com/news/local/grand-jury-indicts-lufkin-police-officer-on-100-felony-counts-for-alleged-misuse-of-flock/article_c661c9a3-f3fc-442a-8be5-88326cc65cb7.html) Officer Zachary Klein was arrested and indicted on 100 felony counts after allegedly searching Flock more than 10,000 times for his ex-girlfriend and people she knew; the department later disabled its cameras.
# - **Hancock County IN SO** — [FOX59 reported that](https://fox59.com/news/indynews/indiana-sheriffs-deputy-arrested-for-flock-camera-misuse-intimidation-and-official-misconduct/) Deputy James Heneghan faces more than 400 felony charges for allegedly making over 6,000 Flock searches involving his wife, ex-girlfriend, and other people he knew.
# - **Niceville FL PD** — [Mid Bay News reported that](https://midbaynews.com/post/former-niceville-cop-no-contest-in-flock-stalking-case) former officer Coty Hall pleaded no contest to several charges after using Flock to track another officer and that officer’s spouse; the department fired him after his arrest.
# - **Pinellas County FL SO** — [Tampa Bay 28 reported that](https://www.tampabay28.com/news/region-pinellas/pinellas-sheriff-acknowledges-gaps-in-flock-style-camera-oversight-after-deputys-arrest) Deputy Karl Gwynne was arrested for allegedly using Flock to search 300 times for a woman he was interested in dating; reporters noticed unusual patterns in the department’s audit data.
#
# ## Misidentification
#
# An ALPR camera misread a vehicle's plate, or an officer misinterpreted ALPR data.
#
# **{ij_misidentification_count:,} incidents nationwide**, including:
#
# - **Morristown TN PD** — [WATE 6 News reported that](https://www.yahoo.com/news/d-think-just-captured-al-204501814.html) officers detained two grandparents at gunpoint after a Flock camera misread an “O” as a “0,” while their three-year-old granddaughter watched from the car.
# - **Lexington KY PD** — [WKYT reported that](https://www.wkyt.com/video/2026/09/28/lexington-man-says-flock-camera-hit-truck-mistakenly-led-police-his-home/?outputType=amp) officers arrived at an innocent couple’s home with guns drawn in the middle of the night after a Flock camera misidentified their truck as involved in a road-rage incident.
# - **Lafayette IN PD** — [WLFI reported that](https://web.archive.org/web/20240725200857/https://www.wlfi.com/news/local/lawsuit-lpd-officers-pull-guns-on-wrong-man-at-chik-fil-a-drive-thru/article_a37cb030-4aa5-11ef-b6f9-a7981fe95d6c.html) officers detained an innocent man at gunpoint after a Flock camera misread his license plate.
# - **Brookfield WI PD** — [FOX6 reported that](https://www.fox6now.com/news/brookfield-police-stop-wrong-vehicle-flock) officers pulled over an innocent person with guns drawn after a Flock camera alerted on a vehicle that should not have been in the system.
#
# ## Non Law-Enforcement Use
# An officer used an ALPR system for personal or other non-law-enforcement purposes.
#
# **{ij_non_law_enforcement_use_count:,} incidents nationwide**, including:
#
# - **Oakland County MI SO** — [CBS Detroit reported that](https://www.cbsnews.com/detroit/news/oakland-county-sheriffs-office-investigate-flock-misuse/) officials are investigating a former deputy’s access to Flock after his employment ended; they have not disclosed what was accessed or how it was used, and said criminal charges are possible.
# - **Eastpointe MI PD** — [The Detroit News reported that](https://www.detroitnews.com/story/news/local/macomb-county/2026/09/16/eastpointe-police-officers-investigated-over-improper-flock-use/91762813007/) an officer searched for one vehicle more than 600 times in ten months for personal reasons, resulting in severe discipline; the officer and the person searched for were not publicly identified.
# - **Oak Ridge TN PD** — [WATE reported that](https://www.wate.com/news/anderson-county-news/indictment-fmr-oak-ridge-police-officer-used-official-systems-for-personal-use/) indictments accuse former officer Zachary Gauthier of personal use of law-enforcement databases; 18 of 23 official-misconduct counts involved Flock, but reports do not identify whom he searched for.
# - **Sharonville OH PD** — [WLWT reported that](https://www.wlwt.com/article/sharonville-police-lieutenant-indicted-felony-flock-misuse/74123168) Lt. Walter Cordes admitted searching 29 times for someone he knew for personal reasons between December 2024 and April 2026; the searches surfaced in a department audit, and he was indicted on a felony unauthorized-use charge.
# - **Oak Ridge TN PD** — [WATE reported that](https://www.wate.com/news/top-stories/oak-ridge-officer-alpr-misuse/) investigators found officer Timothy Buckner used Flock at his family’s request to locate a woman and a man, then shared their locations outside the department; the man later received a photo of himself and the woman near a Knoxville business. Buckner received a three-day unpaid suspension and remains employed.
#
# ## Other
# Other reported policy violations, unauthorized sharing, and other miscellaneous misuse.
#
# **{ij_other_or_unspecified_count:,} incidents nationwide**, including:
#
# - **Johnson County TX SO** — [404 Media reported that](https://www.404media.co/a-texas-cop-searched-license-plate-cameras-nationwide-for-a-woman-who-got-an-abortion/) authorities searched across more than 83,000 Flock cameras nationwide for a woman who had self-administered an abortion; the sheriff said her family feared for her safety, while experts raised concerns about police in one state searching cameras in states where abortion is legal.
# - **Akron OH PD** — [Signal Akron reported that](https://signalakron.org/akron-flock-cameras-part-of-controversial-nationwide-network/) records showed officers tracked activist Autumn Riddle, a critic of police; one search listed “activist recording” as its reason. An auditor found no documented crime or public-safety need, though an internal investigation said the searches were not retaliatory.
# - **Dayton PD - OH** — [Dayton Daily News reported that](https://www.daytondailynews.com/local/dayton-releases-flock-camera-data-here-s-how-system-was-used-for-immigration-enforcement/article_fa86a69c-4aaf-5b48-9647-c77b1178c598.html) more than 140 agencies nationwide accessed Dayton’s Flock cameras for immigration-related searches over several years, despite city policy prohibiting those searches.
# - **Richmond VA PD** — [the City of Richmond said that](https://www.rva.gov/press-releases-and-announcements/news/atf-access-rpd-license-plate-readers-terminated) an administrator gave an ATF analyst access to the department’s system; an audit found immigration-enforcement queries and two searches that inadvertently accessed Illinois vehicle data with “ICE” in the query field. Richmond terminated access; ATF said most searches related to criminal investigations and no apprehension relied solely on the results.
# - **Louisville Metro KY PD** — [WAVE reported that](https://www.wave3.com/2025/12/30/dea-agent-used-lmpds-flock-cameras-search-immigration-related-terms-police-say/) a detective shared his Flock login with a DEA agent, who used it without the detective’s knowledge to search immigration-related terms; three department employees were disciplined.
#

# %%
report_markdown(notebook_markdown_template('ij-risks-summary', globals(), notebook_path=NOTEBOOK_PATH), 'ij-risks-summary')

# %% alt="Pie chart of all IJ database incidents in the supplied export, grouped by reviewed report type where available."
ij_incident_type_counts = ij_all_incidents.incident_type.value_counts()
fig, ax = plt.subplots(figsize=(8.4, 5.2), layout='constrained')
ij_type_wedges, _ = ax.pie(
    ij_incident_type_counts,
    startangle=90,
    colors=[ij_report_type_colors[index % len(ij_report_type_colors)]
            for index in range(len(ij_incident_type_counts))],
    wedgeprops={'edgecolor': 'white', 'linewidth': 1},
)
ij_report_type_total = int(ij_incident_type_counts.sum())
ij_report_type_legend = [
    f'{name}: {int(count):,} ({int(count) / ij_report_type_total:.1%})'
    for name, count in ij_incident_type_counts.items()
]
ax.legend(
    ij_type_wedges, ij_report_type_legend, title='Report Type',
    loc='center left', bbox_to_anchor=(1, 0.5), frameon=False,
)
ij_report_type_dates = pd.to_datetime(ij_all_incidents.date_raw, errors='coerce').dropna()
ij_report_type_date_span = (
    f'{ij_report_type_dates.min():%b %Y}–{ij_report_type_dates.max():%b %Y}'
    if not ij_report_type_dates.empty else 'date range unavailable'
)
ax.set_title(
    f'Reports of ALPR Abuse from IJ: {ij_report_type_total:,} reported incidents · '
    f'{ij_report_type_date_span}'
)
ax.set_aspect('equal')
figman.render(fig, 'ij_all_report_types',
              alt_text='Pie chart of all supplied IJ ALPR abuse incidents by reviewed report type, with counts and percentages in the legend.')

# %% alt="Line chart of all IJ database incidents by corrected recorded month within the selected IJ chart date range."
ij_monthly_chart_data = ij_all_incidents.assign(
    report_month=pd.to_datetime(ij_all_incidents.date_raw, errors='coerce')
    .dt.to_period('M').dt.to_timestamp()
)
ij_monthly_start_period = pd.Period(IJ_REPORTS_START_MONTH, freq='M')
ij_monthly_end_period = pd.Period(IJ_REPORTS_END_MONTH, freq='M')
ij_monthly_first_month = ij_monthly_start_period.to_timestamp()
ij_monthly_last_month = ij_monthly_end_period.to_timestamp()
ij_monthly_chart_data = ij_monthly_chart_data.loc[
    ij_monthly_chart_data.report_month.ge(ij_monthly_first_month)
    & ij_monthly_chart_data.report_month.le(ij_monthly_last_month)
]
ij_monthly_counts = (
    ij_monthly_chart_data.dropna(subset=['report_month']).groupby('report_month').size()
)
if ij_monthly_counts.empty:
    raise ValueError('The IJ export has no parseable incident dates in the selected window')
ij_monthly_axis = pd.date_range(ij_monthly_first_month, ij_monthly_last_month, freq='MS')
ij_monthly_counts = ij_monthly_counts.reindex(ij_monthly_axis, fill_value=0)
ij_monthly_chart_total = int(ij_monthly_counts.sum())
fig, ax = plt.subplots(figsize=(11, 4.8), layout='constrained')
ax.plot(ij_monthly_counts.index, ij_monthly_counts.values, color=BLUE, marker='o', markersize=3)
ax.set(
    title=(
        f'Reports of ALPR Abuse from IJ: {ij_monthly_chart_total:,} reported incidents · '
        f'{ij_monthly_start_period:%b %Y}–{ij_monthly_end_period:%b %Y}'
    ),
    ylabel='Reported incidents',
    xlabel='Month',
)
ax.grid(axis='y', alpha=.2)
ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
ax.xaxis.set_major_locator(mdates.YearLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
ax.set_xlim(ij_monthly_first_month, ij_monthly_last_month)
figman.render(fig, 'ij_all_reports_by_month',
              alt_text='Line chart of supplied IJ ALPR abuse incidents by corrected recorded month in the selected chart window.')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# We used the saved {GUIDE_IJ_CAPTURE} extract of the [Institute for Justice Database of ALPR Abuse](#institute-for-justice-database-of-alpr-abuse). The analysis counts database incident IDs. Where the incident-to-agency file supplied a corrected date or type for the same incident ID, we used that value. For the charts, we grouped “Error” under “Misidentification” and combined “Other Misuse” and unspecified types under “Other / Not Specified.” The type chart includes all {ij_all_incident_count:,} incidents in the extract. The number of incidents without a usable date was {ij_missing_date_count:,}. For the trend chart, we counted incidents by recorded month from {ij_chart_date_start_label} through {ij_chart_date_end_label}. Months with no dated entries show zero reports in the extract. We excluded {ij_excluded_partial_month_label} from the trend because the extract was taken before the end of that month. These charts describe the reports in the database. The cases highlighted in the report illustrate what the cited records describe.

# %% [markdown] tags=["markdown-template:saginaw-legal-risks", "per-city"]
# # Legal risks to Saginaw Township
#
# Recent lawsuits show that public agencies can be named in claims alleging harmful or retaliatory use of Flock data.  Here are just a few examples:
#
# - In [*Elser v. Flock Group*](https://dockets.justia.com/docket/colorado/codce/1%3A2026cv04977/259953), filed in October 2026, a woman sued Flock, Bow Mar, Columbine Valley, and police officials. She alleges a Columbine Valley officer searched a month of her vehicle's Flock location history while investigating a package theft, then issued her a theft summons based on her vehicle being in the area. The complaint alleges that Bow Mar's cameras were accessible to Columbine Valley officers under their police-services arrangement and that the towns had not placed meaningful limits on those searches.
# - In [*Murkerson v. Flock Group*](https://dockets.justia.com/docket/georgia/gandce/3%3A2026cv00223/366113), filed in October 2026, a man sued Flock, Coweta County, the sheriff, and deputies. He alleges deputies used Flock to search for and monitor his vehicle in retaliation while his earlier lawsuit against the sheriff's office was pending.
#
# California's Attorney General also [sued the City of El Cajon](https://www.oag.ca.gov/news/press-releases/attorney-general-bonta-sues-el-cajon-illegally-sharing-license-plate-data-out) over sharing ALPR data with out-of-state agencies. In another case, [Lagleva v. Doyle](https://www.aclunorcal.org/app/uploads/2025/12/Lagleva_v_Doyle_2021.10.14_Verified_Petition_and_Complaint.pdf), plaintiffs challenged Marin County's sharing with federal and out-of-state agencies; [the case settled](https://www.courthousenews.com/wp-content/uploads/2022/06/Lagleva_v_Doyle_Settlement_Agreement_fully_executed-1.pdf) after the County agreed to change its policy.
#
# Separately, [Tan v. San Jose](https://clearinghouse-umich-production.s3.amazonaws.com/media/doc/170060.pdf) challenges San Jose's ALPR collection and retention as warrantless tracking.
#
# [Flock's Terms and Conditions](https://www.flocksafety.com/legal/terms-and-conditions) (the copy on Flock's Web site, which we assume is the version that applies) assign ownership of data and responsibility for approving access to the Township, and cap Flock's aggregate liability at the total amount the Township paid Flock in the 12 months before the claim arose. Under the order form that is roughly $108,000 to $137,100, depending on the year.
#
# > FLOCK'S CUMULATIVE, AGGREGATE LIABILITY IN CONNECTION WITH, OR ARISING IN ANY WAY OR IN ANY DEGREE FROM, THE AGREEMENT, FROM THE FLOCK SERVICES, OR OTHERWISE FROM THE ACTS OR OMISSIONS OF FLOCK WILL NOT EXCEED THE TOTAL AMOUNT PAID BY CUSTOMER TO FLOCK IN THE TWELVE (12) MONTHS BEFORE SUCH CLAIM AROSE.
# >
# > — Section 9, [Flock Terms and Conditions](https://www.flocksafety.com/legal/terms-and-conditions).
#
# In short, this is an area of the law which is still unsettled, and there is a risk of expensive lawsuits for misuse of data collected by our Flock systems, regardless of whether it's misused by Saginaw Township or by one of the {OUTSIDE_AGENCIES_BEFORE:,} agencies that searched its data.

# %%
report_markdown(notebook_markdown_template('saginaw-legal-risks', globals(), notebook_path=NOTEBOOK_PATH), 'saginaw-legal-risks')

# %% [markdown] tags=["markdown-template:conclusion-and-asks", "commentary"]
# # Conclusion and asks (commentary)
# TK as needed
#

# %%
if INCLUDE_COMMENTARY:
    report_markdown(notebook_markdown_template('conclusion-and-asks', globals(), notebook_path=NOTEBOOK_PATH), 'conclusion-and-asks')

# %%

# %% [markdown]
# # Appendix: methods, sources, and FAQ

# %% [markdown]
# ## Frequently asked questions

# %% [markdown] tags=["markdown-template:faq-saginaw", "per-city"]
# **Who could search Saginaw Township's Flock data?** Until {SHARING_END_LABEL}, {OUTSIDE_AGENCIES_BEFORE:,} agencies other than the Township's own searched it. The policy says outside agencies may be given search access with the Chief's approval, and that federal agencies are not allowed. No searching agency is labeled as a federal agency, though a label alone cannot rule out a task force or a federal partner.
#
# **Is the data currently shared?** No. The event log records {SHARES_REMOVED_COUNT:,} network shares removed on {SHARES_REMOVED_DATE_LABEL}, and the {SHARING_SNAPSHOT_DATE} list shows no external agencies.
#
# **How long is the data kept?** At most 30 days, according to both the policy and the order form, unless it becomes evidence.
#
# **Does a search need a case number?** The Township's policy says yes, except in emergencies with a supervisor's approval. Its own officers' searches show a case number or a reason. For {OUTSIDE_NO_CASE_PCT:.1%} of other agencies' searches before {SHARING_END_LABEL} there is no case number, and the Department told us Flock's system did not require one until a change planned for January.
#
# **Who audits the searches?** The policy calls for quarterly audits by the Administrative Lieutenant. We have not seen audit results.
#
# **Who is responsible if the data is misused?** Flock's Terms assign the Township ownership of the data and responsibility for approving access, and cap Flock's liability at what the Township paid in the previous 12 months.

# %%
report_markdown(notebook_markdown_template('faq-saginaw', globals(), notebook_path=NOTEBOOK_PATH), 'faq-saginaw')

# %% [markdown] tags=["markdown-template:home-county-agencies-heading"]
# ## Agencies classified as {HOME_COUNTY}

# %%
report_markdown(notebook_markdown_template('home-county-agencies-heading', globals(), notebook_path=NOTEBOOK_PATH), 'home-county-agencies-heading')

# %% [markdown] tags=["markdown-template:home-county-agencies-intro"]
# This table lists the {HOME_STATE} agencies in {HOME_COUNTY} who searched {LOCALITY_NAME}'s Flock Data.  We reviewed agency names provided by Flock and determined which were in {HOME_COUNTY}, with remaining agencies counted as outside of {HOME_COUNTY}.

# %%
report_markdown(notebook_markdown_template('home-county-agencies-intro', globals(), notebook_path=NOTEBOOK_PATH), 'home-county-agencies-intro')

# %%
home_county_agency_list = agency_geography.query('county_group == @HOME_COUNTY_GROUP').sort_values('org_name')
report_display.display_table(
    home_county_agency_list[['org_name', 'rows']].rename(
        columns={'org_name': 'Agency label', 'rows': 'Recorded searches'}
    ).reset_index(drop=True),
    f'Agency labels classified as {HOME_COUNTY}',
    name='home-county-agencies',
)

# %% [markdown]
# The full [list of outside agencies](outside_agencies.tsv), with each agency's state and county classification, remains available in the exported data.

# %% [markdown]
# ## Article list: Institute for Justice Database of ALPR Abuse

# %% [markdown] tags=["markdown-template:ij-appendix-intro"]
# The [Institute for Justice (IJ) Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) catalogs reported ALPR incidents identified from media reports and public records. This section contains the subset of IJ articles with a "fuzzy match" against the agencies {LOCALITY_NAME} is sharing Flock data with.

# %%
report_markdown(notebook_markdown_template('ij-appendix-intro', globals(), notebook_path=NOTEBOOK_PATH), 'ij-appendix-intro')

# %%
ARTICLE_SUMMARY_OVERRIDES = {
    'https://www.msn.com/en-us/news/other/gbi-arrests-former-polk-county-police-officer-for-allegedly-misusing-flock-camera-system/ar-AA29CxTW': (
        'A former Polk County officer with task-force access to Cedartown’s Flock system was accused of using it for non-law-enforcement purposes.'
    ),
}
agency_article_records = article_records(
    misuse_articles,
    misuse_snapshot_detail,
    summary_overrides=ARTICLE_SUMMARY_OVERRIDES,
)
article_bullets = []
for article_row in agency_article_records.itertuples(index=False):
    department = article_row.matched_department
    searches = int(article_row.august_search_rows)
    if not article_row.source_url:
        article_bullets.append(
            f"- **{department}** — [Article details unavailable]({article_row.summary}) "
            f"({int(article_row.agency_incident_count):,} incidents, {searches:,} {LOCALITY_NAME} searches)"
        )
        continue

    incident_count = int(article_row.incident_count)
    count_label = f'{incident_count} reported incidents' if incident_count > 1 else ''
    incident_parts = [
        part for part in (count_label, article_row.incident_type, article_row.report_date)
        if part
    ]
    if incident_parts and re.fullmatch(r'\d+ reported incidents?', incident_parts[0]):
        incident_count = int(incident_parts.pop(0).split()[0])
    category = incident_parts[0] if incident_parts else 'Category not specified'
    month_year = incident_parts[1] if len(incident_parts) > 1 else 'Date not specified'
    brief_description = article_row.summary.strip() or article_row.source_title
    brief_description = brief_description.replace('[', r'\[').replace(']', r'\]')
    bullet = (
        f"- **{department}** — {month_year}, {category} "
        f"[{brief_description}]({article_row.source_url}) "
        f"({incident_count:,} "
        f"{'incident' if incident_count == 1 else 'incidents'}, "
        f"{searches:,} {LOCALITY_NAME} searches)"
    )
    for supplementary_source in article_row.supplementary_sources:
        bullet += (
            f" ([{supplementary_source['text']}]({supplementary_source['url']}))"
        )
    article_bullets.append(bullet)
if article_bullets:
    report_markdown(chr(10).join(article_bullets), 'article-appendix')

# Export one flat row per accepted incident–article–agency match. The IJ incident
# ID is the row's stable incident key; agency-level counts repeat on its rows.
# Supplementary citations are intentionally excluded from this table for now.
agency_article_appendix_rows = []
ij_date_display_by_id = dict(zip(
    ij_all_incidents.incident_id.astype(str),
    ij_all_incidents.date_display.fillna('').astype(str),
))
# No agency is sharing with this locality's network now, so there may be no incidents to list (and no columns to group by).
for department, department_records in (
    agency_article_records.groupby('matched_department', sort=False) if len(agency_article_records) else ()
):
    first_record = department_records.iloc[0]
    department_names = {name.strip() for name in department.split(' | ') if name.strip()}
    department_incidents = misuse_articles[
        misuse_articles.matched_department.fillna('').astype(str).str.strip().isin(department_names)
    ].drop_duplicates('incident_id')
    for incident in department_incidents.itertuples(index=False):
        def report_value(corrected_name, original_name):
            corrected = getattr(incident, corrected_name, None)
            if pd.notna(corrected) and str(corrected).strip():
                return str(corrected).strip()
            original = getattr(incident, original_name, None)
            return '' if pd.isna(original) else str(original).strip()

        original_source_title = report_value('source_title', 'source_title')
        reviewed_source_title = report_value('report_source_title', 'source_title')
        original_source_url = report_value('original_source_url', 'original_source_url')
        reviewed_source_url = report_value('report_source_url', 'original_source_url')
        original_date_display = ij_date_display_by_id.get(str(incident.incident_id), '')
        incident_date_display = (
            report_value('report_date_display', 'date_display') or original_date_display
        )
        incident_date_raw = report_value('date_raw', 'date_raw')
        reviewed_incident_type = report_value('report_incident_type', 'incident_type')
        incident_type = incident_type_label(reviewed_incident_type)
        correction_parts = []
        if (reviewed_source_title != original_source_title
                or reviewed_source_url != original_source_url):
            correction_parts.append('source title/article URL updated')
        if incident_date_display != original_date_display:
            correction_parts.append(
                f'date_display corrected from {original_date_display} to {incident_date_display}'
            )
        original_incident_type = report_value('incident_type', 'incident_type')
        if reviewed_incident_type != original_incident_type:
            correction_parts.append('incident_type updated')
        original_summary = report_value('summary', 'summary')
        reviewed_summary = report_value('report_summary', 'summary')
        if reviewed_summary != original_summary:
            correction_parts.append('incident_summary updated')
        correction_reason = report_value('correction_notes', 'correction_notes')
        if correction_parts and correction_reason:
            correction_parts.append(correction_reason)
        agency_article_appendix_rows.append({
            'data_source': 'IJ',
            'incident_id': str(incident.incident_id),
            'flock_agency': department,
            'state_code': str(incident.matched_state_code),
            'local_searches_study_window': int(first_record.august_search_rows),
            'incident_type': incident_type,
            'date_display': incident_date_display,
            'date_raw': incident_date_raw,
            'article_url': report_value('report_source_url', 'original_source_url'),
            'incident_summary': report_value('report_summary', 'summary'),
            'ij_entry_label': report_value('report_source_title', 'source_title'),
            'correction_summary': '; '.join(correction_parts),
        })
agency_article_appendix = pd.DataFrame(agency_article_appendix_rows)


# %% [markdown]
# ## Scope and sources

# %% tags=["report_internal"]
org_export_search_count = int(query("SELECT count(*) AS n FROM all_organization_searches WHERE agency_group='Local'", audit_db_con).n.iloc[0])

# %% [markdown] tags=["markdown-template:scope-and-sources", "per-city"]
# - The report splits the searches at {SHARING_END_LABEL}, the last day another agency searched. "Before" is {NETWORK_SHARING_ACTIVE_PERIOD_RANGE}, {STUDY_YEAR}, from the first day of the search data, and "since" is {NETWORK_SHARING_ENDED_PERIOD_LABEL}, to the last day of the search data. Dates are {STUDY_TIMEZONE}. {LOCALITY_NAME}'s count comes from the organization audit; the outside count comes from the network audit for the same days.
# - The organization audits contain {org_export_search_count:,} {LOCALITY_NAME} searches in all; {local_search_count:,} are dated before sharing ended.
# - The September and October network audits list only searches by {LOCAL_POLICE_DEPARTMENT_NAME}, as received. The August network audit is the only export that shows searches by other agencies.
# - For the Michigan breakdown, agencies on a reviewed list are identified as {HOME_COUNTY}. We assume the list includes every {HOME_COUNTY} agency; unlisted Michigan agencies are counted outside the county.
# - The shared-networks list was printed {GUIDE_SHARING_DATE}, after outward sharing had ended, and the event log and the search audit cover earlier dates, so they are separate populations. The ICE file was downloaded {GUIDE_ICE_CAPTURE}; search counts use all agency-name matches to that file, without a signing-date filter.

# %%
report_markdown(notebook_markdown_template('scope-and-sources', globals(), notebook_path=NOTEBOOK_PATH), 'scope-and-sources')


# %% [markdown] tags=["data-methods-guide", "report_internal"]
# # Appendix A. Data sources and schemas
#
# The tables describe the input fields used in the report. Field names appear in monospace and follow the source headers.
#
# ## Flock Organization and Network Audit Logs
#
# One row represents one recorded search. The calculations use the actual parsed timestamps.
#
# | Field | Meaning |
# | --- | --- |
# | `ID` | Search identifier used to check for overlap within and across exports. |
# | `Org Name` | Organization label recorded by Flock. The analysis uses it to distinguish {LOCALITY_NAME} from outside agencies and to group agency activity. |
# | `Search Time` | Timestamp interpreted as UTC and converted to local time ({STUDY_TIMEZONE}) for calendar-day analysis. |
# | `Reason` | Recorded reason text. The export appears to combine a category and, when present, additional text separated by a spaced dash. |
# | `Case #` | Recorded case field. The analysis distinguishes blank entries, masked values containing only asterisks, and other populated values. |
# | `Total Networks Searched` | Recorded network scope of the search. The search itself contributes one audit row. |
#
# ## Sharing snapshot and event log
#
# The {GUIDE_SHARING_DATE} snapshot has one row per organization in the sharing export. The event log has one row per logged event.
#
# | Source | Field | Meaning |
# | --- | --- | --- |
# | Snapshot | `Organization Name` | Organization at the other end of the sharing relationship. |
# | Snapshot | `Networks I'm Sharing` | Networks shared outward by {LOCALITY_NAME} with that organization. |
# | Snapshot | `Networks Shared With Me` | Networks that the organization shares with {LOCALITY_NAME}. |
# | Event log | `Timestamp`, `Event Id` | Event time and identifier used to order records. |
# | Event log | `Event Type`, `Entity Type` | Action and the kind of object affected, such as creation of a network share. |
# | Event log | `User` | Recorded actor label, including the system label `Auto-approved`. |
# | Event log | `Entity Details` | Event-specific text that can contain the network name, recipient, permissions, or settings. |
#
# ## Reviewed agency geography
#
# The agency geography lookup contains one row per reviewed department label.
#
# | Field | Meaning |
# | --- | --- |
# | `department_name` | Department label as it appears in Flock. |
# | `state` | State code. |
# | `county` | County, where recorded. |
# | `jurisdiction` | Statewide designation, where applicable. |
#
# ## Institute for Justice incident extract and incident-to-agency links with manual review
#
# The saved IJ extract has one row per database incident. The reviewed notebook input carries the accepted associations between incidents and outward-sharing agencies, with review decisions and corrections.
#
# | Source | Field | Meaning |
# | --- | --- | --- |
# | IJ extract | `incident_id` | Identifier for the database incident, used to count distinct incidents. |
# | IJ extract | `date_raw`, `incident_type` | Recorded date and source classification used for grouping. |
# | IJ extract | `location`, `state`, `summary`, `original_source_url` | Incident context and source evidence used during review. |
# | Reviewed links | `matched_department`, `matched_state_code`, `matched_agency_key` | Display label and state-aware identity of the linked Flock organization. |
# | Reviewed links | `review_status`, `human_reviewer`, `correction_notes` | Review decision, reviewer, and context for corrections when recorded. |
# | Reviewed links | `report_date_display`, `report_incident_type`, `report_source_url` | Reviewed date, type, and citation used where applicable. |
#
# ## ICE 287(g) Participating Agencies
#
# The {GUIDE_ICE_CAPTURE} workbook lists agreement entries. One agency can have several entries.
#
# | Field | Meaning |
# | --- | --- |
# | `STATE` | State of the participating agency. |
# | `LAW ENFORCEMENT AGENCY` | Agency name as recorded by ICE. |
# | `SUPPORT TYPE` | Agreement model. |
# | `SIGNED` | Recorded signing date. |
#
# ## FOIA, policy, and contract documents
#
# The report links the FOIA responses and the policies, agreements, and articles used to support its analysis. FOIA responses identify which records {LOCALITY_NAME} supplied. We use the event records and audit data for claims about activity visible in the supplied exports.
#
# # Appendix B. Institute for Justice source corrections
#
# | Record | Change and reason |
# | --- | --- |
# | Sharonville, Ohio | Changed the incident date from December 2026 to December 2024. The linked coverage identified December 2024 as the start of the reported searches. We also retained a supplementary citation confirming the search period. |
# | Porter County, Indiana | Added a replacement source title and link for the incident involving a department Flock policy violation. The original source was paywalled. |

# %% [markdown] tags=["report_internal"]
# # Internal: Supporting audit tables
#
# Supporting exports use the materialized inputs; they do not add report sections.

# %% tags=["report_internal"]
local_documentation = query('''SELECT case_status,
      CASE WHEN reason IS NULL OR trim(reason)='' THEN 'Blank reason'
           WHEN strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0
           THEN 'Has text after delimiter' ELSE 'No text after delimiter' END AS reason_structure,
      count(*) AS rows FROM local_searches
      GROUP BY 1,2 ORDER BY 1,2''', audit_db_con)


# %% [markdown] tags=["report_internal"]
# # Internal: Two-page flyer (HTML + CSS)
#
# The flyer's prose, page composition and styling are notebook settings. `write_html_flyer` only packages them with their image assets.

# %% tags=["report_internal"]
from flock.html_flyer import write_html_flyer
from flock.presentation import create_qr_code

FLYER_TITLE = f'Who Used {LOCALITY_NAME}’s Flock Data?'
FLYER_PUBLICATION_DATE = 'Dec 28, 2026'
FLYER_REPORT_URL = 'https://drive.google.com/file/d/1pk-ORL0VtUj2MKSLEueOX8BMs0Il58e8/view'
FLYER_TERMS_URL = 'https://www.flocksafety.com/legal/terms-and-conditions'
FLYER_QR_INSTRUCTION = 'Reading a printed copy? Scan to read the full report online and follow its links.'
FLYER_OUTPUT_DIR = OUTPUT_ROOT / 'Saginaw_Twp_Flock_Flyer_HTML'
FLYER_QR_PATH = FLYER_OUTPUT_DIR / 'assets' / 'report-qr.png'
create_qr_code(FLYER_REPORT_URL, FLYER_QR_PATH)

FLYER_PAGE_ONE_HTML = f'''<header class="opening">
  <aside class="qr-block qr-opening">
    <img class="qr" src="assets/report-qr.png" alt="QR code linking to the full report">
    <p class="qr-caption">{FLYER_QR_INSTRUCTION}</p>
  </aside>
  <h1>{FLYER_TITLE}</h1>
  <p class="date">{FLYER_PUBLICATION_DATE}</p>
  <p class="intro">{LOCALITY_NAME}’s Flock license-plate-reader logs, released by the {LOCALITY_NAME} Police Department in response to a Freedom of Information Act request, show every search of the Township’s Flock camera data from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, when it was shared with other agencies, through {DATA_LAST_LABEL}, after it stopped.</p>
</header>

<section>
  <h2>Sharing Ended on {SHARING_END_LABEL}</h2>
  <figure class="wide"><img src="assets/sharing-cutoff.png" alt="Daily searches by other agencies, which stop after {SHARING_END_LABEL}, and by {LOCALITY_NAME} users, which continue"></figure>
  <p>On {SHARING_END_LABEL}, {LOCALITY_NAME} stopped sharing its Flock data with other agencies. The event log records {SHARES_REMOVED_COUNT:,} network shares removed that day. The last search by another agency came at {LAST_OUTSIDE_SEARCH_TIME}, and the records show none from then until {DATA_LAST_LABEL}.</p>
</section>

<section>
  <h2>Before {SHARING_END_LABEL}, Mostly Other Agencies</h2>
  <div class="feature feature-searches">
    <figure><img src="assets/search-volume.png" alt="Comparison of {LOCALITY_NAME} and outside-agency searches"></figure>
    <div>
      <p>From {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, {OUTSIDE_AGENCIES_BEFORE:,} outside agencies searched {LOCALITY_NAME}’s Flock camera data {outside_agency_search_count:,} times, about {outside_searches_per_local_search:,.0f} times more than the {local_search_count:,} searches {LOCALITY_NAME} PD itself performed.</p>
      <p>Where an agency’s state could be identified, {OUTSIDE_MICHIGAN_SHARE_LABEL} of those searches came from agencies outside {HOME_STATE}.</p>
    </div>
  </div>
</section>

<section>
  <h2>Who Was Searching?</h2>
  <div class="feature feature-misuse">
    <p>We cross-referenced the Institute for Justice’s public database of reported Flock and license-plate-reader misuse against the agencies that searched {LOCALITY_NAME}’s data. {searching_agency_with_ij_report_count:,} of them have at least one report of misuse or failure, and they performed {ij_matched_agency_search_count:,} searches of {LOCALITY_NAME}’s data. {ice_287g_matched_agency_count:,} have 287(g) immigration enforcement agreements with ICE.</p>
    <figure><img src="assets/misuse-reports.png" alt="Types of Flock misuse by agencies that searched {LOCALITY_NAME}’s Flock data"></figure>
  </div>
</section>'''

FLYER_PAGE_TWO_HTML = f'''<section class="reasons">
  <h2>Would Requiring a Reason Have Helped?</h2>
  <p>{LOCALITY_NAME}’s policy requires a case number and a written justification for every search, and Flock is expected to require a case number from every agency when sharing resumes. Recent reporting shows that a required field can be filled in without telling anyone anything:</p>
  <ul class="stories">
    <li><a href="https://www.aol.com/articles/thousands-cops-searched-flock-under-100148000.html">USA TODAY</a> found that more than 780,000 of about 4 million Flock searches with a case number had a clearly invalid one, such as <code>0</code>, <code>12345</code> or “lookup”.</li>
    <li><a href="https://www.404media.co/just-because-cops-explain-why-they-searched-thousands-of-flock-cameras/">404 Media</a> found officers in more than 30 cities entering “because” as their reason, and <a href="https://www.404media.co/cops-search-thousands-of-flock-cameras-for-reasons-of-lmao-idk-hehe-and-asdfg/">one searched 19,000 cameras</a> with the reason “LMAO”.</li>
    <li>A <a href="https://newbedfordlight.org/fairhaven-westport-police-officers-entered-false-vague-reasons-for-flock-searches/">Massachusetts officer</a> entered “welfare check” for more than 750 searches, and a <a href="https://www.404media.co/police-told-to-be-as-vague-as-permissible-about-why-they-use-flock/">Houston-area intelligence center</a> told police to be “as vague as permissible”.</li>
  </ul>
  <p>On its own, requiring a reason does not help: it only works if every entry is audited, including every one of the {OUTSIDE_SEARCHES_BEFORE:,} outside searches from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, about {OUTSIDE_SEARCHES_PER_DAY:,} a day. The data {LOCALITY_NAME} released hid case numbers and has no written reasons, so we cannot tell how this problem affects us locally. That analysis should be done before sharing is re-enabled.</p>
</section>

<section class="next">
  <h2>What Happens Next?</h2>
  <p>The Department has told us that {LOCALITY_NAME} expects to resume sharing its Flock data with other agencies in January 2027. We do not yet know which agencies will be allowed to search or who approves them, how the policy’s written-justification requirement will be enforced, or whether the quarterly audits the policy calls for will be done and made public.</p>
</section>

<section class="risk">
  <h2>What Is the Risk?</h2>
  <p>Several lawsuits around the country name the localities that did not adequately protect their Flock data. Flock’s Terms assign the Township responsibility for approving access and cap Flock’s liability at what the Township paid it in the previous 12 months, roughly $108,000 to $137,100.</p>
  <blockquote>FLOCK’S CUMULATIVE, AGGREGATE LIABILITY IN CONNECTION WITH, OR ARISING IN ANY WAY OR IN ANY DEGREE FROM, THE AGREEMENT, FROM THE FLOCK SERVICES, OR OTHERWISE FROM THE ACTS OR OMISSIONS OF FLOCK WILL NOT EXCEED THE TOTAL AMOUNT PAID BY CUSTOMER TO FLOCK IN THE TWELVE (12) MONTHS BEFORE SUCH CLAIM AROSE.</blockquote>
  <p class="source">— Section 9, <a href="{FLYER_TERMS_URL}">Flock Terms and Conditions</a>.</p>
</section>

<section class="learn-more">
  <aside class="qr-block qr-learn">
    <img class="qr" src="assets/report-qr.png" alt="QR code linking to the full report">
  </aside>
  <h2>Where Can I Learn More?</h2>
  <p>Scan this QR code to read the full report, with its sources, methods and the data behind these numbers.</p>
</section>'''

FLYER_CSS = r'''@page {
  size: letter;
  margin: 0;
}

:root {
  --ink: #171717;
  --blue: #15536d;
  --link: #176c91;
  --page-width: 8.5in;
  --page-height: 11in;
  --page-pad-x: 0.48in;
  --page-pad-y: 0.46in;
}

* { box-sizing: border-box; }
html { background: #e8ebed; }
body { margin: 0; color: var(--ink); font-family: Arial, Helvetica, sans-serif; font-size: 10.25pt; line-height: 1.34; }
.flyer { padding: 22px 0; }
.page { position: relative; width: var(--page-width); height: var(--page-height); margin: 0 auto 22px; padding: var(--page-pad-y) var(--page-pad-x); overflow: hidden; background: #fff; box-shadow: 0 3px 16px #0002; }
h1, h2 { color: var(--blue); font-weight: 400; line-height: 1.12; margin: 0; }
h1 { font-size: 20pt; margin-bottom: 0.13in; }
h2 { font-size: 15.4pt; margin: 0 0 0.13in; }
p { margin: 0 0 0.11in; }
a { color: var(--link); text-decoration: underline; }
.opening { display: flow-root; }
.date { font-size: 10.5pt; margin-bottom: 0.14in; }
.qr-block { text-align: left; }
.qr-opening { float: right; width: 1.42in; margin: 0.08in 0 0.12in 0.2in; }
.qr { display: block; width: 1.05in; height: 1.05in; }
.qr-caption { width: 100%; margin: 0.04in 0 0; font-size: 8.4pt; font-weight: 700; line-height: 1.15; }
section { margin-top: 0.16in; }
.feature { display: grid; align-items: center; gap: 0.18in; }
.feature figure { margin: 0; min-width: 0; }
.feature img { display: block; width: 100%; height: auto; }
.feature-searches { grid-template-columns: 1.9in 1fr; min-height: 1.5in; }
.feature-searches figure { width: 1.9in; }
.feature-access { grid-template-columns: 4.15in 1fr; min-height: 1.8in; }
.feature-access p { margin: 0; }
.feature-misuse { grid-template-columns: 1fr 3in; min-height: 1.6in; }
.feature-misuse figure { width: 3in; }
.feature-geography { grid-template-columns: 3.1in 1fr; min-height: 1.6in; }
.feature-geography figure { width: 3.1in; }
.wide { margin: 0 0 0.1in; }
.wide img { display: block; width: 100%; height: auto; }
.stories { margin: 0.04in 0 0.1in 0.2in; padding-left: 0.18in; }
.stories li { margin-bottom: 0.06in; padding-left: 0; }
.page-2 { padding-top: 0.55in; }
.page-2 section { margin-top: 0; margin-bottom: 0.23in; }
.page-2 h2 { margin-bottom: 0.16in; }
.page-2 p { margin-bottom: 0.13in; }
blockquote { margin: 0.12in 0 0.08in 0.24in; font-size: 9.5pt; line-height: 1.3; }
.source { margin-left: 0.24in; }
.asks { margin-top: 0.23in !important; }
ol { margin: 0.1in 0 0 0.26in; padding-left: 0.22in; }
li { padding-left: 0.05in; margin-bottom: 0.08in; }
.learn-more { position: relative; margin-top: 0.24in !important; min-height: 1.25in; }
.learn-more p { max-width: 6.25in; }
.qr-learn { float: right; width: 1.08in; margin: 0.08in 0 0.1in 0.2in; }
@media screen and (max-width: 8.5in) {
  .flyer { padding: 0; }
  .page { width: 100%; height: auto; min-height: 11in; margin-bottom: 14px; }
}
@media print {
  html, body { background: #fff; }
  body { font-size: 10.25pt; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .flyer { padding: 0; }
  .page { width: var(--page-width); height: var(--page-height); margin: 0; box-shadow: none; break-after: page; page-break-after: always; }
  .page:last-child { break-after: auto; page-break-after: auto; }
}'''

# The report's charts carry titles and legends sized for a report page, so the flyer draws a compact version of the searches pie.
FLYER_SEARCH_FIGURE_SOURCE = FLYER_OUTPUT_DIR / 'assets' / 'search-volume.png'
FLYER_SEARCH_FIGURE_SOURCE.parent.mkdir(parents=True, exist_ok=True)
fig, ax = plt.subplots(figsize=(4.2, 4.45), layout='constrained')
flyer_search_wedges, _ = ax.pie(
    [local_search_count, outside_agency_search_count],
    startangle=90,
    colors=[GOLD, BLUE],
    wedgeprops={'edgecolor': 'white', 'linewidth': 1},
    radius=1.08,
)
ax.text(0, 0, f'{combined_recorded_search_count:,}\nrecorded searches', ha='center', va='center', fontsize=13, fontweight='bold')
ax.annotate(
    f'{LOCALITY_NAME} slice is too small to see at this scale',
    xy=(.02, .05), xytext=(-1.2, .68),
    arrowprops={'arrowstyle': '->', 'color': GOLD},
    color=GOLD, fontweight='bold', fontsize=10,
)
ax.legend(
    flyer_search_wedges,
    [
        f'{LOCALITY_NAME} users: {local_search_count:,} ({local_search_share_pct:.3%})',
        f'Other agencies: {outside_agency_search_count:,} ({outside_agency_search_share_pct:.3%})',
    ],
    loc='lower center', bbox_to_anchor=(.5, -.13), frameon=False, fontsize=10,
)
ax.set(aspect='equal')
fig.savefig(FLYER_SEARCH_FIGURE_SOURCE, bbox_inches='tight')
plt.close(fig)

# A compact version of the report's daily chart: the cutoff day is the last day with a search by another agency.
FLYER_CUTOFF_FIGURE_SOURCE = FLYER_OUTPUT_DIR / 'assets' / 'sharing-cutoff.png'
_flyer_days = pd.date_range(DATA_FIRST_DATE, DATA_LAST_DATE)
_flyer_daily = daily_activity.assign(local_date=pd.to_datetime(daily_activity.local_date))


def _flyer_daily_series(source, group):
    return _flyer_daily[_flyer_daily.source.eq(source) & _flyer_daily.agency_group.eq(group)].set_index('local_date').rows.reindex(_flyer_days, fill_value=0)


flyer_outside_daily = _flyer_daily_series('Network audit', 'Outside')
flyer_local_daily = _flyer_daily_series('Organization audit', 'Local')
flyer_cutoff_date = flyer_outside_daily[flyer_outside_daily.gt(0)].index.max()
fig, (ax_outside, ax_local) = plt.subplots(2, 1, figsize=(7.4, 2.55), sharex=True, layout='constrained', height_ratios=(3, 2))
ax_outside.bar(_flyer_days, flyer_outside_daily.values, color=BLUE, width=.8)
ax_local.bar(_flyer_days, flyer_local_daily.values, color=GOLD, width=.8)
for ax_panel in (ax_outside, ax_local):
    ax_panel.axvline(flyer_cutoff_date + pd.Timedelta(hours=12), color='#b00020', linestyle='--', linewidth=1.3)
    ax_panel.grid(axis='y', alpha=.2)
    ax_panel.set_axisbelow(True)
    ax_panel.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    ax_panel.tick_params(labelsize=8)
ax_outside.set_title('Searches by other agencies', fontsize=9, fontweight='bold')
ax_local.set_title(f'Searches by {LOCALITY_NAME} users', fontsize=9, fontweight='bold')
ax_outside.annotate(
    f'Last search by another agency: {SHARING_END_LABEL}',
    xy=(flyer_cutoff_date + pd.Timedelta(hours=12), flyer_outside_daily.max() * .9),
    xytext=(8, 0), textcoords='offset points', color='#b00020', fontweight='bold', fontsize=8.5, va='center',
)
ax_local.set_xlim(_flyer_days[0] - pd.Timedelta(days=.6), _flyer_days[-1] + pd.Timedelta(days=.6))
ax_local.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=2))
ax_local.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
fig.savefig(FLYER_CUTOFF_FIGURE_SOURCE, bbox_inches='tight', dpi=200)
plt.close(fig)

FLYER_HTML_PATH, FLYER_CSS_PATH = write_html_flyer(
    FLYER_OUTPUT_DIR,
    title=FLYER_TITLE,
    pages=(FLYER_PAGE_ONE_HTML, FLYER_PAGE_TWO_HTML),
    stylesheet=FLYER_CSS,
    assets={
        'report-qr.png': FLYER_QR_PATH,
        'search-volume.png': FLYER_SEARCH_FIGURE_SOURCE,
        'sharing-cutoff.png': FLYER_CUTOFF_FIGURE_SOURCE,
        'misuse-reports.png': figman.unnumbered_dir / 'ij_searching_agency_report_types.png',
    },
)
logger.info('Two-page HTML flyer written to %s and %s', FLYER_HTML_PATH, FLYER_CSS_PATH)

# %% [markdown] tags=["report_internal"]
# # Internal: Write final report

# %% tags=["report_internal"]
export_tables = {
    'source_manifest': source_manifest,
    'outside_agencies': outside_agencies_classified,
    'immigration_agencies': immigration_agencies,
    'local_documentation': local_documentation,
    'ice_287g_agencies': ice_287g_agencies,
    'agency_article_appendix': agency_article_appendix,
}

output_dir = write_outputs(
    export_tables,
    output_dir=OUTPUT_ROOT,
)
logger.info('Analysis outputs written to %s', output_dir)

# %% tags=["report_internal"]
from flock.report_export import data_methods_markdown, preview_deferred_markdown

import nbformat

SHARING_CHECKS_287G = (f'{ice_287g_matched_agency_count:,} have 287(g) immigration enforcement agreements with ICE, whose illegal '
                       'detention of legal immigrants and citizens has been widely reported')
SHARING_CHECKS_SENTENCE = (
    f'Of the agencies that searched, {searching_agency_with_ij_report_count:,} have at least one report of Flock misuse or failure in the '
    'Institute for Justice (IJ) [Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/), and '
    f'{SHARING_CHECKS_287G}.')
executive_summary_text = (
    notebook_markdown_template('executive-summary', globals(), notebook_path=NOTEBOOK_PATH)
    if INCLUDE_COMMENTARY else ''
)
preview_deferred_markdown('executive-summary', executive_summary_text)
guide_template = data_methods_markdown(nbformat.read(NOTEBOOK_PATH, as_version=4))
preview_deferred_markdown('data-methods-guide', guide_template.format_map(globals()))

_report_paths = interactive_report.write(OUTPUT_ROOT)
logger.info('Report written to %s', _report_paths)
