#!/usr/bin/env python3
"""Run the IJ ALPR misuse-report matching, review, and export workflow.

See MISUSE_ARTICLE_REVIEW.md for the repeatable per-article review procedure,
input/result CSV schemas, and rules separating recommendations from confirmed
agency matches.

The interactive article-review sequence from code/ is:
  make prepare-article-review
  # Review the generated HTML page and export article-review-changes.csv.
  make import-article-review FILE="$HOME/Downloads/article-review-changes.csv"

The lower-level data workflow is also available:
  .venv/bin/python scripts/misuse_workflow.py candidates
  # Apply agent recommendations using the agent-confidence threshold.
  .venv/bin/python scripts/misuse_workflow.py apply-reviews --min-agent-confidence 0.90
  .venv/bin/python scripts/misuse_workflow.py prepare

The Make targets `prepare-article-review` and `import-article-review` refresh
the browser page and apply exported decisions. Neither command executes the
report notebook.
"""
from pathlib import Path
import argparse
import logging
import pandas as pd
import subprocess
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


def prepare_exports(min_agent_confidence=0.90, import_agent_reviews=True):
    con = get_db(DATASET_FILES)
    try:
        prepare(con, start='2026-08-01', end='2026-08-28',
                timezone=TIMEZONE, novi_agency=NOVI)
        tables = prepare_analysis_exports(
            con, import_agent_reviews=import_agent_reviews,
            min_agent_confidence=min_agent_confidence)
    finally:
        con.close()
    logging.getLogger(__name__).info(
        'Prepared %s misuse TSVs and notebook input %s',
        sum(name.startswith('misuse_') for name in tables),
        DERIVED_DATA_DIR / 'misuse_notebook_input.csv')


def run_all(min_agent_confidence=0.90):
    candidates = build_match_file()
    logging.getLogger(__name__).info('Refreshed %s incident candidate rows: %s', f'{len(candidates):,}', MISUSE_MATCH_FILE)
    if ARTICLE_RESULTS_FILE.is_file():
        review_count = pd.read_csv(ARTICLE_RESULTS_FILE, usecols=['original_source_url']).original_source_url.nunique()
        updated = apply_article_reviews(min_agent_confidence=min_agent_confidence)
        accepted = updated.loc[updated.review_status.str.startswith('Accepted at agent confidence'), 'original_source_url'].nunique()
        logging.getLogger(__name__).info('Applied %s agent recommendations; accepted %s URLs at agent confidence >= %.0f%%.', f'{review_count:,}', f'{accepted:,}', min_agent_confidence * 100)
    else:
        logging.getLogger(__name__).info('No review results found at %s; skipping review import.', ARTICLE_RESULTS_FILE)
    prepare_exports(import_agent_reviews=False)


def prepare_article_review(min_agent_confidence=0.90):
    """Refresh the review context and generate the standalone review page."""
    run_all(min_agent_confidence)
    subprocess.run(
        [sys.executable, str(CODE_DIR / 'scripts' / 'generate_article_review_page.py')],
        check=True,
    )
    review_page = EXPORTS_DIR / 'article-agency-review.html'
    print('Next: open this page in your browser, review the articles, then export your changes as a CSV.',
          file=sys.stderr, flush=True)
    print(review_page.as_uri(), file=sys.stderr, flush=True)


def import_article_review(path):
    result = import_review_csv(path)
    logging.getLogger(__name__).info(
        'Review CSV: %s changed records, %s unchanged, across %s articles.',
        result['imported'], result['unchanged'], result['articles'])
    logging.getLogger(__name__).info('Merged review decisions and corrections into %s', ARTICLE_REVIEW_STORE)
    try:
        prepare_exports()
        subprocess.run([sys.executable, str(CODE_DIR / 'scripts' / 'generate_article_review_page.py')], check=True)
    except Exception:
        logging.getLogger(__name__).exception(
            'The durable review store is safe at %s, but derived exports need regeneration. Retry with `make prepare-article-review`.',
            ARTICLE_REVIEW_STORE)
        raise
    logging.getLogger(__name__).info('Updated misuse notebook input and review page; rerun the notebook separately.')


def main():
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    parser = argparse.ArgumentParser(
        description='Prepare the IJ ALPR misuse-report candidate and analysis files used by the Novi notebook.',
        epilog='Interactive article review: make prepare-article-review, then make import-article-review FILE=... . Details: MISUSE_ARTICLE_REVIEW.md.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)
    subparsers.add_parser('candidates', help='Generate/refresh the editable agency-candidate CSV; preserve existing decisions.')
    apply_parser = subparsers.add_parser('apply-reviews', help='Apply agent recommendations at the configured confidence threshold.')
    apply_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                              help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    prepare_parser = subparsers.add_parser('prepare', help='Apply agent recommendations and rebuild the curated notebook CSV plus supporting exports.')
    prepare_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                                help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    all_parser = subparsers.add_parser('all', help='Refresh candidates, apply agent recommendations if present, and prepare notebook exports.')
    all_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                            help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    review_parser = subparsers.add_parser('prepare-article-review', help='Refresh article review data and generate the local review page.')
    review_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                               help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    import_parser = subparsers.add_parser('import-article-review', help='Validate and import the review CSV, then rebuild report inputs and the review page.')
    import_parser.add_argument('file', type=Path, help='CSV downloaded from the review page.')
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
        prepare_exports(min_agent_confidence=args.min_agent_confidence)
    elif args.command == 'prepare-article-review':
        prepare_article_review(min_agent_confidence=args.min_agent_confidence)
    elif args.command == 'import-article-review':
        import_article_review(args.file)
    else:
        run_all(args.min_agent_confidence)


if __name__ == '__main__':
    main()
