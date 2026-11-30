"""The installed environment is compared with poetry.lock."""

from types import SimpleNamespace

import pytest

from flock import lockcheck

LOCK = """
[[package]]
name = "Pandas"
version = "2.3.0"

[[package]]
name = "typing_extensions"
version = "4.0"

[[package]]
name = "typing_extensions"
version = "4.1"
"""


@pytest.fixture
def lock(tmp_path):
    path = tmp_path / "poetry.lock"
    path.write_text(LOCK)
    return path


def installed(monkeypatch, **versions):
    dists = [SimpleNamespace(metadata={"Name": name}, version=version) for name, version in versions.items()]
    monkeypatch.setattr(lockcheck.importlib.metadata, "distributions", lambda: dists)


def test_names_are_compared_the_way_pip_does():
    assert lockcheck.normalized("Typing_Extensions") == lockcheck.normalized("typing.extensions") == "typing-extensions"


def test_a_matching_environment_has_no_drift(lock, monkeypatch):
    installed(monkeypatch, pandas="2.3.0", typing_extensions="4.1")  # either locked version is fine
    assert lockcheck.drift(lock) == []


def test_a_different_version_is_drift(lock, monkeypatch):
    installed(monkeypatch, pandas="2.4.0")
    assert lockcheck.drift(lock) == ["pandas 2.4.0 is installed, the lock has 2.3.0"]


def test_an_unlocked_package_is_drift_unless_it_belongs_to_the_environment(lock, monkeypatch):
    installed(monkeypatch, pandas="2.3.0", requests="2.0", pip="25", flock_data="0.1.0")
    assert lockcheck.drift(lock) == ["requests 2.0 is installed but not in the lock"]


def test_locked_packages_that_are_not_installed_are_not_drift(lock, monkeypatch):
    installed(monkeypatch)  # optional groups are locked but need not be installed
    assert lockcheck.drift(lock) == []
