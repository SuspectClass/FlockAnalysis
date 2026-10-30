"""Re-export Markdown and Word from the saved, executed story notebook."""
import argparse
import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from flock.config import EXPORTS_DIR
from flock.report_export import write_report


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Export Novi_Flock_Analysis.md and Novi_Flock_Analysis.docx from a "
            "saved, executed novi_flock_data_analysis.ipynb. Run the notebook "
            "first so its displayed charts and tables are included."
        )
    )
    parser.add_argument(
        "--notebook",
        type=Path,
        default=CODE_DIR / "novi_flock_data_analysis.ipynb",
        help="Executed notebook to export (default: code/novi_flock_data_analysis.ipynb)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=EXPORTS_DIR,
        help="Directory for Markdown, Word, and Markdown image files",
    )
    args = parser.parse_args()
    markdown_path, docx_path = write_report(args.notebook, args.output_dir)
    print(f"Wrote {markdown_path}")
    print(f"Wrote {docx_path}")


if __name__ == "__main__":
    main()
