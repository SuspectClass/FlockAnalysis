import pytest

from flock.ij_data import ij_dir, ij_incidents_file, ij_review_store


def test_the_ij_files_live_in_an_ij_subdirectory_of_the_data_directory(tmp_path):
    assert ij_dir(tmp_path) == tmp_path / 'ij'
    assert ij_review_store(tmp_path) == tmp_path / 'ij' / 'ij_article_review_overrides.csv'


def test_the_single_dated_export_is_found(tmp_path):
    (tmp_path / 'ij').mkdir()
    export = tmp_path / 'ij' / 'ij_alpr_abuse_all_2026_10_27.csv'
    export.write_text('incident_id\n', encoding='utf-8')
    (tmp_path / 'ij' / 'ij_article_review_overrides.csv').write_text('', encoding='utf-8')
    assert ij_incidents_file(tmp_path) == export


def test_no_export_is_an_error_that_names_the_directory(tmp_path):
    with pytest.raises(ValueError, match=r'exactly one.*ij.*found none'):
        ij_incidents_file(tmp_path)


def test_two_exports_are_an_error_that_lists_them(tmp_path):
    (tmp_path / 'ij').mkdir()
    for name in ('ij_alpr_abuse_all_2026_10_27.csv', 'ij_alpr_abuse_all_2026_11_30.csv'):
        (tmp_path / 'ij' / name).write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match='2026_10_27.*2026_11_30'):
        ij_incidents_file(tmp_path)
