# SubnetReady

**Move a Bittensor subnet to SDK v11, then prove the v11 code is real.**

[![Verify](https://github.com/0xuser64bit/SubnetReady/actions/workflows/verify.yml/badge.svg)](https://github.com/0xuser64bit/SubnetReady/actions/workflows/verify.yml)
[Try it in your browser](https://subnetready.vercel.app) · [Watch the demo](https://subnetready.vercel.app/demo.mp4) · [Measured results](docs/evidence.md)

Bittensor v11 removed `AsyncSubtensor`, `Axon`, `Dendrite`, `Synapse`, `bt.config`
and `bt.logging`, and replaced about 165 client methods. Most Bittensor code online
is still v10, so developers and coding agents write v11 code from memory of v10.
The result often looks right and calls things that do not exist:

```text
$ subnetready scan agent.py
agent.py
    10:50  high      client.subnets.metagraph has no parameter named net_uid; this raises TypeError.
           → netuid=…
    11:34  high      No chain read is registered under 'subnet_info'.
           → client.read("subnet", ...)
    15:16  high      Alpha balances raise UnitMismatchError on .tao; alpha is not TAO.
           → Use .amount for the native value, or client.staking.stake_value_for_coldkey(...)
    20:35  high      bt.AddStake has no parameter named hotkey; this raises TypeError.
           → hotkey_ss58=…
```

SubnetReady does not guess what v11 looks like. It carries the API recorded from the
released `bittensor` 11.3.18 package (every export, method, argument, chain read,
transaction and `btcli` option) and checks your code against that.

## Try it

You need [`uv`](https://docs.astral.sh/uv/) and nothing else:

```bash
uvx --from git+https://github.com/0xuser64bit/SubnetReady subnetready scan .
```

To install the command:

```bash
uv tool install git+https://github.com/0xuser64bit/SubnetReady
```

## Migrate, verify, prove

| Step | Command | What it does |
| --- | --- | --- |
| Migrate | `subnetready scan .` | Finds v10 leftovers in Python, requirements, shell scripts and docs. |
| | `subnetready fix .` | Shows a diff of the mechanical rewrites. `--write` applies them. |
| Verify | `subnetready scan .` | Checks v11 names, arguments, reads and `btcli` options against the real SDK. |
| | `subnetready explain get_balance` | Says whether a symbol exists in v11, its signature, or its replacement. |
| Prove | `subnetready init my-subnet` | Creates a working v11 subnet and a script that runs it on a local chain. |
| | `subnetready btauth probe URL` | Sends 14 valid, forged and replayed requests to your running miner. |

`fix` keeps a rewrite only if the file still parses and the result has no new
finding. It corrects argument names, but it never turns a v10 transaction call into a
v11 one: those are reported for you to decide.

### In CI

```yaml
# .github/workflows/subnetready.yml
on: [push, pull_request]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: 0xuser64bit/SubnetReady@main
```

Findings appear as annotations on the pull request. For a project midway through its
migration, record today's findings and fail only on new ones:

```bash
subnetready scan . --write-baseline .subnetready.json
subnetready scan . --baseline .subnetready.json
```

Turn a rule off, or skip paths, in the project's `pyproject.toml`. To accept one line,
end it with `# subnetready: ignore[rule-id]`:

```toml
[tool.subnetready]
exclude = ["vendor/*"]
ignore = ["ignored-result"]
```

`scan` also writes `json`, `sarif` (GitHub code scanning) and `markdown`, and there is
a [pre-commit](https://pre-commit.com) hook named `subnetready`.

### In a coding agent

```bash
claude mcp add subnetready -- uvx --from git+https://github.com/0xuser64bit/SubnetReady subnetready mcp
```

The MCP server lets an agent look up a v11 symbol before using it, and check or
migrate a file afterwards. It is read-only and works with any MCP client over stdio. It
scans projects inside the directory it starts in; `--root` names another one.

### Attack your own miner

`btauth/1` replaces the Axon and Dendrite handshake, and its mistakes are silent: a
miner that skips one check still answers honest validators. The probe signs with the
real SDK and shows what your miner accepts:

```bash
uvx --from "subnetready[live] @ git+https://github.com/0xuser64bit/SubnetReady" \
  subnetready btauth probe http://127.0.0.1:8091/generate --receiver YOUR_MINER_HOTKEY
```

Only probe a miner you operate. By default it signs with a throwaway key. If your miner
takes longer than 10 seconds to answer, raise `--timeout`.

## Does it work?

Everything here can be regenerated; see [docs/evidence.md](docs/evidence.md).

- **18 public subnet repositories:** 6,332 SDK references checked, 4,288 findings,
  2,721 of them cleared by `fix`.
- **Compared with the real package:** CI installs `bittensor` and confirms that what
  the checker accepts and rejects matches what the SDK accepts and rejects.
- **A real chain:** the subnet from `init` registers, serves, scores and sets weights
  on a local Subtensor node, and its miner passes the probe 14 of 14.

## Limits

- It proves a call is well formed, not that it does what you want.
- It follows types within a file. An SDK object passed in from another module is
  checked only when its name or annotation makes the type clear; such findings are
  marked `likely`.
- It knows one SDK release at a time (11.3.18 here). A weekly job reports when a new
  release changes the recorded API.
- `btauth payload` builds and compares bytes. It does not verify signatures;
  `bt.http_auth.verify` does that, on your server.

## Privacy and safety

`scan`, `fix`, `explain`, `doctor` and `mcp` read files and nothing else: no network,
no wallet, no `bittensor` import. Only `btauth probe` sends requests, to the address
you give it, and it opens a wallet only if you name one. The local chain script refuses
any network but a local one. There is no server, account, database, telemetry or AI
model: results are deterministic. The [web playground](https://subnetready.vercel.app)
runs the same Python in your browser, under a content security policy that blocks
requests to other origins.

## Development

```bash
uv sync
make check      # format, lint, types, tests, web bundle, build
make test-sdk   # compare the checker with the real bittensor package
```

Start with [docs/architecture.md](docs/architecture.md),
[docs/development.md](docs/development.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
Verified SDK facts and primary-source URLs are in
[docs/bittensor-references.md](docs/bittensor-references.md).

Licensed under [Apache-2.0](LICENSE).
