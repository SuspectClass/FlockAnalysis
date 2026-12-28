"""Project folders shared by every report. A locality's own files and settings belong to its notebook."""
from pathlib import Path

from .project_root import find

CODE_DIR = Path(__file__).resolve().parents[1]
# Relative project paths (../data, ../exports) are measured from PROJECT_ROOT, and the
# data and exports folders are its siblings. That is this checkout unless it is a Git
# worktree, which has its own code but shares the main checkout's data (found from Git;
# NOTEBOOK_PROJECT_ROOT overrides).
PROJECT_ROOT = find(CODE_DIR)
BASE_DIR = PROJECT_ROOT.parent
SUPPLEMENTAL_AGENCY_DATA = BASE_DIR / 'data' / 'supplemental_agency_data.csv'
DERIVED_DATA_DIR = BASE_DIR / 'data' / 'derived'
