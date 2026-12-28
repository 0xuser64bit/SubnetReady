"""Measure SubnetReady on real public subnets, pinned to exact commits.

    uv run python scripts/evidence.py > docs/evidence/public-subnets.md

Clones are read, never executed. Pass --pin to print the newest commits instead.
"""

import argparse
import subprocess
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from subnetready.domain.surface import get_surface
from subnetready.infrastructure.scan import fix_path, scan_path

CACHE = Path(".cache/evidence")
REPOSITORIES = {
    "GraphiteAI/Graphite-Subnet": "503b5514201f6ab3cc73977b0e760710730082d3",
    "dfusionai/Vericore": "fc931585bd8e78d0958104af4a8c5e46cb541fd0",
    "macrocosm-os/apex-competition-humanoid-parkour": "7fc74529926e8d7c71996154323441f719051931",
    "bitcast-network/bitcast-x": "ee25334bb643c96e5a0208e6fe79df4402265e66",
    "RaoFoundation/bittensor-subnet-template": "539b77c30d60dea236ab1c48a3bde7f495caf516",
    "macrocosm-os/data-universe": "45adf5a142a19194b30f438f26bb050812911a3e",
    "endure-network/endure-subnet": "a1625e2a5271edbe9ea0acc4c1df3564c37a34d9",
    "hanlinai/engy": "6764ce044a3d16f1db1c9b18ed81cd31a1ddab4e",
    "KubeTEE-AI/kubetee-subnet": "5c982d97e3eb168fa8972f485c0a5813a52505a9",
    "microtensor-io/microtensor-subnet": "366c4bc729f451cde70e5d18827289aa8b1179b0",
    "omegalabsinc/omegalabs-bittensor-subnet": "b944654004fecf8a281ffef44027175d29d12847",
    "ORO-AI/oro": "6b63d706dbac84f74a270eea485ab93b7ec85afc",
    "score-technologies/score-vision": "a21c7dd4028c311288d744978f30c7981ec84870",
    "natixnetwork/streetvision-subnet": "5d0756bfb5c827929b02d66446b261fcb14c063a",
    "gopher-lab/subnet-42": "75f38aa7e6e4d672a675e8a79302ae061a2468a9",
    "Swap-Subnet/swap-subnet": "75d7bd9057edb5201ff79d8ceccf369d441ecff6",
    "latent-to/taohash": "1d75f40250102337dc0651a5e762698dbcbd75e4",
    "taoshidev/time-series-prediction-subnet": "5660ff464526daaf2fe2d63e6d0a5ad1416071f5",
}


def git(*arguments: str, cwd: Path | None = None) -> str:
    """Run git without hooks, prompts, or user configuration side effects."""
    command = ["git", "-c", "core.hooksPath=/dev/null", *arguments]
    done = subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def fetch(item: tuple[str, str]) -> Path:
    """Check out one repository at its pinned commit."""
    name, commit = item
    target = CACHE / name.replace("/", "__")
    if not target.exists():
        target.mkdir(parents=True)
        git("init", "--quiet", cwd=target)
        git("remote", "add", "origin", f"https://github.com/{name}", cwd=target)
    head = target / ".git" / "HEAD"  # Detached, so it holds the commit itself.
    if not head.exists() or not head.read_text(encoding="utf-8").startswith(commit):
        git("fetch", "--quiet", "--depth", "1", "origin", commit, cwd=target)
    git("checkout", "--quiet", "--force", commit, cwd=target)
    return target


def measure(item: tuple[str, str]) -> tuple[str, Counter[str], Counter[str]]:
    """Scan and dry-run the fixer on one checkout."""
    name, commit = item
    target = CACHE / name.replace("/", "__")
    result = scan_path(target)
    after = sum(len(fixed.remaining) for fixed in fix_path(target, write=False).results)
    totals = Counter(
        files=result.files_scanned,
        references=result.references_checked,
        findings=len(result.findings),
        resolved=max(len(result.findings) - after, 0),
        unreadable=len(result.issues),
    )
    row = (
        f"| [{name}](https://github.com/{name}/tree/{commit}) | `{commit[:7]}` "
        f"| {totals['files']} | {totals['references']} | {totals['findings']} "
        f"| {totals['resolved']} |"
    )
    return row, totals, Counter(finding.rule_id for finding in result.findings)


def main() -> None:
    """Print the evidence tables as Markdown."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--pin", action="store_true", help="Print the newest commits.")
    if parser.parse_args().pin:
        for name in REPOSITORIES:
            head = git("ls-remote", f"https://github.com/{name}", "HEAD").split()[0]
            print(f'    "{name}": "{head}",')
        return
    with ThreadPoolExecutor(8) as threads:
        list(threads.map(fetch, REPOSITORIES.items()))
    totals: Counter[str] = Counter()
    rules: Counter[str] = Counter()
    print(f"Checked against bittensor {get_surface().version}.\n")
    print("| Repository | Commit | Files | SDK references | Findings | Cleared by `fix` |")
    print("| --- | --- | ---: | ---: | ---: | ---: |")
    with ProcessPoolExecutor(4) as processes:
        for row, counts, found in processes.map(measure, REPOSITORIES.items()):
            print(row)
            totals += counts
            rules += found
    print(
        f"| **Total** | | **{totals['files']}** | **{totals['references']}** "
        f"| **{totals['findings']}** | **{totals['resolved']}** |\n"
    )
    print("| Rule | Findings |\n| --- | ---: |")
    for rule, count in rules.most_common():
        print(f"| `{rule}` | {count} |")


if __name__ == "__main__":
    main()
