"""SubnetReady: developer infrastructure toolkit for Bittensor SDK v11.

The current release contains the engineering foundation only. Product
capabilities are described in ``docs/product-brief.md`` and tracked as data in
:mod:`subnetready.domain.capabilities`.
"""

from subnetready.domain.version import get_version

__version__ = get_version()

__all__ = ["__version__"]
