"""Catalog of planned SubnetReady capabilities.

These entries are planning data only. None of these capabilities are
implemented by the engineering foundation; this catalog exists so code, docs,
and AI agents share one explicit list of what is still to be built.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Capability:
    """A planned product capability."""

    name: str
    summary: str
    implemented: bool = False


PLANNED_CAPABILITIES: tuple[Capability, ...] = (
    Capability(
        name="v11-subnet-starter",
        summary="Scaffold a subnet project whose code and dependencies target Bittensor v11.",
    ),
    Capability(
        name="sdk-compatibility-doctor",
        summary="Detect v10-era SDK assumptions in a project and give documented v11 fixes.",
    ),
    Capability(
        name="http-auth-conformance",
        summary="Test miner-validator btauth/1 signed requests with isolated identities.",
    ),
    Capability(
        name="localnet-integration",
        summary="Verify a subnet against a local Bittensor node.",
    ),
    Capability(
        name="github-actions-readiness",
        summary="Provide reusable CI checks for v11 subnet readiness.",
    ),
)

__all__ = ["PLANNED_CAPABILITIES", "Capability"]
