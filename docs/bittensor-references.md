# Verified Bittensor Technical References

**Last verified:** 2026-12-24
**Rule:** Never rely on model memory or outdated tutorials for SDK APIs. Fetch
the primary source, inspect the installed SDK interfaces, and record the fact
here with its source URL and version context.

## Package and support

| Topic | Primary source | Verified fact |
| --- | --- | --- |
| v11 migration | https://www.bittensor.com/docs/migration | v11 replaces `bittensor` 10.x, `bittensor-cli` 9.x, and `bittensor_wallet` with a single `bittensor` 11.x package (library + `btcli`). |
| Version and Python | https://pypi.org/project/bittensor/ | Latest verified: 11.3.18; `requires-python = ">=3.10,<3.15"`; Apache-2.0. |
| Release context | https://www.bittensor.com/releases/v431-upgrade | v11 shipped with the V431 monorepo release (July 2026), built on a Rust core; chain/SDK/CLI/docs released together from `RaoFoundation/subtensor`. |
| Install | https://www.bittensor.com/docs/migration | `uv pip install bittensor`; `[cli]` and `[evm]` extras are empty; do not pin `<11`. |

## SDK model (current v11)

Source: https://www.bittensor.com/docs/sdk

- `bt.Subtensor()` — one client; blocking when used directly, async when
  awaited. `AsyncSubtensor` is gone. No `close()` is required.
- `bt.Wallet("coldkey", "hotkey")` — wallet support is `bittensor.wallet`;
  the separate `bittensor_wallet` package is superseded. On-disk keyfiles are
  compatible.
- `bt.tao()`, `bt.alpha(amount, netuid)`, `bt.rao()` — balances are unit-tagged;
  cross-unit arithmetic raises `bt.UnitMismatchError`.
- Mutations are intents (`bt.Transfer`, `bt.AddStake`, `bt.SetWeights`, ...)
  executed via `client.plan(intent, wallet)` and `client.execute(intent, wallet)`.
- Results are data: `ExtrinsicResult.success`, `.error.code` (`bt.ErrorCode`),
  `.error.remediation`. Branch on `.code`, not message strings.
- `bt.Policy(max_spend_tao=..., allowed_netuids=[...])` bounds what a client may
  execute.
- Named reads live on namespaces (`client.balances`, `client.subnets`,
  `client.staking`, ...); generic accessors cover the rest.
- Verify live catalogs with `bt.intents.list_tools()` and
  `bt.reads.list_reads()` rather than guessing.

## Miner–validator HTTP identity (btauth/1)

Source: https://www.bittensor.com/docs/guides/signed-requests

- v11 has **no** `Axon`, `Dendrite`, `Synapse`, `StreamingSynapse`, or `Tensor`.
  Bring your own HTTP server/client.
- `bt.http_auth.sign(wallet, method=..., path=..., body=..., receiver_ss58=...)`
  produces signed headers; `bt.http_auth.verify(...)` checks them.
- Signature covers eight newline-joined lines: version marker `btauth/1`,
  scheme, uppercase method, raw request target, lowercase SHA-256 of raw body,
  nanosecond nonce, sender SS58, receiver SS58 or `-`. No trailing newline.
- Hash the **raw received bytes** before parsing; rebuild the percent-encoded
  request target on the server (ASGI `path` is decoded; use `raw_path`).
- Pin the sender's trusted crypto scheme from server configuration; never
  trust the `X-Bittensor-Crypto` header for verification.
- Verification errors are `AuthError` subclasses: `MalformedAuth`,
  `WrongReceiver`, `StaleRequest`, `ReplayedRequest`, `BadSignature`.
- Nonce replay window is in-process by default; multi-process servers need a
  shared `NonceStore`. No Redis or other service is added in the foundation.
- Golden test vectors exist in the guide; use them when implementing auth
  conformance, with isolated test identities only.

## Behavior confirmed by running 11.3.17

- `verify` needs a trusted scheme for the sender: pass `expected_crypto_type=...`, or set
  `trusted_sender_schemes` with `bt.http_auth.configure_verifier`. 11.0.2 had neither.
- The blocking client has no `collateral` namespace; the async client does.
- `execute` returns most failures as data, but preflight failures raise `ChainError`.
- `.tao` on an alpha balance raises `UnitMismatchError`. `Balance * int` raises
  `TypeError`.
- `ServeAxon` refuses loopback addresses.
- On a local chain, weights are rate limited for 100 blocks after registration, and
  owner operations are refused during the protected weights window: the last
  `AdminFreezeWindow` (10) blocks before an epoch. `Tempo` is 10 there too, so only one
  block in ten is open, and root is refused as well. Root can set the window to 0.

The complete recorded API is `src/subnetready/data/sdk-surface.json`.

## Environment variables (v11)

Source: https://www.bittensor.com/docs/migration

- `BT_NETWORK` replaces `BT_SUBTENSOR_NETWORK`.
- `BT_WALLET` replaces `BT_WALLET_NAME`; `BT_WALLET_HOTKEY` and `BT_WALLET_PATH`
  are unchanged.
- `BT_WALLET_PASSWORD` / `BT_WALLET_PASSWORD_FILE` support non-interactive
  coldkey unlock. Never log or commit these values.
- `bt.logging` is gone; use standard `logging` under `bittensor.*`.

## Golden vectors used by this product

`src/subnetready/data/auth-spec.json` pins the official guide's fixtures:

- sender `//Alice` sr25519 `5GrwvaEF...utQY`, ed25519 `5FA9nQDV...TTpu`,
  receiver `//Bob` `5FHneW46...694ty`.
- nonce `1752076800000000000`, body `{"prompt": "hello"}` (19 bytes),
  target `POST /generate?stream=false`.
- body SHA-256
  `341c57448e531310fbbe83f44cea2a5e838bd9e8a6b82b269f01d0dbbc23c3cc`.
- The eight-line payload has no trailing newline; nonce stays a string (it
  exceeds JavaScript's safe integer range).

These are copied from the primary source above, not invented. The product's
inspector builds and compares payload bytes; it does not verify signatures.

## How to re-verify

1. `curl -s https://pypi.org/pypi/bittensor/json` for the newest release.
2. `make surface-check` rebuilds the recorded API and guide and compares them.
3. `make test-sdk` compares the checker's verdicts with the installed package.
4. Update this file when a fact above changes.
