"""Read Flock organization names from single-column agency list files."""
import csv
from pathlib import Path


def load_agency_names(files):
    """Return the sorted, de-duplicated agency names from every file.

    Each file holds one Flock organization name per line, with no header. Files
    are read as TSV, so commas need no quoting; only the first column is used.
    Names are stripped of whitespace and of any surrounding double quotes, and
    blank lines are ignored.
    """
    files = [Path(f) for f in files]
    if not files:
        raise ValueError('At least one agency file is required.')
    names: set[str] = set()
    for path in files:
        with path.open(encoding='utf-8-sig', newline='') as stream:
            for row in csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE):
                name = row[0].strip().strip('"').strip() if row else ''
                if name:
                    names.add(name)
    return sorted(names)
