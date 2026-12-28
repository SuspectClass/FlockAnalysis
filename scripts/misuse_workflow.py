#!/usr/bin/env python3
"""Review a batch of IJ-style articles against an agency list.

See MISUSE_ARTICLE_REVIEW.md for the review procedure and CSV schemas.

  python scripts/misuse_workflow.py prepare-article-review --agencies agencies.txt \
      --review-dir review --input articles.tsv
  # Review the generated HTML page and export <name>-changes.csv.
  python scripts/misuse_workflow.py import-article-review --agencies agencies.txt \
      --review-dir review --input articles.tsv ~/Downloads/<name>-changes.csv

Neither command reads a locality's audit logs or runs a report notebook. A
locality's IJ articles use scripts/ij.py.
"""
from pathlib import Path
import argparse
import logging
import subprocess
import sys

CODE_DIR = Path(__file__).resolve().parents[1]

from flock.article_review import import_review_csv, merge_review_into_input


def _batch_store(review_dir, source_file, review_name=None):
    name = review_name or Path(source_file).stem
    if not name or any(ch not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for ch in name):
        raise ValueError('Review name may contain only letters, numbers, hyphens, and underscores.')
    return Path(review_dir).expanduser().resolve() / f'{name}-overrides.csv'


def generate_page(agency_files, review_dir, source_file=None, review_name=None, store=None, no_store=False,
                  notebook=None):
    """Run the page generator; with no source_file it builds the default IJ queue."""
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
    if notebook:
        command += ['--notebook', notebook]
    subprocess.run(command, check=True)


def prepare_article_review(agency_files, review_dir, source_file, review_name=None, store=None):
    """Generate the review page for one article batch; decisions go to store, by default the batch store."""
    source_file = Path(source_file).expanduser().resolve()
    if not source_file.is_file():
        raise FileNotFoundError(source_file)
    generate_page(agency_files, review_dir, source_file, review_name,
                  store or _batch_store(review_dir, source_file, review_name))
    output_name = review_name or source_file.stem
    review_page = Path(review_dir).expanduser().resolve() / f'{output_name}.html'
    print('Next: open this page in your browser, review the articles, then export your changes as a CSV.',
          file=sys.stderr, flush=True)
    print(review_page.as_uri(), file=sys.stderr, flush=True)


def import_article_review(path, agency_files, review_dir, source_file, review_name=None, merge_input=False, store=None):
    """Validate and import an exported review CSV for one article batch."""
    source_file = Path(source_file).expanduser().resolve()
    if merge_input:
        merged = merge_review_into_input(path, source_file, agency_files=agency_files)
        logging.getLogger(__name__).info('Merged review decisions into %s (backup: %s)', merged['path'], merged['backup'])
        generate_page(agency_files, review_dir, source_file, review_name, no_store=True)
        return
    store = store or _batch_store(review_dir, source_file, review_name)
    result = import_review_csv(path, agency_files=agency_files, store_path=store, source_file=source_file)
    logging.getLogger(__name__).info(
        'Review CSV: %s changed records, %s unchanged, across %s articles.',
        result['imported'], result['unchanged'], result['articles'])
    logging.getLogger(__name__).info('Merged review decisions and corrections into %s', store)
    generate_page(agency_files, review_dir, source_file, review_name, store)


def main():
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    parser = argparse.ArgumentParser(
        description='Review a batch of IJ-style articles against an agency list.',
        epilog='Details: MISUSE_ARTICLE_REVIEW.md.',
    )
    subparsers = parser.add_subparsers(dest='command', required=True)
    review_parser = subparsers.add_parser('prepare-article-review', help='Generate the review page for an article TSV.')
    import_parser = subparsers.add_parser('import-article-review', help='Validate and import a review CSV for an article TSV.')
    import_parser.add_argument('file', type=Path, help='CSV downloaded from the review page.')
    for sub in (review_parser, import_parser):
        sub.add_argument('--agencies', type=Path, action='append', required=True, metavar='FILE',
                         help='Agency list: one Flock organization name per line, no header. Repeat for several files.')
        sub.add_argument('--review-dir', type=Path, required=True, metavar='DIR',
                         help='Directory for the review page, queue CSV and batch store.')
        sub.add_argument('--input', type=Path, required=True, help='IJ-compatible TSV with one row per article URL.')
        sub.add_argument('--store', type=Path, metavar='FILE',
                         help='Review store CSV to hold the decisions (default: <review-dir>/<name>-overrides.csv). '
                              'Use a project\'s ij/ij_review.csv for IJ articles; never for agent-found ones.')
        sub.add_argument('--review-name', help='Batch name when input basenames collide (letters, numbers, - and _).')
    import_parser.add_argument('--merge-input', action='store_true', help='Merge human decisions into the input TSV.')
    args = parser.parse_args()
    if args.command == 'prepare-article-review':
        prepare_article_review(args.agencies, args.review_dir, args.input, args.review_name, args.store)
    else:
        import_article_review(args.file, args.agencies, args.review_dir, args.input,
                              review_name=args.review_name, merge_input=args.merge_input, store=args.store)


if __name__ == '__main__':
    main()
