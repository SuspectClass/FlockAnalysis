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

# %% [markdown]
# # NEEDS REVIEW: Who Is Using Saginaw Township's Flock Data?
#
# # NEEDS REVIEW: Introduction
# To better understand who is using Saginaw Township's Flock system and why, and what safeguards are in place, I made several FOIA requests for Saginaw Township's Flock usage, search, and audit records.  This report presents an analysis of that data, along with my own interpretation and commentary, for the study period given under Scope and sources.  It also incorporates an [ICE list of agencies with 287(g) agreements](https://www.ice.gov/file-download/download/public/209716), the Institute for Justice’s [Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/), and [Saginaw Township Police Directive 581](https://public.powerdms.com/NOVI/documents/3182088).
#
#
# **NEEDS REVIEW:** According to the Flock user agreement, Saginaw Township owns the data collected by our Flock cameras, so requests to access this data must be allowed by Saginaw Township, and these requests and any searches are logged by Flock.  In this document we look at which agencies are allowed to search the Saginaw Township-owned Flock data, the searches they do, and the self-reported reasons for those searches.  The data we have does not tell us how many results were returned for these searches, but in analyzing the privacy implications and safeguards, the ability to search is what matters, not whether that search returns results.  Nonetheless, if Saginaw Township PD or Flock provides more detailed data, we will happily incorporate it.

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# # {LOCALITY_NAME} Flock Data and Methods Guide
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

# %% tags=["report-declaration", "report_internal"]
# What this report says about its own files; read without running the notebook (flock/report_contract.py).
# REPORT_STEM names the .md, the .docx and the image folder.
REPORT_STEM = 'Saginaw_Twp_Flock_Analysis'
# Files the report writes besides those and SCHEMAS.md.
# TODO(saginaw): the council presentation is still Novi's story; for now a one-slide placeholder is written.
EXTRA_REPORT_FILES = ('flock_council_highlights.pptx',)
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
from flock.sources import discover
from flock.agreements import ALIASES_FILE as ROSTER_ALIASES_FILE, ROSTER as DEFAULT_ROSTER, SOURCES_FILE as ROSTER_SOURCES_FILE
from flock.input_files import InputFiles

# Study inputs and primary local-date window. Keep source roles explicit here.
from datetime import date, timedelta

# The folder under INPUT_DIR holding this locality's FOIA exports; their files are found by role (flock/sources.py).
LOCALITY_DIR = 'saginaw-twp'
# The folder under INPUT_DIR holding the IJ misuse files (`ij/`). They are national, not one locality's, so they stay in the
# Novi folder until they move.
IJ_DATA_DIR = 'novi'
STUDY_START = '2026-08-01'
STUDY_END = '2026-09-01'  # Exclusive; includes August 1 through 31 in Detroit.
SUPPLEMENTAL_START = '2026-09-01'
SUPPLEMENTAL_END = '2026-10-01'  # Exclusive; includes September 1 through 30.
# Saginaw's exports are whole calendar months that do not overlap, so the September export is the supplemental period
# exactly (Novi's reached back a day into August).
SUPPLEMENTAL_EXPORT_START = SUPPLEMENTAL_START
SUPPLEMENTAL_EXPORT_END = SUPPLEMENTAL_END
STUDY_TIMEZONE = DEFAULT_TIMEZONE
LOCAL_AGENCY_LABEL = 'Saginaw Township MI PD'
LOCALITY_NAME = 'Saginaw Township'
LOCAL_FLOCK_NETWORK_NAME = 'Saginaw Township MI PD'  # TODO confirm: the network name is in the event details, which the PDFs clipped
SHARING_SNAPSHOT_DATE = '2026-12-18'  # TODO confirm: this is only the date the shared-networks PDF was printed
HOME_STATE = 'Michigan'
HOME_COUNTY = 'Saginaw County'
LOCAL_POLICE_DEPARTMENT_NAME = 'Saginaw Township Police Department'
GUIDE_AUDIT_FOIA = 'N000516-092926'
GUIDE_SHARING_FOIA = 'N000517-092926'
GUIDE_EVENT_FOIA = 'N000518-092926'
GUIDE_CONTRACT_FOIA = 'N000433-082326'
GUIDE_LOCAL_FOIA_TRACKER = 'https://docs.google.com/document/d/13OIKJsUKPPOreV17hzUSDyuOBFsEEm8vGT1KRYQHR_s/edit?usp=sharing'
GUIDE_COUNTY_FOIA_TRACKER = 'https://docs.google.com/document/d/1dLzdO3O7ZzLCDfo6RlOh30K0bG898YKLMy9cWsW36Eg/edit?tab=t.0#heading=h.f07nrhgufu0k'
GUIDE_ICE_CAPTURE = 'October 20, 2026'
GUIDE_IJ_CAPTURE = 'October 27, 2026'
GUIDE_DIRECTIVE = 'Directive 581'
GUIDE_DIRECTIVE_URL = 'https://public.powerdms.com/NOVI/documents/3182088'
GUIDE_POLICY_DIRECTORY = 'https://public.powerdms.com/NOVI/tree'
GUIDE_COMPARISON_CONTRACT = 'Oakland County’s signed contract 010599'
GUIDE_SETTINGS_EVENT_DATE = 'July 22, 2026'
GUIDE_SHARING_DATE = date.fromisoformat(SHARING_SNAPSHOT_DATE).strftime('%B %-d, %Y')
# Automated runs supply the materialized source; interactive runs use the saved notebook.
from pathlib import Path
NOTEBOOK_PATH = Path(TEMPLATE_NOTEBOOK_PATH) if TEMPLATE_NOTEBOOK_PATH else CODE_DIR / 'saginaw_twp_flock_data_analysis.ipynb'

from flock.report_export import InteractiveReport, write_markdown_docx
from flock.html_flyer import write_html_flyer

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
AUDIT_SOURCES = {
    name: inputs.file(path.relative_to(INPUT_ROOT).as_posix())
    for name, path in discover(
        INPUT_ROOT / LOCALITY_DIR, study=(STUDY_START, STUDY_END), supplemental=(SUPPLEMENTAL_START, SUPPLEMENTAL_END)
    ).items()
}
FOIA_RECORD_FILES = ()  # TODO: Saginaw's FOIA response arrived as PDFs, not the Markdown records Novi's did

_study_start_date = date.fromisoformat(STUDY_START)
_study_end_date = date.fromisoformat(STUDY_END) - timedelta(days=1)
_supplemental_start_date = date.fromisoformat(SUPPLEMENTAL_START)
_supplemental_end_date = date.fromisoformat(SUPPLEMENTAL_END) - timedelta(days=1)
SUPPLEMENTAL_PERIOD_LABEL = f'{_supplemental_start_date:%B} {_supplemental_start_date.day}-{_supplemental_end_date.day}'
STUDY_PERIOD_LABEL = (
    f'{_study_start_date:%B} {_study_start_date.day}-{_study_end_date.day}'
    if (_study_start_date.year, _study_start_date.month) == (_study_end_date.year, _study_end_date.month)
    else f'{_study_start_date:%B} {_study_start_date.day}-{_study_end_date:%B} {_study_end_date.day}, {_study_end_date.year}'
)
# The same periods as table labels, with en dashes.
STUDY_PERIOD_RANGE = STUDY_PERIOD_LABEL.replace('-', '–')
SUPPLEMENTAL_PERIOD_RANGE = SUPPLEMENTAL_PERIOD_LABEL.replace('-', '–')
STUDY_YEAR = _study_end_date.year
GUIDE_SUPPLEMENTAL_EXPORT_WINDOW = f'{SUPPLEMENTAL_PERIOD_RANGE}, {_supplemental_end_date.year}'
# The whole calendar month of the study period.
STUDY_MONTH_START = _study_start_date.replace(day=1).isoformat()
STUDY_MONTH_END = (_study_start_date.replace(day=28) + timedelta(days=4)).replace(day=1).isoformat()  # Exclusive

GUIDE_ORG_EXPORT_WINDOW = f"{STUDY_PERIOD_LABEL.replace('-', '–')}, 2026"  # TODO(saginaw): confirm against the exports' own period
GUIDE_NETWORK_PARTS = f"{STUDY_PERIOD_LABEL.replace('-', '–')}, 2026"  # TODO(saginaw): Saginaw's August Network Audit is one file

# %% tags=["report_internal"]
# TODO(saginaw): temporary guards. Each flag is False because an input is missing; search this file for
# "TODO(saginaw)" to find the cells it skips, and remove the guards when the condition in the comment is met.
SHARING_DETAILS_AVAILABLE = False  # the PDF event log lost the share details (network, recipient, permissions): needs Saginaw's original CSV
IJ_REVIEW_AVAILABLE = False  # needs IJ article matches for Saginaw's sharing list (MISUSE_ARTICLE_REVIEW.md); the Novi ones do not apply
COUNCIL_ARTIFACTS_REWRITTEN = False  # the presentation, blog post, flyer and cheat sheet are Novi's; rewrite them for Saginaw

from IPython.display import Markdown as _Markdown, display as _display


def todo_values(*numbers, text=()):
    """Stand-ins for values a skipped section would have computed, so later text still renders (visibly wrong)."""
    for name in numbers:
        globals()[name] = float('nan')
    for name in text:
        globals()[name] = 'TODO'


def todo_note(reason, output=None):
    """Say a section is skipped. `output` names a required report section, which the note then stands in for."""
    text = f'**TODO:** skipped until {reason}'
    if output:
        report_markdown(text, output)
    else:
        _display(_Markdown(text))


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
from flock.rigor import prepare, quality, manifest, event_details
from flock.study import DETAIL_COLUMNS
from flock.delivery import write_outputs
from flock.plots import BLUE, GOLD, GRAY, FigureManager, style
from flock.story import (classify_agencies, novi_reason_summary as summarize_novi_reasons,
                         article_records, misuse_direction_summary,
                         misuse_detail_from_csv, notebook_markdown_template,
                         reconstruct_access)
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
# `flock/pdflock/saginaw_twp.py` holds what is particular to Saginaw's PDFs. Another department whose PDFs
# differ gets its own subclass of `FlockPdf` there, registered in `flock/pdflock/__init__.py`.

# %% [markdown] tags=["report_internal"]
# ## Load Data

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# ## Data Collection & Preparation
#
# ### Sources
#
# - **{LOCALITY_NAME} FOIA records.** The Flock Organization and Network Audit Logs came from request {GUIDE_AUDIT_FOIA}, the SharedNetworks Snapshot from {GUIDE_SHARING_FOIA}, the Flock Event Log from {GUIDE_EVENT_FOIA}, and the Flock agreement from {GUIDE_CONTRACT_FOIA}. [{LOCALITY_NAME} public FOIA tracker]({GUIDE_LOCAL_FOIA_TRACKER})
# - **{HOME_COUNTY} FOIA records.** The county provided its signed Flock agreement. [{HOME_COUNTY} FOIA tracker entry]({GUIDE_COUNTY_FOIA_TRACKER})
# - **{LOCAL_POLICE_DEPARTMENT_NAME} policy directory.** We used the department’s published Flock directive and related policies. [Public policy directory]({GUIDE_POLICY_DIRECTORY})
# - **Institute for Justice Database of ALPR Abuse.** We used the database and the articles it cites. [Institute for Justice database](https://ij.org/the-ij-database-of-alpr-abuse/)
# - **ICE 287(g) Participating Agencies.** We used ICE’s published list of agencies with 287(g) agreements. [ICE workbook](https://www.ice.gov/file-download/download/public/209716)
#
# ### Data Files & Preparation
#
# Appendix A provides additional field definitions.
#
# #### Flock Organization Audit Log
#
# The {GUIDE_ORG_EXPORT_WINDOW} export comes from the {LOCALITY_NAME} FOIA records. Each row records a search by a {LOCALITY_NAME} user. We removed personally identifiable information from the copy used for analysis.
#
# - `Org Name` identifies the searching organization.
# - `Search Time` is the recorded UTC timestamp.
# - `ID` identifies the search.
# - `Reason` is the recorded reason text. The export came without a definition of the field’s structure, but from the pattern of the entries we inferred that it starts with a category and can include additional text after a spaced dash.
# - `Case #` records the case reference. A blank field has no recorded entry, and asterisks indicate a masked value.
#
# #### Flock Network Audit Log
#
# These exports come from the {LOCALITY_NAME} FOIA records. We combined the {GUIDE_NETWORK_PARTS} exports to count outside-agency searches during the same study window as local searches. We kept the {GUIDE_SUPPLEMENTAL_EXPORT_WINDOW} export separate from the study period. We used it to calculate separate September figures, including comparisons with the ICE list. We removed personally identifiable information from the copies used for analysis.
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
prepare(audit_db_con, start=STUDY_START, end=STUDY_END,
        timezone=STUDY_TIMEZONE, novi_agency=LOCAL_AGENCY_LABEL)

source_manifest = manifest(audit_db_con, AUDIT_SOURCES, provenance_files=FOIA_RECORD_FILES, source_ids={})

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
# **Preparation for agency matching.** We used AI tools to suggest matches between agencies in the linked articles and agencies on {LOCALITY_NAME}’s {GUIDE_SHARING_DATE} outward-sharing list. We accepted suggestions that met a confidence cutoff of 90%. Where we recorded a manual decision, it took precedence. We also recorded corrections where the source article clarified or contradicted the database entry. Appendix B lists the substantive edits in the manual corrections.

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
audit_quality = quality(audit_db_con)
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
# **NEEDS REVIEW:** Conclusions and numbers were written for Novi; confirm each holds for {LOCALITY_NAME}.
#
# # Executive summary (commentary)
#
# **NEEDS REVIEW:** {LOCALITY_NAME}'s Flock system is primarily used as a tool for outside agencies to surveil {LOCALITY_NAME} residents and visitors.  During {STUDY_PERIOD_LABEL}, outside agencies performed {outside_agency_search_count:,} searches involving {LOCALITY_NAME}’s Flock data, compared with {novi_search_count:,} searches by {LOCALITY_NAME} PD; **outside agencies account for {outside_agency_search_share_pct:.1%} of {LOCALITY_NAME} Flock searches**.
#
# **NEEDS REVIEW:** Protections for {LOCALITY_NAME}'s use of Flock data need stronger oversight. [{LOCALITY_NAME} Police Directive 581, Flock Cameras](https://public.powerdms.com/NOVI/documents/3182088) and broader department policies establish meaningful safeguards, but the policies reviewed do not establish a mandatory recurring Flock search-audit program.  {LOCALITY_NAME}'s policy requires that all searches have either a case number or an explanation, but audit records show that policy was not followed consistently, with {documentation_gap_pct:.1%} of records missing both fields.
#
# **NEEDS REVIEW:** {LOCALITY_NAME}'s Flock data was open to other agencies, and then it was not. The event log records {SHARES_CREATED_COUNT:,} network shares created ({SHARES_CREATED_DATE_LABEL}) and {SHARES_REMOVED_COUNT:,} removed ({SHARES_REMOVED_DATE_LABEL}). During {STUDY_PERIOD_LABEL}, {OUTSIDE_SEARCHING_AGENCY_COUNT:,} other agencies searched {LOCALITY_NAME}'s data; the last of their searches was on {LAST_OUTSIDE_SEARCH_LABEL}, and none follow. The list of shared networks printed {GUIDE_SHARING_DATE} shows no agencies with outward access. The records do not say why sharing ended; the Township's own public statements are summarized below, and we take them at face value but not as the whole story. {SHARING_CHECKS_SENTENCE}
#
# **NEEDS REVIEW:** {LOCALITY_NAME} City Council should establish rules governing the collection and sharing of license plate data, and an audit poilcy to ensure they are followed.  Until this is done, we should suspend sharing license plate data with any external agencies, especially the ones with a record of misuse.
#
# {IJ_PRESERVE_PARAGRAPH}

# %%
# The executive summary is resolved in finalization, after its section metrics exist.

# %% [markdown]
# # NEEDS REVIEW: How is Saginaw Township using Flock data?

# %% [markdown] tags=["markdown-template:novi-flock-usage-intro"]
# **NEEDS REVIEW:** From {STUDY_PERIOD_LABEL}, records show {novi_search_count:,} Flock searches by {LOCALITY_NAME} PD, between around 10 and 80 depending on the day.  Top reasons given for searches are theft (including vehicle theft), wanted persons, and property damage.

# %%
novi_documentation_detail = query(f'''SELECT {DETAIL_COLUMNS},
      strpos(reason,' - ')>0 AND length(trim(substr(reason,strpos(reason,' - ')+3)))>0 AS has_reason_suffix
      FROM novi_searches ORDER BY search_at_utc,id''', audit_db_con)

# Headline count uses the primary window; this detail is reused for safeguards.
novi_search_count = len(novi_documentation_detail)

report_markdown(notebook_markdown_template('novi-flock-usage-intro', globals(), notebook_path=NOTEBOOK_PATH), 'novi-flock-usage-intro')

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
daily_activity = query('''SELECT 'Organization audit' AS source, agency_group, local_date,count(*) AS rows
      FROM organization_audit_typed GROUP BY 1,2,3
      UNION ALL SELECT 'August network audit',agency_group,local_date,count(*) FROM network_august_typed GROUP BY 1,2,3
      UNION ALL SELECT 'September network audit',agency_group,local_date,count(*) FROM network_september_typed GROUP BY 1,2,3
      ORDER BY source,agency_group,local_date''', audit_db_con)

novi_daily_activity = daily_activity.loc[
    daily_activity.source.eq('Organization audit')
    & daily_activity.agency_group.eq('Local')
].copy()
novi_daily_activity['local_date'] = pd.to_datetime(novi_daily_activity.local_date)
novi_daily_activity = novi_daily_activity.loc[
    novi_daily_activity.local_date.ge(pd.Timestamp(STUDY_START))
    & novi_daily_activity.local_date.lt(pd.Timestamp(STUDY_END))
]

fig, ax = plt.subplots(figsize=(11, 4.8), layout='constrained')
ax.plot(novi_daily_activity.local_date, novi_daily_activity.rows, color=GOLD, marker='o', markersize=3)
ax.set(
    title=f"Daily searches recorded by {LOCALITY_NAME} users · {STUDY_PERIOD_RANGE}",
    ylabel='Recorded searches',
    ylim=(0, None),
)
ax.grid(axis='y', alpha=.2)
ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
ax.set_xlim(pd.Timestamp(STUDY_START), pd.Timestamp(STUDY_END) - pd.Timedelta(days=1))
ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
ax.set_xlabel(f'{STUDY_TIMEZONE} date')
figman.render(fig, 'novi_daily_activity',
              alt_text=f'Line chart of daily recorded {LOCALITY_NAME}-user searches in the primary local-date window.')

# %% alt="Two stacked daily charts for the study period: searches by other agencies, which stop on one date, and searches by local users, which continue."
# TODO(saginaw): the cutoff is read from the data (the last day with an outside-agency search). It is Saginaw's finding;
# generalize or drop this chart when another locality has no cutoff.
outside_daily_activity = daily_activity.loc[
    daily_activity.source.eq('August network audit') & daily_activity.agency_group.eq('Outside')
].copy()
outside_daily_activity['local_date'] = pd.to_datetime(outside_daily_activity.local_date)
outside_daily_activity = outside_daily_activity.loc[
    outside_daily_activity.local_date.ge(pd.Timestamp(STUDY_START))
    & outside_daily_activity.local_date.lt(pd.Timestamp(STUDY_END))
].set_index('local_date').rows
study_days = pd.date_range(STUDY_START, pd.Timestamp(STUDY_END) - pd.Timedelta(days=1))
outside_daily_activity = outside_daily_activity.reindex(study_days, fill_value=0)
local_daily_activity = novi_daily_activity.set_index('local_date').rows.reindex(study_days, fill_value=0)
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
ax_local.set_xlim(pd.Timestamp(STUDY_START) - pd.Timedelta(days=.6), study_days[-1] + pd.Timedelta(days=.6))
ax_local.xaxis.set_major_locator(mdates.DayLocator(interval=3))
ax_local.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
ax_local.set_xlabel(f'{STUDY_TIMEZONE} date')
figman.render(fig, 'sharing_cutoff_daily_searches',
              alt_text=f'Two stacked daily bar charts for {STUDY_PERIOD_LABEL}: searches by other agencies run in the thousands per day, then stop after {last_outside_search_date:%B} {last_outside_search_date.day}, while searches by local users continue to the end of the month.')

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
# ## 1. How is {LOCALITY_NAME} using Flock data?
#
# We used the [Flock Organization Audit Log](#flock-organization-audit-log) for the {LOCAL_POLICE_DEPARTMENT_NAME} search totals.
#
# We converted the recorded search timestamps from UTC to local time ({STUDY_TIMEZONE}), then selected entries labeled `{LOCAL_AGENCY_LABEL}` during the study window ({STUDY_PERIOD_LABEL}, inclusive). We used the same dates for the outside-agency comparison so both counts cover the same period. We counted each qualifying audit row as one recorded search, regardless of how many networks it queried. Grouping those rows by local calendar date produced the daily activity chart.
#
# For the search-reason chart, we grouped the same rows by the category recorded at the start of the `Reason` field. Where the entry contained a spaced dash (` - `), we treated the text before the first spaced dash as the category and the rest as additional detail. This reflects the pattern in the export. We omitted blank categories from the reason chart and kept those searches in the overall count. The chart shows the ten most frequent categories and includes any recorded immigration-related categories that fall outside the top ten.
#
# These calculations describe how often {LOCALITY_NAME} users searched and what reasons they recorded. The audit records the search activity and provides no search results.

# %% [markdown]
# # NEEDS REVIEW: How do other agencies use Saginaw Township's Flock data?

# %% [markdown] tags=["markdown-template:comparison-share-note"]
# **NEEDS REVIEW:** Outside agencies performed {outside_agency_search_count:,} searches during {study_period_label}, accounting for {outside_agency_search_share_pct:.1%} of all recorded searches, and making about {outside_searches_per_novi_search:,.0f} times as many as the {novi_search_count:,} searches as {LOCALITY_NAME} PD.

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
outside_agencies = query('''SELECT org_name,count(*) AS rows, count(*)*100.0/(SELECT count(*) FROM outside_primary) AS pct_of_outside_rows,
      count(DISTINCT name) AS distinct_exported_user_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM outside_primary GROUP BY org_name ORDER BY rows DESC,org_name''', audit_db_con)

outside_agency_search_count = int(outside_agencies.rows.sum())
study_period_label = STUDY_PERIOD_LABEL
combined_recorded_search_count = outside_agency_search_count + novi_search_count
outside_agency_search_share_pct = outside_agency_search_count / combined_recorded_search_count
org_export_search_count = int(query('SELECT count(*) AS n FROM novi_searches', audit_db_con).n.iloc[0])

# %% tags=["report_internal"]
# How the sharing story reads in the records: network shares created, when they were removed, and who searched until then.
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
OUTSIDE_SEARCHING_AGENCY_COUNT = len(outside_agencies)
LAST_OUTSIDE_SEARCH_LABEL = _day_label(last_outside_search_date, last_outside_search_date)

# %% [markdown] tags=["data-methods-guide", "data-methods-source", "report_internal"]
# #### Agency geography lookup
#
# We manually reviewed the {HOME_STATE} agencies in the Flock audit to identify which belonged in the {HOME_COUNTY} group and which had statewide jurisdiction. We recorded those assignments using the department names as they appear in Flock. For other agencies, we looked for an unambiguous state name or abbreviation in the Flock label. When we could not resolve a state, the searches stayed in the overall outside-agency count and were omitted from the state and county percentages. Section 2 explains how we counted searches by {HOME_STATE} agencies outside the {HOME_COUNTY} group.

# %%
SUPPLEMENTAL_AGENCY_SOURCE = inputs.file(SUPPLEMENTAL_AGENCY_DATA.relative_to(DEFAULT_DATA_DIR).as_posix())
supplemental_agency_data = pd.read_csv(
    SUPPLEMENTAL_AGENCY_SOURCE, dtype=str, keep_default_na=False)
agency_geography = classify_agencies(outside_agencies, supplemental_agency_data)
agency_state_breakdown = (
    agency_geography.groupby('state_group', as_index=False)
    .agg(agency_labels=('org_name', 'nunique'), search_rows=('rows', 'sum'))
    .sort_values('search_rows', ascending=False)
)
agency_state_breakdown['pct_outside_rows'] = agency_state_breakdown.search_rows / outside_agency_search_count
# The exported agency table: the outside-agency counts with each agency's state and county classification.
outside_agencies_classified = outside_agencies.merge(
    agency_geography.drop(columns='rows'), on='org_name', how='left', validate='one_to_one')
outside_searches_per_novi_search = outside_agency_search_count / novi_search_count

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
    ~state_searches.state_group.isin(['Unknown / multistate / federal', 'Michigan']), 'search_rows'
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
oakland_county_search_count = int(agency_geography.loc[
    agency_geography.county_group.eq('Oakland County: reviewed'), 'rows'
].sum())
outside_oakland_county_identified_search_count = identified_state_search_count - oakland_county_search_count
outside_oakland_county_identified_search_share_pct = (
    outside_oakland_county_identified_search_count / identified_state_search_count
)
outside_michigan_identified_search_share_pct = (
    outside_searches_other_state_count / identified_state_search_count
)

report_markdown(notebook_markdown_template('comparison-share-note', globals(), notebook_path=NOTEBOOK_PATH), 'comparison-share-note')
novi_search_share_pct = novi_search_count / combined_recorded_search_count
fig, ax = plt.subplots(figsize=(8, 5.2), layout='constrained')
share_wedges, _ = ax.pie(
    [novi_search_count, outside_agency_search_count],
    startangle=90,
    colors=[GOLD, BLUE],
    wedgeprops={'edgecolor': 'white', 'linewidth': 1},
)
ax.set_title(
    f"Share of recorded searches in the matched {pd.Timestamp(STUDY_START):%B} comparison"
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

# %% [markdown] tags=["markdown-template:agency-geography-summary"]
#
# **NEEDS REVIEW:** {outside_oakland_county_identified_search_share_pct:.0%} of searches were from agencies outside of {HOME_COUNTY}, and {outside_michigan_identified_search_share_pct:.0%} were from outside of Michigan.
#
# <!-- FLOCK_GEOGRAPHY_PIE_PAIR -->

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
        'agency_searches_outside_oakland_county',
        outside_oakland_county_identified_search_count, 'Outside Oakland County',
        oakland_county_search_count, 'Oakland County',
        outside_oakland_county_identified_search_share_pct, 'outside Oakland County',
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
    figman.save_unnumbered(report_fig, f'{name}_print', bbox_inches=None)

fig, axes = plt.subplots(1, 2, figsize=(13.2, 5), layout='constrained')
for ax, chart in zip(axes, geography_pies):
    _, outside_count, outside_label, local_count, local_label, share, title = chart
    draw_agency_geography_pie(ax, outside_count, outside_label, local_count, local_label, share, title)
display(fig)
plt.close(fig)

# %% [markdown] tags=["markdown-template:agency-state-summary", "optional"]
# **NEEDS REVIEW:** {HOME_STATE} is not even the top searcher of {LOCALITY_NAME}'s Flock data; {state_above_home} performed {state_above_home_count:,} searches, {state_above_home_pct_more:.0%} more than {HOME_STATE}'s {home_state_search_count:,}. Other top states include {other_top_states[0]}, {other_top_states[1]}, {other_top_states[2]}, and {other_top_states[3]}.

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
# ## 2. How do other agencies use {LOCALITY_NAME}’s Flock data?
#
# We used the main export of the [Flock Network Audit Log](#flock-network-audit-log) and applied the same local-date window as in Section 1. We counted rows with a nonblank organization label other than `{LOCAL_AGENCY_LABEL}` as outside searches. We used search IDs to check whether the same search appeared in both logs. We took local searches from the Flock Organization Audit Log and counted only outside-agency searches from the Flock Network Audit Log. The outside share is the outside count divided by the sum of the {LOCALITY_NAME} and outside counts. The search ratio is the outside count divided by the {LOCALITY_NAME} count.
#
# For the geographic comparisons, we grouped searches by the organization label Flock supplied. We used the [Agency geography lookup](#agency-geography-lookup) where available and otherwise inferred the state from the agency label when possible. The classification describes the agency’s home jurisdiction. We manually classified agencies identified as being in {HOME_STATE} and counted searches by those we verified as being in {HOME_COUNTY}. Both geography percentages use outside searches with an identified state as the denominator. {guide_unknown_state_labels:,} agencies were omitted from these percentages because our parser could not identify their state. The outside-county numerator is that denominator minus the reviewed {HOME_COUNTY} total, so statewide {HOME_STATE} agencies contribute to the outside-county share.

# %% [markdown]
#
# %% [markdown]
# # NEEDS REVIEW: How is Saginaw Township's Flock system being used for immigration enforcement?

# %% [markdown] tags=["markdown-template:novi-immigration-summary"]
# Use of Flock for immigration enforcement deserves special scrutiny because of the widely reported illegal detentions by ICE under the auspices of immigration enforcement (see e.g. [Reuters reports at least 4,400 incidents of ICE jailing people illegally](https://kelo.com/2026/02/14/courts-have-ruled-4400-times-that-ice-jailed-people-illegally-it-hasnt-stopped/) and [Politico reported that courts have ruled challenged ICE detentions were illegal 90% of the time](https://www.politico.com/news/2026/05/13/10k-rulings-ice-mandatory-detention-trump-analysis-00914195) and of Flock data being shared with ICE indirectly even when ICE sharing has not been approved (see e.g. [this article from Minnesota](https://www.startribune.com/police-search-immigration-twin-cities-flock-license-plate-cameras-ice-dhs-metro-surge/601807825)).
#
# **NEEDS REVIEW:** During {STUDY_PERIOD_LABEL}, {LOCALITY_NAME}'s Flock data shows that {LOCALITY_NAME} PD performed {novi_immigration_search_count:,} searches with an immigration-related reason, while outside agencies recorded {outside_agency_immigration_search_count:,} searches with an immigration-related reason.

# %% alt="Chart values and scope are described in the adjacent notebook text and exported tables."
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
report_markdown(notebook_markdown_template('novi-immigration-summary', globals(), notebook_path=NOTEBOOK_PATH), 'novi-immigration-summary')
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
# ## 3. How is {LOCALITY_NAME}’s Flock system being used for immigration enforcement?
#
# We flagged records whose `Reason` contained “immigration,” ignoring case. We used the study window rows for outside agencies. The {LOCALITY_NAME} immigration check scanned the supplied [Flock Organization Audit Log](#flock-organization-audit-log). For the civil and criminal breakdown, we looked for the specific recorded labels “Immigration (civil/administrative)” and “Immigration (criminal).” A row can match both labels, and a row containing “immigration” can match neither. These counts measure what users recorded as their reason.

# %% [markdown] tags=["markdown-template:ij-risks-summary"]
# # How has Flock Data Been Misused?
#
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
# **NEEDS REVIEW:** - **{HOME_COUNTY} MI SO** — [CBS Detroit reported that](https://www.cbsnews.com/detroit/news/oakland-county-sheriffs-office-investigate-flock-misuse/) officials are investigating a former deputy’s access to Flock after his employment ended; they have not disclosed what was accessed or how it was used, and said criminal charges are possible.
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
# **NEEDS REVIEW:** - **Johnson County TX SO** — [404 Media reported that](https://www.404media.co/a-texas-cop-searched-license-plate-cameras-nationwide-for-a-woman-who-got-an-abortion/) authorities searched across more than 83,000 Flock cameras nationwide for a woman who had self-administered an abortion; the sheriff said her family feared for her safety, while experts raised concerns about police in one state searching cameras in states where abortion is legal.
# - **Akron OH PD** — [Signal Akron reported that](https://signalakron.org/akron-flock-cameras-part-of-controversial-nationwide-network/) records showed officers tracked activist Autumn Riddle, a critic of police; one search listed “activist recording” as its reason. An auditor found no documented crime or public-safety need, though an internal investigation said the searches were not retaliatory.
# - **Dayton PD - OH** — [Dayton Daily News reported that](https://www.daytondailynews.com/local/dayton-releases-flock-camera-data-here-s-how-system-was-used-for-immigration-enforcement/article_fa86a69c-4aaf-5b48-9647-c77b1178c598.html) more than 140 agencies nationwide accessed Dayton’s Flock cameras for immigration-related searches over several years, despite city policy prohibiting those searches.
# - **Richmond VA PD** — [the City of Richmond said that](https://www.rva.gov/press-releases-and-announcements/news/atf-access-rpd-license-plate-readers-terminated) an administrator gave an ATF analyst access to the department’s system; an audit found immigration-enforcement queries and two searches that inadvertently accessed Illinois vehicle data with “ICE” in the query field. Richmond terminated access; ATF said most searches related to criminal investigations and no apprehension relied solely on the results.
# - **Louisville Metro KY PD** — [WAVE reported that](https://www.wave3.com/2025/12/30/dea-agent-used-lmpds-flock-cameras-search-immigration-related-terms-police-say/) a detective shared his Flock login with a DEA agent, who used it without the detective’s knowledge to search immigration-related terms; three department employees were disciplined.
#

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
report_markdown(notebook_markdown_template('ij-risks-summary', globals(), notebook_path=NOTEBOOK_PATH), 'ij-risks-summary')

# %% alt="Pie chart of all IJ database incidents in the supplied export, grouped by reviewed report type where available."
ij_incident_type_counts = ij_all_incidents.incident_type.value_counts()
ij_report_type_colors = [BLUE, GOLD, '#6E9D75', '#A65D5D', GRAY, '#8A6FB0']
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
# ## 4. How has Flock data been misused?
#
# We used the saved {GUIDE_IJ_CAPTURE} extract of the [Institute for Justice Database of ALPR Abuse](#institute-for-justice-database-of-alpr-abuse). The analysis counts database incident IDs. Where the incident-to-agency file supplied a corrected date or type for the same incident ID, we used that value. For the charts, we grouped “Error” under “Misidentification” and combined “Other Misuse” and unspecified types under “Other / Not Specified.” The type chart includes all {ij_all_incident_count:,} incidents in the extract. The number of incidents without a usable date was {ij_missing_date_count:,}. For the trend chart, we counted incidents by recorded month from {ij_chart_date_start_label} through {ij_chart_date_end_label}. Months with no dated entries show zero reports in the extract. We excluded {ij_excluded_partial_month_label} from the trend because the extract was taken before the end of that month. These charts describe the reports in the database. The cases highlighted in the report illustrate what the cited records describe.

# %% [markdown]
# # Policies and Agreements
#
# **NEEDS REVIEW:** Protecting Saginaw Township residents' license plate data requires rules for how police use the system, requirements for how Flock protects the data, and a process for checking that both are followed.

# %% [markdown]
# ## NEEDS REVIEW: Saginaw Township's Policies
#
# **NEEDS REVIEW:** [Saginaw Township Police Directive 581, Flock Cameras](https://public.powerdms.com/NOVI/documents/3182088) restricts searches to authorized law enforcement purposes, prohibits personal use and searches based solely on protected characteristics, requires individual credentials and search documentation, and requires officers to verify alerts before taking enforcement action.
#
# **NEEDS REVIEW:** Broader department policies add protections beyond Directive 581. [Directive 856, Computer Passwords](https://public.powerdms.com/NOVI/documents/436162) establishes password standards for systems storing non-public Saginaw Township Police information. [Directive 850, Computers](https://public.powerdms.com/NOVI/documents/436155) permits quarterly computer-system audits. [Directive 895, User Account–Access Validation](https://public.powerdms.com/NOVI/documents/436179) requires annual account reviews and immediate deactivation after separation for the criminal-justice systems within its scope. [Directive 891, Media Protection Policy](https://public.powerdms.com/NOVI/documents/436172) and [Directive 894, Physical Protection Policy](https://public.powerdms.com/NOVI/documents/436177) address protection of Criminal Justice Information (CJI), including security and dissemination controls. The FAQ describes these policies and the remaining questions about their application to Flock.
#
# **NEEDS REVIEW:** However, Directive 581 does not require a recurring program of search audits, and I saw no evidence such audits were occurring. Sections V.B and VII.A establish that searches and users can be audited at any time, but do not specify how often reviews must occur, who must conduct them, which searches must be examined, or how findings must be addressed. Directive 850, §IV.F permits quarterly computer-system audits, but does not require them or establish a review of Flock search justifications.
#
# **NEEDS REVIEW:** Directive 581 does not establish a policy to ensure we only share Saginaw Township's Flock data with agencies who have policies ensuring its protection, or any policy at all setting standards for which agencies can search our camera data.
#
# **NEEDS REVIEW:** Directive 581 also does not specify approval, documented justification, expiration, or periodic review requirements for locally created hotlist entries. It requires verification of alerts before enforcement action, but that is a different safeguard from reviewing why a plate was placed on a hotlist and whether it should remain there.
#
# The policies reviewed do not require multi-factor authentication, a standard IT safeguard for accessing privacy-sensitive data.
#
# No policy provided by the city requires that the effectiveness of Flock be periodically reevaluated, and I saw no evidence an evaluation of its effectiveness has been performed.

# %% [markdown]
# ## Agreements with Flock
#
# **NEEDS REVIEW:** In FOIA request N000433-082326, I obtained [Saginaw Township's 2023 agreement with Flock](https://www.suspectclass.com/sgifford/documents/flock-novi/novi-flock-contract-2023.pdf). Saginaw Township signed a single-page acceptance of Flock's online [Terms and Conditions](https://drive.google.com/file/d/1Rbyeojdp0Wvi4F_Hpn6j1LUJXLwCj292/view), accompanied by a cover page, pricing and billing schedules, and product descriptions; Flocks Terms and Conditions incorporates a [Customer InfoSec Addendum](https://www.flocksafety.com/legal/customer-infosec-addendum) with some limited safeguards.
#
# ### InfoSec Assessment and Notification Clause
#
# Section 8.2 of the Flock Customer InfoSec Addendum promises that:
# > Flock will promptly investigate all reported or detected security issues and assess the impact. If a confirmed incident affects Customer Data, Flock will notify Customer within the timeframe required by Applicable Law, and in any event within seventy-two (72) hours, at the email address provided by Customer for reporting security incidents.
#
# **NEEDS REVIEW:** This provides an avenue for Saginaw Township to find out if its data was involved in the Flock misuses and failures reported above, particularly the recent reported misuse by the Saginaw County Sheriff's department.
#
# ### NEEDS REVIEW: Comparison to Saginaw County Flock agreement
#
# **NEEDS REVIEW:** For comparison, [Saginaw County's signed contract 010599 for license plate readers for Parks and Recreation](https://drive.google.com/file/d/1iJePnPUWW5huxGRAdukq8YL2OjakAQ89/view) contains extensive County contract terms and exhibits, including explicit protections concerning security and oversight:
#
# **NEEDS REVIEW:** - **Security oversight**: Saginaw County’s contract gives the County the right to audit, inspect, and test Flock’s network and system security.
# - **Suspension right**: The County may require Flock to suspend performance, without penalty to the County, if Flock fails to comply with law or contract requirements (§13.7).
# - **Breach notification and investigation**: Saginaw County’s contract requires Flock to report suspected unauthorized access, acquisition, disclosure, or theft of County Data as soon as practicable and within 48 hours of discovery, and to cooperate with the County’s investigation by providing relevant records and logs on request. Flock’s Information Security Addendum instead requires only notice within 72 hours of a confirmed incident affecting Customer Data, and no explicit agreement to cooperate.
# - **Limits on data use and handling**: Saginaw County’s contract limits Flock’s use of County Data to what is necessary to provide the contracted services, restricts other use or disclosure without the County’s written consent, and allows the County to direct Flock to return or securely dispose of the data when the contract ends. It also restricts where data may be processed and sets conditions for use on portable devices.
# - **CJIS requirements**: Saginaw County’s contract includes a CJIS exhibit requiring Flock to comply with the current FBI CJIS Security Policy if Flock has access to CJIS data. The Information Security Addendum does not include that requirement.
# - **Control over contract terms**: Saginaw County’s contract says its core terms take precedence over conflicting contract documents and that website or click-through terms cannot change the contract. This gives the County clearer control over which terms govern.
#
# **NEEDS REVIEW:** This comparison shows that a local government can put specific security obligations, evidence requirements, and oversight rights directly into its agreement with Flock. Saginaw Township's short order form instead relies on incorporated vendor terms.

# %% [markdown] tags=["markdown-template:documentation-requirements"]
# ## NEEDS REVIEW: Recorded adherence to documentation requirements
# [{LOCALITY_NAME} Police Directive 581, Flock Cameras](https://public.powerdms.com/NOVI/documents/3182088) requires that Flock users record an offense type, a case number when available, and a brief reason when no such number is available.  While that policy is often followed, analysis of {LOCALITY_NAME}'s Flock logs did not show either a case number or a reason for {documentation_missing_case_and_reason_search_count:,} cases ({documentation_gap_pct:.1%}), in apparent violation of our policy.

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

report_markdown(notebook_markdown_template('documentation-requirements', globals(), notebook_path=NOTEBOOK_PATH), 'documentation-requirements')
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
              alt_text=f'Recorded {LOCALITY_NAME} searches grouped by whether a case number or reason was present under Directive 581.')

# %% [markdown] tags=["markdown-template:novi-safeguards-commentary", "commentary"]
# **NEEDS REVIEW:** Written about Novi's policies; {LOCALITY_NAME}'s policies have not been reviewed.
#
# ## NEEDS REVIEW: {LOCALITY_NAME} Safeguards Commentary
# {LOCALITY_NAME} has meaningful written safeguards, but those rules need a defined process for checking compliance. For example, the audit records show {documentation_missing_case_and_reason_search_count:,} searches ({documentation_gap_pct:.1%}) with neither a case field nor added reason text, in apparent violation of Directive 581's documentation requirement.
#
# The policies reviewed allow audits without establishing a recurring Flock search-audit program. Our policies should require them, identify who is responsible, define how searches are selected and assessed, and require correction of problems. Independent audits should also test whether the process works to protect residents' privacy, much as external financial audits help protect the residents' tax dollars.
#
# **NEEDS REVIEW:** Broader password, account-management, and security policies should be explicitly applied to Flock where appropriate. The City should confirm that Flock accounts are included in access reviews and departure procedures, and identify the authentication and data-protection requirements that apply to the platform and exported records. The agreement with Flock should also give {LOCALITY_NAME} clear rights to obtain security evidence and inspect compliance.
#
# **NEEDS REVIEW:** These safeguards should be subject to City Council oversight and public input. Law enforcement operates the system, while City Council must weigh its public-safety benefits against the privacy risks to residents and visitors. Mandatory reviews, clear contractual protections, and public reporting would make that oversight more effective.

# %%
if INCLUDE_COMMENTARY:
    report_markdown(notebook_markdown_template('novi-safeguards-commentary', globals(), notebook_path=NOTEBOOK_PATH), 'novi-safeguards-commentary')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ## 5. Policies, agreements, and recorded documentation
#
# We read [{LOCAL_POLICE_DEPARTMENT_NAME} {GUIDE_DIRECTIVE}]({GUIDE_DIRECTIVE_URL}) for its search documentation requirements. We found related policies by browsing and searching [the police department’s public policy directory]({GUIDE_POLICY_DIRECTORY}) and read them for safeguards relevant to Flock. We obtained {LOCALITY_NAME}’s agreement through FOIA request {GUIDE_CONTRACT_FOIA} and compared its incorporated terms with the provisions of {GUIDE_COMPARISON_CONTRACT}, obtained through a [county FOIA request]({GUIDE_COUNTY_FOIA_TRACKER}).
#
# We checked each local search row from Section 1 for a case entry or an added explanation in the reason field. We classified each row according to whether the case field was nonblank and whether the reason contained nonblank text after the first spaced dash. Masked case values counted as present. The “documentation gap” percentage is the number of searches with neither a case entry nor additional reason text divided by all searches in that {LOCALITY_NAME} cohort. This measures what is visible in the export.

# %% [markdown]
# # What safeguards are in place to prevent misuse by agencies we share with?

# %% [markdown] tags=["markdown-template:sharing-access-overview"]
# ## NEEDS REVIEW: Which agencies have access?
# As mentioned above, a total of {outward_sharing_agency_count:,} agencies have approved access to search {LOCALITY_NAME}'s Flock data, and those agencies used their access to perform {outside_agency_search_count:,} searches from {STUDY_PERIOD_LABEL}; {outward_agencies_added_during_event_log_period_count:,} of these agencies were newly added during the period we have logs for, {share_event_log_period_label}.

# %% alt="Stacked area chart of reconstructed outward-sharing agency counts by approval pathway over the recorded event-log period."
sharing_snapshot = query('''SELECT *, row_number() OVER ()+1 AS source_record,
      coalesce(length(trim(networks_i_m_sharing))>0,false) AS outgoing,
      coalesce(length(trim(networks_shared_with_me))>0,false) AS incoming
      FROM shared_networks ORDER BY organization_name''', audit_db_con)

outward_sharing_agency_count = int(sharing_snapshot.outgoing.astype(bool).sum())
parsed_events = event_details(audit_db_con)
# TODO(saginaw): guarded by SHARING_DETAILS_AVAILABLE: the event log lost the share details (network, recipient, permissions) and the snapshot lists no outward agencies, since sharing ended 2026-08-17; needs Saginaw's original event-log CSV
if SHARING_DETAILS_AVAILABLE:
    share_event_detail = parsed_events.loc[parsed_events.entity_type.eq('networkShare')].copy()

    # Match the logged access period and newly added agencies to the outward-sharing snapshot.
    share_access_events = share_event_detail.copy()
    share_access_events = share_access_events.loc[
        share_access_events.entity_type.eq('networkShare')
        & share_access_events.network_name.fillna('').str.strip().eq(LOCAL_FLOCK_NETWORK_NAME)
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
    access_category_order = ['Approved prior to March 2026', 'Manually Approved', 'Auto-Approved']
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

    report_markdown(notebook_markdown_template('sharing-access-overview', globals(), notebook_path=NOTEBOOK_PATH), 'sharing-access-overview')
else:
    todo_values('outward_agencies_added_during_event_log_period_count', text=('share_event_log_period_label',))
    todo_note("the event log lost the share details (network, recipient, permissions) and the snapshot lists no outward agencies, since sharing ended 2026-08-17; needs Saginaw's original event-log CSV", 'sharing-access-overview')

# %% [markdown] tags=["markdown-template:township-statements"]
# ## What the Township has said
#
# **NEEDS REVIEW:** New text, not carried over from Novi. These are the Township's own public statements, as reported by the news media. We take them at face value but not as the whole story, and set them beside what the records show.
#
# - On May 29, 2026, [WNEM reported](https://www.wnem.com/2026/05/29/saginaw-township-approves-flock-camera-system/) that the Township's board of trustees had approved 34 Flock cameras. It quoted Police Chief Scott Malace: "We're not going to share data with anybody that doesn't have a criminal case, that they're looking for information," and "We're going to have quarterly audits." The article does not say which agencies could search. The audit records show {OUTSIDE_SEARCHING_AGENCY_COUNT:,} other agencies performing {outside_agency_search_count:,} searches of {LOCALITY_NAME}'s data during {STUDY_PERIOD_LABEL}; we have not assessed whether each had a criminal case.
# - On August 24, 2026, [WNEM reported](https://www.wnem.com/2026/08/24/new-portal-shows-how-saginaw-twp-police-use-flock-safety-cameras/) that the department had launched a [public Flock transparency portal](https://transparency.flocksafety.com/saginaw-township-mi-pd) showing when searches were conducted, the type of offense they were tied to, and how many cameras were searched. The article does not mention sharing with other agencies. In the event log, the network shares were removed on {SHARES_REMOVED_DATE_LABEL}.
# - On August 14, 2026, [WILX reported](https://www.wilx.com/2026/08/14/flock-safety-overhauls-privacy-policy-license-plate-reader-cameras-used-by-michigan-law-enforcement/) that Flock was adding "offense filtering", which lets cities choose which types of offenses permit other agencies to access their cameras. This is Flock's announcement, not the Township's. Its timing is close to the removals in the event log, but nothing we have shows a connection.
#
# We found no public statement, press release or meeting minutes from the Township saying that it ended or changed its sharing; township board minutes were not searched directly.

# %%
report_markdown(notebook_markdown_template('township-statements', globals(), notebook_path=NOTEBOOK_PATH), 'township-statements')

# %% [markdown]
# ## How are agencies approved?

# %% [markdown] tags=["markdown-template:share-approval-settings"]
# **NEEDS REVIEW:** The approval data we have covers {share_event_log_period_label}, and during that time {share_creation_event_count:,} agencies were approved for access to {LOCALITY_NAME}'s Flock data, with {auto_approved_share_creation_count:,} ({auto_approved_share_creation_pct:.1%}) automatically approved, and {named_actor_share_creation_count:,} manually approved (the remaining {outward_agencies_assumed_preexisting_count:,} shares happened prior to {share_event_log_start_date_label}).
#
# We can see in the event log a configured auto-approval rule on July 22, with these settings:
#
# - Automatic approval enabled for requests within **500 miles** or within **Michigan**.
# - Discoverability enabled within **50 miles**, within **Michigan**, and **nationwide**.
# - Automatic permissions listed as **Search, Alerts, Analytics**.
#
# **NEEDS REVIEW:** Directive 581 does not establish criteria or a recurring review process for external sharing. Directive 891 restricts dissemination of CJI, but does not establish a complete process for approving, reviewing, and terminating Flock partner-agency access or requiring equivalent safeguards from recipients.
#

# %% alt="Pie chart of recorded share-creation events by actor label, with counts and shares."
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
# TODO(saginaw): guarded by SHARING_DETAILS_AVAILABLE: the event log lost the share details (network, recipient, permissions) and the snapshot lists no outward agencies, since sharing ended 2026-08-17; needs Saginaw's original event-log CSV
if SHARING_DETAILS_AVAILABLE:
    outward_agencies_assumed_preexisting_count = (
        outward_sharing_agency_count - outward_agencies_added_during_event_log_period_count
    )
    share_event_log_start_date_label = share_event_log_start.strftime('%B %-d')

    report_markdown(notebook_markdown_template('share-approval-settings', globals(), notebook_path=NOTEBOOK_PATH), 'share-approval-settings')
    access_path_order = access_timeline.columns.tolist()
    fig, ax = plt.subplots(figsize=(11, 5.4), layout='constrained')
    ax.stackplot(
        access_timeline.index,
        *(access_timeline[name].to_numpy() for name in access_path_order),
        labels=access_path_order,
        colors=['#F6E7A6', BLUE, GOLD],
        alpha=.92,
    )
    ax.set_title(f'Agencies with {LOCALITY_NAME} Flock Access')
    ax.set_ylabel('Agency Count')
    ax.set_xlabel('Date')
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
    ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    ax.grid(axis='y', alpha=.2)
    ax.set_axisbelow(True)
    ax.legend(
        loc='lower right',
        frameon=True,
        fancybox=True,
        facecolor='white',
        edgecolor='#C9CDD1',
        framealpha=1,
        borderpad=0.6,
    )
    figman.render(fig, 'sharing_access_timeline',
                  alt_text='Stacked area chart of agencies with Novi Flock access over time by reconstructed approval path.')

    approval_chart_data = (
        share_actors.loc[share_actors.event_type.eq('create')]
        .groupby('actor_type', as_index=False).rows.sum()
    )
    approval_chart_total = int(approval_chart_data.rows.sum())
    approval_colors_by_actor = {'Auto-approved': GOLD, 'Manual Approval': BLUE}
    approval_chart_colors = [
        approval_colors_by_actor.get(actor, GRAY) for actor in approval_chart_data.actor_type
    ]
    fig, ax = plt.subplots(figsize=(8, 4.8), layout='constrained')
    approval_wedges, _ = ax.pie(
        approval_chart_data.rows,
        colors=approval_chart_colors,
        startangle=90,
        wedgeprops={'edgecolor': 'white', 'linewidth': 1},
    )
    approval_chart_legend = [
        f'{actor}: {int(count):,} ({int(count) / approval_chart_total:.1%})'
        for actor, count in zip(approval_chart_data.actor_type, approval_chart_data.rows)
    ]
    ax.legend(
        approval_wedges, approval_chart_legend, title='Approval Type',
        loc='center left', bbox_to_anchor=(1, 0.5), frameon=False,
    )
    ax.set_title(
        f"{LOCALITY_NAME} Flock Agency Approvals {share_event_log_start:%B %-d}–"
        f"{share_event_log_end:%B %-d, %Y}"
    )
    ax.set_aspect('equal')
    figman.render(fig, 'sharing_approval_actors',
                  alt_text='Pie chart of recorded sharing approvals by automatic or manual approval, with counts and percentages in the legend.')
else:
    todo_values('outward_agencies_assumed_preexisting_count', text=('share_event_log_start_date_label',))
    todo_note("the event log lost the share details (network, recipient, permissions) and the snapshot lists no outward agencies, since sharing ended 2026-08-17; needs Saginaw's original event-log CSV", 'share-approval-settings')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ## 6. Which agencies have access, and how was it approved?
#
# We used the [SharedNetworks Snapshot](#sharednetworks-snapshot) to count which organizations {LOCALITY_NAME} shared with on {GUIDE_SHARING_DATE}.
#
# For the approval breakdown, we counted logged network-share creation events and classified them by the recorded actor. Events labeled `Auto-approved` form the automatic count, and the remaining creation events form the other count. The automatic percentage uses all recorded network-share creations as its denominator. We read the configured automatic approval, discovery, and permission settings from the {GUIDE_SETTINGS_EVENT_DATE} entry in the [Flock Event Log](#flock-event-log).
#
# For the access timeline, we used network-share entries in the [Flock Event Log](#flock-event-log) that name {LOCALITY_NAME}’s network and identify a recipient. In chronological order, creations add recipients and deletions remove them. If an organization appears on the {GUIDE_SHARING_DATE} outward-sharing list and has no share event in the relevant log, we assume its access began before the log starts. We make the same assumption for an organization whose first recorded event is a deletion. That opening group is inferred from the available records. The snapshot measures access on {GUIDE_SHARING_DATE}, while the main audit measures recorded search activity during the study window.

# %% [markdown]
# ## NEEDS REVIEW: Saginaw Township-Approved Agencies with reports in public ALPR abuse databases

# %% [markdown] tags=["markdown-template:misuse-sharing-summary"]
# **NEEDS REVIEW:** As discussed above, the [Institute for Justice Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) collects public reports of misuse or failures of Flock, such as officers using Flock to [spy on romantic partners](https://www.firstalert4.com/2026/08/03/brentwood-officer-accused-using-license-plate-reader-stalk-ex-wife/), [accessing Flock after their employment ended (as in {HOME_COUNTY})](https://www.cbsnews.com/detroit/news/oakland-county-sheriffs-office-investigate-flock-misuse/), or [wrongly detaining people based on Flock data](https://abc13.com/post/cypress-neighborhood-arrest-men-wrongfully-arrested-harris-county-sheriffs-office-investigation-deputies-wrong-suspects/13614720/).
#
# **NEEDS REVIEW:** Of the agencies {LOCALITY_NAME} has approved for sharing, {outward_agency_with_accepted_ij_incident_count:,} had at least one Flock misuse or failure report in this database. Those reports cover {ij_novi_access_incident_count:,} distinct incidents, and the matched agencies performed {ij_matched_agency_search_count:,} searches.
#
# The chart below shows distinct IJ incidents associated with those agencies, grouped by the reviewed incident type. An incident associated with more than one agency is counted once.
#
# Some additional examples from agencies on that sharing list:
#
# - **Kettering OH PD** — [The Dayton Daily News reported](https://www.daytondailynews.com/local/use-of-kettering-flock-cameras-for-immigration-violates-prior-police-pledge/article_04815c0e-b328-5878-a561-f6e7f51ad906.html) that Kettering's Flock system was used 184 times for immigration-related searches in January 2026, despite the police chief's pledge that the cameras would not be used for that reason.
# - **Matteson IL PD** — [Internal documents obtained by StopFlock](https://stopflock.org/foias/matteson-internal-investigation.pdf) indicate that Officer Jaila Cole-Clark ran hundreds of Flock searches involving a former domestic partner and that person's new partner; she resigned during the investigation.
# - **Kenosha County WI SO** — The sheriff’s office said an internal investigation found that Deputy Frank McGrath allegedly used Flock to track a coworker for personal reasons. The criminal complaint says he searched the coworker’s plate without official cause and also monitored their live squad-car GPS and body-camera locations; prosecutors charged him with two felony counts. ([FOX6 Milwaukee](https://www.fox6now.com/news/flock-misuse-former-kenosha-county-sheriffs-deputy-charged.amp))
#
#
# For a full list of these incidents, see “Article list: Institute for Justice Database of ALPR Abuse” in the Appendix.
#

# %%
# TODO(saginaw): guarded by IJ_REVIEW_AVAILABLE: Saginaw's IJ article matches have been reviewed (MISUSE_ARTICLE_REVIEW.md); the Novi matches do not apply
if IJ_REVIEW_AVAILABLE:
    ij_agency_activity = outside_agencies[['org_name', 'rows', 'immigration_reason_rows']].copy()
    ij_agency_activity[['matched_state_code', 'matched_agency_key']] = pd.DataFrame(
        [identity(name, None) for name in ij_agency_activity.org_name], index=ij_agency_activity.index)
    ij_agency_activity = (
        ij_agency_activity.groupby(['matched_state_code', 'matched_agency_key'], as_index=False)
        .agg(august_search_rows=('rows', 'sum'), august_immigration_rows=('immigration_reason_rows', 'sum'))
    )
    misuse_snapshot_detail = misuse_detail_from_csv(misuse_articles, sharing_snapshot, ij_agency_activity)
    misuse_shared_agency_summary = misuse_direction_summary(misuse_snapshot_detail, LOCALITY_NAME)
    misuse_outward_sharing = misuse_shared_agency_summary.set_index('relationship_group').loc[f'{LOCALITY_NAME} sharing outward']
    outward_agency_with_accepted_ij_incident_count = int(misuse_outward_sharing.agencies_with_accepted_incidents)

    ij_novi_access_agencies = set(
        misuse_snapshot_detail.loc[
            misuse_snapshot_detail.outgoing.astype(bool)
            & pd.to_numeric(misuse_snapshot_detail.misuse_incident_rows, errors='coerce').fillna(0).gt(0),
            'organization_name',
        ].dropna().astype(str).str.strip()
    )
    ij_novi_access_incidents = misuse_articles.loc[
        misuse_articles.matched_department.fillna('').astype(str).str.strip().isin(ij_novi_access_agencies)
    ].drop_duplicates('incident_id').copy()
    ij_novi_access_incidents['incident_type'] = (
        ij_novi_access_incidents.report_incident_type.fillna(ij_novi_access_incidents.incident_type)
        .fillna('Not specified').replace('', 'Not specified')
        .replace({
            'Error': 'Misidentification',
            'Other Misuse': 'Other / Not Specified',
            'Not specified': 'Other / Not Specified',
        })
    )
    ij_novi_access_type_counts = ij_novi_access_incidents.incident_type.value_counts()
    if ij_novi_access_type_counts.empty:
        raise ValueError('No reviewed IJ incidents matched agencies in Novi’s outward-sharing snapshot')
    ij_novi_access_incident_count = int(ij_novi_access_type_counts.sum())

    outward_agency_with_accepted_ij_report_pct = (
        outward_agency_with_accepted_ij_incident_count / outward_sharing_agency_count
    )
    ij_matched_agency_search_count = int(misuse_outward_sharing.august_search_rows)
    ij_matched_agency_search_share_pct = ij_matched_agency_search_count / outside_agency_search_count
    report_markdown(notebook_markdown_template('misuse-sharing-summary', globals(), notebook_path=NOTEBOOK_PATH), 'misuse-sharing-summary')
else:
    todo_values('outward_agency_with_accepted_ij_incident_count', 'ij_novi_access_incident_count', 'outward_agency_with_accepted_ij_report_pct', 'ij_matched_agency_search_count', 'ij_matched_agency_search_share_pct')
    todo_note("Saginaw's IJ article matches have been reviewed (MISUSE_ARTICLE_REVIEW.md); the Novi matches do not apply", 'misuse-sharing-summary')

# %% alt="Pie chart of distinct reviewed IJ incidents associated with agencies in Novi's outward-sharing snapshot, grouped by incident type."
# TODO(saginaw): guarded by IJ_REVIEW_AVAILABLE: Saginaw's IJ article matches have been reviewed (MISUSE_ARTICLE_REVIEW.md); the Novi matches do not apply
if IJ_REVIEW_AVAILABLE:
    ij_novi_access_total = ij_novi_access_incident_count
    fig, ax = plt.subplots(figsize=(8.4, 5.2), layout='constrained')
    ij_novi_access_wedges, _ = ax.pie(
        ij_novi_access_type_counts,
        startangle=90,
        colors=[ij_report_type_colors[index % len(ij_report_type_colors)]
                for index in range(len(ij_novi_access_type_counts))],
        wedgeprops={'edgecolor': 'white', 'linewidth': 1},
    )
    ij_novi_access_legend = [
        f'{name}: {int(count):,} ({int(count) / ij_novi_access_total:.1%})'
        for name, count in ij_novi_access_type_counts.items()
    ]
    ax.legend(
        ij_novi_access_wedges, ij_novi_access_legend, title='Report Type',
        loc='center left', bbox_to_anchor=(1, 0.5), frameon=False,
    )
    ax.set_title(
        'Types of Flock Misuse by Agencies with Access to Novi Flock Data'
    )
    ax.set_aspect('equal')
    figman.render(fig, 'ij_novi_access_report_types',
                  alt_text='Pie chart of distinct reviewed IJ incidents associated with agencies in Novi’s outward-sharing snapshot, grouped by incident type, with counts and percentages in the legend.')
else:
    todo_note("Saginaw's IJ article matches have been reviewed (MISUSE_ARTICLE_REVIEW.md); the Novi matches do not apply")

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ## 7. Which agencies with {LOCALITY_NAME} access appear in abuse reports or on the ICE roster?
#
# ### Reported ALPR misuse or failures
#
# We used the agency matches prepared from the [Institute for Justice Database of ALPR Abuse](#institute-for-justice-database-of-alpr-abuse) to identify which organizations on the {GUIDE_SHARING_DATE} outward-sharing list were associated with reports in the Institute for Justice database. We counted each linked agency once and each distinct Institute for Justice incident once, even when an incident involved several agencies.
#
# To measure how often those agencies used {LOCALITY_NAME}’s network, we selected outside searches in the study window by the matched agencies and counted their search rows. We matched the agency using its state and standardized name. State helps distinguish agencies in different states that have the same name. The incidents can fall outside the study window.

# %% [markdown]
# ## NEEDS REVIEW: Saginaw Township-Approved Agencies listed by ICE as 287(g) partners

# %% [markdown] tags=["markdown-template:287g-network-context"]
# An ICE 287(g) agreement is an agreement that a state or local law enforcement agency will assist ICE with immigration enforcement.  There have been multiple reported incidents of agencies sharing Flock data with ICE with or without a 287(g) agreement (e.g. [this article from Minnesota](https://www.startribune.com/police-search-immigration-twin-cities-flock-license-plate-cameras-ice-dhs-metro-surge/601807825)), and of ICE engaging in illegal detentions (e.g. [Reuters reports at least 4,400 incidents of ICE jailing people illegally](https://kelo.com/2026/02/14/courts-have-ruled-4400-times-that-ice-jailed-people-illegally-it-hasnt-stopped/) and [Politico reported that courts have ruled challenged ICE detentions were illegal 90% of the time](https://www.politico.com/news/2026/05/13/10k-rulings-ice-mandatory-detention-trump-analysis-00914195).
#
# **NEEDS REVIEW:** Cross-referencing an [ICE list of agencies with 287(g) agreements](https://www.ice.gov/file-download/download/public/209716) with the agencies that searched {LOCALITY_NAME}'s Flock data shows that **agencies with ICE 287(g) agreements performed {ice_287g_matched_outside_search_count:,} searches of {LOCALITY_NAME}'s Flock data** during {STUDY_PERIOD_LABEL}, {ice_287g_matched_outside_immigration_search_count:,} of which were tagged as immigration-related.  {ICE_287G_ACCESS_SENTENCE}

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
    (STUDY_PERIOD_RANGE, 'network_august_typed', STUDY_START, STUDY_END),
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
        searches.id.isin(outside_immigration_ids) if label == STUDY_PERIOD_RANGE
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
        ice_287g_search_agencies.loc[ice_287g_search_agencies.period.eq(STUDY_PERIOD_RANGE), ['org_name', *ice_287g_search_columns]],
        on='org_name', how='left', validate='one_to_one')
    .merge(
        ice_287g_sharing_detail[['org_name', 'outgoing', 'incoming', 'signed_by_snapshot']]
        .rename(columns={'outgoing': 'shared_outward', 'incoming': 'shared_inward'}),
        on='org_name', how='left', validate='one_to_one')
)
ice_287g_agencies[ice_287g_search_columns] = ice_287g_agencies[ice_287g_search_columns].fillna(0).astype(int)
for flag in ['shared_outward', 'shared_inward', 'signed_by_snapshot']:
    ice_287g_agencies[flag] = ice_287g_agencies[flag].fillna(False).astype(bool)

ice_287g_searches = ice_287g_search_summary.set_index('period').loc[STUDY_PERIOD_RANGE]
# TODO(saginaw): guarded by SHARING_DETAILS_AVAILABLE: the snapshot lists no outward agencies (sharing ended 2026-08-17), so who had access must come from the event log's share details.
if SHARING_DETAILS_AVAILABLE:
    ice_287g_outward_sharing = ice_287g_sharing_summary.set_index('population').loc[f'{LOCALITY_NAME} sharing outward']
    outward_agency_with_ice_287g_match_count = int(ice_287g_outward_sharing.roster_matched_agency_rows)
    outward_agency_with_ice_287g_match_share_pct = (
        outward_agency_with_ice_287g_match_count / outward_sharing_agency_count
    )
    ICE_287G_ACCESS_SENTENCE = (f'{LOCALITY_NAME} approved {outward_agency_with_ice_287g_match_count:,} agencies with ICE 287(g) '
                                'agreements to access our Flock camera data.')
else:
    todo_values('outward_agency_with_ice_287g_match_count', 'outward_agency_with_ice_287g_match_share_pct')
    ICE_287G_ACCESS_SENTENCE = ('**TODO:** how many agencies with 287(g) agreements were approved to search needs the share recipients '
                                'from the original event-log CSV.')
ice_287g_matched_outside_search_count = int(ice_287g_searches.roster_matched_rows)
ice_287g_matched_outside_immigration_search_count = int(ice_287g_searches.roster_matched_immigration_rows)
report_markdown(notebook_markdown_template('287g-network-context', globals(), notebook_path=NOTEBOOK_PATH), '287g-network-context')

# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ### ICE 287(g) roster
#
# We separately compared Flock agency labels with the {GUIDE_ICE_CAPTURE} [ICE 287(g) Participating Agencies](#ice-287g-participating-agencies). We standardized punctuation and common abbreviations, such as “Police Department” and “PD,” and matched only within the same state. We also manually matched 3 agencies with slightly different names in Flock and ICE data. We combined multiple agreement entries for the same agency before linking to searches so each search row could contribute only once.
#
# We applied that match to the outward-sharing snapshot for the agency count and to the outside searches in the study window for the search count. The immigration-related subset uses the reason rule in Section 3. The reported match uses the full downloaded roster, including agreements signed after the search window. It measures activity by agencies appearing on that roster. The signing dates support separate comparisons when timing matters.

# %% [markdown] tags=["markdown-template:external-agency-commentary", "commentary"]
# **NEEDS REVIEW:** Commentary was written for Novi's data; confirm it holds for {LOCALITY_NAME}.
#
# ## NEEDS REVIEW: External Agency Safeguards Commentary
# Looking at the above data, it appears that {LOCALITY_NAME} is placing a very low value on the privacy of its residents and visitors, treating their license plate data as a low-value commodity, available to nearly any agency for the asking; the risks of these low standards are apparent from the {outward_agency_with_accepted_ij_incident_count:,} agencies who continue to have access to our data despite reports of Flock misuse.  {LOCALITY_NAME} has policies which offer some protections for its own use of Flock, but the policies reviewed do not establish a requirement that Flock partner agencies demonstrate equivalent safeguards as a condition of access, or undergo recurring review to retain that access.  The privacy of {LOCALITY_NAME} residents deserves serious protection, not an automatic approval of any agency who wants access for any purpose based only on their location.

# %%
if INCLUDE_COMMENTARY:
    report_markdown(notebook_markdown_template('external-agency-commentary', globals(), notebook_path=NOTEBOOK_PATH), 'external-agency-commentary')

# %%

# %% [markdown] vscode={"languageId": "raw"}
# # NEEDS REVIEW: Legal Risks to Saginaw Township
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
# **NEEDS REVIEW:** [Flock's Terms and Conditions](https://drive.google.com/file/d/1Rbyeojdp0Wvi4F_Hpn6j1LUJXLwCj292/view) assign ownership of data and responsibility for approving access to Saginaw Township, and cap Flock’s aggregate liability at the total amount Saginaw Township paid Flock in the 12 months before the claim arose.
#
# > FLOCK’S CUMULATIVE, AGGREGATE LIABILITY IN CONNECTION WITH, OR ARISING IN ANY WAY OR IN ANY DEGREE FROM, THE AGREEMENT, FROM THE FLOCK SERVICES, OR OTHERWISE FROM THE ACTS OR OMISSIONS OF FLOCK WILL NOT EXCEED THE TOTAL AMOUNT PAID BY CUSTOMER TO FLOCK IN THE TWELVE (12) MONTHS BEFORE SUCH CLAIM AROSE.
# >
# > — Section 9, [Flock Terms and Conditions](https://drive.google.com/file/d/1Rbyeojdp0Wvi4F_Hpn6j1LUJXLwCj292/view), updated August 21, 2026.
#
# **NEEDS REVIEW:** In short, this is an area of the law which is still unsettled, and there is a risk of expensive lawsuits for misuse of data collected by our Flock systems, regardless of whether it's misused by Saginaw Township or one of the hundreds of agents we share our data with.

# %% [markdown] tags=["markdown-template:conclusion-and-asks", "commentary"]
# **NEEDS REVIEW:** The asks were written for Novi's City Council; rewrite for {LOCALITY_NAME}.
#
# # NEEDS REVIEW: Conclusion and Asks (Commentary)
# While Flock may offer some public safety advantages, its privacy risks are well documented (for more information see [Privacy Protections for Flock Cameras in {LOCALITY_NAME}](https://www.suspectclass.com/sgifford/takes/flock-novi/)), and having these cameras in our community requires controls to protect the privacy of our residents and visitors. These privacy protections should be created by the City Council, who play an oversight role in our city government, trading the risks and benefits of policy choices among all of the city's stakeholders.
#
# **NEEDS REVIEW:** {LOCALITY_NAME}'s Flock directive and broader department policies are a starting point, but important oversight requirements remain unspecified. The City should require recurring internal and independent audits of Flock searches, define controls for custom hotlists and partner-agency sharing, and explicitly identify how its account-management and security policies apply to Flock. Its agreement with Flock should provide clear security reporting and inspection rights. These protections should be developed with public input and adopted by City Council in an ordinance.
#
# **NEEDS REVIEW:** We should hold the same high bar for other agencies we share our data with.  Before approving a share request, we should ensure that agencies have policies offering protections for our data equivalent to or better than our own, review their external audits of compliance with their policies, and have a formal agreement that they accept liability for any unintended disclosure of {LOCALITY_NAME} data via their systems.
#
# **NEEDS REVIEW:** Based on the data above, I'm refining the asks I presented at the City Council's [September 14 meeting](https://www.cityofnovi.org/agendas-minutes/city-council/2026/sep-14-2026/) to these asks for the {LOCALITY_NAME} Police and City Council:
#
# **NEEDS REVIEW:** 1. The City Council should adopt an ordinance governing Flock and similar technologies, based on best practices and community input.
#     * Require recurring internal and independent audits, standard IT controls, and clear safeguards for internal use and partner-agency access.
#     * Before sharing with an agency, require evidence that it has protections equivalent to or stronger than {LOCALITY_NAME}’s and accepts liability for misuse of {LOCALITY_NAME} data.
#     * Include input from groups at particular risk from privacy breaches, such as domestic violence survivors and immigrants, when developing the ordinance. [Detroit’s Community Input Over Government Surveillance ordinance](https://detroitmi.gov/sites/detroitmi.localhost/files/2022-10/CIOGS%20Final.pdf) is a starting point.
#     * Ensure {LOCALITY_NAME}’s Flock agreement reflects the ordinance.
# 1. The {LOCAL_POLICE_DEPARTMENT_NAME} should suspend external sharing of Flock data until the ordinance is in place, especially for agencies with evidence of possible ALPR misuse or 287(g) ICE agreements.
# 1. Investigate whether reported Flock misuse from other agencies involved {LOCALITY_NAME}’s data. Starting with the unauthorized searches reported by the {HOME_COUNTY} Sheriff’s Office, direct {LOCALITY_NAME} Police to ask Flock and the agencies involved to preserve relevant records and review each reported incident involving an agency that had access to {LOCALITY_NAME}’s license-plate reader data at the time. Report back publicly on whether {LOCALITY_NAME}’s records were accessed, exported, or shared, what the review found about any impact on residents and visitors, and what corrective action was taken.
#

# %%
if INCLUDE_COMMENTARY:
    report_markdown(notebook_markdown_template('conclusion-and-asks', globals(), notebook_path=NOTEBOOK_PATH), 'conclusion-and-asks')

# %% [markdown]
# # Appendix: methods, sources, and FAQ

# %% [markdown]
# ## Frequently asked questions

# %% [markdown]
# **NEEDS REVIEW:** **Do other Saginaw Township policies provide safeguards beyond the Flock directive?** Yes. [Directive 581, Flock Cameras](https://public.powerdms.com/NOVI/documents/3182088) should be read alongside Saginaw Township PD's broader policies, available through the [public policy directory](https://public.powerdms.com/NOVI/tree).  Some additional related policies:
#
# **NEEDS REVIEW:** - **[Directive 856, Computer Passwords](https://public.powerdms.com/NOVI/documents/436162), §§III–IV:** Requires at least eight characters, upper- and lowercase letters, changes every 90 days, and password confidentiality. It does not establish a requirement for MFA on every Flock account.
# - **[Directive 895, User Account–Access Validation](https://public.powerdms.com/NOVI/documents/436179), §II and §III.C–F:** Requires annual account reviews, assigns account-management responsibility, requires notification of changed access needs, and requires immediate removal or disablement of accounts following separation. Its scope concerns criminal-justice networks and systems containing Criminal Justice Information (CJI). Directive 856, §III also requires termination of network access upon separation or retirement.
# - **[Directive 850, Computers](https://public.powerdms.com/NOVI/documents/436155), §IV.F:** Provides that computer-system audits may occur quarterly. This is discretionary and does not establish mandatory quarterly Flock search audits, sampling criteria, or review of search justifications.
# - **[Directive 894, Physical Protection Policy](https://public.powerdms.com/NOVI/documents/436177), §V.E:** Adds provisions for patching, malware protection, event logging, account controls, firewalls, network segmentation, encryption, and advanced authentication.
# - **[Directive 891, Media Protection Policy](https://public.powerdms.com/NOVI/documents/436172), §IV.C–E:** Addresses recipient eligibility and restrictions on dissemination, transfer, and access to CJI. It does not establish a complete process for approving, periodically reviewing, requiring equivalent safeguards from, or terminating Flock partner-agency sharing.
#
# The related IT policies reviewed did not establish approval, documented justification, expiration, or periodic review requirements for locally created Flock hotlists. Confirming Flock's account inventory, MFA settings, access-review records, departure procedures, and completed search audits would help establish which safeguards are applied in practice.
#
# **NEEDS REVIEW:** **What does a network-audit entry mean?** It records a search involving Saginaw Township’s shared Flock system. Searching the shared network is surveillance whether or not the log records a returned result. The supplied logs do not show results or identify the specific person targeted.
#
# **NEEDS REVIEW:** **Why do the Saginaw Township and outside counts use different audit files?** The organization audit records searches by Saginaw Township users; the network audit records searches by other agencies involving Saginaw Township’s shared system. The counts use the same dates but describe different audit populations.
#
# **Why does the August 287(g) search count use the full downloaded agency list?** The downloaded ICE file is dated October 20, 2026. We matched August agency labels against the full file and counted all matches, without filtering by the signing date shown for an entry. This reports searches by agencies on the later list; it does not establish that an agreement was active on each search date.
#
# **Does a match to the ICE agency list mean ICE searched or received data?** No. It means an agency label matched an entry using conservative, state-aware name matching. The audit does not indicate whether the agency received information.
#
# **NEEDS REVIEW:** **Does an IJ match mean an agency misused Saginaw Township’s system?** No. It means an accepted agency match to a reported ALPR incident also appears in Saginaw Township’s later outward-sharing snapshot. The incident is not linked to a search of Saginaw Township’s shared system, and some reports postdate the search window.
#
# **NEEDS REVIEW:** **How does the exported `Reason` field likely map to Flock’s fields?** Flock’s [product description](https://www.flocksafety.com/blog/offense-type-dropdown-a-simpler-more-accurate-audit) presents Offense Type as a standardized required category and Search Reason as separate added detail. Saginaw Township values such as `Larceny/Theft Offenses - Parents Vehicle (possibly used for LFA)` suggest the category precedes the first ` - ` and free text follows it. This is an inference, not a confirmed export schema.
#
# **NEEDS REVIEW:** **What automatic approval rule did Saginaw Township’s Flock settings record?** The July 22 event records these automatic-approval settings verbatim:
#
# > Automatically Approve Requests By Radius: Enabled within 500 miles
# > Automatically Approve Requests Within My State: Enabled
#
# The event records the setting values; it does not show a complete request-by-request approval history.
#
# **Can the event log tell us how many sharing requests were denied?** No. The supplied exports do not provide a complete request or denial history, so no denial rate can be calculated.

# %% [markdown]
# ## NEEDS REVIEW: Agencies classified as Saginaw County

# %% [markdown]
# **NEEDS REVIEW:** This table lists the agencies counted as Saginaw County in the Michigan breakdown. We assume the list includes every Saginaw County agency; other Michigan agencies are counted outside the county.

# %%
oakland_agency_list = agency_geography.query("county_group == 'Oakland County: reviewed'").sort_values('org_name')
report_display.display_table(
    oakland_agency_list[['org_name', 'rows']].rename(
        columns={'org_name': 'Agency label', 'rows': 'Recorded searches'}
    ).reset_index(drop=True),
    'Agency labels classified as Oakland County',
    name='oakland-agencies',
)

# %% [markdown]
# The full [list of outside agencies](outside_agencies.tsv), with each agency's state and county classification, remains available in the exported data.

# %% [markdown]
# ## Article list: Institute for Justice Database of ALPR Abuse

# %% [markdown]
# **NEEDS REVIEW:** The [Institute for Justice (IJ) Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/) catalogs reported ALPR incidents identified from media reports and public records. This section contains the subset of IJ articles with a "fuzzy match" against the agencies Saginaw Township is sharing Flock data with.

# %%
# TODO(saginaw): guarded by IJ_REVIEW_AVAILABLE: Saginaw's IJ article matches have been reviewed (MISUSE_ARTICLE_REVIEW.md); the Novi matches do not apply
if IJ_REVIEW_AVAILABLE:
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
                f"({int(article_row.agency_incident_count):,} incidents, {searches:,} Novi searches)"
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
            f"{searches:,} Novi searches)"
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
else:
    agency_article_appendix = pd.DataFrame()
    todo_note("Saginaw's IJ article matches have been reviewed (MISUSE_ARTICLE_REVIEW.md); the Novi matches do not apply", 'article-appendix')

# %% [markdown]
# ## Scope and sources

# %% [markdown] tags=["markdown-template:scope-and-sources"]
# **NEEDS REVIEW:** - Primary comparison: {STUDY_PERIOD_RANGE}, {STUDY_YEAR}, {STUDY_TIMEZONE}. {LOCALITY_NAME}'s count comes from the organization audit; the outside count comes from the network audit for the same days.
# - The organization export contains {org_export_search_count:,} {LOCALITY_NAME} searches; {novi_search_count:,} are dated within the study period.
# - The {GUIDE_SUPPLEMENTAL_EXPORT_WINDOW} Network Audit Log is kept separate from the study period. The report uses it only for separately labeled figures.
# - For the Michigan breakdown, agencies on a reviewed list are identified as {HOME_COUNTY}. We assume the list includes every {HOME_COUNTY} agency; unlisted Michigan agencies are counted outside the county.
# - The shared-networks list was printed {GUIDE_SHARING_DATE}, after outward sharing had ended, and the event log and the search audit cover earlier dates, so they are separate populations. The ICE file was downloaded {GUIDE_ICE_CAPTURE}; search counts use all agency-name matches to that file, without a signing-date filter.

# %%
report_markdown(notebook_markdown_template('scope-and-sources', globals(), notebook_path=NOTEBOOK_PATH), 'scope-and-sources')


# %% [markdown] tags=["data-methods-guide", "report_internal"]
# ## Appendix A. Data sources and schemas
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
# The report links the FOIA responses and the policies, agreements, and articles used to support its analysis. FOIA responses identify which records {LOCALITY_NAME} supplied. The policy and contract documents provide the written provisions compared in Section 5. We use the event records and audit data for claims about activity visible in the supplied exports. [{LOCALITY_NAME} FOIA tracker]({GUIDE_LOCAL_FOIA_TRACKER}) · [{HOME_COUNTY} FOIA tracker entry]({GUIDE_COUNTY_FOIA_TRACKER})
#
# ## Appendix B. Institute for Justice source corrections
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

network_period_comparison = query(f'''SELECT '{STUDY_PERIOD_LABEL}' AS period,count(*) AS outside_rows,
      count(DISTINCT org_name) AS exact_agency_names,
      count(*) FILTER(WHERE contains(lower(reason),'immigration')) AS immigration_reason_rows
      FROM network_august_typed WHERE local_date>=DATE '{STUDY_START}' AND local_date<DATE '{STUDY_END}' AND agency_group='Outside'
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
# # Internal: Powerpoint Summary
#
# This draft uses the current notebook's calculated values and figure exports. Edit slide order, copy, notes, and colors here. Reusable PowerPoint layout and file-writing logic lives in `flock/presentation.py`.

# %% tags=["report_internal"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    from flock.presentation import FlockDeck
    PRESENTATION_FILENAME = EXTRA_REPORT_FILES[0]

    PRESENTATION_OUTPUT = OUTPUT_ROOT / PRESENTATION_FILENAME
    PRESENTATION_TARGET_MINUTES = 3
    PRESENTATION_SPEAKING_RATE_WPM = 130
    PRESENTATION_TITLE = f'{LOCALITY_NAME} Flock Data: City Council Briefing'
    PRESENTATION_FOOTER_LABEL = f'{LOCALITY_NAME} Flock Data Analysis for {STUDY_PERIOD_LABEL}, {_study_end_date.year}'
    PRESENTATION_COLORS = {
        'navy': '15354A',
        'blue': '27658A',
        'gold': 'E0B24F',
        'gray': '66717D',
        'pale': 'EEF4F7',
        'white': 'FFFFFF',
        'ink': '18242D',
    }
    presentation_deck = FlockDeck(
        organization=LOCALITY_NAME,
        period=STUDY_PERIOD_LABEL,
        palette=PRESENTATION_COLORS,
        presentation_title=PRESENTATION_TITLE,
        footer_label=PRESENTATION_FOOTER_LABEL,
    )


    def presentation_figure(name):
        """Resolve a chart generated by this notebook run by its semantic name."""
        return figman.unnumbered_dir / f'{name}.png'


    PRESENTATION_REPORT_URL = 'https://docs.google.com/document/d/1wtev0DjScY9n2_FffBnEh-0UMh2KgkP6/edit#bookmark=id.56n8s0tth0zh'
    PRESENTATION_BLOG_URL = 'https://www.suspectclass.com/sgifford/takes/flock-novi-data/'
    PRESENTATION_QR_OUTPUT = OUTPUT_ROOT / 'presentation_blog_qr.png'
    PRESENTATION_QR_SIZE_INCHES = 2.0
    PRESENTATION_FOOTER_URL_FONT_SIZE_PT = 24
    PRESENTATION_BODY_QR_SIZE_INCHES = 2.3
    PRESENTATION_CONTENT_HEIGHT_INCHES = 4.45
    PRESENTATION_COVER_ART = inputs.file('novi/article-clippings/novi-cover-composite.png')
    PRESENTATION_SOURCE_URLS = {
        'report': PRESENTATION_REPORT_URL,
        'oakland_flock_agreement': 'https://drive.google.com/file/d/1iJePnPUWW5huxGRAdukq8YL2OjakAQ89/view',
        'novi_flock_agreement': 'https://www.suspectclass.com/sgifford/documents/flock-novi/novi-flock-contract-2023.pdf',
        'directive_581': 'https://public.powerdms.com/NOVI/documents/3182088',
        'ij_database': 'https://ij.org/the-ij-database-of-alpr-abuse/',
        'ice_287g': 'https://www.ice.gov/file-download/download/public/209716',
        'elser': 'https://dockets.justia.com/docket/colorado/codce/1%3A2026cv04977/259953',
        'murkerson': 'https://dockets.justia.com/docket/georgia/gandce/3%3A2026cv00223/366113',
        'el_cajon': 'https://www.oag.ca.gov/news/press-releases/attorney-general-bonta-sues-el-cajon-illegally-sharing-license-plate-data-out',
        'flock_terms': 'https://www.flocksafety.com/legal/terms-and-conditions',
    }
    PRESENTATION_OAKLAND_AGREEMENT_WORD_COUNT = 17067
    PRESENTATION_NOVI_AGREEMENT_WORD_COUNT = 536
    presentation_deck.set_blog_footer(
        PRESENTATION_BLOG_URL,
        PRESENTATION_QR_OUTPUT,
        qr_size=PRESENTATION_QR_SIZE_INCHES,
        url_size=PRESENTATION_FOOTER_URL_FONT_SIZE_PT,
    )
else:
    # TODO(saginaw): flock/report_contract.py requires this file for every report, so write a one-slide placeholder.
    from pptx import Presentation as _Presentation
    _PRESENTATION_FILENAME = EXTRA_REPORT_FILES[0]
    _placeholder = _Presentation()
    _placeholder.slides.add_slide(_placeholder.slide_layouts[5]).shapes.title.text = 'TODO: council presentation for ' + LOCALITY_NAME
    _placeholder.save(str(OUTPUT_ROOT / _PRESENTATION_FILENAME))
    todo_note("the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's")

# %% [markdown] tags=["report_internal"]
# ## NEEDS REVIEW: Who Is Using Saginaw Township's Flock Data?

# %% tags=["report_internal"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    PRESENTATION_COVER_TITLE = 'Who Is Using Novi’s Flock Data?'
    PRESENTATION_COVER_SUBTITLE = f'Report to {LOCALITY_NAME} City Council, November 23, 2026'
    PRESENTATION_COVER_ARTWORK_X = 2.84
    PRESENTATION_COVER_ARTWORK_Y = 2.38


    def add_presentation_cover(*, notes_text=None):
        """Re-emit the shared cover design, with optional presenter notes."""
        slide = presentation_deck.add_slide(
            PRESENTATION_COVER_TITLE,
            subtitle=PRESENTATION_COVER_SUBTITLE,
            cover=True,
        )
        presentation_deck.image(
            slide, PRESENTATION_COVER_ART,
            PRESENTATION_COVER_ARTWORK_X, PRESENTATION_COVER_ARTWORK_Y, 7.65, 2.75,
            'U.S. map, Flock camera, and City of Novi emblem',
            crop=(0.0, 0.23, 0.0, 0.20),
        )
        presentation_deck.blog_callout(
            slide, 0.72, 5.05, 11.9, 2.3, PRESENTATION_BODY_QR_SIZE_INCHES,
            url_size=20, url_color=PRESENTATION_COLORS['white'], clickable=False,
            qr_side='left',
        )
        presentation_deck.notes(
            slide,
            notes_text or 'Novi owns the data from its cameras. The logs show outside agencies used that data far more often than Novi users did.',
            [],
        )
        return slide
else:
    pass

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_presentation_cover(
        notes_text='Good evening, my name is Scott Gifford, I have been a Novi resident for 13 years, and have two children in college who drive by our Flock cameras in Novi every time they come home',
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## How FOIA Revealed the Records Behind This Report

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide('How FOIA Revealed the Records Behind This Report')
    presentation_deck.text(
        slide, 'REQUEST', 0.9, 1.65, 3.5, 0.55, 22, PRESENTATION_COLORS['blue'], True,
    )
    presentation_deck.text(
        slide,
        'Flock search and audit logs, sharing records, policies, and agreements',
        0.9, 2.25, 3.5, 1.65, 25, PRESENTATION_COLORS['ink'], valign='top',
    )
    presentation_deck.text(
        slide, 'CITY RESPONSE', 4.9, 1.65, 3.5, 0.55, 22, PRESENTATION_COLORS['blue'], True,
    )
    presentation_deck.text(
        slide,
        'The City produced audit logs and a sharing export after requests and follow-up',
        4.9, 2.25, 3.5, 1.65, 25, PRESENTATION_COLORS['ink'], valign='top',
    )
    presentation_deck.text(
        slide, 'ANALYSIS', 8.9, 1.65, 3.5, 0.55, 22, PRESENTATION_COLORS['blue'], True,
    )
    presentation_deck.text(
        slide,
        f'We analyzed {STUDY_PERIOD_LABEL} searches and compared agencies with public misuse reports',
        8.9, 2.25, 3.5, 1.65, 25, PRESENTATION_COLORS['ink'], valign='top',
    )
    presentation_deck.notes(
        slide,
        'I spoke to this council in September regarding my concerns about Flock, and shortly after, I obtained Novi’s Flock logs under the Freedom of Information Act.  I want to thank Chief Zinser and his department for their helpful approach to transparency.  There was a lot in there, and I have published them on my Web site above.  Since I only have 3 minutes, I will share the highlights.',
        [],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## NEEDS REVIEW: 99.871% of Searches Were from Outside of Saginaw Township

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide(
        f'{outside_agency_search_share_pct:.3%} of Searches Were from Outside of {LOCALITY_NAME}',
    )
    presentation_deck.image(
        slide, presentation_figure('novi_vs_outside_searches_slide'),
        1.45, 1.55, 10.4, 4.9,
        'Notebook chart comparing Novi-user and outside-agency recorded searches.',
    )
    presentation_deck.notes(
        slide,
        'Our Flock investment mainly funds outside surveillance of Novi residents and visitors',
        [PRESENTATION_SOURCE_URLS['report']],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## The Vast Majority of Searches Are from Other States

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide(
        'The Vast Majority of Searches Are from Other States',
    )
    presentation_deck.image(
        slide, presentation_figure('agency_searches_outside_oakland_county'),
        0.62, 1.65, 5.9, PRESENTATION_CONTENT_HEIGHT_INCHES,
        'Pie chart comparing identified-state agency searches inside and outside Oakland County.',
    )
    presentation_deck.image(
        slide, presentation_figure('agency_searches_outside_michigan'),
        6.82, 1.65, 5.9, PRESENTATION_CONTENT_HEIGHT_INCHES,
        'Pie chart comparing identified-state agency searches inside and outside Michigan.',
    )
    presentation_deck.notes(
        slide,
        'Within those searches, 98% are from outside of Oakland County, and 87% are from outside of Michigan.',
        [PRESENTATION_SOURCE_URLS['report']],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## NEEDS REVIEW: Texas Uses Saginaw Township’s Camera Data More Than Michigan

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide(
        f'{top_search_state} Uses Novi’s Camera Data More Than {HOME_STATE}',
        subtitle='Top 12 identified agency home states.',
    )
    presentation_deck.image(
        slide, presentation_figure('outside_agency_searches_by_state'),
        2.7, 1.65, 10.0, PRESENTATION_CONTENT_HEIGHT_INCHES,
        'Bar chart ranking outside-agency searches by identified agency home state.',
    )
    presentation_deck.notes(
        slide,
        'In fact, Texas is the largest user of our Flock camera data.  Why did Texas search Novi’s Flock camera logs 84,000 times in the month of August alone?  Your guess is as good as mine.',
        [],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## 1,445 Outside Agencies Are Approved to Access Our Camera Data

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide(
        f'{outward_sharing_agency_count:,} Outside Agencies Are Approved to Access Our Camera Data',
        subtitle=f'Access recorded in the {share_event_log_period_label}.',
    )
    presentation_deck.image(
        slide, presentation_figure('sharing_access_timeline'),
        2.7, 1.72, 10.0, PRESENTATION_CONTENT_HEIGHT_INCHES,
        'Notebook chart showing the reconstructed count of agencies with access over time.',
    )
    presentation_deck.notes(
        slide,
        'Nearly 1,500 outside agencies have access to search Novi’s Flock data. Novi has configured our Flock system to automatically approve any agency within Michigan or within 500 miles, and the majority of agencies are approved by this rule, with no apparent human oversight.',
        [PRESENTATION_SOURCE_URLS['report']],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
#
# %% [markdown] tags=["report_internal"]
# ## NEEDS REVIEW: 46 Agencies with Saginaw Township Access Have Reports of Flock Misuse

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide(
        f'{outward_agency_with_accepted_ij_incident_count:,} Agencies with Novi Access Have Reports of Flock Misuse',
        subtitle=f'Those matched agencies recorded {ij_matched_agency_search_count:,} searches in August.',
    )
    presentation_deck.image(
        slide, presentation_figure('ij_novi_access_report_types'),
        2.7, 1.72, 10.0, PRESENTATION_CONTENT_HEIGHT_INCHES,
        'Notebook chart grouping distinct IJ incidents associated with Novi-access agencies by report type.',
    )
    presentation_deck.notes(
        slide,
        'With so little oversight of our sharing policies, what could go wrong?  In the list of agencies Novi has approved to access our Flock data, 46 had public reports of misusing similar data, including stalking, misidentification, and non law-enforcement use',
        [PRESENTATION_SOURCE_URLS['ij_database'], PRESENTATION_SOURCE_URLS['report']],
    )
else:
    pass

# %% tags=["report_internal"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    LEGAL_CASE_SLIDES = {
        'elser': {
            'title': 'Lawsuit: Elser v. Flock Group',
            'clipping': 'elser.png',
            'article': 'https://www.kunc.org/news/2026-10-14/denver-woman-sues-police-flock-safety-after-being-falsely-accused-of-stealing-package-from-porch',
            'case_source': 'https://dockets.justia.com/docket/colorado/codce/1%3A2026cv04977/259953',
            'presenter_note': 'A Denver resident is suing local police after being wrongly accused of theft based on faulty Flock records',
        },
        'murkerson': {
            'title': 'Lawsuit: Murkerson v. Flock Group',
            'clipping': 'murkerson.png',
            'article': 'https://arstechnica.com/tech-policy/2026/10/georgia-man-sues-flock-sheriffs-office-over-alleged-alpr-fueled-retaliation/',
            'case_source': PRESENTATION_SOURCE_URLS['murkerson'],
            'additional_source': 'https://www.wsbtv.com/news/local/man-says-sheriffs-office-used-flock-against-him-retaliation-lawsuit/JYZNSJNE2JBBJPNX3NMFWTFQHI/',
            'presenter_note': 'A Georgia man is suing his local Sheriff’s office for retaliating against him by monitoring his location with Flock',
        },
        'el_cajon': {
            'title': 'Lawsuit: California v. City of El Cajon',
            'clipping': 'el-cajon.png',
            'article': 'https://www.kpbs.org/news/politics/2025/10/03/ca-attorney-general-sues-el-cajon-over-license-plate-reader-data-following-kpbs-story',
            'case_source': PRESENTATION_SOURCE_URLS['el_cajon'],
            'additional_source': 'https://www.oag.ca.gov/news/press-releases/attorney-general-bonta-continues-legal-challenge-stop-el-cajon-illegally-sharing',
            'presenter_note': 'Other localities have seen legal and financial consequences for lack of care with their license plate data.  California’s Attorney General is suing the city of El Cajon for illegally sharing its license plate reader data',
        },
    }

    def add_legal_case_slide(case_key):
        """Show the published article clipping for one legal case."""
        item = LEGAL_CASE_SLIDES[case_key]
        slide = presentation_deck.add_slide(item['title'])
        presentation_deck.image(
            slide, inputs.file(f"novi/article-clippings/lawsuits/{item['clipping']}"),
            0.66, 1.34, 12.0, 5.28,
            f"News article clipping about {item['title']}",
        )
        note = item['presenter_note']
        presentation_deck.notes(slide, note, [])
        return slide
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Lawsuit: California v. City of El Cajon

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_legal_case_slide('el_cajon')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Lawsuit: Elser v. Flock Group

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_legal_case_slide('elser')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Lawsuit: Murkerson v. Flock Group

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_legal_case_slide('murkerson')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Who Is Left Holding the Bag?

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    def add_presentation_rich_text(slide, segments, x, y, w, h, size, color,
                                   *, valign='top'):
        """Add editable inline-bold text while keeping slide wording in the notebook."""
        first_text, first_bold = segments[0]
        shape = presentation_deck.text(
            slide, first_text, x, y, w, h, size, color, first_bold, valign=valign,
        )
        paragraph = shape.text_frame.paragraphs[0]
        template_run = paragraph.runs[0]
        for text, bold in segments[1:]:
            run = paragraph.add_run()
            run.text = text
            run.font.name = template_run.font.name
            run.font.size = template_run.font.size
            run.font.color.rgb = template_run.font.color.rgb
            run.font.bold = bold
        return shape

    slide = presentation_deck.add_slide('Who Is Left Holding the Bag?')
    add_presentation_rich_text(
        slide,
        [
            ('Flock’s cumulative, aggregate ', False),
            ('liability ... will not exceed ', True),
            ('the total amount paid by Customer to Flock in the twelve (12) months before such claim arose.', False),
        ],
        0.92, 2.925, 11.45, 1.65, 24, PRESENTATION_COLORS['ink'],
    )
    presentation_deck.text(
        slide,
        'Flock Terms and Conditions, Section 9 · Updated August 21, 2026',
        0.92, 3.985, 11.4, 0.35, 14, PRESENTATION_COLORS['gray'], valign='top',
    )
    presentation_deck.notes(
        slide,
        'Our agreement with Flock says that Flock’s only liable for whatever we’ve paid them in the last 12 months, in Novi’s case about $12,000.  The lawsuits I discussed earlier will far exceed that, and those localities will be on the hook for whatever a jury awards.',
        [PRESENTATION_SOURCE_URLS['flock_terms']],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## NEEDS REVIEW: Saginaw Township Residents’ Privacy Is Important

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide('Novi Residents’ Privacy Is Important')
    add_presentation_rich_text(
        slide,
        [
            ('Privacy is valuable ', True),
            ('to Novi’s residents and visitors,\n', False),
            ('not a low-value commodity ', True),
            ('available to anyone who asks.', False),
        ],
        0.92, 1.8, 11.4, 3.0, 30, PRESENTATION_COLORS['ink'],
    )
    presentation_deck.notes(
        slide,
        'License plate data can reveal patterns in people’s daily lives. Novi should protect residents’ privacy when it collects and shares these records.',
        [PRESENTATION_SOURCE_URLS['report']],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## City Council Should Govern Privacy

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide('City Council Should Govern Privacy')
    presentation_deck.text(
        slide,
        'Novi’s ordinances should protect our privacy',
        0.92, 1.8, 11.4, 3.0, 32, PRESENTATION_COLORS['ink'], valign='top',
    )
    presentation_deck.notes(
        slide,
        'The privacy of Novi residents and visitors should be protected by ordinances passed by the City Council, an open process that includes public comment and makes the right tradeoffs between privacy and law enforcement.  We should not rely on internal policies, other agencies, and certainly not Flock to protect us.',
        [],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Suspend External Flock Access in the Meantime

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide('Suspend External Flock Access in the Meantime')
    add_presentation_rich_text(
        slide,
        [
            ('Until we have an ordinance in place, we should\n', False),
            ('suspend external sharing ', True),
            ('of our Flock data.', False),
        ],
        0.92, 1.8, 11.4, 3.0, 32, PRESENTATION_COLORS['ink'],
    )
    presentation_deck.notes(
        slide,
        'Until we have done this, we should suspend external access to our Flock data.  It is too risky to allow 1400 agencies, and growing, to use our Flock data without effective oversight.',
        [],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Investigate Reported Flock Misuse

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = presentation_deck.add_slide('Investigate Reported Flock Misuse')
    add_presentation_rich_text(
        slide,
        [
            ('Was any ', False),
            ('Novi data misused', True),
            (' by the the 46 agencies with a history of misusing similar data?', False),
        ],
        0.92, 1.8, 11.4, 0.9, 34, PRESENTATION_COLORS['ink'],
    )
    presentation_deck.notes(
        slide,
        'Starting with the unauthorized searches reported by the Oakland County Sheriff’s Office, direct Novi Police to ask Flock and the agencies involved to preserve relevant records and review each reported incident involving an agency that had access to Novi’s license-plate reader data at the time. Report publicly whether Novi’s records were accessed, exported, or shared, what the review found about any impact on residents and visitors, and what corrective action was taken.',
        [PRESENTATION_SOURCE_URLS['report']],
    )
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## NEEDS REVIEW: Who Is Using Saginaw Township's Flock Data (reprise)

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_presentation_cover(notes_text='Thank you for your time and attention')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Kokomo Police Department

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    FLOCK_INCIDENT_SLIDES = {
        'Kokomo IN PD': {
            'agency': 'Kokomo Police Department', 'clipping': 'kokomo.png',
            'article': 'https://fox59.com/news/prosecutor-kokomo-police-officer-charged-with-misuse-of-flock-cameras-to-track-spouse/',
            'clipping_source': 'https://www.aol.com/articles/kokomo-police-officer-charged-tracking-181508000.html',
            'article_summary': (
                'FOX59 reports that a Kokomo police officer was charged with a felony and two misdemeanors '
                'after allegedly using Flock cameras to track his spouse. The article describes the alleged '
                'searches as personal use of license plate reader data.'
            ),
            'presenter_note': (
                "FOX59 reports that a Kokomo (IN) police officer was charged with a felony and two misdemeanors "
                "after allegedly using Flock cameras for personal use. The department announced that officer Jeffery "
                "Bornes searched for his now-ex-wife's license plate 18 times in February 2026. This was the same "
                "month their divorce proceedings began. Howard County prosecutors charged Bornes with one count "
                "of official misconduct and two counts of fraud, the department said in a news release on October 7, 2026.\n\n"
                "In addition to Bornes, seven Indiana police officers have been publicly charged with making unauthorized "
                "searches using Flock cameras and other ALPR cameras. The officers often searched for and tracked "
                "partners, exes, and romantic interests.\n\n"
                "There were {search_count:,} searches of Novi's Flock data by this agency in the data we looked at "
                "({period} {year})."
            ),
        },
        'Little Rock AR PD': {
            'agency': 'Little Rock Police Department', 'clipping': 'little-rock.png',
            'article': 'https://www.arkansasonline.com/news/2026/oct/09/documents-show-fired-little-rock-police-officer/',
            'clipping_source': 'https://www.arkansasonline.com/news/2026/oct/09/documents-show-fired-little-rock-police-officer/',
            'article_summary': (
                'The Arkansas Democrat-Gazette reports that former Little Rock officer Kyle Dishman was fired '
                'after an audit found 28 searches of his ex-girlfriend’s license plates over 10 days. The '
                'article says the searches were made through the Flock system.'
            ),
            'presenter_note': (
                "The Arkansas Democrat-Gazette reports that former Little Rock officer Kyle Dishman was fired after "
                "an audit found 28 searches of his ex-girlfriend’s license plates over 10 days. The article says the "
                "searches were made through the Flock system.\n\n"
                "Kyle Dishman is facing an administrative decertification process in Arkansas, but there is no evidence "
                "from the provided sources that he is being charged with a crime at this time.\n\n"
                "There were {search_count:,} searches of Novi's Flock data by this agency in the data we looked at "
                "({period} {year})."
            ),
        },
        'Georgetown IN PD': {
            'agency': 'Georgetown Police Department', 'clipping': 'georgetown.png',
            'article': 'https://www.wlky.com/article/georgetown-police-officer-misuse-flock-cameras/74223096',
            'clipping_source': 'https://www.wlky.com/article/georgetown-police-officer-misuse-flock-cameras/74223096',
            'article_summary': (
                'WLKY reports that Georgetown officer Justin Craig was arrested and charged after allegedly '
                'looking up his wife and one of her acquaintances using Flock cameras. The article says the '
                'case drew attention after a Washington Post reporter noticed unusual search patterns in '
                'public data.'
            ),
            'presenter_note': (
                "WLKY reports that Georgetown (IN) officer Justin Craig was arrested and charged after allegedly "
                "looking up his wife and one of her acquaintances using Flock cameras. Officer Craig is accused of "
                "making more than two hundred searches. He was one of three full-time police officers in the "
                "community and was put on administrative leave in August 2026. The article says the case drew "
                "attention after a Washington Post reporter noticed unusual search patterns in public data.\n\n"
                "There were {search_count:,} searches of Novi's Flock data by this agency in the data we looked at "
                "({period} {year})."
            ),
        },
        'Hancock County IN SO': {
            'agency': "Hancock County Sheriff's Office", 'clipping': 'hancock-county.png',
            'article': 'https://fox59.com/news/indynews/indiana-sheriffs-deputy-arrested-for-flock-camera-misuse-intimidation-and-official-misconduct/',
            'clipping_source': 'https://wibc.com/897748/indiana-sheriffs-deputy-arrested-for-flock-camera-misuse/',
            'article_summary': (
                'FOX59 reports that Hancock County Sheriff’s deputy James Heneghan faces 441 criminal charges '
                'after investigators said he misused Flock cameras. The reported allegations include tracking '
                'his wife, former girlfriend, and other people he knew.'
            ),
            'presenter_note': (
                "Fox59 reports that Hancock (IN) County Sheriff’s Deputy James Heneghan faces four hundred and "
                "forty-one criminal charges after investigators discovered his misuse of Flock data. Allegations "
                "include tracking his wife, a former girlfriend, and other people he knew.\n\n"
                "There were {search_count:,} searches of Novi's Flock data by this agency in the data we looked at "
                "({period} {year})."
            ),
        },
        'Brentwood MO PD': {
            'agency': 'Brentwood Police Department', 'clipping': 'brentwood.png',
            'article': 'https://www.firstalert4.com/2026/08/03/brentwood-officer-accused-using-license-plate-reader-stalk-ex-wife/',
            'clipping_source': 'https://www.firstalert4.com/2026/08/03/brentwood-officer-accused-using-license-plate-reader-stalk-ex-wife/',
            'article_summary': (
                'First Alert 4 reports that an outside investigation found a Brentwood officer committed '
                'sustained policy violations by using a Flock system to track his ex-wife during their divorce. '
                'The article describes the tracking as a misuse of the department’s license plate reader system.'
            ),
            'presenter_note': (
                "First Alert 4 reports that an outside investigation found a Brentwood (MO) officer committed "
                "sustained policy violations by using a Flock system to track his ex-wife during their divorce. "
                "The department’s internal investigation determined that nothing criminal had taken place.\n\n"
                "There were {search_count:,} searches of Novi's Flock data by this agency in the data we looked at "
                "({period} {year})."
            ),
        },
        'Lufkin TX PD': {
            'agency': 'Lufkin Police Department', 'clipping': 'lufkin.png',
            'article': 'https://lufkindailynews.com/news/local/grand-jury-indicts-lufkin-police-officer-on-100-felony-counts-for-alleged-misuse-of-flock/article_c661c9a3-f3fc-442a-8be5-88326cc65cb7.html',
            'clipping_source': 'https://lufkindailynews.com/news/local/grand-jury-indicts-lufkin-police-officer-on-100-felony-counts-for-alleged-misuse-of-flock/article_c661c9a3-f3fc-442a-8be5-88326cc65cb7.html',
            'article_summary': (
                'The Lufkin Daily News reports that officer Zachary Klein was indicted on 100 felony counts '
                'related to alleged misuse of Flock cameras. The allegations include searches involving his '
                'ex-girlfriend and people she knew, after which the department disabled its Flock cameras.'
            ),
            'presenter_note': (
                "The Lufkin (TX) Daily News reports that officer Zachary Klein was indicted on 100 felony counts "
                "related to alleged misuse of Flock cameras. He has now been sentenced to five years in prison. "
                "The allegations include searches involving his ex-girlfriend and people she knew, after which the "
                "department disabled its Flock cameras.\n\n"
                "The department’s internal review found at least 25,000 misuses of official information across "
                "multiple databases.\n\n"
                "There were {search_count:,} searches of Novi's Flock data by this agency in the data we looked at "
                "({period} {year})."
            ),
        },
        'Mooresville NC PD': {
            'agency': 'Mooresville Police Department', 'clipping': 'mooresville.png',
            'article': 'https://www.wdbj7.com/2026/08/07/police-officer-accused-using-flock-cameras-track-boyfriends-ex-wife/',
            'clipping_source': 'https://www.wdbj7.com/2026/08/07/police-officer-accused-using-flock-cameras-track-boyfriends-ex-wife/',
            'article_summary': (
                'WDBJ7 reports that Mooresville officer Elizabeth Snowman was charged with using Flock cameras '
                'to track her boyfriend’s ex-wife. Police said she accessed the system 31 times for personal '
                'reasons, with searches listed for motor vehicle infractions, burglary, or robbery.'
            ),
            'presenter_note': (
                "WDBJ7 reports that Mooresville (NC) officer Elizabeth Snowman was charged with using Flock cameras "
                "to track her boyfriend’s ex-wife. Police said she accessed the system 31 times for personal reasons, "
                "with searches listed for motor vehicle infractions, burglary, or robbery. She was arrested and paid "
                "a $5,000 bond for a misdemeanor charge of accessing computers. The department is following 10 other "
                "cases of misuse.\n\n"
                "There were {search_count:,} searches of Novi's Flock data by this agency in the data we looked at "
                "({period} {year})."
            ),
        },
        'Pinellas County FL SO': {
            'agency': "Pinellas County Sheriff's Office", 'clipping': 'pinellas.png',
            'article': 'https://www.tampabay28.com/news/region-pinellas/pinellas-sheriff-acknowledges-gaps-in-flock-style-camera-oversight-after-deputys-arrest',
            'clipping_source': 'https://www.tampabay28.com/news/region-pinellas/pinellas-sheriff-acknowledges-gaps-in-flock-style-camera-oversight-after-deputys-arrest',
            'article_summary': (
                'Tampa Bay 28 reports that a Pinellas County deputy was arrested after allegedly using an '
                'automated license plate reader to search 300 times for a woman. The sheriff acknowledged '
                'oversight gaps after reporters identified unusual search activity in the department’s audit data.'
            ),
            'presenter_note': (
                "A report from Tampa Bay 28 states that Pinellas County deputy Karl Gwynee was arrested after "
                "allegedly using an automated license plate reader to search 300 times for a woman he wanted to date. "
                "The charges against Gwynee have since been dropped. The sheriff acknowledged oversight gaps after "
                "reporters identified unusual search activity in the department’s audit data. An updated report from "
                "WUSF on November 10 states that former Deputy Ronald Scott was arrested and charged with four felonies "
                "(he resigned) related to misuse of Flock. Deputy Scott started the illegal activity in February while "
                "he and his ex-wife were in the process of a divorce. State Attorney Bruce Bartlett plans to charge a "
                "third deputy, Travis Stanton, with harassment by use of personal information after Stanton accessed "
                "the databases to find a 17-year-old’s address and photos. Stanton visited her at a restaurant where "
                "she worked.\n\n"
                "There were {search_count:,} searches of Novi's Flock data by this agency in the data we looked at "
                "({period} {year})."
            ),
        },
    }

    def add_flock_incident_slide(department):
        """Pair a published article clipping with the agency's Novi audit count."""
        item = FLOCK_INCIDENT_SLIDES[department]
        matched = agency_article_records.loc[
            agency_article_records.matched_department.eq(department), 'august_search_rows'
        ].dropna().astype(int).unique()
        if len(matched) != 1:
            raise ValueError(f'Expected one August Novi count for {department}; got {matched!r}')
        search_count = int(matched[0])
        slide = presentation_deck.add_slide(item['agency'])
        presentation_deck.text(
            slide, 'NOVI DATA SEARCHES', 0.91, 1.84, 3.8, 0.26, 11,
            PRESENTATION_COLORS['blue'], bold=True,
        )
        presentation_deck.shape(
            slide, 0.66, 1.62, 4.05, 3.65, PRESENTATION_COLORS['pale'], rounded=True,
        )
        presentation_deck.text(
            slide, f'{search_count:,}', 0.88, 2.32, 3.62, 1.28, 52,
            PRESENTATION_COLORS['navy'], bold=True,
        )
        presentation_deck.text(
            slide, 'searches attributed to this agency', 0.91, 3.64, 3.52, 0.66, 17,
            PRESENTATION_COLORS['ink'], bold=True, valign='top',
        )
        presentation_deck.text(
            slide, f"{STUDY_PERIOD_LABEL.replace('-', '–')}, {pd.Timestamp(STUDY_START).year}", 0.91, 4.46, 3.52, 0.32, 14,
            PRESENTATION_COLORS['gray'],
        )
        presentation_deck.text(
            slide, 'Agency-level Novi audit activity', 0.91, 4.94, 3.52, 0.28, 11,
            PRESENTATION_COLORS['gray'],
        )
        presentation_deck.image(
            slide, inputs.file(f"novi/article-clippings/{item['clipping']}"),
            5.0, 1.34, 7.67, 5.28,
            f"News article clipping about reported Flock misuse by {item['agency']}",
        )
        note = item['presenter_note'].format(search_count=search_count, period=STUDY_PERIOD_LABEL, year=pd.Timestamp(STUDY_START).year)
        presentation_deck.notes(slide, note, [
            item['article'], item['clipping_source'], PRESENTATION_SOURCE_URLS['report'],
        ], include_in_timing=False)
        return slide

    slide = add_flock_incident_slide('Kokomo IN PD')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Little Rock Police Department

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_flock_incident_slide('Little Rock AR PD')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Georgetown Police Department

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_flock_incident_slide('Georgetown IN PD')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Hancock County Sheriff's Office

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_flock_incident_slide('Hancock County IN SO')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Brentwood Police Department

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_flock_incident_slide('Brentwood MO PD')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Lufkin Police Department

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_flock_incident_slide('Lufkin TX PD')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Mooresville Police Department

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_flock_incident_slide('Mooresville NC PD')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Pinellas County Sheriff's Office

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_flock_incident_slide('Pinellas County FL SO')
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## NEEDS REVIEW: Who Is Using Saginaw Township's Flock Data (rereprise)

# %% tags=["report_internal", "presentation_slide"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    slide = add_presentation_cover(notes_text='Thank you for your time and attention')
else:
    pass

# %% tags=["report_internal"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    presentation_path = presentation_deck.save(PRESENTATION_OUTPUT)
    logger.info(
        'Council presentation written to %s (%d slides, %d spoken words, %.1f estimated minutes; target %.1f minutes)',
        presentation_path,
        len(presentation_deck.presentation.slides),
        presentation_deck.narration_word_count,
        presentation_deck.estimated_minutes(PRESENTATION_SPEAKING_RATE_WPM),
        PRESENTATION_TARGET_MINUTES,
    )
else:
    pass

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

if SHARING_DETAILS_AVAILABLE and IJ_REVIEW_AVAILABLE:
    SHARING_CHECKS_SENTENCE = (
        f'Of the agencies that had access, {outward_agency_with_accepted_ij_incident_count:,} have at least one report of Flock misuse or failure in the '
        'Institute for Justice (IJ) [Database of ALPR Abuse](https://ij.org/the-ij-database-of-alpr-abuse/), and '
        f'{outward_agency_with_ice_287g_match_count:,} have 287(g) immigration enforcement agreements with ICE, whose illegal detention of legal '
        'immigrants and citizens has been widely reported.')
    IJ_PRESERVE_PARAGRAPH = (
        f'**NEEDS REVIEW:** For the {outward_agency_with_accepted_ij_incident_count:,} which have at least one report of Flock misuse or failure to see if '
        f'{LOCALITY_NAME} data was involved, {LOCALITY_NAME} Police should ask Flock and the agencies involved to preserve relevant records and review each '
        f'documented misuse case where the agency had access to {LOCALITY_NAME}’s license-plate reader data, starting with {HOME_COUNTY}, to determine if '
        f'{LOCALITY_NAME} residents or visitors were impacted.')
else:
    # TODO(saginaw): how many agencies had access, and how many of them are in the IJ database or have 287(g) agreements, needs the
    # share recipients, which the PDF event log lost; Saginaw's original event-log CSV would supply them.
    SHARING_CHECKS_SENTENCE = ('**TODO:** which of the agencies that had access appear in the IJ database or have 287(g) agreements '
                               'cannot be told until the share recipients are recovered from the original event-log CSV.')
    IJ_PRESERVE_PARAGRAPH = ''

executive_summary_text = (
    notebook_markdown_template('executive-summary', globals(), notebook_path=NOTEBOOK_PATH)
    if INCLUDE_COMMENTARY else ''
)
preview_deferred_markdown('executive-summary', executive_summary_text)
guide_template = data_methods_markdown(nbformat.read(NOTEBOOK_PATH, as_version=4))
preview_deferred_markdown('data-methods-guide', guide_template.format_map(globals()))

_report_paths = interactive_report.write(OUTPUT_ROOT)
logger.info('Report written to %s', _report_paths)

# %% [markdown]
# # Internal: Blog Post

# %% [markdown] tags=["markdown-template:flock-blog-post", "report_internal"]
# **NEEDS REVIEW:** First-person post written for Novi (council presentation, FOIA history, thanks to its chief); rewrite for {LOCALITY_NAME}.
#
# ### NEEDS REVIEW: Who Is Using {LOCALITY_NAME}'s Flock Data?
#
# **NEEDS REVIEW:** Back in September, I presented to {LOCALITY_NAME} City Council [my concerns about Flock cameras](/sgifford/takes/flock-novi/), and the lack of adequate protections for the privacy of our residents and visitors.  Thinking about the risks got me curious about what was actually happening with our Flock data, and so in October I requested {LOCALITY_NAME}'s Flock logs under the Freedom of Information Act.  The logs were from {BLOG_STUDY_PERIOD_SHORT}, and contained Flock searches by the {LOCAL_POLICE_DEPARTMENT_NAME}, as well as other agencies {LOCALITY_NAME} has approved to search our Flock camera data.  I'd like to thank Chief Zinser and the {LOCAL_POLICE_DEPARTMENT_NAME} for being friendly, helpful, and responsive to my questions.
#
# #### NEEDS REVIEW: How Much Are Outside Agencies Using {LOCALITY_NAME}'s Flock Data?
# ![Comparison of recorded {LOCALITY_NAME}-user and outside-agency searches from {BLOG_STUDY_PERIOD_DISPLAY}.]({{{{ '/sgifford/images/flock-novi-data/novi-vs-outside-searches.png' | relative_url }}}})
# I found in our data that {LOCALITY_NAME} has approved {outward_sharing_agency_count:,} other agencies to search our Flock camera data, and these agencies have performed {outside_agency_search_count:,} searches, {outside_searches_per_novi_search:,.0f} times more than the {novi_search_count:,} searches {LOCALITY_NAME} itself performed.
#
# **NEEDS REVIEW:** That was very different from what I expected, and from this data it is clear that nearly all of our Flock investment is in support of other agencies surveilling {LOCALITY_NAME} residents and visitors.
#
# #### NEEDS REVIEW: Who Are These Other Agencies?
# <table class="flock-geography-pair" style="width:100%; table-layout:fixed;">
#   <tbody><tr>
#     <td><img src="{{{{ '/sgifford/images/flock-novi-data/outside-oakland-county.png' | relative_url }}}}" alt="{outside_oakland_county_identified_search_share_pct:.0%} of identified-state searches were associated with agencies outside {HOME_COUNTY}." style="width:100%; height:auto;"></td>
#     <td><img src="{{{{ '/sgifford/images/flock-novi-data/outside-michigan.png' | relative_url }}}}" alt="{outside_michigan_identified_search_share_pct:.0%} of identified-state searches were associated with agencies outside Michigan." style="width:100%; height:auto;"></td>
#   </tr></tbody>
# </table>
#
# **NEEDS REVIEW:** I found that over {BLOG_OUTSIDE_NOVI_SEARCH_SHARE_FLOOR_PERCENT}% of searches of our Flock data were from outside of {LOCALITY_NAME}, {outside_oakland_county_identified_search_share_pct:.0%} were from outside of {HOME_COUNTY}, and {outside_michigan_identified_search_share_pct:.0%} were from outside of Michigan.
#
# In fact, {HOME_STATE} wasn't even the top state searching our Flock cameras. Why did {top_search_state} need to search our Flock cameras {top_search_count:,} times in {BLOG_STUDY_MONTH}? Your guess is as good as mine.
#
# #### NEEDS REVIEW: How Are We Vetting Agencies for Access?
# ![Access recorded in the {share_event_log_period_label}.]({{{{ '/sgifford/images/flock-novi-data/sharing-access-timeline.png' | relative_url }}}})
#
# **NEEDS REVIEW:** [{LOCALITY_NAME} Police Directive 581, Flock Cameras](https://public.powerdms.com/NOVI/documents/3182088) lays out {LOCALITY_NAME}'s policy for using Flock cameras, providing basic safeguards to reduce the risk of our own officers misusing our Flock cameras.  However it does not have any rules for determining which outside agencies will get access, and in the data I obtained, our system was configured to automatically approve any agency within {BLOG_AUTO_APPROVAL_RADIUS_MILES:,} miles or within {HOME_STATE}, and {auto_approved_share_creation_pct:.0%} of the approvals were automatic.
#
# #### NEEDS REVIEW: What Could Possibly Go Wrong?
# ![Institute for Justice ALPR abuse incidents associated with agencies in {LOCALITY_NAME}'s sharing list, grouped by report type.]({{{{ '/sgifford/images/flock-novi-data/ij-novi-access-report-types.png' | relative_url }}}})
#
# **NEEDS REVIEW:** The Institute for Justice maintains a database of public reports of Flock or other license-plate reader misuse that show up in the news, including stalking, misidentification, and non-law-enforcement use.  So far their database has collected {ij_all_incident_count:,} of these reports nationwide.  I cross-referenced these agencies against those who have access to {LOCALITY_NAME}'s Flock data, and found that we have allowed {outward_agency_with_accepted_ij_incident_count:,} of these agencies to search our Flock data, and these agencies performed {ij_matched_agency_search_count:,} searches just during the month of {BLOG_STUDY_MONTH}.
#
# #### Well, at Least ICE Can't Access the Data, Right?
# Reports of ICE breaking the law are widespread: [Reuters reported at least 4,400 incidents in which courts ruled ICE jailed people illegally](https://kelo.com/2026/02/14/courts-have-ruled-4400-times-that-ice-jailed-people-illegally-it-hasnt-stopped/), and [Politico reported that courts ruled challenged ICE detentions illegal 90% of the time](https://www.politico.com/news/2026/05/13/10k-rulings-ice-mandatory-detention-trump-analysis-00914195). There are also reports of agencies' Flock data reaching immigration authorities indirectly, including [Minnesota agencies sharing Flock data with ICE and DHS](https://www.startribune.com/police-search-immigration-twin-cities-flock-license-plate-cameras-ice-dhs-metro-surge/601807825).
#
# **NEEDS REVIEW:** While ICE does not appear to have direct access to {LOCALITY_NAME}'s Flock data, law enforcement agencies can enter 287(g) agreements to assist ICE with immigration enforcement, often in exchange for money. ICE publishes a list of agencies with 287(g) agreements, and cross-referencing it with agencies {LOCALITY_NAME} has approved to access our Flock data shows {outward_agency_with_ice_287g_match_count:,} agencies who performed {ice_287g_matched_outside_search_count:,} searches.  Without seeing audits from these agencies, we can't know if they shared their data with ICE, and we can't know whether ICE used that data legally or not.
#
# #### Hmm, Sounds Risky
#
# **NEEDS REVIEW:** Looking at {LOCALITY_NAME}'s Flock data, it is clear that our city is placing a very low value on the privacy of its residents and visitors, treating their license plate data as a low-value commodity, available to nearly any agency for the asking; the risks of these low standards are apparent from the {outward_agency_with_accepted_ij_incident_count:,} agencies who continue to have access to our data despite reports of Flock misuse.  The privacy of {LOCALITY_NAME} residents deserves serious protection, not an automatic approval of any agency who wants access for any purpose based only on their location.
#
# **NEEDS REVIEW:** In addition to privacy risks, there are financial and legal risks for {LOCALITY_NAME} when our Flock data is collected or shared without effective safeguards. In the lawsuit [*Elser v. Flock Group*](https://dockets.justia.com/docket/colorado/codce/1%3A2026cv04977/259953), a woman alleges that a Columbine Valley police officer searched a month of her vehicle's location history while investigating a package theft, then issued her a theft summons because her vehicle had been in the area. The complaint also says that Columbine Valley officers could access cameras in nearby Bow Mar and that the towns had not set meaningful limits on these searches. In [*Murkerson v. Flock Group*](https://dockets.justia.com/docket/georgia/gandce/3%3A2026cv00223/366113), a man alleges that deputies used Flock to monitor his vehicle in retaliation for his earlier lawsuit.  California's Attorney General has also [sued the city of El Cajon over sharing ALPR data with out-of-state agencies](https://www.oag.ca.gov/news/press-releases/attorney-general-bonta-sues-el-cajon-illegally-sharing-license-plate-data-out).
#
# These are just a few examples of lawsuits in progress against localities that provided insufficient protection for the license plate data of their residents and visitors.  Because this is a new technology many are still in progress and the outcome is not yet known, but it is very likely these localities are spending a lot of tax dollars defending their use of Flock data, and that they are spending a lot more than the cost of providing adequate protections to begin with.
#
# #### Who Is Left Holding the Bag?
#
# **NEEDS REVIEW:** Flock's Terms assign {LOCALITY_NAME} responsibility for approving access and limit its aggregate liability to the amount paid by Customer in the twelve months before a claim arose:
#
# > FLOCK’S CUMULATIVE, AGGREGATE LIABILITY IN CONNECTION WITH, OR ARISING IN ANY WAY OR IN ANY DEGREE FROM, THE AGREEMENT, FROM THE FLOCK SERVICES, OR OTHERWISE FROM THE ACTS OR OMISSIONS OF FLOCK WILL NOT EXCEED THE TOTAL AMOUNT PAID BY CUSTOMER TO FLOCK IN THE TWELVE (12) MONTHS BEFORE SUCH CLAIM AROSE.
# >
# > — Section 9, [Flock Terms and Conditions](https://drive.google.com/file/d/1Rbyeojdp0Wvi4F_Hpn6j1LUJXLwCj292/view), updated August 21, 2026.
#
# #### NEEDS REVIEW: What Should {LOCALITY_NAME} Do?
# Based on the data above, I'm refining the asks I presented at the City Council's [September 14 meeting](https://www.cityofnovi.org/agendas-minutes/city-council/2026/sep-14-2026/) for the {LOCALITY_NAME} Police and City Council:
#
# **NEEDS REVIEW:** 1. The City Council should adopt an ordinance governing Flock and similar technologies, based on best practices and community input.
#    * Require recurring internal and independent audits, standard IT controls, and clear safeguards for internal use and partner-agency access.
#    * Before sharing with an agency, require evidence that it has protections equivalent to or stronger than {LOCALITY_NAME}’s and accepts liability for misuse of {LOCALITY_NAME} data.
#    * Include input from groups at particular risk from privacy breaches, such as domestic violence survivors and immigrants, when developing the ordinance. [Detroit’s Community Input Over Government Surveillance ordinance](https://detroitmi.gov/sites/detroitmi.localhost/files/2022-10/CIOGS%20Final.pdf) is a starting point.
#    * Ensure {LOCALITY_NAME}’s Flock agreement reflects the ordinance.
# 1. The {LOCAL_POLICE_DEPARTMENT_NAME} should suspend external sharing of Flock data until the ordinance is in place, especially for agencies with evidence of possible ALPR misuse or 287(g) ICE agreements.
# 1. Investigate whether reported Flock misuse from other agencies involved {LOCALITY_NAME}’s data. Starting with the unauthorized searches reported by the {HOME_COUNTY} Sheriff’s Office, ask Flock and the agencies involved to preserve relevant records and review every reported incident involving an agency that had access to {LOCALITY_NAME}’s data at the time. Report publicly whether {LOCALITY_NAME}’s records were accessed, exported, or shared, any impact on residents and visitors, and what corrective action was taken.
#
#
# #### NEEDS REVIEW: Where Can I Learn More
# You can see a full report on this data in [{LOCALITY_NAME}_Flock_Analysis_Final.docx](https://docs.google.com/document/d/1wtev0DjScY9n2_FffBnEh-0UMh2KgkP6/edit#bookmark=id.56n8s0tth0zh).
#
# If you are interested in the underlying data or methodology, please contact me at [sgifford@suspectclass.com](mailto:sgifford@suspectclass.com)

# %% [markdown] tags=["report_internal"]
# # Two-Page Flyer (HTML + CSS)

# %% [markdown] tags=["report_internal"]
# # Internal: Export Blog Body and Figures
#
# Generate a Jekyll include and its chart assets from this notebook run. The
# staged tree mirrors Jekyll paths, so it can be reviewed before it is synced.

# %% tags=["report_internal"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    BLOG_AUTO_APPROVAL_RADIUS_MILES = 500
    BLOG_OUTSIDE_NOVI_SEARCH_SHARE_FLOOR_PERCENT = int(
        outside_agency_search_share_pct * 100
    )
    BLOG_STUDY_PERIOD_SHORT = (
        f'{_study_start_date:%B} {_study_start_date.day}-{_study_end_date.day}'
    )
    BLOG_STUDY_MONTH = _study_start_date.strftime('%B')
    BLOG_STUDY_PERIOD_DISPLAY = (
        f'{_study_start_date:%B} {_study_start_date.day}–{_study_end_date.day}, '
        f'{_study_start_date.year}'
    )
    BLOG_POST_BODY = notebook_markdown_template(
        'flock-blog-post', globals(), notebook_path=NOTEBOOK_PATH,
    )

    BLOG_PUBLISH_STAGE_DIR = OUTPUT_ROOT / 'blog-publish'
    BLOG_BODY_STAGE_PATH = (
        BLOG_PUBLISH_STAGE_DIR / '_includes' / 'generated' / 'flock-novi-data-body.md'
    )
    BLOG_IMAGE_STAGE_DIR = (
        BLOG_PUBLISH_STAGE_DIR / 'sgifford' / 'images' / 'flock-novi-data'
    )
    BLOG_BODY_STAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BLOG_BODY_STAGE_PATH.write_text(BLOG_POST_BODY, encoding='utf-8')

    BLOG_FIGURE_EXPORTS = {
        'novi_vs_outside_searches_slide': 'novi-vs-outside-searches.png',
        'agency_searches_outside_oakland_county': 'outside-oakland-county.png',
        'agency_searches_outside_michigan': 'outside-michigan.png',
        'sharing_access_timeline': 'sharing-access-timeline.png',
        'ij_novi_access_report_types': 'ij-novi-access-report-types.png',
    }
    for _figure_name, _blog_filename in BLOG_FIGURE_EXPORTS.items():
        figman.export_unnumbered(
            _figure_name, BLOG_IMAGE_STAGE_DIR / _blog_filename,
        )

    logger.info(
        'Generated Jekyll blog staging files under %s (%d figures)',
        BLOG_PUBLISH_STAGE_DIR,
        len(BLOG_FIGURE_EXPORTS),
    )
else:
    todo_note("the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's")

# %% tags=["report_internal"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    from IPython.display import Markdown, display
    display(Markdown(BLOG_POST_BODY))
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Flyer Content and Layout
#
# The content and page composition below are notebook settings. The helper only
# packages these pages, styles, and image assets into reviewable HTML files.

# %% tags=["report_internal"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    FLYER_TITLE = 'Who Is Using Novi’s Flock Data?'
    FLYER_PUBLICATION_DATE = 'Nov 20, 2026'
    FLYER_ARTICLE_URL = PRESENTATION_BLOG_URL
    FLYER_TERMS_URL = 'https://drive.google.com/file/d/1Rbyeojdp0Wvi4F_Hpn6j1LUJXLwCj292/view'
    FLYER_COUNCIL_MINUTES_URL = 'https://www.cityofnovi.org/agendas-minutes/city-council/2026/sep-14-2026/'
    FLYER_LOG_PERIOD = f'{_study_start_date:%B} {_study_start_date.day}-{_study_end_date.day}'
    FLYER_QR_INSTRUCTION = 'Reading a printed copy? Scan to read this article online and follow its links.'
    FLYER_OUTPUT_DIR = OUTPUT_ROOT / 'Novi_Flock_Flyer_HTML'
    FLYER_HTML_PATH = FLYER_OUTPUT_DIR / 'index.html'
    FLYER_CSS_PATH = FLYER_OUTPUT_DIR / 'flyer.css'

    # The flyer has a deliberately specific two-page composition. Edit its prose,
    # image placements, and page ordering here without changing helper functions.
    FLYER_PAGE_ONE_HTML = f'''<header class="opening">
      <aside class="qr-block qr-opening">
        <img class="qr" src="assets/article-qr.png" alt="QR code linking to the article">
        <p class="qr-caption">{FLYER_QR_INSTRUCTION}</p>
      </aside>
      <h1>{FLYER_TITLE}</h1>
      <p class="date">{FLYER_PUBLICATION_DATE}</p>
      <p class="intro">In October, I requested Novi’s Flock logs under the Freedom of Information Act. The logs were from {FLYER_LOG_PERIOD}, and contained Flock searches by the Novi Police Department, as well as other agencies Novi has approved to search our Flock camera data. I’d like to thank Chief Zinser and the Novi Police Department for being friendly, helpful, and responsive to my questions.</p>
    </header>

    <section>
      <h2>How Much Are Outside Agencies Using Novi’s Flock Data?</h2>
      <div class="feature feature-searches">
        <figure><img src="assets/search-volume.png" alt="Comparison of Novi and outside-agency searches"></figure>
        <div>
          <p>Novi has approved {outward_sharing_agency_count:,} other agencies to search our Flock camera data, and these agencies have performed {outside_agency_search_count:,} searches, {outside_searches_per_novi_search:,.0f} times more than the {novi_search_count:,} searches Novi itself performed.</p>
          <p>From this data it is clear that nearly all of our Flock investment is in support of other agencies surveilling Novi residents and visitors.</p>
        </div>
      </div>
    </section>

    <section>
      <h2>How Are We Vetting Agencies for Access?</h2>
      <div class="feature feature-access">
        <figure><img src="assets/agency-access.png" alt="Agencies with Novi Flock access over time"></figure>
        <p><a href="https://public.powerdms.com/NOVI/documents/3182088">Novi Police Directive 581</a> is Novi’s policy for Flock cameras, providing safeguards against Novi officers misusing Flock cameras. But, it does not have rules for which outside agencies get access, and Novi’s Flock automatically approves any agency within 500 miles or within Michigan, with {auto_approved_share_creation_pct:.0%} of agencies auto-approved.</p>
      </div>
    </section>

    <section>
      <h2>What Could Possibly Go Wrong?</h2>
      <div class="feature feature-misuse">
        <p>I cross-referenced a database of public reports of Flock or other license-plate reader misuse against agencies that have access to Novi’s Flock, and found that we have allowed {outward_agency_with_accepted_ij_incident_count:,} of these agencies to search our Flock data, and these agencies performed {ij_matched_agency_search_count:,} searches just during the month of August.</p>
        <figure><img src="assets/misuse-reports.png" alt="Types of Flock misuse by agencies with access to Novi Flock data"></figure>
      </div>
    </section>'''

    FLYER_PAGE_TWO_HTML = f'''<section class="risk">
      <h2>Hmm, Sounds Risky</h2>
      <p>Looking at Novi’s Flock data, it is clear that our city is placing a very low value on the privacy of its residents and visitors, treating their license plate data as a low-value commodity, available to nearly any agency for the asking.</p>
      <p>In addition to privacy risks, there are financial and legal risks for Novi when our Flock data is collected or shared without effective safeguards. Several lawsuits are in progress around the country against localities who have not adequately protected their Flock data.</p>
      <p>Flock’s Terms assign Novi responsibility for approving access and limit its liability what we paid them in the last year, leaving Novi holding the bag if any lawsuit were to occur.</p>
      <blockquote>FLOCK’S CUMULATIVE, AGGREGATE LIABILITY IN CONNECTION WITH, OR ARISING IN ANY WAY OR IN ANY DEGREE FROM, THE AGREEMENT, FROM THE FLOCK SERVICES, OR OTHERWISE FROM THE ACTS OR OMISSIONS OF FLOCK WILL NOT EXCEED THE TOTAL AMOUNT PAID BY CUSTOMER TO FLOCK IN THE TWELVE (12) MONTHS BEFORE SUCH CLAIM AROSE.</blockquote>
      <p class="source">— Section 9, <a href="{FLYER_TERMS_URL}">Flock Terms and Conditions</a>, updated August 21, 2026.</p>
    </section>

    <section class="asks">
      <h2>What Should Novi Do?</h2>
      <p>Based on the data above, I’m refining the asks I presented at the City Council’s <a href="{FLYER_COUNCIL_MINUTES_URL}">September 14 meeting</a> for the Novi Police and City Council:</p>
      <ol>
        <li>The City Council should adopt an ordinance governing Flock and similar technologies, based on best practices and community input.</li>
        <li>The Novi Police Department should suspend external sharing of Flock data until the ordinance is in place, especially for agencies with evidence of possible ALPR misuse or 287(g) ICE agreements.</li>
        <li>Investigate whether reported Flock misuse from other agencies involved Novi’s data.</li>
      </ol>
    </section>

    <section class="learn-more">
      <aside class="qr-block qr-learn">
        <img class="qr" src="assets/article-qr.png" alt="QR code linking to the article">
      </aside>
      <h2>Where Can I Learn More</h2>
      <p>You can see a longer version of this post and a link to the full report on my Web site by scanning this QR code to or navigating to:<br><a href="{FLYER_ARTICLE_URL}">{FLYER_ARTICLE_URL}</a></p>
      <p>If you are interested in the underlying data or methodology, please contact me at <a href="mailto:sgifford@suspectclass.com">sgifford@suspectclass.com</a>.</p>
    </section>'''

    # Styling is also kept here because these measurements and placements are part
    # of the flyer a user may want to customize.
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
    .feature-searches { grid-template-columns: 2.25in 1fr; min-height: 1.85in; }
    .feature-searches figure { width: 2.25in; }
    .feature-access { grid-template-columns: 4.15in 1fr; min-height: 1.8in; }
    .feature-access p { margin: 0; }
    .feature-misuse { grid-template-columns: 1fr 3in; min-height: 1.6in; }
    .feature-misuse figure { width: 3in; }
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

    # The full-report chart includes a title and a legend sized for a report page.
    # This compact flyer version uses the same notebook calculations and claims.
    FLYER_SEARCH_FIGURE_SOURCE = FLYER_OUTPUT_DIR / 'assets' / 'search-volume.png'
    FLYER_SEARCH_FIGURE_SOURCE.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(4.2, 4.45), layout='constrained')
    flyer_search_wedges, _ = ax.pie(
        [novi_search_count, outside_agency_search_count],
        startangle=90,
        colors=[GOLD, BLUE],
        wedgeprops={'edgecolor': 'white', 'linewidth': 1},
        radius=1.08,
    )
    ax.text(
        0, 0, f'{combined_recorded_search_count:,}\nrecorded searches',
        ha='center', va='center', fontsize=13, fontweight='bold',
    )
    ax.annotate(
        f'{LOCALITY_NAME} slice is too small to see at this scale',
        xy=(.02, .05), xytext=(-1.2, .68),
        arrowprops={'arrowstyle': '->', 'color': GOLD},
        color=GOLD, fontweight='bold', fontsize=10,
    )
    ax.legend(
        flyer_search_wedges,
        [
            f'{LOCALITY_NAME} users: {novi_search_count:,} ({novi_search_share_pct:.3%})',
            f'Other agencies: {outside_agency_search_count:,} ({outside_agency_search_share_pct:.3%})',
        ],
        loc='lower center', bbox_to_anchor=(.5, -.13), frameon=False, fontsize=10,
    )
    ax.set(aspect='equal')
    fig.savefig(FLYER_SEARCH_FIGURE_SOURCE, bbox_inches='tight')
    plt.close(fig)

    FLYER_HTML_ASSETS = {
        'article-qr.png': PRESENTATION_QR_OUTPUT,
        'search-volume.png': FLYER_SEARCH_FIGURE_SOURCE,
        'agency-access.png': presentation_figure('sharing_access_timeline'),
        'misuse-reports.png': presentation_figure('ij_novi_access_report_types'),
    }
    FLYER_HTML_PATH, FLYER_CSS_PATH = write_html_flyer(
        FLYER_OUTPUT_DIR,
        title=FLYER_TITLE,
        pages=(FLYER_PAGE_ONE_HTML, FLYER_PAGE_TWO_HTML),
        stylesheet=FLYER_CSS,
        assets=FLYER_HTML_ASSETS,
    )
    logger.info('Two-page HTML flyer written to %s and %s', FLYER_HTML_PATH, FLYER_CSS_PATH)
else:
    pass

# %% [markdown] tags=["report_internal"]
# ## Presentation Cheat Sheet
#
# Export the presentation headings and speaker remarks as a quick reference.

# %% tags=["report_internal"]
# TODO(saginaw): guarded by COUNCIL_ARTIFACTS_REWRITTEN: the council presentation, blog post, flyer and cheat sheet are rewritten for Saginaw; they are Novi's
if COUNCIL_ARTIFACTS_REWRITTEN:
    PRESENTATION_CHEAT_SHEET_MARKDOWN_PATH = OUTPUT_ROOT / 'Novi_Flock_Presentation_Cheat_Sheet.md'
    PRESENTATION_CHEAT_SHEET_DOCX_PATH = OUTPUT_ROOT / 'Novi_Flock_Presentation_Cheat_Sheet.docx'

    _cheat_sheet_sections = ['# Presentation Cheat Sheet']
    for _slide_number, _slide in enumerate(presentation_deck.presentation.slides, start=1):
        _slide_titles = [
            shape.text.strip()
            for shape in _slide.shapes
            if shape.has_text_frame
            and shape.text.strip()
            and 0.35 <= shape.top / 914400 <= 0.5
        ]
        if not _slide_titles:
            raise ValueError(f'Could not find a title for presentation slide {_slide_number}')
        _speaker_remarks = _slide.notes_slide.notes_text_frame.text.strip()
        _speaker_remarks = _speaker_remarks.split('\n\nSources:', maxsplit=1)[0].strip()
        _cheat_sheet_sections.append(
            f'## Slide {_slide_number}: {_slide_titles[0]}\n\n{_speaker_remarks}'
        )

    PRESENTATION_CHEAT_SHEET_MARKDOWN = '\n\n'.join(_cheat_sheet_sections) + '\n'
    write_markdown_docx(
        PRESENTATION_CHEAT_SHEET_MARKDOWN,
        PRESENTATION_CHEAT_SHEET_MARKDOWN_PATH,
        PRESENTATION_CHEAT_SHEET_DOCX_PATH,
        resource_path=OUTPUT_ROOT,
    )
    logger.info(
        'Presentation cheat sheet written to %s and %s',
        PRESENTATION_CHEAT_SHEET_MARKDOWN_PATH,
        PRESENTATION_CHEAT_SHEET_DOCX_PATH,
    )
else:
    pass

