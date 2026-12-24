# Demo video

[A captioned cut](https://subnetready.vercel.app/demo.mp4) (1:43, no voice) is ready to
upload. It is rendered from real command output and screenshots of the real page. The
script below is for recording a version with narration.

About two and a half minutes. Record at 1920 × 1080 with a large terminal font.

**Before recording**

```bash
docker run --rm -d --name subtensor -p 9944:9944 ghcr.io/raofoundation/subtensor-localnet:testnet
```

Have the site open, a clone of a public v10 subnet, and an empty directory.

| Time | Show | Say |
| --- | --- | --- |
| 0:00 | The site's headline and report | "This looks like Bittensor v11 code. Five of these lines fail on the real SDK. Python won't tell you until the line runs, and on a validator that means missed weights." |
| 0:15 | Playground: the example, then **Apply fixes** | "SubnetReady checks every name and argument against the API recorded from the released package. This is the real Python engine, running in the browser. Nothing is uploaded." |
| 0:35 | Type `bt.SetWeights(net_uid=1, weights={})` into the editor | "No list of old names contains this mistake. We catch it because the real signature says netuid." |
| 0:50 | `subnetready scan` on the v10 subnet, then `subnetready fix` | "On a real v10 subnet it shows the whole migration, then rewrites the mechanical part. It drops any rewrite that doesn't check clean, and it leaves v10 transaction calls for you to decide." |
| 1:15 | `subnetready init my-subnet`, then `uv run python scripts/localnet.py --hold 120` | "Static checks aren't proof, so we generate a subnet and run it on a local chain: register, serve, score, set weights, and read them back." |
| 1:45 | `subnetready btauth probe …` against that miner | "Then we attack the miner. Changed bodies, stale requests, replays. Fourteen of fourteen." |
| 2:05 | A pull request with annotations; the MCP server in an agent | "It runs on every pull request, and inside coding agents, so they check before they write." |
| 2:20 | The evidence page | "Eighteen public subnets, more than six thousand SDK references. It's open source, and one command to try." |

The localnet script waits up to a few minutes for chain rate limits. Record it in full and
speed that part up, with a caption saying so.
