"""Reusable inventory and explicit TSV exports."""
import pandas as pd
from .config import DATASET_FILES, EXPORTS_DIR


def dataset_inventory(con, files=None):
    files = DATASET_FILES if files is None else files
    rows = []
    for name, path in files.items():
        relation = con.table(name)
        rows.append({'dataset': name, 'rows': relation.count('*').fetchone()[0],
                     'source_columns': len(relation.columns) - 1,
                     'size_mb': round(path.stat().st_size / 1_000_000, 2),
                     'source_file': path.name})
    return pd.DataFrame(rows)


def export_tsv(frame, filename, directory=EXPORTS_DIR):
    """Write a named, tab-separated extract under the export directory."""
    from pathlib import Path
    if Path(filename).name != filename or not filename.endswith('.tsv'):
        raise ValueError('Use a plain filename ending in .tsv')
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    # The UTF-8 BOM helps spreadsheet apps (especially Excel) detect Unicode
    # when opening TSVs directly instead of importing them through a dialog.
    frame.to_csv(path, sep='\t', index=False, encoding='utf-8-sig')
    return path
