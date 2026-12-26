"""Prepare the agency-county review worksheet, and apply its reviewed rows to the shared agency file.

  agency_county.py prepare EXPORTS_DIR WORKSHEET   add the report's unreviewed Michigan labels to WORKSHEET
  agency_county.py apply WORKSHEET [--write]       show (or, with --write, make) the changes to the agency file
"""
import argparse
from pathlib import Path

import pandas as pd

from flock.agency_county import apply_worksheet, prepare_worksheet
from flock.config import SUPPLEMENTAL_AGENCY_DATA


def read_agency_file(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('exports_dir', type=Path, help="A report's exports folder (it holds outside_agencies.tsv)")
    prep.add_argument('worksheet', type=Path)
    apply = sub.add_parser('apply')
    apply.add_argument('worksheet', type=Path)
    apply.add_argument('--exports-dir', type=Path, help='Also require every label to appear in this report\'s agencies')
    apply.add_argument('--write', action='store_true', help='Write the agency file; without it, only show what would change')
    parser.add_argument('--agency-file', type=Path, default=SUPPLEMENTAL_AGENCY_DATA)
    args = parser.parse_args()
    agency_file = read_agency_file(args.agency_file)
    if args.command == 'prepare':
        outside = pd.read_csv(args.exports_dir / 'outside_agencies.tsv', sep='\t', keep_default_na=False)
        existing = read_agency_file(args.worksheet) if args.worksheet.exists() else None
        sheet = prepare_worksheet(outside, agency_file, existing)
        sheet.to_csv(args.worksheet, index=False)
        print(f'{len(sheet)} labels in {args.worksheet} ({len(sheet) - (0 if existing is None else len(existing))} new)')
        return
    outside = None
    if args.exports_dir:
        outside = pd.read_csv(args.exports_dir / 'outside_agencies.tsv', sep='\t', keep_default_na=False)
    updated = apply_worksheet(read_agency_file(args.worksheet), agency_file, outside)
    changed = pd.concat([agency_file, updated]).drop_duplicates(keep=False)
    print(f'{len(updated) - len(agency_file)} added, {len(changed) - (len(updated) - len(agency_file))} rows changed or added in all')
    if args.write:
        updated.to_csv(args.agency_file, index=False)
        print(f'Wrote {args.agency_file}')


if __name__ == '__main__':
    main()
