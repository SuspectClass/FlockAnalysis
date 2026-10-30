# IJ misuse article review procedure

This is the repeatable workflow for reviewing IJ ALPR misuse reports that have
a location-based department candidate but no confirmed department. It was run
for the current 97-URL candidate queue. Future reviews are entered in the
generated article-review TSV and imported into the durable result CSV.

The script `scripts/misuse_workflow.py` owns candidate generation, review-result
validation/import, analysis-table preparation, and misuse exports. It produces
`../exports/novi-analysis/misuse_notebook_input.csv`, the one misuse-specific
file consumed by the notebook. Candidate lists, recommendations, and review
history remain outside the notebook. See `EXPORTS.md` for output purposes.

Run `.venv/bin/python scripts/misuse_workflow.py --help` from `code/` for the
command reference. The normal end-to-end refresh is:

```bash
.venv/bin/python scripts/misuse_workflow.py all
```

That refreshes the candidate CSV while preserving decisions, imports human
review fields from the review TSV, and writes `misuse_notebook_input.csv` plus
the supporting review and reproducibility exports.
For separate steps, use `candidates`, `apply-reviews`, or `prepare`.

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

1. Give the agent the incident summary and metadata, candidate department
   names, and source URL. Ask it to compare the summary with the candidates and
   return the most likely department, confidence, and concise supporting
   evidence. It may return “no reliable match.”
2. If the summary alone does not support a clear match, have that same
   article-specific agent fetch and inspect the linked article, then make the
   comparison again. Record whether the conclusion used the summary alone or
   the article text. If the article cannot be accessed, record that and do not
   imply that the article was reviewed.
3. Ask for a proposed incident-summary rewrite that names the department only
   when the evidence supports that identification. Otherwise leave the
   department unnamed and explain what is unresolved.
4. Save the result before moving to the next URL. This makes each article an
   independent, recoverable unit of work.

## Save and apply the results

Save one row per article URL in
`../exports/novi-analysis/ij_alpr_abuse_article_review_results.csv`. Include the
incident IDs and input context so every recommendation can be traced to the
IJ record and candidate list. The current file contains all 97 completed
candidate-URL reviews.

The generated `misuse_article_review.tsv` is the human-review surface. Import
it in Excel with UTF-8 encoding and Tab as the delimiter, then fill
`human_reviewer` and `human_confidence` for recommendations you have checked.
Human confidence is a score from 0 to 1 in the recommended department. For
example, enter `sgifford` and `0.95` after a spot-check and acceptance. Keep
the original `review_confidence` as the agent's score. Save the edited file as
the same tab-delimited TSV, preserving its filename and headers.

For the current provisional analysis, recommendations with agent
`review_confidence` of 0.90 or higher are accepted automatically. Run this to
apply that rule and refresh the analysis tables:

```bash
.venv/bin/python scripts/misuse_workflow.py prepare --min-agent-confidence 0.90
```

The script checks URL uniqueness and confidence bounds, imports both human
fields into the durable results and candidate CSVs, and sets `matched_department`
to `reviewed_department` when either agent confidence meets
`--min-agent-confidence` (default 0.90) or a named human reviewer meets
`--min-human-confidence` (default 0.90). Below-threshold, unresolved, and
blank recommendations remain unconfirmed. The script backs up the candidate
CSV before applying changes. The refreshed TSV shows agent confidence, human
review fields, and acceptance status. Agent confidence is a triage score, not a
calibrated probability; the current automatic acceptance rule is provisional.

## Required result fields

The per-URL results CSV and generated agency-match CSV should carry the
following review fields, keyed by `original_source_url` (and retain incident
IDs so each result can be traced):

- `review_confidence`: numeric confidence from 0 to 1 for the proposed
  department, blank when there is no reliable match.
- `reviewed_department`: the agent's proposed department name, or blank when
  unresolved. Under the current provisional threshold, a recommendation at or
  above `--min-agent-confidence` is copied into `matched_department`.
- `review_evidence`: short explanation tied to details in the summary or
  article, including the article URL or relevant passage/location.
- `review_basis`: `summary`, `article`, `article unavailable`, or
  `unresolved`.
- `proposed_summary`: proposed clearer summary, naming a department only when
  supported by the review.
- `agent_model`: record `gpt-6-luna (low)` for traceability.
- `review_candidate_check`: `candidate`, `outside candidates`, or
  `unresolved`, so a proposed name beyond the location-derived candidate list
  is visibly flagged for human review.
- `review_scope_note`: any incident-specific limitation, such as an article
  supporting only one of several records grouped under the same URL.
- `human_reviewer`: reviewer name or identifier entered after checking the
  recommendation.
- `human_confidence`: the reviewer's 0–1 confidence in the recommended
  department. Values at or above `--min-human-confidence` qualify the
  recommendation even when agent confidence is lower.

Use confidence consistently: 0.90–1.00 = strong direct support; 0.70–0.89 =
likely but with a material ambiguity; below 0.70 = weak or unresolved. Treat
these as triage labels, not calibrated probabilities. Do not force a department
match simply because the candidate list contains one.

## Review and incorporation

- Preserve the raw incident fields and candidate list. Store model suggestions
  separately; do not overwrite source summaries. Current analysis accepts the
  configured high-confidence recommendations provisionally.
- Compare each proposed department to the candidate list and agency roster.
  Flag a proposed name outside the candidates for human review rather than
  silently adding it as a match.
- Inspect ambiguous, low-confidence, inaccessible, and out-of-candidate
  results manually. Record the human reviewer and confidence in the article
  review TSV when appropriate. Threshold-qualified recommendations are
  promoted to `matched_department`, which the notebook uses for agency-level
  joins; these automatic acceptances can be revisited later. The temporary
  agent threshold also accepts some departments outside the location candidate
  list; those rows remain flagged in `review_candidate_check`.
- After review, check that each input URL has exactly one result,
  no article was inadvertently skipped or duplicated, all confidence values
  are in range, and unresolved results remain blank rather than guessed.
- Run `.venv/bin/python scripts/misuse_workflow.py prepare`, then rerun the
  notebook. Inspect the prepared joined results before reporting counts.
  Distinguish agent recommendations from confirmed matches in any findings.

## Per-article prompt template

> You are reviewing one article about a reported ALPR misuse incident. Use only
> the supplied incident summary and metadata, candidate department names, and
> (if needed) the linked article. First assess whether the summary supports one
> candidate. If it does not, fetch and read the article, then reassess. Do not
> infer a department from location alone or force a match. Return structured
> fields: `reviewed_department` (or blank), `review_confidence` (0–1 or blank),
> `review_basis`, `review_evidence`, and `proposed_summary`. Name a department
> in `proposed_summary` only if the supplied evidence supports it. State
> uncertainty and whether article access failed. The result is a review
> recommendation, not a confirmed join.
