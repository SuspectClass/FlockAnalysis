import pytest

from flock.ij_data import IjPaths


def test_files_are_found_by_name_inside_the_projects_ij_directory(tmp_path):
    paths = IjPaths(tmp_path)
    assert paths.directory == tmp_path / 'ij'
    assert paths.review_file == tmp_path / 'ij' / 'ij_review.csv'
    assert paths.agencies == tmp_path / 'ij' / 'agencies.txt'


def test_the_ij_export_is_ij_alpr_abuse_csv(tmp_path):
    (tmp_path / 'ij').mkdir()
    export = tmp_path / 'ij' / 'ij_alpr_abuse.csv'
    export.write_text('', encoding='utf-8')
    assert IjPaths(tmp_path).incidents == export


def test_a_missing_export_is_an_error_naming_the_file(tmp_path):
    (tmp_path / 'ij').mkdir()
    with pytest.raises(FileNotFoundError, match='ij_alpr_abuse.csv'):
        IjPaths(tmp_path).incidents
