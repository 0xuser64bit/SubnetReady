# SubnetReady: pitch and go-to-market

*2026 Bittensor Global Hackathon · Developer Tools & Infrastructure*
[Live](https://subnetready.vercel.app) · [Code](https://github.com/0xuser64bit/SubnetReady) · [Evidence](../evidence.md)

## The problem

Bittensor v11 is a new SDK under the old name. The networking stack, the config system
and about 165 client methods are gone. Every subnet has to migrate.

The hard part comes after the old names are gone. Years of tutorials, repositories and
model training data describe v10, so people and coding agents write "v11" code that calls
things v11 does not have. Python reports that only when the line runs. On a validator,
that is a missed weight set.

Even careful sources slip. In Bittensor's own documentation we found commands with options
that the released `btcli` does not accept. While building this project, our own localnet
script invented an argument for `bt.AddStake`; the SDK rejected it, and so does the checker.

## The product

SubnetReady records the complete public API of the released v11 package, 1,845 symbols in
all, and checks code against it.

1. **Migrate.** `scan` finds v10 code. `fix` rewrites what is mechanical and drops any
   rewrite that does not check clean.
2. **Verify.** `scan` then checks that every v11 name, argument, chain read and `btcli`
   option exists. In an editor, an agent asks the MCP server before it writes the call.
3. **Prove.** `init` creates a subnet that runs on a local chain and sets real weights.
   `btauth probe` attacks a running miner with forged and replayed requests.

It works on the command line, on pull requests, in Claude Code or Cursor, and in the
browser. Checking needs no SDK install, wallet, account or network.

## Why it is different

Several good tools find v10 patterns with a list of rules. A list can only catch mistakes
someone wrote down. `client.subnets.metagraph(net_uid=7)` matches no v10 pattern, because
it was never v10 either. SubnetReady catches it because the real signature says `netuid`.

The same data is compared with the real package in CI, and a weekly job reports when a new
SDK release changes it. The tool stays useful after the migration is over: the next SDK
release is another recorded API.

## Evidence

- 18 public subnet repositories, 6,332 SDK references, 4,288 findings; `fix` cleared 2,722.
- A mistake found in the documentation of a subnet that is already on v11.
- A generated subnet that completed a validation round on a local Subtensor chain, with
  weights read back from chain state, and a miner that passed the probe 14 of 14.

[Method, limits and how to repeat it](../evidence.md).

## Who uses it, and how they find it

**First users:** the subnet teams still on v10. Migration is a task they already have, and
one command shows its size without an install.

| Step | What we do | How we know it worked |
| --- | --- | --- |
| January 2027 | Publish to PyPI and the GitHub Marketplace. Report the documentation mistakes upstream. Send small migration pull requests to public v10 subnets. | Merged pull requests |
| February | Offer the Action to subnet template maintainers, so new subnets start with the check. | Repositories running the Action |
| March onward | Record each SDK release on the day it ships and publish what changed. | Teams using it for a second upgrade |

**Distribution** comes from the work itself: a migration pull request names the tool that
made it, and the Action annotates every pull request after that.

**Cost** is close to zero. There is no server; the page is static files.

**Sustainability.** The tool stays open source under Apache-2.0. If teams rely on it, the
natural paid work is migration help and SDK upgrade support for subnets that cannot pause
to do it themselves. Nothing is sold today.

## Next

- Follow types across files in a project.
- Record several SDK releases, so a project can check an upgrade before making it.
- Extend the probe to request limits and concurrency.
