# ADR-0011: Use the real SDK only for live checks

**Status:** Accepted (2026-12-24)

## Context

ADR-0006 kept `bittensor` out of the package. Static checks cannot show that a miner
refuses a replayed request, and reimplementing signatures would prove nothing.

## Decision

- `btauth probe` uses the real SDK through the optional `live` extra, imported inside
  functions in `integrations/`. Nothing else imports it.
- The probe sends requests only to the address given. It signs with a throwaway key
  unless the user names a wallet, and never prints a key or signature.
- `init` generates a script that runs the subnet on a local chain and refuses any other
  network. Docker, deferred in ADR-0007, is needed only for that chain.
- A separate `sdk` dependency group pins the package for tests.

## Consequences

ADR-0006 still holds for installing and running the checker. The statement that the CLI
never touches a wallet or the network now has one documented, opt-in exception.
