# Product brief

**Problem.** Bittensor v11 replaced most of the SDK. Subnet teams must migrate, and the
code they and their agents write is shaped by years of v10 examples. A call that does
not exist in v11 fails only when it runs, which on a validator means missed weights.

**Users.** Subnet owners migrating a v10 repository; developers starting on v11; coding
agents writing either.

**Position.** Other tools match v10 patterns. SubnetReady also checks that the v11 code
is real, against the API recorded from the released package, and then proves the result
on a local chain. Migrate, verify, prove.

## Implemented

| Capability | Surface |
| --- | --- |
| Find v10 code and v11 mistakes | `scan`, web page |
| Rewrite mechanical changes | `fix`, web page |
| Look up a symbol | `explain`, `mcp`, web page |
| Create a working v11 subnet | `init` |
| Run it on a local chain | generated `scripts/localnet.py` |
| Probe a miner's request signing checks | `btauth probe` |
| Inspect `btauth/1` payloads | `btauth payload`, `btauth golden`, web page |
| Check in CI | GitHub Action, SARIF, baseline, pre-commit |
| Serve coding agents | `mcp` |

## Not planned

- Hosted services, accounts, databases, telemetry or paid APIs.
- Mainnet transactions, or storing keys.
- An AI model inside the tool. Results are deterministic.
- Replacing `bt.http_auth.verify`.
