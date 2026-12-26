from flock import local_config


def test_a_local_table_overrides_key_by_key_and_descends_into_nested_tables(tmp_path):
    config = tmp_path / "reports.toml"
    config.write_text("")
    (tmp_path / "reports.local.toml").write_text("[x]\na = 2\n[x.n]\nb = 3\n")
    tracked = {"a": 1, "keep": True, "n": {"b": 1, "c": 9}}
    assert local_config.table(config, "x", tracked) == {"a": 2, "keep": True, "n": {"b": 3, "c": 9}}


def test_without_a_local_file_or_table_the_tracked_table_is_returned(tmp_path):
    config = tmp_path / "reports.toml"
    config.write_text("")
    assert local_config.table(config, "x", {"a": 1}) == {"a": 1}
    (tmp_path / "reports.local.toml").write_text("[other]\na = 2\n")
    assert local_config.table(config, "x", {"a": 1}) == {"a": 1}


def test_a_locked_key_cannot_be_set_locally(tmp_path):
    import pytest
    config = tmp_path / "reports.toml"
    config.write_text("")
    (tmp_path / "reports.local.toml").write_text("[x]\na = 2\n")
    with pytest.raises(ValueError, match="cannot set a"):
        local_config.table(config, "x", {"a": 1}, locked=("a",))
