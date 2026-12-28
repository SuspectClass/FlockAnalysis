"""Materialized DuckDB tables over original CSVs; retain text and provenance."""
import re
from pathlib import Path
import duckdb
from duckdb.sqltypes import VARCHAR
from .agency_names import normalize_agency_name

# The columns that hold an agency name in the Flock exports. get_db normalizes them once, at load, so every query counts
# and joins the same name; the text as exported stays in a column with the suffix below.
AGENCY_NAME_COLUMNS = ('org_name', 'organization_name')
AS_EXPORTED = '_as_exported'


def column_name(name):
    return re.sub(r'[^a-z0-9]+', '_', name.strip().lower()).strip('_')


def validate_required_files(files):
    missing = [str(path) for path in files.values() if not Path(path).is_file()]
    if missing:
        raise FileNotFoundError('Missing source files:\n' + '\n'.join(missing))


def get_db(files):
    """Load `files`, a mapping of table name to CSV path, into an in-memory database."""
    validate_required_files(files)
    con = duckdb.connect(':memory:')
    con.create_function('normalize_agency_name', normalize_agency_name, [VARCHAR], VARCHAR)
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
            # A view over read_csv would reopen and rescan the source file for
            # every downstream query. Materialize the normalized source once
            # so all analysis reads use this in-memory table.
            staging = f'__source_{name}'
            relation.project(projection + f", '{source}' AS source_file").create_view(staging)
            con.execute(f'CREATE TABLE "{name}" AS SELECT * FROM "{staging}"')
            con.execute(f'DROP VIEW "{staging}"')
            for column in AGENCY_NAME_COLUMNS:
                if column in names:
                    con.execute(f'''CREATE OR REPLACE TABLE "{name}" AS
                        SELECT * REPLACE (normalize_agency_name("{column}") AS "{column}"),
                               "{column}" AS "{column}{AS_EXPORTED}" FROM "{name}"''')
        return con
    except Exception:
        con.close()
        raise


def query(sql, con, parameters=None):
    """Return a SQL result as a pandas DataFrame using an explicit connection."""
    return con.execute(sql, parameters or []).df()
