# Bittensor v11 API map (compact reference)

Source of truth is the official documentation, not this file. This is a quick
map to avoid v10 assumptions; re-verify against the URLs below before coding.

## Primary sources

- Migration: https://www.bittensor.com/docs/migration
- SDK: https://www.bittensor.com/docs/sdk
- Signed requests: https://www.bittensor.com/docs/guides/signed-requests
- PyPI version metadata: https://pypi.org/pypi/bittensor/json
- Releases: https://www.bittensor.com/releases

## Package / version facts

- One package `bittensor` 11.x includes SDK, `btcli`, and wallet support.
- Removed: `bittensor-cli`, `bittensor_wallet` (wallet is `bittensor.wallet`).
- Python `>=3.10,<3.15`; wheels for Linux/macOS; Windows via WSL.
- `[cli]` / `[evm]` extras are empty.

## Structural changes

| Gone in v10 | v11 replacement |
| --- | --- |
| `AsyncSubtensor`, `bt.initialize()` | `await bt.Subtensor()` / `async with` |
| ~165 `Subtensor` methods | typed reads: `client.balances`, `client.subnets`, ... |
| transaction methods on client | intents + `client.plan()` / `client.execute()` |
| `ExtrinsicResponse` | `ExtrinsicResult` + `bt.ErrorCode` + `.remediation` |
| `bt.Axon` / `Dendrite` / `Synapse` | your own HTTP stack + `bt.http_auth` |
| `bt.config` / `bt.logging` | your own args + stdlib `logging` |
| `weight_utils` preprocessing | floats/dicts in `bt.SetWeights` |
| `query_subtensor`, `query_map`, ... | `client.query()` / `query_map()` / `constant()` |

## Money and results

- `bt.tao(x)`, `bt.alpha(x, netuid)`, `bt.rao(x)`; balances are unit-tagged.
- Cross-unit arithmetic or `.tao` on alpha raises `bt.UnitMismatchError`.
- Branch on `result.error.code`, never message strings.
- `bt.Policy(max_spend_tao=..., allowed_netuids=[...])` bounds executions.

## Signed requests (btauth/1)

- `bt.http_auth.sign(wallet, method=..., path=..., body=raw_bytes, receiver_ss58=...)`
  and `bt.http_auth.verify(headers, body, method=..., path=..., self_hotkey_ss58=...)`.
- Eight-line payload, no trailing newline: `btauth/1`, scheme, uppercase method,
  raw request target, lowercase SHA-256 body, nanosecond nonce, sender SS58,
  receiver SS58 or `-`.
- Hash raw bytes before parsing; rebuild percent-encoded target server-side.
- Pin trusted sender crypto scheme; never trust `X-Bittensor-Crypto` from client.
- Replay store is in-process by default; shared store needed for multi-process.
- Golden vectors in the guide are the test fixtures for future conformance work.

## Environment variables

`BT_NETWORK` (was `BT_SUBTENSOR_NETWORK`), `BT_WALLET` (was `BT_WALLET_NAME`),
`BT_WALLET_HOTKEY`, `BT_WALLET_PATH`, `BT_WALLET_PASSWORD[_FILE]`.
