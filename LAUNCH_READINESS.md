# Launch readiness

## My request

> NOW I WANT YOU TO WORK IN WAY WHERE, LET'S SAY YOU START WITH FRONT END, THEN I WANT YOU TO MAKE CURRENT UI, VERY PIXEL PERFECT, LIKE PERFECT ALIGNING ON EVERYTHING, PERFECTLY RESPONSIVE IN ALL SCREENS ETC ETC, A POLISHED PREMIUM UI...
>
> THEN I WANT YOU TO DO DEEP ANALYSIS OF EVERY PART OF PRODUCT ITSELF, THEN MAKE THINGS BETTER THERE TOO, I WOULD SAY MAKE THINGS WILD BUT STAY IN HACKATHON RULES... MAKE THE TOOL INSANELY BETTER... GO IN LOCK IN MODE TO WIN THIS HACKATHON...
>
> AND WHEN YOU'RE DONE WITH ALL IMPLEMENTATION THIS AND THAT... DO REALLY DEEP CLEAN UP BY REMOVING NOT-NEEDED DOCS AND DEAD CODE ETC ETC....
>
> DO PROPER COMMIT BY COMMIT NO CO AUTHOR IMPLEMENTATION...
>
> ps: maybe do consult `pm` command to make this prompt better.

## Profile

- **Product:** a CLI, MCP server and GitHub Action that attack a subnet's scoring with fake work, check its code against the real SDK v11, and probe its signature checks. A static page runs the same Python in the browser. Users: subnet owners and teams moving to v11.
- **Stack:** Python 3.10-3.14, Typer, Rich, uv. TypeScript, Vite, Pyodide. No server, database, account, model call or on-chain program.
- **Maturity:** v0 until the hackathon is over; 467 offline tests at the start; CI in GitHub Actions; Vercel deploys `main`.
- **Top risks:** a false confession, a stranger's code on the page, `fix` editing other people's files.

## Phases

| Command | Status | Sections covered | Commit | Reason or evidence |
|---|---|---|---|---|
| `/map` | running |  |  |  |
| `/spec` | pending | | | |
| `/solana-audit` | pending | | | |
| `/qa` | pending | | | |
| `/backend-audit` | pending | | | |
| `/db-audit` | pending | | | |
| `/ai-audit` | pending | | | |
| `/frontend-audit` | running |  |  |  |
| `/refactor` | pending | | | |
| `/test-gap` | pending | | | |
| `/deps` | pending | | | |
| `/ci` | pending | | | |
| `/tech-debt` | pending | | | |
| `/ux-flows` | pending | | | |
| `/a11y` | pending | | | |
| `/seo` | pending | | | |
| `/copy` | pending | | | |
| `/logo-loader` | pending | | | |
| `/redesign` | pending | | | |
| `/docs-refresh` | pending | | | |
| `/ship-gate` | pending | | | |
| `/debug` | pending | | | |
| `/incident` | pending | | | |

## Full check

Baseline (54548f1): `make check` PASS with 467 tests, 18 web tests, 15 browser tests, web build PASS. Migrations N/A.
Latest:

## Final acceptance

- [ ] Second pass over the whole diff:
- [ ] Definition of Done in `launch.md`, item by item:

## Decisions

- `my call:` the order is UI, product, audits, cleanup, because the request says so.
- `my call:` polish the current design; no redesign.
- `my call:` three upgrades, chosen by the judging weights (utility 25%, reliability 25%, ease 15%, extensibility 15%): judge scorers that compare miners in a full room (was a false verdict), find groups that collude, and mend what was found (`forge --mend`).
- `my call:` nothing is pushed without a yes, because a push to `main` deploys the page.

## Needs me

## Next step

Build the three upgrades in Decisions (`domain/forge/till.py`, `shop.py`, new `mend.py`), then run the audits from `/qa` on.
