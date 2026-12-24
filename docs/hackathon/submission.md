# Submission copy

Text for the HackQuest form. Fields may be named differently there.

**Project name**

SubnetReady

**One line**

Move a Bittensor subnet to SDK v11, then prove the v11 code is real.

**Track**

Developer Tools & Infrastructure

**Links**

- Live: https://subnetready.vercel.app
- Code: https://github.com/0xuser64bit/SubnetReady
- Pitch and go-to-market: https://github.com/0xuser64bit/SubnetReady/blob/main/docs/hackathon/pitch.md
- Evidence: https://github.com/0xuser64bit/SubnetReady/blob/main/docs/evidence.md
- Demo video: https://subnetready.vercel.app/demo.mp4

**Description**

Bittensor v11 replaced most of the SDK. Developers and coding agents learned from v10, so
the v11 code they write often calls names, arguments and `btcli` options that do not exist,
and Python only says so when the line runs.

SubnetReady records the API of the released `bittensor` 11.3.17 package and checks code
against it. It finds v10 leftovers, rewrites the mechanical ones, and verifies that the v11
code is real. Then it proves the result: it can generate a subnet that sets weights on a
local chain, and attack a running miner with forged and replayed signed requests.

It runs as a CLI, a GitHub Action, an MCP server for coding agents, and a web page that
runs the same Python engine in your browser. Checking needs no SDK, wallet or network.

Across 18 public subnet repositories it checked 6,332 SDK references and reported 4,288
findings, 2,722 of which `fix` cleared.

**How it is built**

Python 3.10+, `ast`, Typer and Rich. The API data is generated from the real wheel and
compared with it in CI. The page is TypeScript and Pyodide with no backend. The generated
subnet uses `bt.http_auth`, intents and typed reads from SDK v11.

**Prior work**

The first commit is from December 19, 2026, during the hackathon.

**Checkpoint #2 update**

The prototype works and is public. Since the first version, 13 text patterns became a
checker with 36 rules backed by the recorded SDK, plus verified rewrites, a GitHub Action,
an MCP server, a subnet generator tested on a local chain, and a live probe for miner
request signing. Next: demo video, PyPI release, and migration pull requests to public
subnets.
