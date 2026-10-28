# Validation record

Completed for the five local full CSV inputs identified by SHA-256 in
`../exports/novi-analysis/source_manifest.tsv`.

- All 28 notebook code cells executed top-to-bottom with the project kernel;
  saved notebook has no error outputs.
- Six pytest tests passed: CSV quoting/identifier preservation, missing-file
  handling, normalized-header collision, Detroit midnight boundaries and masked
  cases, rejection of a multiplying reconciliation join, and event-detail parsing.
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
- Eight exported PNG figures were visually inspected together for labels,
  values, axes, missing marks and clipping. Full plots are saved at 180 DPI.
- HTML was successfully rendered from the executed notebook. Full notebook-page
  visual inspection was unavailable: browser inventory was empty and the native
  computer-use service failed to start. Inspect the saved notebook or its HTML
  copy locally for table layout at your preferred screen width.

Reproduce with the test and notebook execution commands in README.md. The notebook
contains the assertions and writes its runtime versions, execution time, query
text, source hashes and independent recount to the export directory.
