"""SubnetReady: migrate a Bittensor subnet to SDK v11, and check that the result is real."""

from subnetready.domain.version import get_version

__version__ = get_version()

__all__ = ["__version__"]
