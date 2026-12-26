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
#     display_name: flock-data-TUYKKaph-py3.14
#     language: python
#     name: python3
# ---

# %% [markdown] tags=["report_internal"]
# # TODO
#
# - [✅] Reframe around sharing changes
#   - [✅] "What changed" section first, then the "before" sections
#   - [✅] Check the before-sections' present-tense text, and the report title
#   - [✅] Methods guide: describe the before and since periods
# - [✅] Rewrite the sharing sections around the agencies that searched, and drop the `SHARING_DETAILS_AVAILABLE` guard
# - [ ] De-Novify
#   - [✅] Use Saginaw County instead of Oakland County (agency list, county table)
#   - [✅] Council artifacts (presentation, blog, flyer, cheat sheet): dropped; copy them from the Novi notebook if wanted, and have whoever presents write them
# - [✅] IJ review (match the agencies that searched; drop the `IJ_REVIEW_AVAILABLE` guard)
# - [✅] Get & review policies from FOIA (PP 50A, Flock agreement), then rewrite the policy, safeguards, legal-risk and FAQ sections
#   - [ ] Decide what other VOIA docs to include and where
# - [ ] Remove/update asks and the partner-agency commentary
# - [ ] Incorporate department comparison from scratch notebook (We aren't even the largest agency to use this data!)
# - [✅] Ask the agency for the original CSV files (event log, shared networks) in place of the PDFs
#   - [✅] Contact PD
#   - [✅] Get Response
# - [✅] Ask the agency to confirm that network sharing is disabled
#   - [✅] Contact PD
#   - [✅] Get Response
# - [ ] Final review: clear the remaining NEEDS REVIEW markers
#

# %% [markdown]
# # Who Is Using Saginaw Township's Flock Data?
#
# ## Introduction
# To better understand who is using Saginaw Township's Flock system and why, and what safeguards are in place, we made several FOIA requests for Saginaw Township's Flock usage, search, and audit records.  **NEEDS REVIEW:** We filed the requests through [MuckRock](https://www.muckrock.com/), a site that files and publishes public-records requests, and each request below links to its MuckRock page, where the Township's responses are posted.  This report presents an analysis of that data, along with our own interpretation and commentary. The records show that Saginaw Township stopped sharing its Flock data with other agencies partway through the period, so the report covers what changed first, and then how the data was used before.  It also incorporates an [ICE list of agencies with 287(g) agreements](https://www.ice.gov/file-download/download/public/209716), and the Institute for Justice’s [Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/).
#
#
# According to Flock's Terms and Conditions, which the Township's agreement with Flock incorporates, Saginaw Township owns the data collected by its Flock cameras, so requests to access this data must be allowed by Saginaw Township, and these requests and any searches are logged by Flock.
#
# In this document we look at which agencies have been allowed to search the Saginaw Township-owned Flock data, the searches they did, and the self-reported reasons for those searches.  The data we have does not tell us how many results were returned for these searches, but in analyzing the privacy implications and safeguards, the ability to search is what matters, not whether that search returns results.  Nonetheless, if Saginaw Township PD or Flock provides more detailed data, we will happily incorporate it.

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# # {LOCALITY_NAME} Flock Data and Methods Guide
#
# This guide accompanies *Who Is Using {LOCALITY_NAME}'s Flock Data?* It explains how we turned the records {LOCALITY_NAME} supplied and the public sources we reviewed into the counts, comparisons, and charts in the report. Reference A describes what each input contains and defines the fields used across the analyses.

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

# %% tags=["report-declaration", "report_internal"]
# What this report says about its own files; read without running the notebook (flock/report_contract.py).
# REPORT_STEM names the .md, the .docx and the image folder.
REPORT_STEM = 'Saginaw_Twp_Flock_Analysis'
# Files the report writes besides those and SCHEMAS.md.
EXTRA_REPORT_FILES = ()
# Named report_markdown outputs with no template cell behind them: the report needs the first, may have the second.
# A template cell is itself an output unless it is tagged `optional` (or `commentary`, which the data-only report omits).
REQUIRED_OUTPUTS = ('article-appendix',)
OPTIONAL_OUTPUTS = ('immigration-agencies-note',)

# %% tags=["report_internal"]
# Reload locally edited modules automatically during interactive notebook work.
# %load_ext autoreload
# %autoreload 2

# %% tags=["report_internal"]
from flock.config import (
    BASE_DIR, CODE_DIR, PROJECT_ROOT, TIMEZONE as DEFAULT_TIMEZONE, SUPPLEMENTAL_AGENCY_DATA,
)
from flock.sources import discover, extra_audits
from flock.agreements import ALIASES_FILE as ROSTER_ALIASES_FILE, ROSTER as DEFAULT_ROSTER, SOURCES_FILE as ROSTER_SOURCES_FILE
from flock.input_files import InputFiles

# Study inputs and primary local-date window. Keep source roles explicit here.
from datetime import date, timedelta

# The folder under INPUT_DIR holding this locality's FOIA exports; their files are found by role (flock/sources.py).
LOCALITY_DIR = 'saginaw-twp'
# The folder under INPUT_DIR holding the IJ misuse files (`ij/`): the IJ extract, and the matches made against the agencies
# that searched this locality's data.
IJ_DATA_DIR = 'saginaw-twp'
# The last day on which another agency searched Saginaw Township's Flock data, and the day its network shares were removed.
# A cell below checks this against the searches, so it fails if the data says otherwise.
SHARING_END_DATE = '2026-08-17'
# The date as the report writes it; the "What changed" heading uses it before that section's calculations run.
SHARING_END_LABEL = f'{date.fromisoformat(SHARING_END_DATE):%B} {date.fromisoformat(SHARING_END_DATE).day}'
# The "before" window runs from the start of the search data to the sharing end date; the report treats what follows
# separately, because sharing was so different.
NETWORK_SHARING_ACTIVE_START = '2026-08-01'
NETWORK_SHARING_ACTIVE_END = (date.fromisoformat(SHARING_END_DATE) + timedelta(days=1)).isoformat()  # Exclusive; includes the sharing end date.
SUPPLEMENTAL_START = '2026-09-01'
SUPPLEMENTAL_END = '2026-10-01'  # Exclusive; includes September 1 through 30.
# Saginaw's exports are whole calendar months that do not overlap, so the September export is the supplemental period
# exactly (Novi's reached back a day into August).
SUPPLEMENTAL_EXPORT_START = SUPPLEMENTAL_START
SUPPLEMENTAL_EXPORT_END = SUPPLEMENTAL_END
STUDY_TIMEZONE = DEFAULT_TIMEZONE
LOCAL_AGENCY_LABEL = 'Saginaw Township MI PD'
LOCALITY_NAME = 'Saginaw Township'
LOCAL_FLOCK_NETWORK_NAME = 'Saginaw Township MI PD'  # confirmed: the event details of every network share name this network
SHARING_SNAPSHOT_DATE = '2026-12-18'  # the Department answered the request on this date; the export itself carries no date
HOME_STATE = 'Michigan'
HOME_COUNTY = 'Saginaw County'
HOME_COUNTY_NAME = HOME_COUNTY.removesuffix(' County')  # as the agency file spells it
LOCAL_POLICE_DEPARTMENT_NAME = 'Saginaw Township Police Department'
# The Township's responses came through MuckRock. One request covered the audits, the Shared Networks export and the Event Log.
# These are markdown links, so the report and guide name each request and link to its MuckRock page.
GUIDE_AUDIT_FOIA = '[the Nov 30 FOIA request to Saginaw Twp. PD for audit records](https://www.muckrock.com/foi/saginaw-17164/flock-audit-2026-08-01-to-2026-10-31-228290/)'
GUIDE_SHARING_FOIA = GUIDE_AUDIT_FOIA
GUIDE_EVENT_FOIA = GUIDE_AUDIT_FOIA
GUIDE_CONTRACT_FOIA = '[the Nov 30 FOIA request to Saginaw Twp. PD for policies and agreements](https://www.muckrock.com/foi/saginaw-17164/flock-policies-228291/)'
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
_found_sources = discover(
    INPUT_ROOT / LOCALITY_DIR, study=(NETWORK_SHARING_ACTIVE_START, NETWORK_SHARING_ACTIVE_END), supplemental=(SUPPLEMENTAL_START, SUPPLEMENTAL_END))
# Months past those windows (the later organization audits, the October exports) are read too, for the "after" period.
_found_sources.update(extra_audits(INPUT_ROOT / LOCALITY_DIR, _found_sources.values()))
AUDIT_SOURCES = {name: inputs.file(path.relative_to(INPUT_ROOT).as_posix()) for name, path in _found_sources.items()}
AUDIT_TABLES = tuple(name for name in AUDIT_SOURCES if name not in ('shared_networks', 'event_logs'))
FOIA_RECORD_FILES = ()  # Saginaw's FOIA response is CSV and xlsx exports, not the Markdown records Novi's was

_study_start_date = date.fromisoformat(NETWORK_SHARING_ACTIVE_START)
_study_end_date = date.fromisoformat(NETWORK_SHARING_ACTIVE_END) - timedelta(days=1)
_supplemental_start_date = date.fromisoformat(SUPPLEMENTAL_START)
_supplemental_end_date = date.fromisoformat(SUPPLEMENTAL_END) - timedelta(days=1)
SUPPLEMENTAL_PERIOD_LABEL = f'{_supplemental_start_date:%B} {_supplemental_start_date.day}-{_supplemental_end_date.day}'
NETWORK_SHARING_ACTIVE_PERIOD_LABEL = (
    f'{_study_start_date:%B} {_study_start_date.day}-{_study_end_date.day}'
    if (_study_start_date.year, _study_start_date.month) == (_study_end_date.year, _study_end_date.month)
    else f'{_study_start_date:%B} {_study_start_date.day}-{_study_end_date:%B} {_study_end_date.day}, {_study_end_date.year}'
)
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
logger = logging.getLogger('novi_analysis')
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
from flock.agreements import load_287g_agencies, load_aliases, crosswalk, identity
from flock.rigor import prepare, quality, manifest, event_details, detail_fields
from flock.study import DETAIL_COLUMNS
from flock.delivery import write_outputs
from flock.plots import BLUE, GOLD, GRAY, FigureManager, style
from flock.story import (classify_agencies, novi_reason_summary as summarize_novi_reasons,
                         article_records, misuse_direction_summary,
                         misuse_detail_from_csv, notebook_markdown_template)
from flock.ij_matches import load_ij_matches
from flock.misuse import load_ij_misuse_incidents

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
# ## Preparing the Saginaw Township input files
#
# Saginaw Township's FOIA response came as PDFs printed from Flock's CSV exports (only the August Network
# Audit Log is a real CSV). The notebook reads redacted CSVs from `../data/saginaw-twp/`, so the PDFs are
# converted and redacted first. Run these from `code/`:
#
# 1. **Rebuild the CSVs from the PDFs**, into the unredacted folder (the tool never overwrites):
#    ```
#    poetry install --with pdf
#    poetry run poe pdflock saginaw-twp "../unredacted-data/saginaw-twp/<folder with the PDFs>" ../unredacted-data/saginaw-twp
#    ```
#    Copy the August Network Audit CSV that came with the response into `../unredacted-data/saginaw-twp/` too.
# 2. **Read the report it prints, and the `.pdflock.json` file beside each CSV.** Any `PROBLEM` line means the
#    extraction is wrong; do not go on. "Clipped fields" are information the print cut off and the PDF does not
#    contain (Time Frame's second line, the rest of the event log's Entity Details). The sidecar names each
#    source PDF and its hash.
# 3. **Redact into a fresh folder, then copy the result into `../redacted-data/saginaw-twp/`:**
#    ```
#    poetry install --with redaction
#    poetry run python scripts/redact_data_tree.py --input-root ../unredacted-data --output-root <new folder> --redact-glob 'saginaw-twp/*.csv'
#    ```
# 4. **Run this notebook.** `flock.sources.discover` finds the files by their Flock names and the study windows
#    set above. If a window matches no file, or two, it stops and says which.
#
# **Update, Dec 23, 2026:** the Department re-sent the audit logs, Shared Networks and the Event Log as .xlsx files
# with nothing clipped, in `../unredacted-data/saginaw-twp/Flock Audit 2026-08-01 to 2026-10-31 (xlsx re-send)/`. The
# notebook now reads CSVs made from those (one sheet each; the monthly Event Log files joined, newest month first).
# The CSVs built from the PDFs are kept in `../unredacted-data/saginaw-twp/pdf-derived/`. Redact the new CSVs as in
# step 3, adding `--pseudonymize-people --pseudonym-salt-file ../unredacted-data/saginaw-twp/pseudonym-salt.txt`:
# the Department masked some names and case numbers and missed others, so officers' names become `Officer-<hash>`
# IDs (the same person has the same ID in every file). The results were the same as those from the PDFs.
#
# `flock/pdflock/saginaw_twp.py` holds what is particular to Saginaw's PDFs. Another department whose PDFs
# differ gets its own subclass of `FlockPdf` there, registered in `flock/pdflock/__init__.py`.

# %% [markdown] tags=["report_internal"]
# ## Load Data

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# ## Data collection and preparation
#
# ### Sources
#
# - **{LOCALITY_NAME} FOIA records.** We filed both requests through [MuckRock](https://www.muckrock.com/), a site that files and publishes public-records requests; each link below goes to the request's MuckRock page. The Flock Organization and Network Audit Logs came from {GUIDE_AUDIT_FOIA}, the SharedNetworks Snapshot from {GUIDE_SHARING_FOIA}, the Flock Event Log from {GUIDE_EVENT_FOIA}, and the Flock agreement and policy from {GUIDE_CONTRACT_FOIA}.
# - **{LOCAL_POLICE_DEPARTMENT_NAME} policy and agreement.** The Flock policy (Policy and Procedure 50A, effective April 27, 2026 and revised September 28, 2026) and the order form with Flock (signed May 2026) came with {GUIDE_CONTRACT_FOIA}. The order form incorporates Flock's online Terms and Conditions, which the response did not include. We used the copy on [Flock's Web site](https://www.flocksafety.com/legal/terms-and-conditions), which we assume is the version that applies; it is the same document we used for our report on Novi.
# - **Institute for Justice Database of ALPR Abuse.** We used the database and the articles it cites. [Institute for Justice database](https://ij.org/the-ij-database-of-alpr-abuse/)
# - **ICE 287(g) Participating Agencies.** We used ICE’s published list of agencies with 287(g) agreements. [ICE workbook](https://www.ice.gov/file-download/download/public/209716)
#
# ### Time periods
#
# The report splits the records at {SHARING_END_LABEL}, the last day another agency searched {LOCALITY_NAME}'s Flock data. The *before* period runs from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, starting with the first day of the search records. The *since* period runs from {NETWORK_SHARING_ENDED_PERIOD_LABEL}, ending with the last day the search records cover.
#
# We set the cutoff from the network audit, where the last search by another agency falls on {SHARING_END_LABEL}, and the notebook stops with an error if that day changes. The event log shows the network shares removed on the same day. We assign each search to a period by its {STUDY_TIMEZONE} local date, converted from the UTC timestamps in the exports.
#
# The searches and agencies in the sections on how {LOCALITY_NAME} and other agencies used the data cover the before period only. The since period is used in "What changed", which compares the two periods: the searches by other agencies after the cutoff, the {LOCALITY_NAME} searches before and after it, and the shared-networks list.
#
# ### Data files and preparation
#
# Reference A provides additional field definitions.
#
# #### Flock Organization Audit Log
#
# The monthly exports for {GUIDE_EXPORT_MONTHS} come from the {LOCALITY_NAME} FOIA records. Each row records a search by a {LOCALITY_NAME} user. We removed personally identifiable information from the copy used for analysis.
#
# - `Org Name` identifies the searching organization.
# - `Search Time` is the recorded UTC timestamp.
# - `ID` identifies the search.
# - `Reason` is the recorded reason text. The export came without a definition of the field’s structure, but from the pattern of the entries we inferred that it starts with a category and can include additional text after a spaced dash.
# - `Case #` records the case reference. A blank field has no recorded entry, and asterisks indicate a masked value.
#
# #### Flock Network Audit Log
#
# The monthly exports for {GUIDE_EXPORT_MONTHS} come from the {LOCALITY_NAME} FOIA records. Only the August export lists searches by other agencies, so we used it to count outside-agency searches in the before period. The September and October exports list only searches by {LOCAL_POLICE_DEPARTMENT_NAME}; we used them to check that no other agency searched in the since period. We removed personally identifiable information from the copies used for analysis.
#
# Each row records a search involving {LOCALITY_NAME}’s shared network. The export provides no search results.
#
# - `Org Name` identifies the agency that ran the search.
# - `ID`, `Search Time`, and `Reason` have the same meanings as in the [Flock Organization Audit Log](#flock-organization-audit-log).
# - `Total Networks Searched` gives the scope of the search. Each row contributes one search, regardless of that value.
#
# #### SharedNetworks Snapshot
#
# The snapshot comes from the {LOCALITY_NAME} FOIA records. Each row describes a sharing relationship as of {GUIDE_SHARING_DATE}.
#
# - `Organization Name` identifies the agency.
# - `Networks I'm Sharing` is populated when {LOCALITY_NAME} shared with the agency.
# - `Networks Shared With Me` is populated when the agency shared with {LOCALITY_NAME}. Both fields can be populated.
#
# #### Flock Event Log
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
        timezone=STUDY_TIMEZONE, novi_agency=LOCAL_AGENCY_LABEL, audits=AUDIT_TABLES)

source_manifest = manifest(audit_db_con, AUDIT_SOURCES, provenance_files=FOIA_RECORD_FILES, source_ids={})

# %% tags=["report_internal"]
# Every search in every export, for the whole period of the data, not just the "before" window.
for _kind, _view in (('network', 'all_network_searches'), ('organization', 'all_organization_searches')):
    audit_db_con.execute(f'CREATE OR REPLACE VIEW {_view} AS ' + ' UNION ALL BY NAME '.join(
        f'SELECT * FROM {table}_typed' for table in AUDIT_TABLES if table.startswith(_kind)))
_search_span = query('''SELECT min(local_date) AS first_date, max(local_date) AS last_date FROM all_network_searches''', audit_db_con).iloc[0]
DATA_FIRST_DATE, DATA_LAST_DATE = _search_span.first_date, _search_span.last_date
GUIDE_EXPORT_MONTHS = f'{pd.Timestamp(DATA_FIRST_DATE):%B}–{pd.Timestamp(DATA_LAST_DATE):%B %Y}'
_last_outside = query("SELECT max(local_date) AS last_date FROM all_network_searches WHERE agency_group='Outside'", audit_db_con).last_date.iloc[0]
if str(_last_outside)[:10] != SHARING_END_DATE:
    raise ValueError(f'SHARING_END_DATE is {SHARING_END_DATE}, but the last search by another agency is on {_last_outside}')

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# #### ICE 287(g) Participating Agencies
#
# The [ICE roster workbook](https://www.ice.gov/file-download/download/public/209716) we downloaded on {GUIDE_ICE_CAPTURE} lists law enforcement agencies and their agreements. We use agency name and state to identify matches. A single agency can have multiple agreements, each with its own recorded signing date.

# %%
ICE_ROSTER_SOURCE = inputs.file(DEFAULT_ROSTER.relative_to(DEFAULT_DATA_DIR).as_posix())
inputs.file((DEFAULT_ROSTER.parent / ROSTER_SOURCES_FILE).relative_to(DEFAULT_DATA_DIR).as_posix())  # load_287g_agencies also reads the roster's capture record
ice_287g_roster = load_287g_agencies(ICE_ROSTER_SOURCE)
ICE_ALIASES_SOURCE = inputs.file((DEFAULT_ROSTER.parent / ROSTER_ALIASES_FILE).relative_to(DEFAULT_DATA_DIR).as_posix())
ice_287g_aliases = load_aliases(ICE_ALIASES_SOURCE)

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# #### Institute for Justice Database of ALPR Abuse
#
# The {GUIDE_IJ_CAPTURE} extract of the [Institute for Justice Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) contains one row per reported incident. We use the incident ID, date, and type to summarize the database and the summaries and linked articles to understand individual incidents.

# %%
IJ_SOURCE = inputs.file(f'{IJ_DATA_DIR}/ij/ij_alpr_abuse.csv')
ij_all_incidents = load_ij_misuse_incidents(IJ_SOURCE)

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# We used AI tools to suggest matches between agencies in the linked articles and the agencies that searched {LOCALITY_NAME}’s Flock data (the “How did other agencies use {LOCALITY_NAME}'s Flock data when it was shared?” section). A person reviewed every article with several possible agencies and every suggestion below a confidence cutoff of 90%. Suggestions at or above the cutoff that no person reviewed were accepted as the AI tool made them, so they are agent matches, not manually reviewed ones. Where we recorded a manual decision, it took precedence. We also recorded corrections where the source article clarified or contradicted the database entry. Reference B lists the substantive edits in the manual corrections.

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

# %% [markdown] tags=["markdown-template:executive-summary"]
# # Executive summary (commentary)
#
# On {SHARING_END_LABEL}, {LOCALITY_NAME} appeared to stop sharing its Flock data with other agencies. The last search by another agency came the same afternoon, and the records show none from then until {DATA_LAST_LABEL}. {ALL_SHARES_REMOVED_SENTENCE} The records do not say why sharing ended; the Township's own public statements are summarized in the report, and we take them at face value but not as the whole story.
#
# Prior to that, {LOCALITY_NAME}'s Flock system was primarily a tool for outside agencies to search {LOCALITY_NAME}'s data.  From {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, {OUTSIDE_AGENCIES_BEFORE:,} outside agencies performed {outside_agency_search_count:,} searches involving {LOCALITY_NAME}’s Flock data, compared with {novi_search_count:,} searches by {LOCALITY_NAME} PD; **outside agencies accounted for {outside_agency_search_share_pct:.1%} of {LOCALITY_NAME} Flock searches**. {SHARING_CHECKS_SENTENCE}
#
# The Township's own use of the system is governed by Saginaw Township Police Policy and Procedure 50A. It limits use to investigating misdemeanors and felonies or a specific threat to someone's well-being, requires a case number and a written justification for each search, keeps data for at most 30 days, and calls for quarterly audits by the Administrative Lieutenant. The sections below compare the records with these requirements.
#
# {IJ_PRESERVE_PARAGRAPH}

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


def _day_label(first, last):
    first, last = pd.Timestamp(first), pd.Timestamp(last)
    if first.date() == last.date():
        return f'{first:%B} {first.day}'
    return f'{first:%B} {first.day}–{last.day}' if first.month == last.month else f'{first:%B} {first.day}–{last:%B} {last.day}'


SHARES_CREATED_COUNT = int(sharing_events.events.get('create', 0))
SHARES_REMOVED_COUNT = int(sharing_events.events.get('delete', 0))
if not (SHARES_CREATED_COUNT and SHARES_REMOVED_COUNT):
    raise ValueError(f'Expected networkShare create and delete events, found {list(sharing_events.index)}')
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
if set(_share_events.network_name.dropna()) != {LOCAL_FLOCK_NETWORK_NAME}:
    raise ValueError(f'Network shares for networks other than {LOCAL_FLOCK_NETWORK_NAME}: {sorted(set(_share_events.network_name.dropna()))}')
_created_for = set(_share_events[_share_events.event_type.eq('create')].receiving_organization.dropna())
_removed_for = set(_share_events[_share_events.event_type.eq('delete')].receiving_organization.dropna())
if _removed_for - _created_for:
    raise ValueError(f'Shares removed for agencies the log never shows created: {sorted(_removed_for - _created_for)}')
SHARES_CREATED_AGENCY_COUNT = len(_created_for)
SHARES_REMOVED_AGENCY_COUNT = len(_removed_for)
_not_removed = sorted(_created_for - _removed_for)
SHARES_NOT_REMOVED_COUNT = len(_not_removed)
SHARES_NOT_REMOVED_LIST = ' and '.join(_not_removed) if len(_not_removed) < 3 else ', '.join(_not_removed[:-1]) + ', and ' + _not_removed[-1]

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
if SNAPSHOT_OUTWARD_COUNT:
    raise ValueError(f'The shared-networks list shows {SNAPSHOT_OUTWARD_COUNT} external agencies, so "all shares were removed" no longer holds')
ALL_SHARES_REMOVED_SENTENCE = (
    f'It appears all shares were removed on {SHARES_REMOVED_DATE_LABEL}: the event log records {SHARES_REMOVED_COUNT:,} removals, '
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
# On {SHARING_END_LABEL}, {LOCALITY_NAME} appeared to stop sharing its Flock data with other agencies.
#
# **What the records show.** The administrative event log records {SHARES_CREATED_COUNT:,} network shares created ({SHARES_CREATED_DATE_LABEL}) and {SHARES_REMOVED_COUNT:,} removed. All of the removals are on {SHARES_REMOVED_DATE_LABEL}, between {SHARES_REMOVED_FIRST_TIME} and {SHARES_REMOVED_LAST_TIME}, by {SHARES_REMOVED_ACTOR_PHRASE}. The last search of {LOCALITY_NAME}'s data by another agency is at {LAST_OUTSIDE_SEARCH_TIME} that day. Before then, other agencies searched every day the search records cover: {OUTSIDE_SEARCHES_BEFORE:,} searches by {OUTSIDE_AGENCIES_BEFORE:,} agencies from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}. {ALL_SHARES_REMOVED_SENTENCE}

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

# %% [markdown] tags=["markdown-template:township-statements"]
# ## What the Township has said publicly
#
# These are the Township's own public statements, as reported by the news media. We take them at face value but not as the whole story, and set them beside what the records show.
#
# - On May 29, 2026, [WNEM reported](https://www.wnem.com/2026/05/29/saginaw-township-approves-flock-camera-system/) that the Township's board of trustees had approved 34 Flock cameras. It quoted Police Chief Scott Malace: "We're not going to share data with anybody that doesn't have a criminal case, that they're looking for information," and "We're going to have quarterly audits." The article does not say which agencies could search. The audit records show {OUTSIDE_AGENCIES_BEFORE:,} other agencies performing {OUTSIDE_SEARCHES_BEFORE:,} searches of {LOCALITY_NAME}'s data from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}; we have not assessed whether each had a criminal case.
# - On August 24, 2026, [WNEM reported](https://www.wnem.com/2026/08/24/new-portal-shows-how-saginaw-twp-police-use-flock-safety-cameras/) that the department had launched a [public Flock transparency portal](https://transparency.flocksafety.com/saginaw-township-mi-pd) showing when searches were conducted, the type of offense they were tied to, and how many cameras were searched. The article does not mention sharing with other agencies. In the event log, the network shares were removed on {SHARES_REMOVED_DATE_LABEL}.
#
# We found no public statement, press release or meeting minutes from the Township saying that it ended or changed its sharing; township board minutes were not searched directly.

# %%
report_markdown(notebook_markdown_template('township-statements', globals(), notebook_path=NOTEBOOK_PATH), 'township-statements')

# %% [markdown] tags=["markdown-template:before-sharing-ended"]
# # How was {LOCALITY_NAME}'s Flock data used before {SHARING_END_LABEL}?

# %%
report_markdown(notebook_markdown_template('before-sharing-ended', globals(), notebook_path=NOTEBOOK_PATH), 'before-sharing-ended')

# %% [markdown] tags=["markdown-template:township-use-heading", "data-methods-guide"]
# ## How did {LOCALITY_NAME} use Flock data?

# %%
report_markdown(notebook_markdown_template('township-use-heading', globals(), notebook_path=NOTEBOOK_PATH), 'township-use-heading')

# %% [markdown] tags=["report_internal"]
# ### Internal: Totals for the Township's own searches

# %%
novi_documentation_detail = query(f'''SELECT {DETAIL_COLUMNS},
      strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0 AS has_reason_suffix
      FROM novi_searches ORDER BY search_at_utc,id''', audit_db_con)

# Headline count uses the primary window; this detail is reused for safeguards.
novi_search_count = len(novi_documentation_detail)

# %% [markdown] tags=["markdown-template:novi-flock-usage-intro"]
# From {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, records show {novi_search_count:,} Flock searches by {LOCALITY_NAME} PD, between around 10 and 80 depending on the day.  Top reasons given for searches were theft (including vehicle theft), wanted persons, and property damage.

# %%
report_markdown(notebook_markdown_template('novi-flock-usage-intro', globals(), notebook_path=NOTEBOOK_PATH), 'novi-flock-usage-intro')

# %% [markdown] tags=["report_internal"]
# ### Internal: The Township's own searches by day

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
novi_daily_activity = daily_activity.loc[
    daily_activity.source.eq('Organization audit')
    & daily_activity.agency_group.eq('Local')
].copy()
novi_daily_activity['local_date'] = pd.to_datetime(novi_daily_activity.local_date)
novi_daily_activity = novi_daily_activity.loc[
    novi_daily_activity.local_date.ge(pd.Timestamp(NETWORK_SHARING_ACTIVE_START))
    & novi_daily_activity.local_date.lt(pd.Timestamp(NETWORK_SHARING_ACTIVE_END))
]

fig, ax = plt.subplots(figsize=(11, 4.8), layout='constrained')
ax.plot(novi_daily_activity.local_date, novi_daily_activity.rows, color=GOLD, marker='o', markersize=3)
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
figman.render(fig, 'novi_daily_activity',
              alt_text=f'Line chart of daily recorded {LOCALITY_NAME}-user searches in the primary local-date window.')

# %% [markdown] tags=["report_internal"]
# ### Internal: Reasons given for the Township's own searches

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
novi_reason_summary = summarize_novi_reasons(novi_documentation_detail)

novi_reason_chart_data = novi_reason_summary.sort_values('searches', ascending=True)
fig, ax = plt.subplots(figsize=(11, max(3, .44 * len(novi_reason_chart_data) + 1.6)), layout='constrained')
novi_reason_bars = ax.barh(
    novi_reason_chart_data.reason_category,
    novi_reason_chart_data.searches,
    color=BLUE,
)
ax.bar_label(novi_reason_bars, labels=[f'{count:,}' for count in novi_reason_chart_data.searches], padding=4)
ax.set(title=f'Most common recorded {LOCALITY_NAME} search reasons', xlabel='Recorded searches')
ax.grid(axis='x', alpha=.18)
ax.set_axisbelow(True)
figman.render(fig, 'novi_search_reasons',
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
# ### Internal: Searches by other agencies: totals and share

# %%
outside_agencies = query('''SELECT org_name,count(*) AS rows, count(*)*100.0/(SELECT count(*) FROM outside_primary) AS pct_of_outside_rows,
      count(DISTINCT name) AS distinct_exported_user_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM outside_primary GROUP BY org_name ORDER BY rows DESC,org_name''', audit_db_con)

outside_agency_search_count = int(outside_agencies.rows.sum())
combined_recorded_search_count = outside_agency_search_count + novi_search_count
outside_agency_search_share_pct = outside_agency_search_count / combined_recorded_search_count
outside_searches_per_novi_search = outside_agency_search_count / novi_search_count

# %% [markdown] tags=["markdown-template:comparison-share-note"]
# While network sharing was active, outside agencies performed {outside_agency_search_count:,} searches during {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, accounting for {outside_agency_search_share_pct:.1%} of all recorded searches, and making about {outside_searches_per_novi_search:,.0f} times as many as the {novi_search_count:,} searches as {LOCALITY_NAME} PD.


# %%
report_markdown(notebook_markdown_template('comparison-share-note', globals(), notebook_path=NOTEBOOK_PATH), 'comparison-share-note')

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
novi_search_share_pct = novi_search_count / combined_recorded_search_count
fig, ax = plt.subplots(figsize=(8, 5.2), layout='constrained')
share_wedges, _ = ax.pie(
    [novi_search_count, outside_agency_search_count],
    startangle=90,
    colors=[GOLD, BLUE],
    wedgeprops={'edgecolor': 'white', 'linewidth': 1},
)
ax.set_title(
    f"Share of recorded searches while network sharing active ({NETWORK_SHARING_ACTIVE_PERIOD_LABEL})"
)
ax.legend(
    share_wedges,
    [
        f'{LOCALITY_NAME} users: {novi_search_count:,} ({novi_search_share_pct:.3%})',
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
# Keep the slide version free of the chart caption while retaining it in the report.
presentation_share_chart = figman.unnumbered_dir / 'novi_vs_outside_searches_slide.png'
figman.unnumbered_dir.mkdir(parents=True, exist_ok=True)
share_chart_title = ax.title.get_text()
ax.set_title('')
fig.savefig(presentation_share_chart, bbox_inches='tight')
ax.set_title(share_chart_title)
figman.render(fig, 'novi_vs_outside_searches',
              alt_text=f'Comparison of recorded {LOCALITY_NAME}-user and outside-agency searches in the matched primary window.')

# %% [markdown] tags=["report_internal"]
# ### Internal: Agency home location: county and state classification

# %%
SUPPLEMENTAL_AGENCY_SOURCE = inputs.file(SUPPLEMENTAL_AGENCY_DATA.relative_to(DEFAULT_DATA_DIR).as_posix())
supplemental_agency_data = pd.read_csv(
    SUPPLEMENTAL_AGENCY_SOURCE, dtype=str, keep_default_na=False)
agency_geography = classify_agencies(outside_agencies, supplemental_agency_data, home_county=HOME_COUNTY_NAME)
agency_state_breakdown = (
    agency_geography.groupby('state_group', as_index=False)
    .agg(agency_labels=('org_name', 'nunique'), search_rows=('rows', 'sum'))
    .sort_values('search_rows', ascending=False)
)
agency_state_breakdown['pct_outside_rows'] = agency_state_breakdown.search_rows / outside_agency_search_count
# The exported agency table: the outside-agency counts with each agency's state and county classification.
outside_agencies_classified = outside_agencies.merge(
    agency_geography.drop(columns='rows'), on='org_name', how='left', validate='one_to_one')

# State and county shares use outside-agency searches with an identified state.
# Note: Manual review found no Michigan agencies among these unresolved labels.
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
    ~state_searches.state_group.isin(['Unknown / multistate / federal', 'Michigan']), 'search_rows'
].sum())
identified_state_searches = state_searches.loc[
    ~state_searches.state_group.eq('Unknown / multistate / federal')
].sort_values('search_rows', ascending=False)
identified_searches_by_state = identified_state_searches.set_index('state_group').search_rows
top_search_state = str(identified_state_searches.iloc[0].state_group)
top_search_count = int(identified_searches_by_state.loc[top_search_state])
home_state_search_count = int(identified_searches_by_state.get(HOME_STATE, 0))
michigan_agencies = agency_geography.loc[
    agency_geography.state_code.eq('MI')
]
michigan_search_count = int(michigan_agencies.rows.sum())
home_county_search_count = int(agency_geography.loc[
    agency_geography.county_group.eq(f'{HOME_COUNTY}: reviewed'), 'rows'
].sum())
outside_home_county_identified_search_count = identified_state_search_count - home_county_search_count
outside_home_county_identified_search_share_pct = (
    outside_home_county_identified_search_count / identified_state_search_count
)
outside_michigan_identified_search_share_pct = (
    outside_searches_other_state_count / identified_state_search_count
)
# The county share is within a hair of 100% (the county's own agencies made few searches), so two decimals keep it honest.
# Everything that quotes the shares uses these strings, so they always agree.
OUTSIDE_HOME_COUNTY_SHARE_LABEL = f'{outside_home_county_identified_search_share_pct:.2%}'
OUTSIDE_MICHIGAN_SHARE_LABEL = f'{outside_michigan_identified_search_share_pct:.0%}'

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# #### Agency geography lookup
#
# We manually reviewed the {HOME_STATE} agencies in the Flock audit to identify which belonged in the {HOME_COUNTY} group and which had statewide jurisdiction. We recorded those assignments using the department names as they appear in Flock. For other agencies, we looked for an unambiguous state name or abbreviation in the Flock label. When we could not resolve a state, the searches stayed in the overall outside-agency count and were omitted from the state and county percentages. The “How did other agencies use {LOCALITY_NAME}'s Flock data when it was shared?” section explains how we counted searches by {HOME_STATE} agencies outside the {HOME_COUNTY} group.

# %% [markdown] tags=["markdown-template:agency-geography-summary"]
# {OUTSIDE_HOME_COUNTY_SHARE_LABEL} of searches were from agencies outside of {HOME_COUNTY}, and {OUTSIDE_MICHIGAN_SHARE_LABEL} were from outside of Michigan.

# %%
report_markdown(notebook_markdown_template('agency-geography-summary', globals(), notebook_path=NOTEBOOK_PATH), 'agency-geography-summary')

# %%
def draw_agency_geography_pie(
    ax, outside_count, outside_label, local_count, local_label, outside_share, title,
    *, title_size=14, legend_size=10,
):
    """Draw one independently titled pie using the identified-state denominator."""
    wedges, _ = ax.pie(
        [outside_count, local_count], startangle=90, colors=[BLUE, GOLD],
        wedgeprops={'edgecolor': 'white', 'linewidth': 1},
    )
    ax.set_title(f'{outside_share:.0%} {title}', fontweight='bold', fontsize=title_size)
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
        outside_home_county_identified_search_share_pct, f'outside {HOME_COUNTY}',
    ),
    (
        'agency_searches_outside_michigan',
        outside_searches_other_state_count, 'Outside Michigan',
        michigan_search_count, 'Michigan',
        outside_michigan_identified_search_share_pct, 'outside Michigan',
    ),
]
for name, outside_count, outside_label, local_count, local_label, share, title in geography_pies:
    standalone_fig, standalone_ax = plt.subplots(figsize=(6.6, 5), layout='constrained')
    draw_agency_geography_pie(
        standalone_ax, outside_count, outside_label, local_count, local_label, share, title,
    )
    figman.save_unnumbered(standalone_fig, name, bbox_inches=None)

    report_fig, report_ax = plt.subplots(figsize=(3.2, 3.3), layout='constrained')
    draw_agency_geography_pie(
        report_ax, outside_count, outside_label, local_count, local_label, share, title,
        title_size=11, legend_size=7.5,
    )
    figman.render(report_fig, f'{name}_print', alt_text=f'Searches {title}', numbered=False, row='agency-geography')

fig, axes = plt.subplots(1, 2, figsize=(13.2, 5), layout='constrained')
for ax, chart in zip(axes, geography_pies):
    _, outside_count, outside_label, local_count, local_label, share, title = chart
    draw_agency_geography_pie(ax, outside_count, outside_label, local_count, local_label, share, title)
display(fig)
plt.close(fig)

# %% [markdown] tags=["markdown-template:agency-geography-caption"]
# Agency home location

# %%
report_markdown(notebook_markdown_template('agency-geography-caption', globals(), notebook_path=NOTEBOOK_PATH), 'agency-geography-caption')

# %% [markdown] tags=["report_internal"]
# ### Internal: Searches by home state

# %%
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
              alt_text='Horizontal bars show outside-agency searches by identified agency home state, with Texas first; agency home location is not search location.')


# %% [markdown] tags=["data-methods-guide", "report_internal"]
# We used the main export of the [Flock Network Audit Log](#flock-network-audit-log) and applied the same local-date window as in the “How did {LOCALITY_NAME} use Flock data?” section. We counted rows with a nonblank organization label other than `{LOCAL_AGENCY_LABEL}` as outside searches. We used search IDs to check whether the same search appeared in both logs. We took local searches from the Flock Organization Audit Log and counted only outside-agency searches from the Flock Network Audit Log. The outside share is the outside count divided by the sum of the {LOCALITY_NAME} and outside counts. The search ratio is the outside count divided by the {LOCALITY_NAME} count.
#
# For the geographic comparisons, we grouped searches by the organization label Flock supplied. We used the [Agency geography lookup](#agency-geography-lookup) where available and otherwise inferred the state from the agency label when possible. The classification describes the agency’s home jurisdiction. We manually classified agencies identified as being in {HOME_STATE} and counted searches by those we verified as being in {HOME_COUNTY}. Both geography percentages use outside searches with an identified state as the denominator. {guide_unknown_state_labels:,} agencies were omitted from these percentages because our parser could not identify their state. The outside-county numerator is that denominator minus the reviewed {HOME_COUNTY} total, so statewide {HOME_STATE} agencies contribute to the outside-county share.

# %% [markdown]
#

# %% [markdown] tags=["markdown-template:misuse-agencies-heading", "data-methods-guide"]
# ## Which agencies that searched {LOCALITY_NAME}'s Flock data have been reported for misuse?

# %%
report_markdown(notebook_markdown_template('misuse-agencies-heading', globals(), notebook_path=NOTEBOOK_PATH), 'misuse-agencies-heading')

# %%
# Flock's own export pads some organization names with spaces; trim them so a name matches the same agency elsewhere.
sharing_snapshot = query('''SELECT * REPLACE (trim(organization_name) AS organization_name), row_number() OVER ()+1 AS source_record,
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
if ij_searching_agency_type_counts.empty:
    raise ValueError('No IJ incidents matched the agencies that searched')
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
    if not count:
        raise ValueError(f'No searches found for {label!r}')
    return count


MATTESON_SEARCH_COUNT = _agency_search_count('Matteson IL PD')
KENOSHA_COUNTY_SEARCH_COUNT = _agency_search_count('Kenosha County WI SO')
SAVANNAH_SEARCH_COUNT = _agency_search_count('Savannah PD - GA')
AKRON_SEARCH_COUNT = _agency_search_count('Akron OH PD')
CREVE_COEUR_SEARCH_COUNT = _agency_search_count('Creve Coeur IL PD')
JOHNSON_COUNTY_TX_SEARCH_COUNT = _agency_search_count('Johnson County TX SO')

# %% [markdown] tags=["markdown-template:misuse-sharing-summary"]
# As discussed above, the [Institute for Justice Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) collects public reports of misuse or failures of Flock, such as officers using Flock to [spy on romantic partners](https://www.firstalert4.com/2026/08/03/brentwood-officer-accused-using-license-plate-reader-stalk-ex-wife/), [accessing Flock after their employment ended (as in Oakland County)](https://www.cbsnews.com/detroit/news/oakland-county-sheriffs-office-investigate-flock-misuse/), or [wrongly detaining people based on Flock data](https://abc13.com/post/cypress-neighborhood-arrest-men-wrongfully-arrested-harris-county-sheriffs-office-investigation-deputies-wrong-suspects/13614720/).
#
# Of the agencies that searched {LOCALITY_NAME}’s Flock data from {IJ_PERIOD_LABEL}, {searching_agency_with_ij_report_count:,} had at least one Flock misuse or failure report in this database. Those reports cover {ij_searching_agency_incident_count:,} distinct incidents, and during those dates the matched agencies performed {ij_matched_agency_search_count:,} searches of {LOCALITY_NAME}’s data.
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

novi_immigration_detail = immigration_detail.loc[
    immigration_detail.org_name.eq(LOCAL_AGENCY_LABEL)
].copy()
novi_immigration_search_count = len(novi_immigration_detail)
immigration_summary = immigration_categories.iloc[0]
outside_agency_immigration_search_count = int(immigration_summary.immigration_rows)

# %% [markdown] tags=["markdown-template:novi-immigration-summary"]
# Use of Flock for immigration enforcement deserves special scrutiny because of the widely reported illegal detentions by ICE under the auspices of immigration enforcement (see e.g. [Reuters reports at least 4,400 incidents of ICE jailing people illegally](https://kelo.com/2026/02/14/courts-have-ruled-4400-times-that-ice-jailed-people-illegally-it-hasnt-stopped/) and [Politico reported that courts have ruled challenged ICE detentions were illegal 90% of the time](https://www.politico.com/news/2026/05/13/10k-rulings-ice-mandatory-detention-trump-analysis-00914195) and of Flock data being shared with ICE indirectly even when ICE sharing has not been approved (see e.g. [this article from Minnesota](https://www.startribune.com/police-search-immigration-twin-cities-flock-license-plate-cameras-ice-dhs-metro-surge/601807825)).
#
# While sharing was active from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, {LOCALITY_NAME}'s Flock data shows that {LOCALITY_NAME} PD performed {novi_immigration_search_count:,} searches with an immigration-related reason, and outside agencies recorded {outside_agency_immigration_search_count:,} searches with an immigration-related reason.

# %%
report_markdown(notebook_markdown_template('novi-immigration-summary', globals(), notebook_path=NOTEBOOK_PATH), 'novi-immigration-summary')

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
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
ice_sharing_summaries = []
for label, mask in [
    (f'{LOCALITY_NAME} sharing outward', ice_287g_sharing_detail.outgoing),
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
    (NETWORK_SHARING_ACTIVE_PERIOD_RANGE, 'network_august_typed', NETWORK_SHARING_ACTIVE_START, NETWORK_SHARING_ACTIVE_END),
    ('Full August', 'network_august_typed', STUDY_MONTH_START, STUDY_MONTH_END),
    (SUPPLEMENTAL_PERIOD_LABEL, 'network_september_typed', SUPPLEMENTAL_START, SUPPLEMENTAL_END),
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

# %% [markdown] tags=["markdown-template:since-heading"]
# # How has {LOCALITY_NAME}'s Flock data been used since {SHARING_END_LABEL}?

# %%
report_markdown(notebook_markdown_template('since-heading', globals(), notebook_path=NOTEBOOK_PATH), 'since-heading')

# %% [markdown] tags=["report_internal"]
# ## Internal: Since sharing ended: calculations

# %% tags=["report_internal"]
# The searches and the shared-networks snapshot since sharing ended.
NETWORK_SHARING_ENDED_START = (date.fromisoformat(SHARING_END_DATE) + timedelta(days=1)).isoformat()
NETWORK_SHARING_ENDED_PERIOD_LABEL = _day_label(NETWORK_SHARING_ENDED_START, DATA_LAST_DATE).replace('–', ' to ') if pd.Timestamp(NETWORK_SHARING_ENDED_START).month != pd.Timestamp(DATA_LAST_DATE).month else _day_label(NETWORK_SHARING_ENDED_START, DATA_LAST_DATE)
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
if len(_local_after) != LOCAL_SEARCHES_AFTER:
    raise ValueError(f'Expected {LOCAL_SEARCHES_AFTER} searches by {LOCAL_AGENCY_LABEL} since sharing ended, found {len(_local_after)}')
_after_has_case = _local_after.case_status.ne('Blank')
_after_has_reason = _local_after.has_reason_suffix.fillna(False).astype(bool)
LOCAL_AFTER_NO_CASE_OR_REASON_COUNT = int((~_after_has_case & ~_after_has_reason).sum())
LOCAL_AFTER_DOCUMENTATION_SENTENCE = (
    'Every one of these searches has a case number or a reason.' if not LOCAL_AFTER_NO_CASE_OR_REASON_COUNT
    else f'{LOCAL_AFTER_NO_CASE_OR_REASON_COUNT:,} of these searches have neither a case number nor a reason.')
LOCAL_AFTER_IMMIGRATION_COUNT = int(_local_after.reason.str.contains('immigration', case=False, na=False).sum())
_after_top_reasons = [str(reason).lower() for reason in
                      _local_after.reason.str.split(' - ', n=1).str[0].str.strip().value_counts().head(3).index]
LOCAL_AFTER_TOP_REASONS = (_after_top_reasons[0] if len(_after_top_reasons) == 1
                           else ', '.join(_after_top_reasons[:-1]) + f' and {_after_top_reasons[-1]}')

# %% [markdown] tags=["markdown-template:since-township"]
# ## How did {LOCALITY_NAME} use it?
#
# From {NETWORK_SHARING_ENDED_PERIOD_LABEL}, {LOCALITY_NAME}'s own users made {LOCAL_SEARCHES_AFTER:,} searches, about {LOCAL_PER_DAY_AFTER:.1f} a day, compared with {LOCAL_PER_DAY_BEFORE:.1f} a day before {SHARING_END_LABEL}.
#
# **NEEDS REVIEW:** The most common recorded reasons were {LOCAL_AFTER_TOP_REASONS}. {LOCAL_AFTER_DOCUMENTATION_SENTENCE} {LOCALITY_NAME} users ran {LOCAL_AFTER_IMMIGRATION_COUNT:,} searches with an immigration-related reason.

# %%
report_markdown(notebook_markdown_template('since-township', globals(), notebook_path=NOTEBOOK_PATH), 'since-township')

# %% [markdown] tags=["markdown-template:since-agencies"]
# ## How did other agencies use it?
#
# From {NETWORK_SHARING_ENDED_PERIOD_LABEL}, the network audit records {OUTSIDE_SEARCHES_AFTER:,} searches by other agencies. The list of shared networks printed {GUIDE_SHARING_DATE} shows {SNAPSHOT_OUTWARD_COUNT:,} external agencies with the ability to search Saginaw Township's Flock data.
#
# - **NEEDS REVIEW:** No other agency searched, so there are no searches to count by state or county.
# - **NEEDS REVIEW:** Other agencies recorded no immigration-related searches.
# - **NEEDS REVIEW:** No agency with reports in the Institute for Justice database or on the ICE 287(g) list searched.
# - **NEEDS REVIEW:** There were no outside searches to check for a case number or a reason.
#
# There are limits to what we can say:
#
# - The search records end on {DATA_LAST_LABEL}, and the shared-networks list was printed {GUIDE_SHARING_DATE}. Nothing we have covers the time between.
# - {ALL_SHARES_REMOVED_SENTENCE} The event log names the receiving agency for each share. It records {SHARES_CREATED_COUNT:,} shares created for {SHARES_CREATED_AGENCY_COUNT:,} agencies and removals for {SHARES_REMOVED_AGENCY_COUNT:,} of them. {SHARES_NOT_REMOVED_COUNT} agencies, {SHARES_NOT_REMOVED_LIST}, have no removal in the log, although the {SHARING_SNAPSHOT_DATE} list shows no external agencies, so the log does not explain if or how their access ended.

# %%
report_markdown(notebook_markdown_template('since-agencies', globals(), notebook_path=NOTEBOOK_PATH), 'since-agencies')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ## How has {LOCALITY_NAME}'s Flock data been used since {SHARING_END_LABEL}?
#
# **NEEDS REVIEW:** For {NETWORK_SHARING_ENDED_PERIOD_LABEL}, we counted searches by `{LOCAL_AGENCY_LABEL}` in the [Flock Organization Audit Log](#flock-organization-audit-log) and searches by every other agency in the [Flock Network Audit Log](#flock-network-audit-log), using the same local-date conversion as for the earlier period. We checked the {LOCALITY_NAME} searches with the same case-number and reason rule as before, and flagged immigration-related searches by the same “immigration” match in the `Reason` field. The most common reasons are the categories recorded at the start of that field. The statements about shared networks come from the [SharedNetworks Snapshot](#sharednetworks-snapshot) and the [Flock Event Log](#flock-event-log).

# %% [markdown] tags=["markdown-template:whats-next"]
# # What changes in 2027?
#
# **NEEDS REVIEW:** The Department has told us that {LOCALITY_NAME} expects to resume sharing its Flock data with other agencies in January 2027. It limited access to the Township's own officers because the system did not require a case number, and Flock will require one for every agency's searches starting in January.
#
# **NEEDS REVIEW:** Before {SHARING_END_LABEL}, {OUTSIDE_NO_CASE_PCT:.1%} of the {OUTSIDE_SEARCHES_BEFORE:,} searches by other agencies had no case number in the network audit. A required case number would close that gap in the records. It would not show which agencies are approved to search, what the searches were for, or whether the limits in the Township's policy are followed.
#
# **NEEDS REVIEW:** What we do not yet know:
#
# - Which agencies will be allowed to search, and who approves them. The policy says outside agencies may be given search access with the Chief's approval, and that federal agencies are not allowed.
# - Whether the quarterly audits the policy calls for will be done, and whether their results will be public.
# - Whether searches will need a written justification as well as a case number, as the policy requires.
#
# We will add to this section as we learn more.

# %%
report_markdown(notebook_markdown_template('whats-next', globals(), notebook_path=NOTEBOOK_PATH), 'whats-next')

# %% [markdown]
# # Policies and Agreements
#
# Protecting Saginaw Township residents' license plate data requires rules for how police use the system, requirements for how Flock protects the data, and a process for checking that both are followed.

# %% [markdown] tags=["markdown-template:saginaw-policies"]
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
# > Flock will promptly investigate all reported or detected security issues and assess the impact. If a confirmed incident affects Customer Data, Flock will notify Customer within the timeframe required by Applicable Law, and in any event within seventy-two (72) hours, at the email address provided by Customer for reporting security incidents.
#
# This gives the Township a way to learn whether its data was involved in a security incident, but only for a confirmed incident that affects the Township's data.

# %%
report_markdown(notebook_markdown_template('saginaw-agreements', globals(), notebook_path=NOTEBOOK_PATH), 'saginaw-agreements')

# %% [markdown] tags=["report_internal"]
# ## Internal: Documentation adherence: calculation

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
figman.render(fig, 'novi_directive_documentation',
              alt_text=f'Recorded {LOCALITY_NAME} searches grouped by whether a case number or reason was present.')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ## Policies, agreements, and recorded documentation
#
# We read the department's Flock policy (PP 50A) and the order form with Flock, both received in {GUIDE_CONTRACT_FOIA}, and summarized what they say. The order form is a scan of images, so we read its pages by eye. We took Flock's Terms and Conditions and Customer InfoSec Addendum from Flock's Web site, because the response did not include them. We compared the policy's requirements with the audit logs and the event log: the case-number requirement against the case field of each search, and the sharing provisions against the share requests and shares in the event log.
#
# We checked each local search row from the “How did {LOCALITY_NAME} use Flock data?” section for a case entry or an added explanation in the reason field. We classified each row according to whether the case field was nonblank and whether the reason contained nonblank text after the first spaced dash. Masked case values counted as present. The “documentation gap” percentage is the number of searches with neither a case entry nor additional reason text divided by all searches in that {LOCALITY_NAME} cohort. This measures what is visible in the export.

# %% [markdown]
# # What safeguards were in place to prevent misuse by agencies Saginaw Township shared with?

# %% [markdown] tags=["markdown-template:sharing-access-overview"]
# ## Which agencies searched?
# {searching_agency_count:,} agencies searched {LOCALITY_NAME}'s Flock data from {NETWORK_SHARING_ACTIVE_PERIOD_LABEL}, and performed {outside_agency_search_count:,} searches. The records do not show which other agencies were approved to search without doing so, and the shared-networks list we have was printed after sharing ended, so the number of agencies that had access may be higher.

# %%
report_markdown(notebook_markdown_template('sharing-access-overview', globals(), notebook_path=NOTEBOOK_PATH), 'sharing-access-overview')

# %% [markdown]
# ## How were agencies approved?

# %%
AUTO_APPROVED_ACTOR = 'Auto-approved'
share_actors = query('''SELECT event_type,
      CASE WHEN "user"='Auto-approved' THEN 'Auto-approved' ELSE 'Named actor' END AS actor_type,
      count(*) AS rows FROM events
      WHERE entity_type='networkShare' GROUP BY 1,2 ORDER BY event_type,rows DESC,actor_type''', audit_db_con)

share_creation_event_count = int(share_actors.loc[share_actors.event_type.eq('create'), 'rows'].sum())
auto_approved_share_creation_count = int(share_actors.loc[
    share_actors.event_type.eq('create') & share_actors.actor_type.eq(AUTO_APPROVED_ACTOR), 'rows'
].sum())
auto_approved_share_creation_pct = auto_approved_share_creation_count / share_creation_event_count

named_actor_share_creation_count = share_creation_event_count - auto_approved_share_creation_count

share_creating_account_count = int(query('''SELECT count(DISTINCT "user") AS n FROM events
      WHERE entity_type='networkShare' AND event_type='create' AND "user"<>'Auto-approved' ''', audit_db_con).n.iloc[0])
SHARE_CREATORS_PHRASE = ('a single named administrator account' if share_creating_account_count == 1
                         else f'{share_creating_account_count} named administrator accounts')

# %% [markdown] tags=["markdown-template:share-approval-settings"]
# The event log records {share_creation_event_count:,} network shares created ({SHARES_CREATED_DATE_LABEL}), {auto_approved_share_creation_count:,} of them automatically approved and {named_actor_share_creation_count:,} created by {SHARE_CREATORS_PHRASE}.

# %%
report_markdown(notebook_markdown_template('share-approval-settings', globals(), notebook_path=NOTEBOOK_PATH), 'share-approval-settings')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ## Which agencies searched, and how were shares approved?
#
# We counted the agencies that searched {LOCALITY_NAME}'s Flock data as the distinct organization labels on the outside searches in the before period (the “How did other agencies use {LOCALITY_NAME}'s Flock data when it was shared?” section). The records do not show which agencies had access and did not search, and the [SharedNetworks Snapshot](#sharednetworks-snapshot) was printed on {GUIDE_SHARING_DATE}, after sharing ended.
#
# For the approval breakdown, we counted logged network-share creation events in the [Flock Event Log](#flock-event-log) and classified them by the recorded actor. Events labeled `Auto-approved` form the automatic count, and the remaining creation events were created by a named account. The log we have lost the network, recipient, and permissions of each share, so it cannot show which agencies a share was for.

# %% [markdown] tags=["commentary", "markdown-template:external-agency-commentary"]
# ## External agency safeguards commentary
# TK if wanted

# %%
if INCLUDE_COMMENTARY:
    report_markdown(notebook_markdown_template('external-agency-commentary', globals(), notebook_path=NOTEBOOK_PATH), 'external-agency-commentary')

# %% [markdown] tags=["markdown-template:misuse-heading"]
# # How has Flock data been misused?

# %%
report_markdown(notebook_markdown_template('misuse-heading', globals(), notebook_path=NOTEBOOK_PATH), 'misuse-heading')

# %%
ij_overlay_corrections = (misuse_articles[
    ['incident_id', 'report_incident_type', 'report_date_display']
].drop_duplicates('incident_id', keep='last'))
ij_all_incidents = ij_all_incidents.merge(ij_overlay_corrections, on='incident_id', how='left', validate='one_to_one')
ij_all_incidents['incident_type'] = (
    ij_all_incidents.report_incident_type.fillna(ij_all_incidents.incident_type)
    .fillna('Not specified').replace('', 'Not specified')
    .replace({
        'Error': 'Misidentification',
        'Other Misuse': 'Other / Not Specified',
        'Not specified': 'Other / Not Specified',
    })
)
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
# ## How has Flock data been misused?
#
# We used the saved {GUIDE_IJ_CAPTURE} extract of the [Institute for Justice Database of ALPR Abuse](#institute-for-justice-database-of-alpr-abuse). The analysis counts database incident IDs. Where the incident-to-agency file supplied a corrected date or type for the same incident ID, we used that value. For the charts, we grouped “Error” under “Misidentification” and combined “Other Misuse” and unspecified types under “Other / Not Specified.” The type chart includes all {ij_all_incident_count:,} incidents in the extract. The number of incidents without a usable date was {ij_missing_date_count:,}. For the trend chart, we counted incidents by recorded month from {ij_chart_date_start_label} through {ij_chart_date_end_label}. Months with no dated entries show zero reports in the extract. We excluded {ij_excluded_partial_month_label} from the trend because the extract was taken before the end of that month. These charts describe the reports in the database. The cases highlighted in the report illustrate what the cited records describe.

# %% [markdown] tags=["markdown-template:saginaw-legal-risks"]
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

# %% [markdown]
# # Appendix: methods, sources, and FAQ

# %% [markdown]
# ## Frequently asked questions

# %% [markdown] tags=["markdown-template:faq-saginaw"]
# **Who could search Saginaw Township's Flock data?** Until {SHARING_END_LABEL}, {OUTSIDE_AGENCIES_BEFORE:,} agencies other than the Township's own searched it. The policy says outside agencies may be given search access with the Chief's approval, and that federal agencies are not allowed. No searching agency is labeled as a federal agency, though a label alone cannot rule out a task force or a federal partner.
#
# **Is the data still shared?** It appears not. The event log records {SHARES_REMOVED_COUNT:,} network shares removed on {SHARES_REMOVED_DATE_LABEL}, and the {SHARING_SNAPSHOT_DATE} list shows no external agencies.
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

# %% [markdown]
# ## Agencies classified as Saginaw County

# %% [markdown]
# This table lists the Michigan agencies in Saginaw County who searched {LOCALITY_NAME}'s Flock Data.  We reviewed agency names provided by Flock and determined which were in {HOME_COUNTY}, with remaining agencies counted as outside of {HOME_COUNTY}.

# %%
home_county_agency_list = agency_geography.loc[agency_geography.county_group.eq(f'{HOME_COUNTY}: reviewed')].sort_values('org_name')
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

# %% [markdown]
# The [Institute for Justice (IJ) Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) catalogs reported ALPR incidents identified from media reports and public records. This section contains the subset of IJ articles with a "fuzzy match" against the agencies Saginaw Township is sharing Flock data with.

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
report_markdown(chr(10).join(article_bullets), 'article-appendix')

# Export one flat row per accepted incident–article–agency match. The IJ incident
# ID is the row's stable incident key; agency-level counts repeat on its rows.
# Supplementary citations are intentionally excluded from this table for now.
agency_article_appendix_rows = []
ij_date_display_by_id = dict(zip(
    ij_all_incidents.incident_id.astype(str),
    ij_all_incidents.date_display.fillna('').astype(str),
))
for department, department_records in agency_article_records.groupby(
    'matched_department', sort=False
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
        incident_type = reviewed_incident_type
        incident_type = {
            'Error': 'Misidentification',
            'Other Misuse': 'Other / Not Specified',
            'Not specified': 'Other / Not Specified',
        }.get(incident_type, incident_type)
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
            'novi_searches_august': int(first_record.august_search_rows),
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

# %% [markdown] tags=["markdown-template:scope-and-sources"]
# - The report splits the searches at {SHARING_END_LABEL}, the last day another agency searched. "Before" is {NETWORK_SHARING_ACTIVE_PERIOD_RANGE}, {STUDY_YEAR}, from the first day of the search data, and "since" is {NETWORK_SHARING_ENDED_PERIOD_LABEL}, to the last day of the search data. Dates are {STUDY_TIMEZONE}. {LOCALITY_NAME}'s count comes from the organization audit; the outside count comes from the network audit for the same days.
# - The organization audits contain {org_export_search_count:,} {LOCALITY_NAME} searches in all; {novi_search_count:,} are dated before sharing ended.
# - The September and October network audits list only searches by {LOCAL_POLICE_DEPARTMENT_NAME}, as received. The August network audit is the only export that shows searches by other agencies.
# - For the Michigan breakdown, agencies on a reviewed list are identified as {HOME_COUNTY}. We assume the list includes every {HOME_COUNTY} agency; unlisted Michigan agencies are counted outside the county.
# - The shared-networks list was printed {GUIDE_SHARING_DATE}, after outward sharing had ended, and the event log and the search audit cover earlier dates, so they are separate populations. The ICE file was downloaded {GUIDE_ICE_CAPTURE}; search counts use all agency-name matches to that file, without a signing-date filter.

# %%
report_markdown(notebook_markdown_template('scope-and-sources', globals(), notebook_path=NOTEBOOK_PATH), 'scope-and-sources')


# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ## Reference A. Data sources and schemas
#
# The tables describe the input fields used in the report. Field names appear in monospace and follow the source headers.
#
# ### Flock Organization and Network Audit Logs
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
# ### Sharing snapshot and event log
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
# ### Reviewed agency geography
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
# ### Institute for Justice incident extract and incident-to-agency links with manual review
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
# ### ICE 287(g) Participating Agencies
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
# ### FOIA, policy, and contract documents
#
# The report links the FOIA responses and the policies, agreements, and articles used to support its analysis. FOIA responses identify which records {LOCALITY_NAME} supplied. We use the event records and audit data for claims about activity visible in the supplied exports.
#
# ## Reference B. Institute for Justice source corrections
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
matched_groups = query('''SELECT 'Novi organization audit' AS population, count(*) AS rows,
      count(DISTINCT id) AS distinct_ids, count(DISTINCT org_name) AS organizations FROM novi_searches
      UNION ALL SELECT 'Outside network audit', count(*),count(DISTINCT id),count(DISTINCT org_name) FROM outside_primary
      UNION ALL SELECT 'Unknown agency in network audit',count(*),count(DISTINCT id),count(DISTINCT org_name)
      FROM network_primary WHERE agency_group='Unknown' ''', audit_db_con)

agency_name_sensitivity = query('''SELECT count(DISTINCT org_name) AS exact_names,
      count(DISTINCT trim(org_name)) AS trimmed_names,
      count(DISTINCT lower(trim(org_name))) AS casefolded_trimmed_names,
      count(*) FILTER(WHERE org_name!=trim(org_name)) AS padded_rows FROM outside_primary''', audit_db_con)

agency_name_variants = query('''SELECT lower(trim(org_name)) AS normalized_name,
      count(DISTINCT org_name) AS spelling_variants, sum(1) AS rows,
      string_agg(DISTINCT org_name,' | ' ORDER BY org_name) AS original_names
      FROM outside_primary GROUP BY 1 HAVING count(DISTINCT org_name)>1 ORDER BY rows DESC''', audit_db_con)

network_period_comparison = query(f'''SELECT '{NETWORK_SHARING_ACTIVE_PERIOD_LABEL}' AS period,count(*) AS outside_rows,
      count(DISTINCT org_name) AS exact_agency_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM network_august_typed WHERE local_date>=DATE '{NETWORK_SHARING_ACTIVE_START}' AND local_date<DATE '{NETWORK_SHARING_ACTIVE_END}' AND agency_group='Outside'
      UNION ALL SELECT '{SUPPLEMENTAL_PERIOD_LABEL}',count(*),count(DISTINCT org_name),count(*) FILTER(WHERE contains(lower(reason),'immigration'))
      FROM network_september_typed WHERE local_date>=DATE '{SUPPLEMENTAL_START}' AND local_date<DATE '{SUPPLEMENTAL_END}' AND agency_group='Outside' ''', audit_db_con)

network_scope = query('''SELECT 'Novi organization audit' AS population,
      min(networks_searched) AS minimum, quantile_cont(networks_searched,.5) AS median,
      quantile_cont(networks_searched,.9) AS p90,max(networks_searched) AS maximum FROM novi_searches
      UNION ALL SELECT 'Outside network audit',min(networks_searched),quantile_cont(networks_searched,.5),
      quantile_cont(networks_searched,.9),max(networks_searched) FROM outside_primary''', audit_db_con)

federal_reason_leads = query(f'''SELECT {DETAIL_COLUMNS} FROM outside_primary
      WHERE regexp_matches(reason,'(?i)(\\bICE\\b|\\bCBP\\b|\\bDHS\\b|\\bHSI\\b)') ORDER BY search_at_utc,id''', audit_db_con)

novi_documentation = query('''SELECT case_status,
      CASE WHEN reason IS NULL OR trim(reason)='' THEN 'Blank reason'
           WHEN strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0
           THEN 'Has text after delimiter' ELSE 'No text after delimiter' END AS reason_structure,
      count(*) AS rows FROM novi_searches
      GROUP BY 1,2 ORDER BY 1,2''', audit_db_con)


# %% [markdown] tags=["report_internal"]
# # Internal: Write final report

# %% tags=["report_internal"]
export_tables = {
    'source_manifest': source_manifest,
    'outside_agencies': outside_agencies_classified,
    'immigration_agencies': immigration_agencies,
    'novi_documentation': novi_documentation,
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
IJ_PRESERVE_PARAGRAPH = (
    f'For the {searching_agency_with_ij_report_count:,} agencies with at least one report of Flock misuse or failure, '
    f'{LOCALITY_NAME} Police should ask Flock and those agencies to preserve relevant records, and should review each '
    f'documented misuse case in which the agency could search {LOCALITY_NAME}’s data, to determine whether '
    f'{LOCALITY_NAME} residents or visitors were affected.')
executive_summary_text = (
    notebook_markdown_template('executive-summary', globals(), notebook_path=NOTEBOOK_PATH)
    if INCLUDE_COMMENTARY else ''
)
preview_deferred_markdown('executive-summary', executive_summary_text)
guide_template = data_methods_markdown(nbformat.read(NOTEBOOK_PATH, as_version=4))
preview_deferred_markdown('data-methods-guide', guide_template.format_map(globals()))

_report_paths = interactive_report.write(OUTPUT_ROOT)
logger.info('Report written to %s', _report_paths)
