import pytest

from flock.agency_sources import load_agency_names


def _write(path, text):
    path.write_text(text, encoding='utf-8')
    return path


def test_reads_one_name_per_line_stripped_without_blanks(tmp_path):
    a = _write(tmp_path / 'a.txt', 'Van Buren MI PD\n  Springdale OH PD  \n\n')
    assert load_agency_names([a]) == ['Springdale OH PD', 'Van Buren MI PD']


def test_files_are_combined_and_deduplicated(tmp_path):
    a = _write(tmp_path / 'a.txt', 'Adrian MI PD\nTampa FL PD\n')
    b = _write(tmp_path / 'b.txt', 'Adrian MI PD\nEcorse MI PD\n')
    assert load_agency_names([a, b]) == ['Adrian MI PD', 'Ecorse MI PD', 'Tampa FL PD']


def test_commas_need_no_quotes_and_quotes_and_extra_columns_are_ignored(tmp_path):
    a = _write(tmp_path / 'a.tsv', 'Warren Manor Associates, LLC MI\tmichigan\tMI\n"Adrian MI PD"\tmichigan\n')
    assert load_agency_names([a]) == ['Adrian MI PD', 'Warren Manor Associates, LLC MI']


def test_no_files_is_an_error():
    with pytest.raises(ValueError, match='At least one'):
        load_agency_names([])
