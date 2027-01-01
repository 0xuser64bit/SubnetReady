# QA report

## 2027-01-02, with the forgers

Run from fresh clones, on macOS with Python 3.12 unless it says otherwise.

| Surface | How it was tested |
| --- | --- |
| Engine, CLI, MCP, reports | 467 offline tests, also on Linux with Python 3.10, 3.12 and 3.14 |
| Agreement with the SDK | 178 tests against `bittensor` 11.3.18; `make surface-check` |
| Generated subnet | its own 22 tests, on Python 3.14; one validation round on a local chain |
| Forgers on a chain | `make witness`: eight miners, two scoring files, incentive read back |
| Action | on GitHub's machines: v10 code, v11 code, a till with holes and one without |
| Built wheel | `forge`, `scan`, `explain`, `btauth golden`, `init` and the MCP server |
| Web page | 18 unit tests; 15 in Chromium with production headers: desktop and phone, early clicks, failed downloads, a dare, a hostile dare, saved tests, keyboard, reduced motion, axe |

| Severity | Defect fixed | Regression test |
| --- | --- | --- |
| High | In subnets made by `init`, one odd answer ended the round for every miner, and one `NaN` stayed in the moving average | the starter's own tests |
| High | The page's buttons did nothing until two files had arrived, or ever, if one failed | `tests/browser` |
| High | When the connection was cut while Python was on its way, the page waited for ever. Found on the published page, where 9 of 34 dares had no result after 15 seconds | `web/tests/steady.test.ts`, `tests/browser` |
| Medium | An early click on a dare link started a visit to the sample instead, and lost it | `tests/browser` |
| Medium | A repair of the same size within the same second was not seen, because of Python's bytecode | `tests/test_forge_cli.py` |
| Low | One recorded note differed between macOS and Linux by a tenth of a unit | `tests/test_note.py` |
| Medium | Burr stopped at the first small payment, and missed that a whole answer could be had letter by letter | `tests/test_forge.py` |
| Medium | Clicking the banknote threw the result away | `tests/browser` |
| Medium | A hostile dare could draw its own page over ours. Found before this was published | `tests/browser` |
| Low | Hester reseeded Python's global random numbers and left them so | `tests/test_forge.py` |
| Low | Long sentences broke in the middle of a word in a terminal | `tests/test_struck.py` |

Not covered: browsers other than Chromium, screen readers and Windows.

## 2026-12-28

Every defect below was reproduced before it was fixed.

## Coverage

| Surface | How it was tested |
| --- | --- |
| Engine, CLI, MCP, reports | 299 offline tests; every command in the README run from the built wheel |
| Agreement with the SDK | 175 tests against `bittensor` 11.3.18; `make surface-check` |
| Real code | 18 public repositories: 1,900 files, 6,332 references |
| Probe | the real SDK against good, slow and careless servers |
| Generated subnet | its own 7 tests; one validation round on a local chain, in CI |
| Action | run in CI on a v10 and a v11 project; simulated with an oversized report |
| Web page | 8 unit tests; the built page in Chromium with production headers, at 1211, 375 and 320 px, by keyboard, with axe, and with the engine script and the runtime failing |

## Defects fixed

| Severity | Defect | Regression test |
| --- | --- | --- |
| High | `btauth probe` passed a slow miner that had no replay protection | `tests/test_probe.py`, `tests/sdk` |
| High | The MCP server could scan any directory on the machine | `tests/test_mcp.py` |
| High | `fix` changed a version pinned by hash, which breaks the install | `tests/test_fix.py` |
| High | The web page kept old findings next to new code when the engine was slow or had failed | `web/tests/engine.test.ts`, browser |
| Medium | One rejected rewrite left 28 of 40 good ones unapplied | `tests/test_fix.py` |
| Medium | `fix` put an import above the shebang, and rewrote logging when the name was taken | `tests/test_fix.py` |
| Medium | 8,000 findings took 12.99 s; now 0.31 s | none; measured by hand |
| Medium | Long expressions and deep nesting crashed the scan, and stopped Python in the browser | `tests/test_scan.py`, browser |
| Medium | The action failed when the report was larger than a job summary | simulated run |
| Medium | Annotations pointed at no file when `path` was a subdirectory | `tests/test_cli.py` |
| Medium | Mistakes in `[tool.subnetready]` were ignored, and `fix` did not read it | `tests/test_scan.py` |
| Medium | The drift job compared the pinned release with itself | run by hand; it reported 11.3.18 |
| Medium | Every unknown address on the site answered 200 | `tests/test_web.py` |
| Low | A line break in the method, sender or receiver shifted the signed payload | `tests/test_auth.py` |
| Low | Layout shift 0.346 → 0, contrast, heading order, 12 px of sideways scroll at 320 px | browser |

## Limits

- Browser checks ran in Chromium only. Screen readers were not used; axe and the keyboard were.
- No load test: nothing here is a server.
