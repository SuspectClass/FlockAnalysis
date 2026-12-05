#!/usr/bin/env python3
"""Build the Novi report's IJ ALPR misuse inputs and review its default IJ queue.

This is the part of the misuse workflow that reads the Novi audit logs: it
matches IJ incidents to Flock agencies, applies agent recommendations and human
review decisions, and joins accepted matches to Novi's August search activity to
write ../data/derived/misuse_notebook_input.csv for the report notebook. The
default IJ review queue is built from those Novi tables, so its commands live
here too. Reviewing any other article batch is scripts/misuse_workflow.py.

See MISUSE_ARTICLE_REVIEW.md for the review procedure and CSV schemas.

  python scripts/novi_misuse_inputs.py candidates
  # Apply agent recommendations using the agent-confidence threshold.
  python scripts/novi_misuse_inputs.py apply-reviews --min-agent-confidence 0.90
  python scripts/novi_misuse_inputs.py prepare --agencies agencies.txt

Interactive review of the default IJ queue:
  python scripts/novi_misuse_inputs.py prepare-ij-review --agencies agencies.txt --review-dir review
  # Review the generated HTML page and export misuse_article_review-changes.csv.
  python scripts/novi_misuse_inputs.py import-ij-review --agencies agencies.txt \
      --review-dir review ~/Downloads/misuse_article_review-changes.csv

Neither review command executes the report notebook.
"""
from pathlib import Path
import argparse
import logging
import pandas as pd
import sys

CODE_DIR = Path(__file__).resolve().parents[1]

from flock.config import DATASET_FILES, DERIVED_DATA_DIR, EXPORTS_DIR, NOVI, TIMEZONE
from flock.db import get_db
from flock.misuse import (
    ARTICLE_RESULTS_FILE, MISUSE_MATCH_FILE, apply_article_reviews,
    build_match_file, prepare_analysis_exports,
)
from flock.article_review import ARTICLE_REVIEW_STORE, import_review_csv
from flock.rigor import prepare
from misuse_workflow import generate_page

IJ_REVIEW_QUEUE = EXPORTS_DIR / 'misuse_article_review.tsv'


def prepare_exports(agency_files, min_agent_confidence=0.90, import_agent_reviews=True):
    con = get_db(DATASET_FILES)
    try:
        prepare(con, start='2026-08-01', end='2026-08-28',
                timezone=TIMEZONE, novi_agency=NOVI)
        tables = prepare_analysis_exports(
            con, agency_files, import_agent_reviews=import_agent_reviews,
            min_agent_confidence=min_agent_confidence)
    finally:
        con.close()
    logging.getLogger(__name__).info(
        'Prepared %s misuse TSVs and notebook input %s',
        sum(name.startswith('misuse_') for name in tables),
        DERIVED_DATA_DIR / 'misuse_notebook_input.csv')


def run_all(agency_files, min_agent_confidence=0.90):
    candidates = build_match_file()
    logging.getLogger(__name__).info('Refreshed %s incident candidate rows: %s', f'{len(candidates):,}', MISUSE_MATCH_FILE)
    if ARTICLE_RESULTS_FILE.is_file():
        review_count = pd.read_csv(ARTICLE_RESULTS_FILE, usecols=['original_source_url']).original_source_url.nunique()
        updated = apply_article_reviews(min_agent_confidence=min_agent_confidence)
        accepted = updated.loc[updated.review_status.str.startswith('Accepted at agent confidence'), 'original_source_url'].nunique()
        logging.getLogger(__name__).info('Applied %s agent recommendations; accepted %s URLs at agent confidence >= %.0f%%.', f'{review_count:,}', f'{accepted:,}', min_agent_confidence * 100)
    else:
        logging.getLogger(__name__).info('No review results found at %s; skipping review import.', ARTICLE_RESULTS_FILE)
    prepare_exports(agency_files, import_agent_reviews=False)


def prepare_ij_review(agency_files, review_dir, min_agent_confidence=0.90):
    """Refresh the IJ review queue and generate its local page."""
    run_all(agency_files, min_agent_confidence)
    generate_page(agency_files, review_dir)
    review_page = Path(review_dir).expanduser().resolve() / 'misuse_article_review.html'
    print('Next: open this page in your browser, review the articles, then export your changes as a CSV.',
          file=sys.stderr, flush=True)
    print(review_page.as_uri(), file=sys.stderr, flush=True)


def import_ij_review(path, agency_files, review_dir):
    """Validate a review CSV, merge it into the IJ overrides store and rebuild the inputs."""
    result = import_review_csv(path, agency_files=agency_files, store_path=ARTICLE_REVIEW_STORE,
                               source_file=IJ_REVIEW_QUEUE)
    logging.getLogger(__name__).info(
        'Review CSV: %s changed records, %s unchanged, across %s articles.',
        result['imported'], result['unchanged'], result['articles'])
    logging.getLogger(__name__).info('Merged review decisions and corrections into %s', ARTICLE_REVIEW_STORE)
    try:
        prepare_exports(agency_files)
        generate_page(agency_files, review_dir)
    except Exception:
        logging.getLogger(__name__).exception(
            'The durable review store is safe at %s, but derived exports need regeneration. Retry with `poe prepare-ij-review`.',
            ARTICLE_REVIEW_STORE)
        raise
    logging.getLogger(__name__).info('Updated misuse notebook input and review page; rerun the notebook separately.')


def main():
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    parser = argparse.ArgumentParser(
        description='Prepare the IJ ALPR misuse-report candidate and analysis files used by the Novi notebook.',
        epilog='Interactive IJ review: poetry run poe prepare-ij-review, then poetry run poe import-ij-review path/to/review.csv . Details: MISUSE_ARTICLE_REVIEW.md.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)
    subparsers.add_parser('candidates', help='Generate/refresh the editable agency-candidate CSV; preserve existing decisions.')
    apply_parser = subparsers.add_parser('apply-reviews', help='Apply agent recommendations at the configured confidence threshold.')
    prepare_parser = subparsers.add_parser('prepare', help='Apply agent recommendations and rebuild the curated notebook CSV plus supporting exports.')
    all_parser = subparsers.add_parser('all', help='Refresh candidates, apply agent recommendations if present, and prepare notebook exports.')
    review_parser = subparsers.add_parser('prepare-ij-review', help='Refresh the IJ review data and generate its review page.')
    import_parser = subparsers.add_parser('import-ij-review', help='Validate and import a review CSV for the IJ queue.')
    import_parser.add_argument('file', type=Path, help='CSV downloaded from the review page.')
    for sub in (apply_parser, prepare_parser, all_parser, review_parser):
        sub.add_argument('--min-agent-confidence', type=float, default=0.90,
                         help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    for sub in (prepare_parser, all_parser, review_parser, import_parser):
        sub.add_argument('--agencies', type=Path, action='append', required=True, metavar='FILE',
                         help='Agency list: one Flock organization name per line, no header. Repeat for several files.')
    for sub in (review_parser, import_parser):
        sub.add_argument('--review-dir', type=Path, required=True, metavar='DIR',
                         help='Directory for the review page and queue CSV.')
    args = parser.parse_args()
    if args.command == 'candidates':
        result = build_match_file()
        logging.getLogger(__name__).info('Wrote %s incident rows to %s', f'{len(result):,}', MISUSE_MATCH_FILE)
        logging.getLogger(__name__).info('Edit matched_department only after verifying the report; model recommendations remain separate fields.')
    elif args.command == 'apply-reviews':
        review_count = pd.read_csv(ARTICLE_RESULTS_FILE, usecols=['original_source_url']).original_source_url.nunique()
        result = apply_article_reviews(min_agent_confidence=args.min_agent_confidence)
        accepted = result.loc[result.review_status.str.startswith('Accepted at agent confidence'), 'original_source_url'].nunique()
        logging.getLogger(__name__).info('Applied %s agent recommendations; accepted %s URLs at agent confidence >= %.0f%%.', f'{review_count:,}', f'{accepted:,}', args.min_agent_confidence * 100)
    elif args.command == 'prepare':
        prepare_exports(args.agencies, min_agent_confidence=args.min_agent_confidence)
    elif args.command == 'prepare-ij-review':
        prepare_ij_review(args.agencies, args.review_dir, min_agent_confidence=args.min_agent_confidence)
    elif args.command == 'import-ij-review':
        import_ij_review(args.file, args.agencies, args.review_dir)
    else:
        run_all(args.agencies, args.min_agent_confidence)


if __name__ == '__main__':
    main()
