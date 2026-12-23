# IJ misuse article review procedure

This is the repeatable workflow for deciding whether an IJ ALPR misuse article
can be linked to an agency on the agency list. The agency list is one or more
files passed with `--agencies`, each holding one Flock organization name per
line with no header (read as TSV, first column only). Build it outside this
workflow, for example by filtering a Flock sharing export to the organizations
that share with the city being studied. Each allowed agency is identified by the
composite key `STATE|normalized name`; its name is a display label, not the
identifier. The agency list is not the full Flock customer universe, the
ICE/287(g) roster, or every agency with a similar location. A location-based
candidate is a lead, not evidence that the agency was involved. The article must
support the incident-to-agency link, and that agency must be on the agency list.
Otherwise record the article as unmatched for this comparison; do not substitute
a different allowed agency merely because it serves the same location. The
current agent recommendations and acceptance rules predate this clarified rule
and must be audited before they are treated as valid links.

`scripts/ij.py` runs the whole IJ workflow for any project, with three commands
that differ between projects only in `--data-dir` (see "A project's IJ data
directory" below). The Novi report reads the IJ export, `ij_flock_matches.csv` and
`ij_corrections.csv` from `../data/novi/ij/`. The decisions behind them are in the review file shared by all projects, `../data/ij/ij_review.csv`. Candidate lists, recommendations and
review history stay outside the notebook. See `EXPORTS.md` for output purposes.
`scripts/misuse_workflow.py` reviews any other article batch (see below).

From `code/`, with the project's data directory (shown for Novi):

```bash
poetry run poe ij prepare --data-dir ../data/novi
# Review the page it prints, then click "Export changed rows CSV".
poetry run poe ij import  --data-dir ../data/novi "$HOME/Downloads/ij_review-changes.csv"
poetry run poe ij export  --data-dir ../data/novi
```

`prepare` finds candidate agencies, queues the articles that need a person, and builds
the review page. `import` validates the downloaded CSV, merges it into the project's
review file `ij_review.csv`, and refreshes the page. `export` writes the shareable
`ij_flock_matches.csv` and `ij_corrections.csv` from the review file and any agent
results. Repeat `import` as often as you review; run `export` when you want fresh
shareable files. None of them runs the report notebook; run the standard report
workflow when you are ready to update the report.

### Review a non-IJ article batch

Use the same review interface for article lists from another agent or source.
The input contract is a tab-separated file with one row per unique article URL,
using the `misuse_article_review.tsv` column names. Put proposed agencies in
`reviewed_department`, separated by ` | ` when there is more than one. Each
proposed agency must resolve to an agency on the agency list;
the generator reports an error if a proposed name does not resolve. Do not add
`human_review_json` to the input before review.

1. Prepare the batch. This reads the alternate input and does not refresh or
   modify IJ data:

   ```bash
   poetry run poe prepare-article-review --agencies path/to/agencies.txt --review-dir path/to/review \
     --input "$HOME/path/to/non_ij_misuse_article_review.tsv"
   ```

   The command prints one instruction and then the generated page URL as its
   last line. The page and review queue are written to
   `--review-dir`, named from the input basename. Open the
   `.html` page in a browser. If another batch already uses that basename,
   supply a unique `--review-name ...` and use it on both prepare and import.
   Decisions are saved to a batch store, `<review-dir>/<name>-overrides.csv`. For a
   batch of IJ articles whose decisions belong in a project's own IJ review store, add
   `--store path/to/data/ij/ij_review.csv` (the shared review file) to both prepare
   and import. Never do that for articles found by agents outside IJ.

2. Review articles in the page. Drafts are saved in browser Local Storage under
   that page's identity. **Export changed rows CSV** downloads
   `<input-basename>-changes.csv`; keep that file as the handoff.

3. Import the downloaded CSV against the same input file:

   ```bash
   poetry run poe import-article-review --agencies path/to/agencies.txt --review-dir path/to/review \
     --input "$HOME/path/to/non_ij_misuse_article_review.tsv" \
     "$HOME/Downloads/non_ij_misuse_article_review-changes.csv"
   ```

   Import validates every URL, agency key, and incident correction against the
   selected batch, stores results separately for this batch, and regenerates
   its page. Importing one batch does not replace another batch's review data.

4. If the reviewed decisions should replace the agent's original input, add
   `--merge-input` to the import command. This is optional and only for non-IJ
   inputs. It backs up the TSV, then atomically adds importer-owned
   `human_review_json` and `human_corrections_json` columns while preserving
   agent fields. The page is regenerated from the merged input. Never use this
   option with the IJ input; the workflow refuses it. For example:

   ```bash
   poetry run poe import-article-review --agencies path/to/agencies.txt --review-dir path/to/review \
     --input "$HOME/path/to/non_ij_misuse_article_review.tsv" \
     "$HOME/Downloads/non_ij_misuse_article_review-changes.csv" --merge-input
   ```

5. Use the imported decisions or merged file in a later notebook-integration
   step. The review/import commands do not add non-IJ articles or incidents to
   the notebook or its IJ-based incident counts.

## Local multi-agency review page

Open `ij/review/ij_review.html` in a browser (`ij prepare` prints its address). The default
queue is limited to articles with at least one agency on the agency list. Choose
**All articles** or **No agency-list candidate** to inspect other articles. Previously saved rows do not change an
article's allowlist eligibility.

Review one association per supported agency. The agency key is the
relationship identifier; the label is for display. Mark an article unmatched
when it does not support a link to an allowed agency. Use the separate
**Article corrections** form for optional article title/URL corrections and
incident-level type, report date/period, or description corrections. Attach
reasoning and supporting sources in correction notes. Corrections are keyed by
the original article URL and incident ID, so corrected URLs do not break the review
key.

Association decisions use the stored values `pending`, `accepted`, `rejected`,
and `unmatched`, displayed as **Pending**, **Accepted**, **Rejected**, and
**Unmatched**. The page and importer continue to read prior values such as
`proposed` and `accept`, converting them to the current values when loaded or
imported.

The page autosaves to browser Local Storage as a convenience. Export changed
rows CSV for a portable copy. The single CSV contains `association`,
`article_correction`, `incident_correction`, and `supplementary_source` row
types; its Import review CSV button restores those rows into the page. The
`ij import` command validates the complete file and merges it into the project's
`ij/ij_review.csv`. That review file is the durable source of truth; imports create
a backup under `code/tmp/article-review-backups/`. Run `ij export` afterward to
regenerate the matches and corrections files, then rerun the standard report
workflow to update the report. The review page stamps each decision and correction
with the reviewer name typed at the top of the page and the time.

## Refreshing the IJ source CSV

IJ publishes no CSV or API, and the page cannot be fetched by script (the
original `curl` and in-app browser requests returned HTTP 403). The incidents
are in the page's HTML, so the procedure is manual-then-scripted:

1. Open <https://ij.org/the-ij-database-of-alpr-abuse/> in a browser and save
   the page as HTML (for example to `~/Downloads/`).
2. From `code/`, parse it:

   ```bash
   python scripts/ij_database_to_csv.py \
     --html "$HOME/Downloads/The IJ Database of ALPR Abuse - Institute for Justice.html" \
     --out ../data/<project>/ij/ij_alpr_abuse.csv
   ```

   The script checks the parsed count against the page's own count, requires
   unique incident IDs, and flags rows whose title date differs from the
   displayed date or whose date is in the future (`quality_flags`). Source values
   are not corrected.
3. Record the capture date in the project's README and keep the previous capture
   in Google Drive's version history (see "A project's IJ data directory").
   Compare against the previous file before rerunning the review; new incident
   IDs are new articles to review.

The raw CSV has no agency-name column, only `location`, `state`, `summary`,
`source_title`, and the article URL, so agency matching depends on the location
candidates and the article review below. The Oct 27, 2026 capture (297
incidents) was produced this way by an earlier Codex-written script that is no
longer on disk; `scripts/ij_database_to_csv.py` is its replacement.

## Scope and inputs

- Start with the unique article URLs in
  `../exports/novi-analysis/misuse_article_review.tsv` whose candidate list is
  nonempty and whose department has not been confirmed. The current queue has
  97 such URLs.
- Use the corresponding incident `summary`, `source_title`, `location`,
  `state`, and candidate department names from
  `../exports/novi-analysis/ij_alpr_abuse_agency_matches.csv`.
- Review each URL once, even when it is associated with multiple incident
  records. Keep the incident IDs associated with the URL in the result.

## One fresh agent per article

For every URL, start a **fresh `gpt-6-luna` agent with low reasoning**. Process
one article per agent; do not give an agent multiple articles or reuse an
agent's prior article context.

1. Give the agent the incident summary and metadata, the allowed
   agencies from the agency list, location-derived candidates, and
   source URL. Ask whether the evidence links the incident to one of those
   allowed agencies. It may return more than one supported agency. Return each
   match as a separate agency composite key with its own confidence and concise
   evidence, or return no matches (“unmatched”). Include names only as display
   labels; never use them as join keys. A location
   candidate helps identify possible agencies but does not itself prove the
   article concerns that agency.
2. If the summary alone does not support a clear match, have that same
   article-specific agent fetch and inspect the linked article, then make the
   comparison again. Record whether the conclusion used the summary alone or
   the article text. If the article cannot be accessed, record that and do not
   imply that the article was reviewed.
3. Ask for a proposed incident-summary rewrite that names a Flock agency only
   when the evidence supports linking the incident to an agency on the
   agency list. If the article names another agency, record it in
   evidence/context if useful, but classify it as unmatched for this comparison.
   Do not substitute a location candidate.
4. Save the result before moving to the next URL. This makes each article an
   independent, recoverable unit of work.

## Save and apply the results

Save one row per article URL in the project's `ij/ij_agent_results.csv`.
Include the incident IDs and input context so every recommendation can be traced
to the IJ record and candidate list.

The review queue is a generated list of articles for people to review, not the
human decision form. Use the local multi-agency review page described above, then
export its CSV and import it with `poetry run poe ij import`.
Keep `review_confidence` as the agent's score; human reviewers make a categorical
decision and record their name and optional notes in the browser page.

For the current provisional analysis, `ij export` includes agent recommendations
with `review_confidence` of 0.90 or higher (`--min-agent-confidence` changes the
threshold). Human decisions imported with `ij import` override agent acceptance for
those URLs: an accepted row enters the matches file when it has a key on the
agency list and a reviewer name. Confidence is not required for a human decision.
Pending, rejected and unmatched rows do not fall through to automatic agent
acceptance.

## Required result fields

The review CSV has one row per article–agency association. Repeat article
context and incident IDs on each row. An article may have multiple association
rows; an unmatched article has one row with a blank agency key.

- `agency_key`: the exact composite key for one agency on the agency list.
  Blank only on an unmatched or unreviewed article row. The agency name is
  a display label derived from the key, never a join identifier.
- `human_decision`: the categorical decision for this article–agency
  association (`pending`, `accepted`, `rejected`, or `unmatched`).
- `human_reviewer` and `human_notes`: the reviewer and optional notes recorded
  for an association. Human confidence and human-specific evidence are not
  required fields in this workflow.

The agent recommendation file and its TSV summary carry separate fields:

- `review_evidence`: short explanation tied to details in the summary or
  article, including the article URL or relevant passage/location.
- `review_basis`: `summary`, `article`, `article unavailable`, or
  `unresolved`.
- `proposed_summary`: proposed clearer summary, naming a department only when
  supported by the review.
- `agent_model`: record `gpt-6-luna (low)` for traceability.
- `review_candidate_check`: whether the agency key is a location candidate or
  another key on the agency list. An agency outside location
  candidates may be considered only when the article supports it.
- `review_scope_note`: any incident-specific limitation, such as an article
  supporting only one of several records grouped under the same URL.
Use `review_confidence` only as the agent's recommendation score and triage
signal. It is not a calibrated probability and does not replace checking the
article. Do not force a department match simply because the candidate list
contains one.

## Review and incorporation

- Preserve raw incident fields and candidate lists. Store recommendations
  separately; do not overwrite source summaries.
- Validate every proposed match against the agency list. A high confidence score
  cannot make an agency outside that list matchable. A recommendation for an outside agency is unmatched for this
  comparison, even if the article names it clearly or it serves the same location.
- A match outside the location-derived candidate list is permitted only if the
  agency is on the agency list and the article supports the link. Keep it flagged for review; never substitute a different candidate.
- Inspect ambiguous, low-confidence, inaccessible, and out-of-candidate results
  manually. Only a validated Flock agency match may populate `matched_department`
  and enter the notebook's agency-level joins. Otherwise leave it unmatched.
- After review, check each article's agency rows and ensure every accepted key is
  in the allowlist. Agent confidence and evidence describe the recommendation;
  human decisions are recorded by status, reviewer, and optional notes.
- Import human decisions with `poetry run poe ij import --data-dir DIR path/to/review.csv`,
  then `ij export`. Then rerun the standard report workflow and inspect the prepared joined results
  before reporting counts. Distinguish agent recommendations from human
  decisions in any findings.

## A project's IJ data directory

Each project keeps its IJ work in `<data-dir>/ij/` (for example `../data/michigan/ij/`). The one
exception is the review file, which every project shares as `../data/ij/ij_review.csv`, beside the
project directories. The commands find every file below by name.

| File in `<data-dir>/ij/` | What it is |
| --- | --- |
| `ij_alpr_abuse.csv` | Input. Our scrape of the IJ database from https://ij.org/the-ij-database-of-alpr-abuse/. Keep earlier captures in Google Drive's version history; record the capture date in the README. |
| `agencies.txt` | Input. The agency list: one Flock organization name per line, no header. Build it outside this workflow, for example from a sharing export (the organizations that share outward). |
| `ij_agent_results.csv` | Input, optional. Agent recommendations, one row per article URL (see "One fresh agent per article"). |
| `../ij/ij_review.csv` | The shared review file (in `<data root>/ij/`, not in the project's `ij/`): every decision and correction, by article URL, each stamped with reviewer and time. It is the permanent record; `ij import` adds to it. See "Sharing decisions between projects". |
| `ij_agency_candidates.csv`, `ij_review_queue.tsv`, `review/` | Rebuilt by `ij prepare`: candidates, the queue of articles that need a person, and the review page. |
| `ij_flock_matches.csv`, `ij_corrections.csv` | Rebuilt by `ij export`: the shareable output (see below). |
| `README.md` | For people who receive the data: where it came from and the schema of each file. It is not generated, so update its counts when the files are regenerated. |

### Sharing decisions between projects

Every project reads and writes the same review file, so an article reviewed for one project
is not reviewed again for another. A decision applies to a project like this:

- **Corrections** (article, incident and supplementary-source rows) apply to every project.
- **Accepted** and **rejected** associations apply to every project whose agency list has that
  agency. A row for an agency not on a project's list is ignored by that project, so it cannot
  hide that project's own agent recommendation.
- **Unmatched** means no agency on *this project's* list is the one in the article, so it
  applies only to the project that recorded it. The `notebooks` column holds the project's
  name (its data directory name, for example `novi`); `ij import` fills it in. A blank
  `notebooks` value applies to every project, and several names are separated by `;`.
  If someone later accepts a listed agency for the article, that acceptance wins.

`ij prepare` therefore queues an article again for a project only when nothing in the file
decides it for that project. When two rows accept the same agency for one article, `ij export`
writes the match once.

To set up a new project: save the IJ export and write `agencies.txt` in `<data-dir>/ij/`
(optionally copy in agent results), then run the three commands
above with `--data-dir <data-dir>`. By default `prepare` queues the articles whose
incidents have several candidate agencies, proposing "<location> PD" when it is the
only such candidate; `--status` queues other match statuses. `prepare` also queues
the articles whose agent recommendation is below `--min-agent-confidence` (default
0.90) or empty and that no person has decided, showing the agent's agency, confidence
and evidence. The same threshold decides which agent recommendations `export` accepts.

## The IJ export file

`ij_alpr_abuse.csv` is our own capture of the Institute for Justice's
database of ALPR abuse, made by parsing a saved copy of https://ij.org/the-ij-database-of-alpr-abuse/
(see "Refreshing the IJ source CSV") on the capture date given in the README. It is not an IJ download, and we do not change it:
corrections go in `ij_corrections.csv`. One row per incident.

| Column | Meaning |
| --- | --- |
| `incident_id` | IJ's incident ID; unique. The matches and corrections files join on it. |
| `source_title` | IJ's title for the entry, in the form "Location, ST – Month Year". It is not necessarily the article's headline. |
| `location` | The place IJ gives for the incident, a city or county name. |
| `state` | The state's full name. |
| `date_display` | The incident's date as IJ shows it, to the month. |
| `date_raw` | The same date as `YYYY-MM-DD` (IJ gives a month, so the day may be a placeholder). |
| `incident_type` | IJ's category: `Non Law-Enforcement Use`, `Stalking`, `Error` or `Other Misuse`. Blank for a few incidents. |
| `camera_vendor` | The vendor IJ names, mostly `Flock`; also `Unspecified`, `Vigilant`, `Guardian`, `Rekor` and `NDI`. |
| `summary` | IJ's one- or two-sentence description. |
| `original_source_url` | The news article IJ cites. IJ has no article ID, so this identifies the article; one URL can cover several incidents. |
| `latitude`, `longitude` | The coordinates IJ gives for the incident's location. |
| `quality_flags` | Checks raised when the page was captured, separated by `;`; blank when none. `title_date_differs_from_display_date`: the title's month or year disagrees with `date_display`. `date_after_saved_page_month`: the date is later than the month the page was saved. |
| `database_url` | The IJ page the row was scraped from; the same on every row. |

## Shared files: matches and corrections

`ij export` writes two CSV files for sharing the reviewed result. It overwrites them
each time. Neither copies IJ's incident data: a recipient starts from the IJ CSV and
joins on `incident_id`, which is unique per IJ incident. An article has no ID of its
own; it is identified by `original_source_url`, and one URL can cover several
incidents. Incidents with no accepted agency have no row in the matches file, so an
inner join skips them.

**Matches file**, one row per accepted incident and Flock agency:

| Column | Meaning |
| --- | --- |
| `incident_id` | IJ's incident ID; joins to the IJ CSV. |
| `flock_agency_name` | The Flock organization name, as on the agency list. |
| `agency_state`, `agency_key` | The agency's normalized key (state code and normalized name), for joining across spellings. |
| `decision_source` | `human` (a reviewer accepted it on the review page), `agent` (an agent recommendation at or above `--min-agent-confidence`, default 0.90) or `article` (the agency is named in `ARTICLE_CONFIRMED_AGENCIES` in `flock/misuse.py`). |
| `agent_confidence` | The agent's score for `agent` rows; blank otherwise. It is a triage score, not a calibrated probability. |
| `reviewer`, `reviewed_at` | The reviewer name and time recorded on the review page, for `human` rows; blank otherwise. |
| `notes` | The reviewer's notes for `human` rows, the agent's evidence for `agent` rows, or the article note for `article` rows. |

A human decision on a URL replaces any agent or article match for that URL. Only
agencies on the agency list are written. Agent matches have not been audited
against the agency-list rule above, so filter on `decision_source` to keep only
reviewed rows. The reviewer is whatever name was typed on the review page; check it
before sharing.

A human decision applies to every incident under that URL unless the agency row is
limited to some of them. When an article covers several incidents, each agency row
on the review page has an **Applies to incidents** checklist (all checked by
default); uncheck the incidents the agency does not concern. The choice is saved in
the review file's `applies_to_incidents` column (blank means every incident). Agent
and article matches are resolved per incident using the incident's state.

**Corrections file**, one row per corrected field, in long form:

| Column | Meaning |
| --- | --- |
| `scope` | `incident` for a correction to one incident, `article` for a correction to the article. |
| `incident_id` | The incident corrected (`incident` scope; blank for `article`). |
| `original_source_url` | The article URL, as in the IJ CSV. |
| `field` | `incident_type`, `date_display` or `summary` (incident scope); `source_title`, `source_url`, `note` or `supplementary_source` (article scope). |
| `original_value` | IJ's value for that field, for comparison; blank for `note` and `supplementary_source`. |
| `corrected_value` | Our value. For `supplementary_source` it is the extra source's URL; for `note` it is the note text. |
| `note` | The reason or supporting source recorded with the correction; for `supplementary_source`, the source's display text. |
| `reviewer`, `reviewed_at` | Who made the correction and when, as recorded on the review page. |

## Per-article prompt template

> You are reviewing one article about a reported ALPR misuse incident. Use only
> the supplied incident summary and metadata, Flock agency labels/keys and
> location-derived candidate department names, and
> (if needed) the linked article. First assess whether the summary supports one
> candidate. If it does not, fetch and read the article, then reassess. Return
> a match only to an agency in the supplied agency list. If the
> article names an agency outside that list, report the article as
> unmatched; never substitute a location candidate. Do not infer a department
> from location alone or force a match. Return structured fields:
> `reviewed_agency_matches` (list of `{agency_key, confidence, evidence}` records; empty means unmatched),
> `review_basis`, `review_evidence`, and `proposed_summary`. Name a department
> in `proposed_summary` only if the supplied evidence supports it. State
> uncertainty and whether article access failed. The result is a review
> recommendation, not a confirmed join.
