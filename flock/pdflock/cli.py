"""``poe pdflock <locality> <pdf folder> <output folder>``"""
import argparse
import sys

from . import LOCALITIES


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pdflock", description=__doc__)
    parser.add_argument("locality", choices=sorted(LOCALITIES), help="whose PDFs these are")
    parser.add_argument("source", help="folder holding the PDFs")
    parser.add_argument("destination", help="folder for the CSVs (an unredacted folder; existing files are never overwritten)")
    args = parser.parse_args(argv)
    results, skipped = LOCALITIES[args.locality]().extract_folder(args.source, args.destination)
    failed = False
    for name, result in sorted(results.items()):
        clipped = ", ".join(f"{k}: {v}" for k, v in result.clipped.items() if v) or "none"
        print(f"{name}: {len(result.rows)} rows; clipped fields: {clipped}")
        for problem in result.problems:
            failed = True
            print(f"  PROBLEM: {problem}")
    for path in skipped:
        print(f"skipped (not a Flock export table): {path.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
