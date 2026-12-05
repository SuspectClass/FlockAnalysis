#!/usr/bin/env python3
"""Run the IJ ALPR misuse-report matching, review, and export workflow.

See MISUSE_ARTICLE_REVIEW.md for the repeatable per-article review procedure,
input/result CSV schemas, and rules separating recommendations from confirmed
agency matches.

The interactive article-review sequence from code/ is:
  make prepare-article-review
  # Review the generated HTML page and export misuse_article_review-changes.csv.
  make import-article-review FILE="$HOME/Downloads/misuse_article_review-changes.csv"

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
from flock.article_review import ARTICLE_REVIEW_STORE, import_review_csv, merge_review_into_input
from flock.rigor import prepare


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


def _batch_store(review_dir, source_file, review_name=None):
    name = review_name or Path(source_file).stem
    if not name or any(ch not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for ch in name):
        raise ValueError('Review name may contain only letters, numbers, hyphens, and underscores.')
    return Path(review_dir).expanduser().resolve() / f'{name}-overrides.csv'


def _generate_page(agency_files, review_dir, source_file=None, review_name=None, store=None, no_store=False):
    command = [sys.executable, str(CODE_DIR / 'scripts' / 'generate_article_review_page.py'),
               '--review-dir', str(Path(review_dir).expanduser().resolve())]
    for agency_file in agency_files:
        command += ['--agencies', str(Path(agency_file).expanduser().resolve())]
    if source_file:
        command += ['--input', str(Path(source_file).expanduser().resolve())]
    if review_name:
        command += ['--review-name', review_name]
    if store:
        command += ['--store', str(store)]
    if no_store:
        command += ['--no-store']
    subprocess.run(command, check=True)


def prepare_article_review(agency_files, review_dir, min_agent_confidence=0.90, source_file=None, review_name=None):
    """Refresh the IJ queue by default, or generate a page for an alternate TSV."""
    if source_file is None:
        run_all(agency_files, min_agent_confidence)
        source_file = EXPORTS_DIR / 'misuse_article_review.tsv'
        store = ARTICLE_REVIEW_STORE
    else:
        source_file = Path(source_file).expanduser().resolve()
        if not source_file.is_file():
            raise FileNotFoundError(source_file)
        store = _batch_store(review_dir, source_file, review_name)
    _generate_page(agency_files, review_dir, source_file, review_name, store)
    output_name = review_name or Path(source_file).stem
    review_page = Path(review_dir).expanduser().resolve() / f'{output_name}.html'
    print('Next: open this page in your browser, review the articles, then export your changes as a CSV.',
          file=sys.stderr, flush=True)
    print(review_page.as_uri(), file=sys.stderr, flush=True)


def import_article_review(path, agency_files, review_dir, source_file=None, review_name=None, merge_input=False):
    source_file = Path(source_file).expanduser().resolve() if source_file else EXPORTS_DIR / 'misuse_article_review.tsv'
    is_ij = source_file.resolve() == (EXPORTS_DIR / 'misuse_article_review.tsv').resolve()
    if merge_input and is_ij:
        raise ValueError('MERGE_INPUT=1 is not allowed for the IJ article-review input.')
    store = ARTICLE_REVIEW_STORE if is_ij else _batch_store(review_dir, source_file, review_name)
    if merge_input:
        merged = merge_review_into_input(path, source_file, agency_files=agency_files)
        logging.getLogger(__name__).info('Merged review decisions into %s (backup: %s)', merged['path'], merged['backup'])
        _generate_page(agency_files, review_dir, source_file, review_name, no_store=True)
        return
    result = import_review_csv(path, agency_files=agency_files, store_path=store, source_file=source_file)
    logging.getLogger(__name__).info(
        'Review CSV: %s changed records, %s unchanged, across %s articles.',
        result['imported'], result['unchanged'], result['articles'])
    logging.getLogger(__name__).info('Merged review decisions and corrections into %s', store)
    if not is_ij:
        _generate_page(agency_files, review_dir, source_file, review_name, store)
        return
    try:
        prepare_exports(agency_files)
        _generate_page(agency_files, review_dir)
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
        epilog='Interactive article review: poetry run poe prepare-article-review, then poetry run poe import-article-review path/to/review.csv . Details: MISUSE_ARTICLE_REVIEW.md.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)
    subparsers.add_parser('candidates', help='Generate/refresh the editable agency-candidate CSV; preserve existing decisions.')
    apply_parser = subparsers.add_parser('apply-reviews', help='Apply agent recommendations at the configured confidence threshold.')
    apply_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                              help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    prepare_parser = subparsers.add_parser('prepare', help='Apply agent recommendations and rebuild the curated notebook CSV plus supporting exports.')
    prepare_parser.add_argument('--agencies', type=Path, action='append', required=True, metavar='FILE',
                                help='Agency list: one Flock organization name per line, no header. Repeat for several files.')
    prepare_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                                help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    all_parser = subparsers.add_parser('all', help='Refresh candidates, apply agent recommendations if present, and prepare notebook exports.')
    all_parser.add_argument('--agencies', type=Path, action='append', required=True, metavar='FILE',
                            help='Agency list: one Flock organization name per line, no header. Repeat for several files.')
    all_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                            help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    review_parser = subparsers.add_parser('prepare-article-review', help='Refresh the IJ review data by default, or generate a page for an alternate TSV.')
    review_parser.add_argument('--agencies', type=Path, action='append', required=True, metavar='FILE',
                               help='Agency list: one Flock organization name per line, no header. Repeat for several files.')
    review_parser.add_argument('--min-agent-confidence', type=float, default=0.90,
                               help='Minimum agent confidence from 0 to 1 accepted without human review (default: 0.90).')
    review_parser.add_argument('--review-dir', type=Path, required=True, metavar='DIR',
                               help='Directory for the review page, queue CSV and batch store.')
    review_parser.add_argument('--input', type=Path, help='Alternate IJ-compatible TSV; skips all IJ refresh steps.')
    review_parser.add_argument('--review-name', help='Optional unique batch name when input basenames collide.')
    import_parser = subparsers.add_parser('import-article-review', help='Validate and import a review CSV against the selected input batch.')
    import_parser.add_argument('file', type=Path, help='CSV downloaded from the review page.')
    import_parser.add_argument('--agencies', type=Path, action='append', required=True, metavar='FILE',
                               help='Agency list: one Flock organization name per line, no header. Repeat for several files.')
    import_parser.add_argument('--review-dir', type=Path, required=True, metavar='DIR',
                               help='Directory for the review page, queue CSV and batch store.')
    import_parser.add_argument('--input', type=Path, help='The input TSV used to generate this review page (default: IJ).')
    import_parser.add_argument('--review-name', help='Batch name used when generating the review page.')
    import_parser.add_argument('--merge-input', action='store_true', help='Merge human decisions into a non-IJ input TSV.')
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
    elif args.command == 'prepare-article-review':
        prepare_article_review(args.agencies, args.review_dir, min_agent_confidence=args.min_agent_confidence, source_file=args.input, review_name=args.review_name)
    elif args.command == 'import-article-review':
        import_article_review(args.file, args.agencies, args.review_dir, source_file=args.input, review_name=args.review_name, merge_input=args.merge_input)
    else:
        run_all(args.agencies, args.min_agent_confidence)


if __name__ == '__main__':
    main()
