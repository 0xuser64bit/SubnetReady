---
name: bittensor-v11-engineering
description: Research and implement current Bittensor SDK v11 integrations. Use for any task touching Bittensor APIs, wallet/network/client code, miner-validator HTTP auth, migration from v10, or SDK compatibility diagnostics.
---

# Bittensor v11 Engineering

Use this skill whenever code, docs, or diagnostics involve the Bittensor SDK.
The single rule: **v11 is the only current API. Never assume v10 behavior.**

## Procedure

1. **Establish the version.** Read `docs/bittensor-references.md` for recorded
   facts, then verify against a primary source (see `references/v11-api-map.md`).
   If the SDK is installed, print `bt.__version__` and inspect actual interfaces.
2. **Reject legacy assumptions.** Treat any of these as bugs to fix, not APIs to
   use: `bt.AsyncSubtensor`, `bt.Axon`, `bt.Dendrite`, `bt.Synapse`,
   `bittensor-cli`, `bittensor_wallet`, `bt.config`, `bt.logging`,
   `weight_utils`, `get_balance`-style method zoo, `query_subtensor`.
3. **Inspect real interfaces.** When `bittensor` is installed, verify names and
   signatures before writing code:
   - `bt.intents.list_tools()` for transaction ops.
   - `bt.reads.list_reads()` for chain reads.
   - `help(bt.Subtensor)`, `help(bt.http_auth)` for signatures.
   If the SDK is not installed, fetch official docs; do not guess signatures.
4. **Implement minimally.** v11 model:
   - `bt.Subtensor()` is one client (blocking direct, async awaited).
   - Reads are typed namespace methods; mutations are intents via
     `plan`/`execute`; results are data with `error.code` / `.remediation`.
   - Miner-validator identity is `bt.http_auth.sign` / `verify` (btauth/1),
     with your own HTTP framework. There is no built-in server/client.
5. **Verify honestly.** Preview mutations with `client.plan(...)`. Use isolated
   test identities and `test`/localnet endpoints. Never claim a mocked call
   proves a real integration. No mainnet transactions or secrets.
6. **Synchronize context.** Update `docs/bittensor-references.md`, affected
   ADRs, `domain/capabilities.py`, and `CLAUDE.md` when SDK facts or versions
   change. Run `make check`.

## Scope guard

Run `uv run subnetready explain SYMBOL` before using a v11 name, and
`uv run subnetready scan FILE` on code you wrote. `data/sdk-surface.json` is the recorded
API; regenerate it with `make surface`, never edit it. Signature checks and chain calls
belong in `integrations/` or in `templates/subnet/`, with isolated test identities.

## Progressive reference

- `references/v11-api-map.md` — compact v10→v11 map, signed-request wire format,
  environment variables, and primary-source URLs. Load only when needed.
