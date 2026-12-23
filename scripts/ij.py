#!/usr/bin/env python3
"""Review IJ ALPR-abuse incidents against a project's Flock agency list.

Every project keeps its IJ work in <data-dir>/ij/ (see flock/ij_data.py for the files).
The same three commands serve every project; only --data-dir changes.

  poetry run poe ij prepare --data-dir ../data/michigan
      Find candidate agencies, queue the articles that need a person, build the review page.
  # Review the page in a browser, then click "Export changed rows CSV".
  poetry run poe ij import --data-dir ../data/michigan ~/Downloads/<name>-changes.csv
      Merge the exported decisions into ij_review.csv and refresh the page.
  poetry run poe ij export --data-dir ../data/michigan
      Write ij_flock_matches.csv and ij_corrections.csv for sharing and for the reports.

See MISUSE_ARTICLE_REVIEW.md for the procedure and file schemas.
"""
from pathlib import Path
import argparse
import csv
import logging
import sys

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR))

import pandas as pd

from flock.article_review import import_review_csv, load_review_overrides
from flock.ij_data import REVIEW_NAME, IjPaths
from flock.ij_export import build_exports
from flock.ij_prepare import (DEFAULT_STATUSES, build_agent_review_queue, build_candidates, build_review_queue,
                              build_scope_review_queue)
from flock.misuse import load_ij_misuse_incidents
from scripts.misuse_workflow import generate_page

log = logging.getLogger('ij')


def prepare(data_dir, statuses=None, min_agent_confidence=0.90):
    paths = IjPaths(data_dir)
    reports = load_ij_misuse_incidents(paths.incidents)
    candidates = build_candidates(reports, [paths.agencies], paths.review_file, paths.notebook)
    candidates.to_csv(paths.candidates, index=False, encoding='utf-8-sig')
    summaries = dict(zip(reports.incident_id.astype(str), reports.summary.fillna('')))
    queue = build_review_queue(candidates, summaries, statuses or DEFAULT_STATUSES)
    if paths.agent_results.is_file():
        agent_results = pd.read_csv(paths.agent_results, encoding='utf-8-sig', dtype=str).fillna('')
        decided = {url for url, groups in load_review_overrides(
            paths.review_file, notebook=paths.notebook, agency_files=[paths.agencies]).items() if 'association' in groups}
        weak = build_agent_review_queue(candidates, summaries, agent_results, [paths.agencies], decided,
                                        min_agent_confidence)
        queue = pd.concat([queue, weak[~weak.original_source_url.isin(queue.original_source_url)]],
                          ignore_index=True)
    scope = build_scope_review_queue(candidates, summaries, paths.review_file, paths.notebook, [paths.agencies])
    queue = pd.concat([queue, scope[~scope.original_source_url.isin(queue.original_source_url)]], ignore_index=True)
    queue.to_csv(paths.queue, sep='\t', index=False, encoding='utf-8-sig', quoting=csv.QUOTE_MINIMAL)
    log.info('%s incidents, %s candidate rows; %s articles queued for review.',
             candidates.incident_id.nunique(), len(candidates), len(queue))
    generate_page([paths.agencies], paths.review_dir, paths.queue, REVIEW_NAME, paths.review_file,
                  notebook=paths.notebook)
    print('Next: open this page in your browser, review the articles, then export your changes as a CSV.',
          file=sys.stderr, flush=True)
    print((paths.review_dir.resolve() / f'{REVIEW_NAME}.html').as_uri(), file=sys.stderr, flush=True)


def import_changes(data_dir, changes_csv):
    paths = IjPaths(data_dir)
    result = import_review_csv(changes_csv, agency_files=[paths.agencies],
                               store_path=paths.review_file, source_file=paths.queue,
                               notebook=paths.notebook)
    log.info('Review CSV: %s changed records, %s unchanged, across %s articles.',
             result['imported'], result['unchanged'], result['articles'])
    log.info('Merged into %s', paths.review_file)
    generate_page([paths.agencies], paths.review_dir, paths.queue, REVIEW_NAME, paths.review_file,
                  notebook=paths.notebook)


def export(data_dir, min_agent_confidence=0.90):
    paths = IjPaths(data_dir)
    reports = load_ij_misuse_incidents(paths.incidents)
    agent_results = paths.agent_results if paths.agent_results.is_file() else None
    matches, corrections = build_exports(reports, [paths.agencies], paths.review_file,
                                         agent_results, min_agent_confidence, paths.notebook)
    matches.to_csv(paths.matches, index=False, encoding='utf-8-sig')
    corrections.to_csv(paths.corrections, index=False, encoding='utf-8-sig')
    print(f'Wrote {len(matches)} matches ({matches.incident_id.nunique()} incidents, '
          f'{matches.flock_agency_name.nunique()} agencies) to {paths.matches}')
    print(f'Wrote {len(corrections)} corrections to {paths.corrections}')


def main():
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    for name, text in (('prepare', 'Find candidates, queue articles, build the review page.'),
                       ('import', 'Merge a downloaded changes CSV into the review file.'),
                       ('export', 'Write the shareable matches and corrections files.')):
        sub = commands.add_parser(name, help=text, description=text)
        sub.add_argument('--data-dir', type=Path, required=True, metavar='DIR',
                         help='Project data directory; its ij/ subdirectory holds all IJ files.')
        if name == 'prepare':
            sub.add_argument('--status', action='append', dest='statuses', metavar='STATUS',
                             help=f'match_status to queue; repeatable (default: {DEFAULT_STATUSES[0]!r}).')
        if name in ('prepare', 'export'):
            sub.add_argument('--min-agent-confidence', type=float, default=0.90,
                             help='Agent confidence (0 to 1) needed to accept a recommendation without review '
                                  '(default: 0.90). Weaker ones are queued by prepare.')
        if name == 'import':
            sub.add_argument('file', type=Path, help='CSV downloaded from the review page.')
    args = parser.parse_args()
    if args.command == 'prepare':
        prepare(args.data_dir, args.statuses, args.min_agent_confidence)
    elif args.command == 'import':
        import_changes(args.data_dir, args.file)
    else:
        export(args.data_dir, args.min_agent_confidence)


if __name__ == '__main__':
    main()
