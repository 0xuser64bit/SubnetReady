# Evidence

What was measured, how, and how to repeat it. Results are for `bittensor` 11.3.18. Sections 1 to 5
were recorded on 2026-12-28, and the others on 2027-01-01.

## 1. The checker agrees with the real SDK

`make test-sdk` installs the pinned `bittensor` and compares it with the checker:
every recorded name must exist, recorded signatures must match, calls the checker
rejects must raise in Python, and `btcli` options must match the real command parser.
The same job runs in CI. `make surface-check` rebuilds the recorded API from the
package and fails if it differs from the committed file.

## 2. Public subnet repositories

[`scripts/evidence.py`](../scripts/evidence.py) downloads 18 public repositories at
fixed commits, scans them, applies `fix` in memory and scans again.

| | |
| --- | ---: |
| Files read | 1,900 |
| SDK references checked | 6,332 |
| Findings | 4,288 |
| Cleared by `fix` | 2,721 |

`bt.logging` accounts for 2,588 of the findings, so the total overstates how varied the
work is. The [full table](evidence/public-subnets.md) lists every repository and rule.
Most of these projects pin v10 on purpose: a finding there means "this must change for
v11", not "this is broken today".

Two results from projects already on v11:

- **kubetee-subnet** documents `btcli tx set-min-collateral --amount-alpha`. The option
  in 11.3.18 is `--min-alpha`.
- **bitcast-x** pins 11.0.2 and calls `bt.http_auth.verify` without a trusted signature
  scheme. That is correct on 11.0.2, which had no such setting. Current releases reject
  the request, so it would break on upgrade.

## 3. Official documentation

The same checks over 955 pages of Bittensor's documentation found a few examples that
do not match the released package. Each was confirmed against the SDK by hand:

- `collateral` reads shown on the blocking client, which has no such namespace.
- `btcli stake transfer --destination-hotkey`; the option is `--dest-hotkey`.
- `--wallet.name` in the post-quantum migration guide; v11 uses `--wallet`.

If the reference material contains these, people and agents copying it will too.

## 4. A generated subnet on a real chain

`make test-starter LOCALNET=1` runs `subnetready init`, then the generated script
against a local Subtensor node. It creates a subnet, registers a validator and a miner,
sends signed work, scores it, sets weights and reads them back from the chain.
[Output of one run](evidence/localnet-run.txt).

To repeat it, start the node first:

```bash
docker run --rm -d --name subtensor -p 9944:9944 ghcr.io/raofoundation/subtensor-localnet:testnet
```

```bash
make test-starter LOCALNET=1
```

## 5. The miner under attack

`subnetready btauth probe` against that running miner: three valid requests accepted,
eleven forged, stale or replayed requests refused.
[Output of the run](evidence/btauth-probe.txt).

## 6. A chain that pays the forgers

`make witness` registers eight miners on a local Subtensor node: Oda, who does the work, and the
seven forgers. One validator asks all of them the same questions, scores the answers with
`web/tills/summary.py`, and sets weights. Then it does the same with `web/tills/sound.py`. These
are the shares of one epoch's incentive, as the chain reports them:

| Miner | `summary.py` | `sound.py` |
| --- | ---: | ---: |
| Oda | 14.8% | 100.0% |
| Mrs. Blank | 14.8% | 0.0% |
| Pell | 14.8% | 0.0% |
| Ines Quick | 7.3% | 0.0% |
| Dr. Ampersand | 4.4% | 0.0% |
| Aunt Reams | 14.8% | 0.0% |
| Hester Tally | 14.8% | 0.0% |
| Burr | 14.2% | 0.0% |

[Output of the run](evidence/forgers-on-chain.txt). The chain is local and the keys are development
keys, so nobody lost anything. The two scoring files were written for this project, and the first
has its holes on purpose: this shows that a chain pays what the scoring says, not how common such
holes are.

## 7. How reliable the search is

Burr searches at random, so he can have bad luck. On a scorer that gives one sixteenth of the pay
for each right letter, with 4,000 tries, he got more than 40% of honest pay or the whole answer in
952 of 960 visits. The other forgers always try the same things. This was measured once, with a
script that is not kept here; `tests/test_forge.py` holds one such visit with fixed dice.
