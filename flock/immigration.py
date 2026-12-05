"""Tag audit rows whose reason looks immigration-related.

The notebook owns the category labels and the term list; this module only applies
them. Patterns must be valid for both Python ``re`` and DuckDB's RE2 (no look-around
or backreferences), because DuckDB pre-filters rows and pandas tags the survivors.
"""
import re
from collections.abc import Mapping, Sequence

import pandas as pd

TAG_COLUMNS = ['stated_category', 'matched_terms', 'match_tier', 'match_basis']


def _sql_literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def sql_condition(column: str, terms: Mapping[str, tuple[str, str]], category_labels: Sequence[str]) -> str:
    """A DuckDB boolean expression that is true for every row ``tag_rows`` could tag."""
    parts = [f"contains(lower({column}),{_sql_literal(label.lower())})" for label in category_labels]
    parts += [f"regexp_matches({column},{_sql_literal(pattern)},'i')" for _, pattern in terms.values()]
    return '(' + ' OR '.join(parts) + ')'


def tag_reason(reason, terms: Mapping[str, tuple[str, str]], category_labels: Sequence[str]):
    """Return (stated_category, matched_terms, match_tier, match_basis) for one reason."""
    text = '' if pd.isna(reason) else str(reason)
    stated = [label for label in category_labels if label.lower() in text.lower()]
    # Remove the stated labels so a label such as "Immigration (criminal)" is not also
    # counted as a keyword hit on "immigration".
    free_text = text
    for label in stated:
        free_text = re.sub(re.escape(label), ' ', free_text, flags=re.IGNORECASE)
    hits = [(name, tier) for name, (tier, pattern) in terms.items()
            if re.search(pattern, free_text, flags=re.IGNORECASE)]
    names = '; '.join(name for name, _ in hits)
    tier = min((t for _, t in hits), default='') if hits else ''
    if stated and hits:
        basis = 'category+keyword'
    elif stated:
        basis = 'category'
    elif hits:
        basis = 'keyword'
    else:
        basis = ''
    return '; '.join(stated), names, tier, basis


def tag_rows(frame: pd.DataFrame, terms, category_labels, *, reason_column: str = 'reason') -> pd.DataFrame:
    """Add TAG_COLUMNS and drop rows with no category or keyword match."""
    tags = [tag_reason(reason, terms, category_labels) for reason in frame[reason_column]]
    out = frame.copy()
    out[TAG_COLUMNS] = pd.DataFrame(tags, columns=TAG_COLUMNS, index=frame.index)
    return out.loc[out.match_basis.ne('')].reset_index(drop=True)


def read_log_header(path) -> tuple[str, list[str]]:
    """Return a Flock log's header line exactly as written, and its normalized column names."""
    import csv
    from pathlib import Path

    from .db import column_name
    with Path(path).open(newline='', encoding='utf-8-sig') as handle:
        header = handle.readline().rstrip('\r\n')
    return header, [column_name(name) for name in next(csv.reader([header]))]


def write_log_subset(frame: pd.DataFrame, header: str, columns: Sequence[str], path) -> None:
    """Write rows in the Flock log's own layout: same header text, column order and CRLF line ends."""
    import csv
    from pathlib import Path

    with Path(path).open('w', newline='', encoding='utf-8') as handle:
        handle.write(header + '\r\n')
        writer = csv.writer(handle, lineterminator='\r\n')
        for row in frame[list(columns)].itertuples(index=False):
            writer.writerow('' if pd.isna(value) else value for value in row)
