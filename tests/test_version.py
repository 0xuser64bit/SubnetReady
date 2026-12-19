"""Version resolution behavior."""

from importlib.metadata import PackageNotFoundError

import pytest

from subnetready import __version__
from subnetready.domain.version import FALLBACK_VERSION, get_version


def test_version_matches_metadata() -> None:
    assert __version__ == get_version()


def test_version_falls_back_when_distribution_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(_name: str) -> str:
        raise PackageNotFoundError(_name)

    monkeypatch.setattr("subnetready.domain.version.version", missing)
    assert get_version() == FALLBACK_VERSION == "0.1.0"
