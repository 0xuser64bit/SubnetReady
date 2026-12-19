"""Resolve the installed distribution version.

This module is intentionally dependency-free so the CLI can report its version
without importing Typer, Rich, or any Bittensor SDK code.
"""

from importlib.metadata import PackageNotFoundError, version

FALLBACK_VERSION = "0.1.0"
_DISTRIBUTION_NAME = "subnetready"


def get_version() -> str:
    """Return the installed distribution version, or a safe source-tree fallback.

    The fallback keeps ``python -m subnetready --version`` useful when running
    directly from a checkout before an editable install has been performed.
    """
    try:
        return version(_DISTRIBUTION_NAME)
    except PackageNotFoundError:
        return FALLBACK_VERSION
