import pytest

from flock.ij_data import IjPaths


def test_files_are_found_by_name_inside_the_projects_ij_directory(tmp_path):
    paths = IjPaths(tmp_path)
    assert paths.directory == tmp_path / 'ij'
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


def test_the_review_file_is_shared_beside_the_project_directories(tmp_path):
    novi, saginaw = IjPaths(tmp_path / 'novi'), IjPaths(tmp_path / 'saginaw-twp')
    assert novi.review_file == saginaw.review_file == tmp_path / 'ij' / 'ij_review.csv'
    assert (novi.notebook, saginaw.notebook) == ('novi', 'saginaw-twp')
