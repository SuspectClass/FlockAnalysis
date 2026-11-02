#!/usr/bin/env python3
"""Run the IJ ALPR misuse-report matching, review, and export workflow.

See MISUSE_ARTICLE_REVIEW.md for the repeatable per-article review procedure,
input/result CSV schemas, and rules separating recommendations from confirmed
agency matches.

Typical sequence from code/:
  .venv/bin/python scripts/misuse_workflow.py candidates
  # Fill human_reviewer/human_confidence in misuse_article_review.tsv.
  .venv/bin/python scripts/misuse_workflow.py apply-reviews --min-human-confidence 0.90
  .venv/bin/python scripts/misuse_workflow.py prepare

Use `all` to refresh candidates, import human fields from the review TSV, and
prepare review exports in one run. `prepare` imports review fields before
rebuilding exports; the notebook reads only misuse_notebook_input.csv.
"""
from pathlib import Path
import argparse
import logging
import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]

from flock.config import DATASET_FILES, EXPORTS_DIR, NOVI, TIMEZONE
from flock.db import get_db
from flock.misuse import (
    ARTICLE_RESULTS_FILE, MISUSE_MATCH_FILE, apply_article_reviews,
    build_match_file, prepare_analysis_exports,
)
from flock.rigor import prepare


def prepare_exports(min_human_confidence=0.90, min_agent_confidence=0.90,
                    import_human_reviews=True):
    con = get_db(DATASET_FILES)
    try:
        prepare(con, start='2026-08-01', end='2026-08-28',
                timezone=TIMEZONE, novi_agency=NOVI)
        tables = prepare_analysis_exports(
            con, import_human_reviews=import_human_reviews,
            min_human_confidence=min_human_confidence,
            min_agent_confidence=min_agent_confidence)
    finally:
        con.close()
    logging.getLogger(__name__).info(
        'Prepared %s misuse TSVs and notebook input %s',
        sum(name.startswith('misuse_') for name in tables),
        EXPORTS_DIR / 'misuse_notebook_input.csv')


def run_all(min_human_confidence=0.90, min_agent_confidence=0.90):
    candidates = build_match_file()
    logging.getLogger(__name__).info('Refreshed %s incident candidate rows: %s', f'{len(candidates):,}', MISUSE_MATCH_FILE)
    if ARTICLE_RESULTS_FILE.is_file():
        review_count = pd.read_csv(ARTICLE_RESULTS_FILE, usecols=['original_source_url']).original_source_url.nunique()
        updated = apply_article_reviews(min_human_confidence=min_human_confidence,
                                        min_agent_confidence=min_agent_confidence)
        accepted = updated.loc[updated.review_status.str.startswith(('Accepted at human confidence', 'Accepted at agent confidence')), 'original_source_url'].nunique()
        logging.getLogger(__name__).info('Imported %s article reviews; accepted %s URLs at agent confidence >= %.0f%% or qualifying human confidence.', f'{review_count:,}', f'{accepted:,}', min_agent_confidence * 100)
    else:
        logging.getLogger(__name__).info('No review results found at %s; skipping review import.', ARTICLE_RESULTS_FILE)
    prepare_exports(import_human_reviews=False)


def main():
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    parser = argparse.ArgumentParser(
        description='Prepare the IJ ALPR misuse-report candidate and analysis files used by the Novi notebook.',
        epilog='Workflow details: MISUSE_ARTICLE_REVIEW.md. Run from code/; use `all` for the normal end-to-end refresh.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)
    subparsers.add_parser('candidates', help='Generate/refresh the editable agency-candidate CSV; preserve existing decisions.')
    apply_parser = subparsers.add_parser('apply-reviews', help='Import human review fields and accept recommendations meeting the human-confidence threshold.')
    apply_parser.add_argument('--min-human-confidence', type=float, default=0.90,
                              help='Minimum human confidence from 0 to 1 required to confirm the recommendation (default: 0.90).')
    apply_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                              help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    prepare_parser = subparsers.add_parser('prepare', help='Import human edits and rebuild the curated CSV read by the notebook plus supporting exports.')
    prepare_parser.add_argument('--min-human-confidence', type=float, default=0.90,
                                 help='Minimum human confidence from 0 to 1 required to confirm a recommendation (default: 0.90).')
    prepare_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                                help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    all_parser = subparsers.add_parser('all', help='Refresh candidates, apply review fields if present, and prepare the notebook CSV plus supporting exports.')
    all_parser.add_argument('--min-human-confidence', type=float, default=0.90,
                            help='Minimum human confidence from 0 to 1 required to confirm a recommendation (default: 0.90).')
    all_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                            help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    args = parser.parse_args()
    if args.command == 'candidates':
        result = build_match_file()
        logging.getLogger(__name__).info('Wrote %s incident rows to %s', f'{len(result):,}', MISUSE_MATCH_FILE)
        logging.getLogger(__name__).info('Edit matched_department only after verifying the report; model recommendations remain separate fields.')
    elif args.command == 'apply-reviews':
        review_count = pd.read_csv(ARTICLE_RESULTS_FILE, usecols=['original_source_url']).original_source_url.nunique()
        result = apply_article_reviews(min_human_confidence=args.min_human_confidence,
                                       min_agent_confidence=args.min_agent_confidence)
        accepted = result.loc[result.review_status.str.startswith(('Accepted at human confidence', 'Accepted at agent confidence')), 'original_source_url'].nunique()
        logging.getLogger(__name__).info('Imported %s article reviews; accepted %s URLs at agent confidence >= %.0f%% or qualifying human confidence.', f'{review_count:,}', f'{accepted:,}', args.min_agent_confidence * 100)
    elif args.command == 'prepare':
        prepare_exports(min_human_confidence=args.min_human_confidence,
                        min_agent_confidence=args.min_agent_confidence)
    else:
        run_all(args.min_human_confidence, args.min_agent_confidence)


if __name__ == '__main__':
    main()
