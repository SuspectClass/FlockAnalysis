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

The script `scripts/novi_misuse_inputs.py` owns candidate generation, review-result
validation/import, analysis-table preparation, and misuse exports for the Novi
report. The notebook reads the IJ export, `ij_flock_matches.csv` and
`ij_corrections.csv` from `../data/novi/ij/` (see "Shared files" below for how
the last two are written). Candidate lists, recommendations, and review
history remain outside the notebook. See `EXPORTS.md` for output purposes.
The script `scripts/misuse_workflow.py` reviews any other article batch (see
below) and does not read the Novi logs.

From `code/`, use these two commands for the article-review phase of the default
IJ queue:

```bash
poetry run poe prepare-ij-review --agencies path/to/agencies.txt --review-dir path/to/review
poetry run poe import-ij-review --agencies path/to/agencies.txt --review-dir path/to/review \
  "$HOME/Downloads/misuse_article_review-changes.csv"
```

`--review-dir` is required: the page, the queue CSV and any non-IJ batch store
are written there. The first command refreshes the IJ review data and generates
the local page. The second
validates the downloaded CSV, applies its decisions and corrections, and
refreshes the review data and page. The report notebook is not run as part of
these review commands; run the standard report workflow when you are ready to
update the report.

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
   `--store path/to/project-data/ij/ij_article_review_overrides.csv` to both prepare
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

Open `misuse_article_review.html` in the `--review-dir` in a browser. The default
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
import command above validates the complete file, merges it into
`../data/novi/ij/ij_article_review_overrides.csv`, and rebuilds the review exports.
Regenerate the notebook's matches and corrections files afterward (see "Shared
files"). The overrides file is the durable source of truth;
imports create a backup under `code/tmp/article-review-backups/`. The notebook
is not executed automatically. Rerun the standard report workflow after import
to update the report.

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

Save one row per article URL in
`../exports/novi-analysis/ij_alpr_abuse_article_review_results.csv`. Include the
incident IDs and input context so every recommendation can be traced to the
IJ record and candidate list. The current file contains all 97 completed
candidate-URL reviews.

`misuse_article_review.tsv` is a generated agent-recommendation summary, not the human decision form. Use the local multi-agency review page described above, then export its CSV and import it with `poetry run poe import-ij-review`.
Keep `review_confidence` as the agent's score; human reviewers make a categorical
decision and record their name and optional notes in the browser page.

For the current provisional analysis, recommendations with agent
`review_confidence` of 0.90 or higher are accepted automatically. Run this to
apply that rule and refresh the analysis tables:

```bash
.venv/bin/python scripts/novi_misuse_inputs.py prepare --agencies path/to/agencies.txt --min-agent-confidence 0.90
```

The lower-level `apply-reviews` command applies agent recommendations using
the agent-confidence threshold. For current human decisions, use the browser
page and `poetry run poe import-ij-review`. Imported article association snapshots
override agent acceptance for those URLs: an accepted row enters the notebook
input when it has a key on the agency list and a reviewer name.
Confidence is not required for a human decision. Pending, rejected, and
unmatched rows do not fall through to automatic agent acceptance.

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
- Import human decisions with `poetry run poe import-ij-review path/to/review.csv`; it
  validates the export and rebuilds the notebook input and review page. Then
  rerun the standard report workflow and inspect the prepared joined results
  before reporting counts. Distinguish agent recommendations from human
  decisions in any findings.

## Building a project's IJ data directory

Each project keeps all of its IJ work in `<data-dir>/ij/` (for example `../data/michigan/ij/`),
so the data directory is standalone. The scripts take the directory as `--data-dir`.

| File in `<data-dir>/ij/` | What it is |
| --- | --- |
| `ij_alpr_abuse_all_<date>.csv` | The IJ database export; exactly one per directory. It is screen-scraped from https://ij.org/the-ij-database-of-alpr-abuse/, and the date in the name is the capture date. |
| `ij_article_review_overrides.csv` | The review store: every decision and correction, by article URL. It is the durable source for everything below. |
| `ij_alpr_abuse_article_review_results.csv` | Agent recommendations, one row per article URL (optional; see "One fresh agent per article"). |
| `ij_agency_candidates.csv`, `ij_ambiguous_review.tsv` | Staging files from steps 3 and 4. |
| `review/` | The review page, its queue, and any batch store the page wrote. |
| `ij_flock_matches.csv`, `ij_corrections.csv` | The shareable output (see "Shared files" below). |
| `README.md` | For people who receive the data: where it came from and the schema of each file. It is not generated, so update its counts when the files are regenerated. |

To build it, from `code/` (shown for `../data/michigan`):

1. Save the IJ export as `ij/ij_alpr_abuse_all_<date>.csv`. Start the review store by copying another
   project's `ij_article_review_overrides.csv` to reuse its decisions, or leave it out to start empty.
2. Write the agency list: one Flock organization name per line, no header. For Michigan it is every
   organization that shares outward in the two sharing exports.
3. Find candidate agencies by location (existing outputs are not overwritten):

   ```bash
   poetry run python scripts/michigan_ij_csv.py --data-dir ../data/michigan \
     --agencies ../data/michigan/agencies.txt --output ../data/michigan/ij/ij_agency_candidates.csv
   ```

4. Queue the articles that need a person. By default these are the articles whose incidents have
   several candidate agencies:

   ```bash
   poetry run python scripts/michigan_review_tsv.py --data-dir ../data/michigan \
     --candidates ../data/michigan/ij/ij_agency_candidates.csv \
     --output ../data/michigan/ij/ij_ambiguous_review.tsv
   ```

5. Review them on the page, saving decisions to the project's review store. Use the same `--store` on
   `import-article-review` after exporting the page's CSV:

   ```bash
   poetry run poe prepare-article-review --agencies ../data/michigan/agencies.txt \
     --input ../data/michigan/ij/ij_ambiguous_review.tsv --review-name michigan \
     --review-dir ../data/michigan/ij/review \
     --store ../data/michigan/ij/ij_article_review_overrides.csv
   ```

6. Optionally add agent recommendations for the remaining articles, saved as
   `ij/ij_alpr_abuse_article_review_results.csv`. The export takes them with `--agent-results`.
7. Write the shareable files with `scripts/ij_flock_export.py` (next section), into `ij/`.

## Shared files: matches and corrections

`scripts/ij_flock_export.py` writes two CSV files for sharing the reviewed result.
Neither copies IJ's incident data: a recipient starts from the IJ CSV and joins on
`incident_id`, which is unique per IJ incident. An article has no ID of its own;
it is identified by `original_source_url`, and one URL can cover several incidents.
Incidents with no accepted agency have no row in the matches file, so an inner join
skips them. Run it from `code/`:

```bash
poetry run python scripts/ij_flock_export.py --data-dir path/to/project-data \
  --agencies path/to/agencies.txt [--agent-results path/to/article_review_results.csv] \
  --correction-reviewer reviewer@example.com \
  --matches-output ij_flock_matches.csv --corrections-output ij_corrections.csv
```

`--data-dir` is the project's data directory. Each project keeps its own copy of the
IJ files in its `ij/` subdirectory: the saved export `ij/ij_alpr_abuse_all_<date>.csv`
(exactly one) and the review store `ij/ij_article_review_overrides.csv`. The same
flag locates them for `michigan_ij_csv.py` and `michigan_review_tsv.py`. Output
files are never overwritten.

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
reviewed rows. The reviewer is whatever identifier was typed on the review page;
check it before sharing.

An article decision applies to every incident under that URL, so an article that
covers incidents with different agencies in the same state can produce a pairing
that no reviewer chose. Agent and article matches are resolved per incident using
the incident's state, which avoids this across states.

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
| `reviewer`, `reviewed_at` | Who made the correction and when. The review page does not store these for corrections, so the export stamps every row with `--correction-reviewer` and the time the export ran; it is not the time the correction was made. |

The Novi report reads its copies from `../data/novi/ij/`. The agency list is every
organization in the sharing snapshot that shares outward, and the agent results file
is kept beside the other IJ files. Regenerate both files after review decisions
change (move the previous ones aside first, since existing outputs are not
overwritten):

```bash
poetry run python scripts/ij_flock_export.py --data-dir ../data/novi \
  --agencies <(python3 -c "import csv,sys; [print(r['Organization Name']) for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig')) if r[\"Networks I'm Sharing\"].strip()]" ../data/novi/SharedNetworks_2026_October_5.csv) \
  --agent-results ../data/novi/ij/ij_alpr_abuse_article_review_results.csv \
  --correction-reviewer reviewer@example.com \
  --matches-output ../data/novi/ij/ij_flock_matches.csv \
  --corrections-output ../data/novi/ij/ij_corrections.csv
```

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
