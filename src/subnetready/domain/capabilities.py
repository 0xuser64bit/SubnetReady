"""Catalog of SubnetReady capabilities.

Shared status data, so code, docs and coding agents agree on what is implemented.
Mark a capability implemented only when it has real behavior and tests.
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
        name="sdk-compatibility-doctor",
        summary="Find v10 code, and v11 code that does not match the released SDK.",
        implemented=True,
    ),
    Capability(
        name="verified-rewrites",
        summary="Rewrite mechanical changes and keep only rewrites that check clean.",
        implemented=True,
    ),
    Capability(
        name="http-auth-conformance",
        summary="Inspect btauth/1 payloads, and probe a running miner's signature checks.",
        implemented=True,
    ),
    Capability(
        name="v11-subnet-starter",
        summary="Create a subnet with a signed miner, a validator and tests.",
        implemented=True,
    ),
    Capability(
        name="localnet-integration",
        summary="Run the generated subnet through a validation round on a local chain.",
        implemented=True,
    ),
    Capability(
        name="github-actions-readiness",
        summary="Check pull requests with a GitHub Action, SARIF and baselines.",
        implemented=True,
    ),
    Capability(
        name="mcp-server",
        summary="Let coding agents look up v11 symbols and check their own code.",
        implemented=True,
    ),
)

__all__ = ["CAPABILITIES", "Capability"]
