"""Catalog of SubnetReady capabilities.

The entries are shared planning/status data so code, docs, and AI agents agree
on what is implemented. Capabilities marked ``implemented=True`` have real
behavior and tests; the rest remain planned.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Capability:
    """A product capability and its implementation status."""

    name: str
    summary: str
    implemented: bool = False


CAPABILITIES: tuple[Capability, ...] = (
    Capability(
        name="v11-subnet-starter",
        summary="Scaffold a subnet project whose code and dependencies target Bittensor v11.",
    ),
    Capability(
        name="sdk-compatibility-doctor",
        summary="Detect v10-era SDK assumptions in a project and give documented v11 fixes.",
        implemented=True,
    ),
    Capability(
        name="http-auth-conformance",
        summary="Inspect btauth/1 signed-request payloads against official golden vectors.",
        implemented=True,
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

# Backwards-compatible alias used by the original foundation docs.
PLANNED_CAPABILITIES = CAPABILITIES

__all__ = ["CAPABILITIES", "PLANNED_CAPABILITIES", "Capability"]
