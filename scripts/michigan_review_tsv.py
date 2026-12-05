#!/usr/bin/env python3
"""Build an article-review TSV from the IJ agency-candidates CSV.

Reads the CSV written by michigan_ij_csv.py and writes one row per article URL
in the layout the article-review page expects. The agencies proposed for each
incident go in reviewed_department, so each becomes a pending association row to
accept or reject. Every candidate stays listed in candidate_names. When exactly
one candidate is "<location> PD", only that one is proposed: a city location
usually means the city police department, not the county sheriff or a campus,
airport or specialty unit that shares its name.

  poetry run python scripts/michigan_review_tsv.py --data-dir ../data/michigan \\
      --candidates ../data/michigan/ij/ij_agency_candidates.csv \\
      --output ../data/michigan/ij/ij_ambiguous_review.tsv
  poetry run poe prepare-article-review --agencies ../data/michigan/agencies.txt \\
      --input ../data/michigan/ij/ij_ambiguous_review.tsv --review-name michigan \\
      --review-dir ../data/michigan/ij/review \\
      --store ../data/michigan/ij/ij_article_review_overrides.csv
  (use the same --store with import-article-review)
"""
from pathlib import Path
import argparse
import csv
import sys

import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR))

from flock.agreements import identity
from flock.ij_data import ij_incidents_file
from flock.misuse import load_misuse

DEFAULT_STATUSES = ['Ambiguous location candidates']
COLUMNS = [
    'original_source_url', 'source_title', 'incident_ids', 'locations', 'candidate_names',
    'summaries', 'reviewed_department', 'review_confidence', 'review_evidence',
]


def _joined(values):
    return ' | '.join(sorted({str(v) for v in values if str(v).strip()}))


def proposed_agencies(incident_rows):
    """Return the agency names to propose for one incident's candidate rows."""
    first = incident_rows.iloc[0]
    location_key = identity(first.location, first.state)[1]
    plain = incident_rows[incident_rows.agency_key == f'{location_key} pd']
    return list(plain.agency_name if len(plain) == 1 else incident_rows.agency_name)


def build_review_rows(candidates, summaries_by_incident, statuses):
    """Return one review row per article URL that has an incident with a selected status."""
    selected = candidates[candidates.match_status.isin(statuses) & candidates.agency_name.notna()
                          & candidates.agency_name.ne('')]
    rows = []
    for url, group in selected.groupby('original_source_url', sort=True):
        incidents = sorted({str(i) for i in group.incident_id})
        proposed = _joined(name for _, incident in group.groupby('incident_id')
                           for name in proposed_agencies(incident))
        rows.append(dict(
            original_source_url=url, source_title=group.source_title.iloc[0],
            incident_ids=' | '.join(incidents), locations=_joined(group.location),
            candidate_names=_joined(group.agency_name),
            summaries=_joined(summaries_by_incident.get(i, '') for i in incidents),
            reviewed_department=proposed, review_confidence='', review_evidence=''))
    return pd.DataFrame(rows, columns=COLUMNS)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data-dir', type=Path, required=True, metavar='DIR',
                        help='Project data directory holding ij/ij_alpr_abuse_all_<date>.csv.')
    parser.add_argument('--candidates', type=Path, required=True, help='CSV from michigan_ij_csv.py.')
    parser.add_argument('--output', type=Path, required=True, help='TSV to write; an existing file is not overwritten.')
    parser.add_argument('--status', action='append', dest='statuses',
                        help=f'match_status to include; repeatable (default: {DEFAULT_STATUSES[0]!r}).')
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f'{args.output} already exists; choose a new path.')
    candidates = pd.read_csv(args.candidates, encoding='utf-8-sig', dtype=str, keep_default_na=False)
    reports, _ = load_misuse(ij_incidents_file(args.data_dir))
    summaries = dict(zip(reports.incident_id.astype(str), reports.summary.fillna('')))
    result = build_review_rows(candidates, summaries, args.statuses or DEFAULT_STATUSES)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, sep='\t', index=False, encoding='utf-8-sig', quoting=csv.QUOTE_MINIMAL)
    print(f'Wrote {len(result)} articles to {args.output}')


if __name__ == '__main__':
    main()
