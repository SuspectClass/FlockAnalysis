# Validation record

Completed for the five local audit CSV inputs identified by SHA-256 in
`../exports/novi-analysis/source_manifest.tsv`, the local ICE workbook, and the
IJ misuse-report source/agency-review CSV described below.

- All 81 notebook cells executed top-to-bottom with the project kernel;
  saved notebook has no error outputs.
- The existing six pytest tests passed before the misuse-report workflow was
  added; they have not been rerun after this change.
- Independent standard-library CSV/date parsing reproduced the main August
  counts: 832 Novi rows, 642,360 outside rows, 1,095 exact outside names, and
  104 outside immigration-substring rows.
- All 23 selected numeric document claims matched. This is not an audit of every
  qualitative, legal, governance, affiliation, or editorial claim in the document.
- Audit IDs are unique within each source; no exact duplicate audit rows,
  invalid audit timestamps, missing IDs, or unknown agency labels were found.
- Group totals reconcile for outside agencies/reasons and sharing directions.
- The ICE 287(g) workbook was read successfully (2,697 roster rows); its
  SHA-256 and filesystem capture mtime are recorded in the generated
  provenance table. Conservative state-aware name matching produced 156
  roster matches among 1,445 outward-sharing snapshot labels, 110,759 matched
  August 1–27 outside search rows, and 84 matched immigration-reason rows.
- Fuzzy agency candidates were exported for review and excluded from totals.
- `scripts/misuse_workflow.py` generated the editable
  `ij_alpr_abuse_agency_matches.csv` with 297 unique incident IDs and 119
  location-based department candidates. The full article queue contains 243
  unique URLs: 3 separately human-confirmed, 97 candidate URLs reviewed by
  one fresh `gpt-6-luna (low)` agent each, and 143 URLs without location
  candidates retained for manual search. Among the 97 agent recommendations,
  76 names align with a location candidate, 20 recommend an agency outside
  that candidate list, and 1 is unresolved. Under the current provisional
  0.90 agent-confidence threshold, 91 recommendations are accepted in the
  analysis: 73 align with location candidates and 18 fall outside them. The 97 results comprise 49
  article-text reviews, 36 where the supplied URL was unavailable, 11
  summary-only matches, and 1 unresolved case. The six recommendations below
  threshold or unresolved remain unconfirmed. Agent confidence is not
  calibrated; this temporary acceptance rule may be revisited. The accepted
  department is recorded in `matched_department`, the field used for agency
  joins.
- The three reviewed stories identify Pinellas County Sheriff's Office,
  Brunswick County Sheriff's Office, and Brevard County Sheriff's Office:
  [Pinellas coverage](https://www.tampabay28.com/news/region-pinellas/pinellas-sheriff-acknowledges-gaps-in-flock-style-camera-oversight-after-deputys-arrest),
  [Brunswick coverage](https://www.wect.com/2026/09/01/brunswick-co-sheriffs-office-employee-resigns-amid-investigation-into-flock-system-misuse/),
  and [Brevard coverage](https://www.clickorlando.com/news/investigators/2026/08/20/brevard-deputy-of-the-year-quits-after-egregious-misconduct-exposed/).
- The independent misuse/sharing-snapshot linkage found 46 of 79 accepted
  incident agencies in the October 5 snapshot (33 were absent). Those 46
  snapshot agencies account for 61 incident records and 140,966 August outside
  network-audit rows, counted once per agency. All 46 are in the outward-sharing
  group; 10 are also in the incoming-sharing group. The match uses normalized
  state and agency names, and does not establish the relationship existed on an
  incident date or that the audit searches were connected to reported incidents.
- Eight exported PNG figures were visually inspected together for labels,
  values, axes, missing marks and clipping. Full plots are saved at 180 DPI.
- HTML was successfully rendered from the executed notebook. Full notebook-page
  visual inspection was unavailable: browser inventory was empty and the native
  computer-use service failed to start. Inspect the saved notebook or its HTML
  copy locally for table layout at your preferred screen width.

Regenerate misuse inputs and prepared tables with
`.venv/bin/python scripts/misuse_workflow.py all` from `code/`, then reproduce
the notebook with the command in README.md. The
notebook writes runtime versions, execution time, query text, source hashes and
independent recount to the export directory.
