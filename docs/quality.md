# Quality

What is tested, what has been wrong, and what is still open. Every number here comes from a run.

## How each part is tested

| Part | How | Where |
| --- | --- | --- |
| Engine, CLI, MCP, reports | 535 offline tests | CI, on Python 3.10, 3.12 and 3.14 |
| Agreement with the SDK | every recorded name and signature against `bittensor` 11.3.18 | CI, `make test-sdk` |
| The page | 29 tests of the built page under its production headers: phone and desk, early clicks, failed downloads, hostile dares, repairs, keyboard, reduced motion, axe | CI, in Chromium, Firefox and WebKit |
| Page logic | 18 unit tests | CI, `npm test` |
| A generated subnet | its own tests, and a validation round on a local chain | CI, `make test-starter LOCALNET=1` |
| The forgers on a chain | eight miners, two scoring files, incentive read back | CI, `make witness` |
| The Action | v10 code, v11 code, a till with holes and one without | CI |
| Repairs | 2,000 random tills with 17 shapes of answer and 10 kinds of scoring: no repair broke a file or cost an honest miner their pay | by hand, 2027-01-02 |

## Defects fixed

Each was reproduced first. All but the one marked have a regression test.

| Severity | Defect |
| --- | --- |
| High | A scorer that compares miners was judged on one answer at a time, so its verdict meant nothing |
| High | In subnets made by `init`, one odd answer ended the round for every miner, and one `NaN` stayed in the moving average |
| High | The page waited for ever when the connection was cut while Python was on its way |
| High | The page's buttons did nothing until two files had arrived |
| High | `btauth probe` passed a slow miner that had no replay protection |
| High | The MCP server could scan any directory on the machine |
| High | `fix` changed a version pinned by hash, which breaks the install |
| High | The page kept old findings next to new code when the engine was slow or had failed |
| Medium | A hostile dare could draw its own page over ours. Found before it was published |
| Medium | The page could offer a repair that left the note worth less |
| Medium | A scorer that ended its own process during a repair took the finished visit with it |
| Medium | In a scorer that compares miners, an answer that turned another miner's score into `NaN` was reported as refused |
| Medium | A scoring function with type hints, or with a slow honest miner, could not be mended |
| Medium | Burr missed a scorer that pays for any one letter of the answer in 8 of 120 visits; now in 0 of 600 |
| Medium | A file with a byte order mark could not be mended |
| Medium | Burr stopped at the first small payment, and missed an answer that could be had letter by letter |
| Medium | A repair within a second of the last run was not seen, because of Python's bytecode |
| Medium | One rejected rewrite left 28 of 40 good ones unapplied |
| Medium | 8,000 findings took 12.99 s; now 0.31 s (no test; measured by hand) |
| Medium | Long expressions and deep nesting crashed the scan |

## Not covered

- Screen readers and Windows. axe, the keyboard and three browser engines are covered.
- Real phones. Small screens and touch are emulated.
- How common scoring holes are in live subnets. We do not publish what we find in other people's code.

## Known debt

| Item | Cost | When to pay it |
| --- | --- | --- |
| `domain/pyscan.py` holds imports, inference and rewrites in one 1,500-line class | slower reviews; its branches are flat type switches, so the risk is low | when a rule needs state that does not fit the class |
| The btauth payload is written twice, in `domain/auth.py` and `web/src/auth.ts` | they can drift; the page is held to the published vectors by a test | when the inspector gains a feature |
| Typer is locked at 0.29.1 on Python 3.10 | no fixes from newer versions | when Python 3.10 support ends |
