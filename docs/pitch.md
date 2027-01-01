# Pitch

For the 2026 Bittensor Global Hackathon, Track 2: Developer Tools and Infrastructure.

## In one breath

A Bittensor subnet pays strangers for answers, and one scoring function decides who earned it.
SubnetReady hires seven counterfeiters who hand that function fake work until something pays.
Each one who is paid signs a confession: the fake answer, the line that paid for it, and a
failing test. Then the honest miner writes the checks that stop them, and the crew goes back in to
prove it.

## The problem

- **Scoring is the product.** Emission follows weights, and weights follow scores. A miner who
  finds an answer that is cheap and well paid takes the share of everybody who does the work.
- **Miners can read it.** Subnet code is often public, and the one person who studies the scoring
  for holes gains from them.
- **It fails quietly.** Nothing crashes when an empty string earns full marks. And when a score is
  `NaN`, the SDK refuses the whole weight set, so honest miners are not paid either.
- **Ordinary tests do not look for it.** They ask whether a good answer scores well. Nobody writes
  the test for an empty string that scores better.

Two older problems come first for anybody moving to SDK v11: code written from memory of v10, and
signature checks that were left out. SubnetReady covers those too, with the same idea: do not ask
whether it looks right, try to get past it.

## Who it is for

| Who | When | What they run |
| --- | --- | --- |
| Subnet owners | before launch, and on every change to scoring | the GitHub Action with `till` |
| Teams building a first subnet | on the first day | `subnetready init`, which comes with the crew |
| Developers moving from v10 | once, and then in CI | `scan` and `fix` |
| Coding agents | while they write | the MCP server |

## How it reaches them

1. **Nothing to install.** The page runs the crew on your own code in your browser. Nothing is
   sent anywhere, which matters to somebody whose scoring is not public yet.
2. **Dares.** An owner who thinks their scoring is safe can put it in a link and dare others to rob
   it. Everybody who opens the link is using the tool.
3. **The banknote.** It is made from the hash of your code, and it says what your scoring is worth.
   People can show it, and it changes when the code does.
4. **The starter.** Every subnet made with `subnetready init` has the crew in its CI already.
5. **Private reports.** Run the crew on public subnets, tell the owners in private, and offer the
   fix with the test. Nothing is published without them.

These are plans, apart from the features in them, which work today. There are no users to report
yet.

## What keeps it alive

It is open source under Apache 2.0, with no server, account or model to pay for, so it costs
nothing to keep running. The engine has no dependencies, and each forger is one small module that
somebody else can add to: `--forger` already accepts yours. A weekly job reports when a new SDK
release changes the recorded API.

Next would come miners who copy each other's weights, and a museum of holes, with the code that paid,
the forgery and the repair, published only with the owners' permission.

## What is new here

Tools that check code for v11 exist, and so do fuzzers. In our search we found none that takes a
subnet's own scoring file and tries to be paid by it. The result is not a list of warnings either:
it is a forged answer that works, on your code, a test that fails until it no longer does, and a
repair whose worth is measured and not promised.

## Try it in a minute

1. Open [the page](https://subnetready.vercel.app) and press **Let them in**.
2. Turn on the ultraviolet lamp, and read a confession.
3. Press **Let Oda mend it**, and see what the note is worth after her.
4. Press **Votes**, where nobody is paid alone and a crowd is.
5. Scroll to **The chain paid them too**, and press **After the fix**.

Or [watch the film](https://subnetready.vercel.app/demo.mp4), which takes two and a half minutes.
