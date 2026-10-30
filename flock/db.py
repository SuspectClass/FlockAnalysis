"""DuckDB views over original CSVs; retain text values and source provenance."""
import re
import duckdb
from .config import DATASET_FILES, validate_required_files


def column_name(name):
    return re.sub(r'[^a-z0-9]+', '_', name.strip().lower()).strip('_')


def get_db(files=None):
    files = DATASET_FILES if files is None else files
    validate_required_files(files)
    con = duckdb.connect(':memory:')
    try:
        for name, path in files.items():
            if not re.fullmatch(r'[a-z][a-z0-9_]*', name):
                raise ValueError(f'Invalid table name: {name}')
            # Every field is intentionally read as text, so scanning the entire
            # file to infer types is unnecessary. DuckDB still parses all rows;
            # a sample is only used for CSV structure/header detection.
            relation = con.read_csv(str(path), header=True, all_varchar=True,
                                    sample_size=20480, strict_mode=True)
            names = [column_name(col) for col in relation.columns]
            if len(set(names)) != len(names) or 'source_file' in names:
                raise ValueError(f'Conflicting normalized columns in {path}')
            projection = ', '.join(
                '"' + old.replace('"', '""') + '" AS "' + new + '"'
                for old, new in zip(relation.columns, names)
            )
            source = str(path.name).replace("'", "''")
            relation.project(projection + f", '{source}' AS source_file").create_view(name)
        return con
    except Exception:
        con.close()
        raise


def query(sql, con, parameters=None):
    """Return a SQL result as a pandas DataFrame using an explicit connection."""
    return con.execute(sql, parameters or []).df()
