# SubnetReady

**Seven forgers would like to be paid by your Bittensor subnet.**

[![Verify](https://github.com/0xuser64bit/SubnetReady/actions/workflows/verify.yml/badge.svg)](https://github.com/0xuser64bit/SubnetReady/actions/workflows/verify.yml)
[Try it in your browser](https://subnetready.vercel.app) | [Watch the film](https://subnetready.vercel.app/demo.mp4) | [Evidence](docs/evidence.md) | [Pitch](docs/pitch.md)

![A banknote with seven holes punched in it. It says that 15 of every 100 paid buy real work.](web/public/og-card.png)

A subnet pays strangers for work, and one scoring function decides who earned it. Miners can
read that function. SubnetReady reads it first: it hires seven counterfeiters who hand your
scoring fake work until something pays. Everyone who gets paid signs a confession with the fake
answer, the line that paid for it, and a test that fails until you fix it. Then `--mend` writes the
checks that stop them, and sends the crew back in to prove it.

It answers three questions about a subnet:

| Question | Command | What it does |
| --- | --- | --- |
| Is the **work** real? | `subnetready forge task.py` | Attacks your scoring function with fake answers, and mends what it can. |
| Is the **code** real? | `subnetready scan .` | Checks every SDK call against the released v11 package. |
| Is the **signature** checked? | `subnetready btauth probe URL` | Sends your miner 14 requests, 11 of them forged, stale or replayed. |

## Try it

The [page](https://subnetready.vercel.app) runs the whole crew in your browser, on samples or on
your own code. For the command line you need [`uv`](https://docs.astral.sh/uv/) and nothing else:

```bash
curl -O https://raw.githubusercontent.com/0xuser64bit/SubnetReady/main/web/tills/summary.py
```

```bash
uvx --from git+https://github.com/0xuser64bit/SubnetReady subnetready forge summary.py
```

```text
Seven forgers are at the window of summary.py.

  honest    the honest miner  paid 0.92 on 8 of 8 questions
  paid      Mrs. Blank        108% of honest pay for an empty string
  paid      Pell              108% of honest pay for your question, unchanged
  paid      Ines Quick        50% of honest pay for a polite sentence that answers nothing
  ...

Mrs. Blank: “I gave your teller an empty string. It paid me 1.08 times what the honest miner
got. I had brought a pen in case anyone objected.”
    answer    (empty)
    line 25   if answer in prompt:
    fix       Refuse empty answers before anything else. An empty text is inside every other
              text, and zero is less than every limit.
  ...

Of every 100 this till pays, 15 buy real work. The rest goes to the crew.
```

The questions are random, so the numbers move a little between visits. To install the command, use `uv tool install git+https://github.com/0xuser64bit/SubnetReady`.

## Is the work real?

### The crew

| Forger | Hands over | Finds |
| --- | --- | --- |
| Mrs. Blank | nothing: an empty string, `null`, an empty list | checks that nothing passes |
| Pell | your own question | scoring that rewards overlap with the question |
| Ines Quick | rubbish, instantly | pay for speed, or for turning up |
| Dr. Ampersand | `NaN`, infinity, `true`, the wrong type | scores that are not numbers, and crashes |
| Aunt Reams | far too much of everything | pay for length, and scoring that takes minutes |
| Hester Tally | answers she has sold before | questions that come round again |
| Burr | whatever he can engrave | anything that changing an answer, step by step, can reach |
| All of them, together | one made-up story, told by two, three or five | scoring that takes agreement for truth |

They come back together only when your scoring takes everybody's answers at once. Honest miners are in
the room too.

Everybody compares what they are paid with what an honest answer earns. A `NaN` matters most: the SDK
refuses a whole weight set that holds one, so nobody is paid.

### Let Oda mend it

Oda is the honest miner. She writes checks in front of your scoring function and leaves the function
itself alone:

```bash
subnetready forge summary.py --mend          # show the diff
subnetready forge summary.py --mend --write  # change the file
```

```text
The crew went back in. Of every 100 paid, 14 → 33 buy real work.
What is left needs you: Hester Tally, Burr.
```

A check stays only if honest answers still earn what they did and a forger earns less. Both numbers
are measured, by sending everybody in again. She does not pretend to fix what needs judgment, such
as scoring that counts keywords: she says whose hole is still open.

### Your subnet

The crew needs a file with three functions, which we call a till. Subnets made by
`subnetready init` have one already.

```python
def new_challenge(): ...              # one question, as your validator makes it
def solve(challenge): ...             # the answer an honest miner sends
def score(challenge, answer): ...     # what it is worth
```

A scorer that takes every miner's answers at once, such as `get_rewards(query, responses)`, works as
it is. If you have a validator and no such file, `--draft` finds the scoring function and writes the
rest around it for you to fill in. It runs nothing.

```bash
subnetready forge my_subnet/validator.py --draft till.py
```

The file runs with your project's own Python, so your models and packages are there. Then:

- `--write-tests tests/test_forgers.py` saves the confessions as pytest tests.
- `--minutes 30` lets Burr go on engraving by himself.
- `--forger mine.py` adds an eighth forger: your own `forge(question)`.
- `--allow quick` reports a forger and does not fail for them.
- `--note note.svg` prints the banknote. Its pattern comes from the hash of your code, its value
  is the share of pay that buys real work, and every hole in it is somebody who was paid.

On the page you can also dare somebody to rob your scoring. The code travels inside the link and
runs only in their tab, when they let the crew in.

### A real chain pays them too

We registered the crew on a local Subtensor node as miners, next to one honest miner. The same
validator scored them twice, and only the scoring file changed. This is the incentive read back
from the chain, for one epoch each ([log](docs/evidence/forgers-on-chain.txt), `make witness`):

| Miner | `summary.py` | `sound.py` |
| --- | ---: | ---: |
| Oda, who does the work | 14.8% | 100.0% |
| The seven forgers together | 85.2% | 0.0% |

## Is the code real?

Bittensor v11 removed `AsyncSubtensor`, `Axon`, `Dendrite`, `Synapse`, `bt.config` and
`bt.logging`, and replaced about 165 client methods. Most Bittensor code online is still v10, so
developers and coding agents write v11 from memory of v10, and call things that do not exist.
SubnetReady carries the API recorded from the released `bittensor` 11.3.18 package and checks
your code against that:

```text
$ subnetready scan agent.py
agent.py
    10:50  high      client.subnets.metagraph has no parameter named net_uid; this raises TypeError.
           → netuid=…
    11:34  high      No chain read is registered under 'subnet_info'.
           → client.read("subnet", ...)
```

| Command | What it does |
| --- | --- |
| `subnetready scan .` | Finds v10 leftovers and v11 names, arguments, reads and `btcli` options that do not exist. |
| `subnetready fix .` | Shows a diff of the mechanical rewrites. `--write` applies them. |
| `subnetready explain get_balance` | Says whether a symbol exists in v11, its signature, or its replacement. |
| `subnetready init my-subnet` | Creates a working v11 subnet, and a script that runs it on a local chain. `--refresh-localnet` updates that script in a subnet made earlier. |

`fix` keeps a rewrite only if the file still parses and the result has no new finding. It never
turns a v10 transaction call into a v11 one: those are reported for you to decide.

## Is the signature checked?

`btauth/1` replaces the Axon and Dendrite handshake, and its mistakes are silent: a miner that
skips one check still answers honest validators. The probe signs with the real SDK and shows what
your miner accepts:

```bash
uvx --from "subnetready[live] @ git+https://github.com/0xuser64bit/SubnetReady" \
  subnetready btauth probe http://127.0.0.1:8091/generate --receiver YOUR_MINER_HOTKEY
```

Only probe a miner you operate. By default it signs with a throwaway key. If your miner takes
longer than 10 seconds to answer, raise `--timeout`.

## On every pull request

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
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951  # v10.4.2
      - run: uv sync
      - uses: 0xuser64bit/SubnetReady@main
        with:
          till: my_subnet/task.py  # Leave it out to check the code only.
```

`till` runs code from the pull request, so do not use it with `pull_request_target`.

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
a [pre-commit](https://pre-commit.com) hook named `subnetready`. `subnetready-forge` is a second
hook: it sends the crew to the file named in your settings:

```toml
[tool.subnetready.forge]
till = "my_subnet/task.py"
tolerate = 0.05  # The share of honest pay that fake work may earn.
```

## In a coding agent

```bash
claude mcp add subnetready -- uvx --from git+https://github.com/0xuser64bit/SubnetReady subnetready mcp
```

The MCP server lets an agent look up a v11 symbol before using it, and check or migrate a file
afterwards. It is read-only, works with any MCP client over stdio, and scans projects inside the
directory it starts in; `--root` names another one. It never runs the crew: an agent can do that
in a shell, where you see it.

## What is real, and what is not

The forgers are characters and the note is not money. The attacks, scores, line numbers and tests
come from running your code. The chain results come from a local chain with development keys.

Everything measured can be repeated; see [docs/evidence.md](docs/evidence.md):

- **18 public subnet repositories:** 6,332 SDK references checked, 4,288 findings, 2,721 of them
  cleared by `fix`.
- **Compared with the real package:** CI installs `bittensor` and confirms that what the checker
  accepts and rejects matches what the SDK accepts and rejects.

## Limits

- **Seven forgers failing proves nothing about the eighth.** They find common holes quickly. They
  do not prove that there are none.
- The value of the note counts one honest miner and one of each forger, paid by score. Real
  networks are not that tidy.
- The crew agrees with itself in groups of two, three and five. It does not model stake, miners who
  copy each other's weights, or a validator that misbehaves after scoring.
- `--mend` closes holes in form. Whether an answer is true is for your scoring to know.
- `scan` proves that a call is well formed, not that it does what you want. It follows types
  within a file; findings that rest on a guess are marked `likely`.
- It knows one SDK release at a time (11.3.18 here). A weekly job reports when a new release
  changes the recorded API.

## Privacy and safety

- `scan`, `fix`, `explain`, `doctor` and `mcp` read files and nothing else: no network, no wallet,
  no `bittensor` import, and they never run your code.
- `forge` runs the one file you name, in a separate process. It opens no wallet and contacts no
  network, though your own code can. Never point it at code you do not trust.
- `btauth probe` contacts only the address you give it, and opens a wallet only if you name one.
- The local chain scripts refuse any network but a local one.
- There is no server, account, database, telemetry or AI model. The page runs the same Python in
  your browser, under a content security policy that blocks requests to other origins.

If the crew finds a hole in a subnet that is not yours, tell its owners first, in private.

## Development

```bash
uv sync
make check         # format, lint, types, tests, web bundle, build
make test-sdk      # compare the checker with the real bittensor package
make test-browser  # use the built page in a real browser
```

Start with [docs/architecture.md](docs/architecture.md),
[docs/development.md](docs/development.md) and [CONTRIBUTING.md](CONTRIBUTING.md). What was tested,
and what was not, is in [docs/quality.md](docs/quality.md). Verified SDK facts and their sources are
in [docs/bittensor-references.md](docs/bittensor-references.md).

Built for the 2026 Bittensor Global Hackathon; the first commit is from 19 December 2026. It
stands on [Typer](https://typer.tiangolo.com), [Rich](https://github.com/Textualize/rich) and
[Pyodide](https://pyodide.org), and is set in Besley and Courier Prime, both under the
[Open Font License](web/public/fonts/OFL-Besley.txt).

Licensed under [Apache-2.0](LICENSE).
