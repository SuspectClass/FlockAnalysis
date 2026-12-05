#!/usr/bin/env python3
"""Write a CSV linking IJ ALPR-abuse incidents to Flock agencies.

One row per (incident, candidate Flock organization). Candidates are the names
in the agency list file(s): one Flock organization name per line, no header (read
as TSV, so commas need no quoting). Filter or combine lists
outside this script, for example with process substitution. The 287(g) roster
and the audit exports are not used. Existing human decisions from
the data directory's ij/ij_article_review_overrides.csv are attached by article URL and agency key.

  poetry run python scripts/michigan_ij_csv.py --data-dir ../data/michigan \\
      --agencies ../data/michigan/agencies.txt \\
      --output ../data/michigan/ij/ij_agency_candidates.csv
  poetry run python scripts/michigan_ij_csv.py --data-dir ../data/michigan \\
      --agencies <(python3 -c "import csv,sys; [print(r['org_name']) for r in csv.DictReader(open(sys.argv[1])) if r['direction'] != 'in']" \\
                   ../data/michigan/fraser_sharing_orgs.csv) \\
      --output ../data/michigan/ij/ij_agency_candidates.csv
"""
from pathlib import Path
import argparse
import sys

import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR))

from flock.agency_sources import load_agency_names
from flock.agreements import identity
from flock.article_review import load_review_overrides, normalize_decision
from flock.ij_data import ij_incidents_file, ij_review_store
from flock.misuse import load_misuse, match_locations

COLUMNS = [
    'incident_id', 'original_source_url', 'source_title', 'location', 'state', 'incident_type',
    'date_display', 'agency_name', 'agency_state', 'agency_key', 'match_status',
    'match_score', 'human_decision', 'human_reviewer',
]


def build_candidates(reports, agency_files, store_path):
    """Return one row per incident and candidate Flock organization."""
    names = load_agency_names(agency_files)
    no_roster = pd.DataFrame(columns=['state_code', 'LAW ENFORCEMENT AGENCY', 'agency_key'])
    matches = match_locations(reports, no_roster, names)
    frame = reports.merge(matches, on='incident_id', validate='one_to_one')
    decisions = {}
    for url, groups in load_review_overrides(store_path).items():
        for row in groups.get('association', []):
            decision, _ = normalize_decision(row.get('human_decision'), row.get('human_notes'))
            decisions[(url, row.get('agency_key', ''))] = (decision, row.get('human_reviewer', ''))
    rows = []
    for rec in frame.itertuples(index=False):
        candidates = rec.candidate_names.split(' | ') if isinstance(rec.candidate_names, str) else []
        for name in candidates or ['']:
            state, key = identity(name, None) if name else ('', '')
            decision, reviewer = decisions.get((rec.original_source_url, f'{state}|{key}'), ('', ''))
            rows.append(dict(
                incident_id=rec.incident_id, original_source_url=rec.original_source_url,
                source_title=rec.source_title, location=rec.location, state=rec.state,
                incident_type=rec.incident_type, date_display=rec.date_display,
                agency_name=name, agency_state=state, agency_key=key,
                match_status=rec.match_status, match_score=rec.match_score,
                human_decision=decision, human_reviewer=reviewer))
    return pd.DataFrame(rows, columns=COLUMNS)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data-dir', type=Path, required=True, metavar='DIR',
                        help='Project data directory holding ij/ij_alpr_abuse_all_<date>.csv and the review store.')
    parser.add_argument('--agencies', type=Path, action='append', required=True, metavar='FILE',
                        help='Agency list: one Flock organization name per line, no header. Repeat for several files.')
    parser.add_argument('--output', type=Path, required=True, help='CSV to write; an existing file is not overwritten.')
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f'{args.output} already exists; choose a new path.')
    reports, _ = load_misuse(ij_incidents_file(args.data_dir))
    result = build_candidates(reports, args.agencies, ij_review_store(args.data_dir))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False, encoding='utf-8-sig')
    matched = result[result.agency_name != '']
    print(f'Wrote {len(result):,} rows for {result.incident_id.nunique():,} incidents '
          f'({matched.incident_id.nunique():,} with a candidate agency) to {args.output}')


if __name__ == '__main__':
    main()
