import pytest

from flock.ij_data import IjPaths


def test_files_are_found_by_name_inside_the_projects_ij_directory(tmp_path):
    paths = IjPaths(tmp_path)
    assert paths.directory == tmp_path / 'ij'
    assert paths.review_file == tmp_path / 'ij' / 'ij_review.csv'
    assert paths.agencies == tmp_path / 'ij' / 'agencies.txt'


def test_the_ij_export_is_the_single_matching_file(tmp_path):
    (tmp_path / 'ij').mkdir()
    export = tmp_path / 'ij' / 'ij_alpr_abuse_all_2026_10_27.csv'
    export.write_text('', encoding='utf-8')
    assert IjPaths(tmp_path).incidents == export


def test_a_missing_or_ambiguous_export_is_an_error(tmp_path):
    (tmp_path / 'ij').mkdir()
    with pytest.raises(ValueError, match='found none'):
        IjPaths(tmp_path).incidents
    for name in ('ij_alpr_abuse_all_a.csv', 'ij_alpr_abuse_all_b.csv'):
        (tmp_path / 'ij' / name).write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match='found ij_alpr_abuse_all_a.csv, ij_alpr_abuse_all_b.csv'):
        IjPaths(tmp_path).incidents
