from pathlib import Path
import pytest
from flock import get_db, dataset_inventory


def test_csv_preserves_identifiers_and_quoted_fields(tmp_path):
    source = tmp_path / 'audit.csv'
    source.write_text('ID, Name, Reason\n001,Alice,"comma, and\nnewline"\n')
    with get_db({'audit': source}) as con:
        row = con.execute('SELECT id, name, reason, source_file FROM audit').fetchone()
        assert row == ('001', 'Alice', 'comma, and\nnewline', 'audit.csv')
        assert con.execute("SELECT table_type FROM information_schema.tables WHERE table_name='audit'").fetchone()[0] == 'BASE TABLE'
        assert dataset_inventory(con, {'audit': source}).iloc[0]['rows'] == 1


def test_missing_source_fails_early(tmp_path):
    with pytest.raises(FileNotFoundError, match='Missing source files'):
        get_db({'audit': tmp_path / 'missing.csv'})


def test_normalized_column_collision(tmp_path):
    source = tmp_path / 'collision.csv'
    source.write_text('Case #,Case !\n1,2\n')
    with pytest.raises(ValueError, match='Conflicting normalized columns'):
        get_db({'audit': source})
