# Launch readiness

Status on 2027-01-01. The version stays at v0 until the hackathon is over. Details: [QA_REPORT.md](QA_REPORT.md),
[TECH_DEBT.md](TECH_DEBT.md), [docs/architecture.md](docs/architecture.md),
[CHANGELOG.md](CHANGELOG.md).

**Product:** a CLI, MCP server and GitHub Action that attack a subnet's scoring with fake work,
check its code against the real SDK v11, and probe its miner's signature checks, plus a static
page that runs the same Python in the browser. No server, database, account, model call or
on-chain program.

## Phases of 2026-12-28, before the forgers

| Phase | Decision | Result |
| --- | --- | --- |
| map | ran | `docs/architecture.md` was accurate; it gained the risky areas. My call: no second architecture file at the root. |
| spec | skipped | nothing unfinished or ambiguous was planned |
| qa | ran | [QA_REPORT.md](QA_REPORT.md) |
| backend-audit | ran | CLI, MCP server, file handling and the probe |
| frontend-audit, ux-flows | ran | failure states, slow start, undo, 320 px to desktop |
| a11y | ran | axe: 2 rules failing before, 0 after, on all three tabs; keyboard path checked |
| seo | ran | canonical link, sitemap, robots, structured data, real 404 |
| copy | ran | error and loading messages, social card, 404 page |
| refactor | ran, narrow | rewrite selection in `fix.py`; hero report moved to build time |
| test-gap | ran | 187 → 299 offline tests, 86% → 93% coverage, 8 web tests |
| deps | ran | `npm audit` and `pip-audit`: no known vulnerabilities |
| ci | ran | pinned actions, time limits, Python 3.14, web tests, a drift job that works |
| tech-debt | ran | [TECH_DEBT.md](TECH_DEBT.md) |
| docs-refresh | ran | documented commands run from the built wheel |
| ship | ran | gates below |
| ai-audit | skipped | no model is called; MCP input handling was part of the backend audit |
| db-audit, solana-audit | skipped | no database, no on-chain program |
| incident | skipped | no live symptoms |
| redesign, logo-loader | skipped | the design is consistent and legible in the browser; no loader exists |

## Gates

| Gate | Command |
| --- | --- |
| Format, lint, types, tests, bundle, build | `make check` |
| Agreement with the SDK | `make test-sdk`, `make surface-check` |
| Generated subnet | `make test-starter`, and with `LOCALNET=1` in CI |
| Forgers on a chain | `make witness`, also in CI |
| Web page | `cd web && npm ci && npm test && npm run build` |
| Web page in a browser | `make test-browser`, by hand |
| Action | the `action` job in CI |

`main` is ready when all of them pass in CI and the live page works.
Rollback steps are in [docs/development.md](docs/development.md#rolling-back).

## Needs the owner

- The hackathon registration, video upload and submission. The pitch is in
  [docs/pitch.md](docs/pitch.md), and the video is `web/public/demo.mp4`.
- Watching the film once with the sound on: its levels were measured, but nobody has listened to it.

## Accepted limits

- `@main` is the documented action version, because there are no releases before the hackathon is over.
  The same goes for PyPI: the documented install uses the Git address.
- The page and the CLI know one SDK release at a time; the weekly drift job says when to move.
- There is no error reporting from the page or the CLI. That is deliberate: neither sends
  anything anywhere.
