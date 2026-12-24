"""Turn the official migration guide's tables into ``data/guide.json``.

Each v10 name keeps the guide's own v11 wording and the anchor of the section it
came from, so every finding can cite the primary source.
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path

GUIDE_URL = "https://www.bittensor.com/llms.mdx/docs/migration/content.md"
DOCS_URL = "https://www.bittensor.com/docs/migration"
HEADING = re.compile(r"^#{2,4} .*\[#(?P<anchor>[\w-]+)\]\s*$")
CODE = re.compile(r"`([^`]+)`")
SECTIONS = {
    "balances-and-stake": "subtensor",
    "subnets-and-hyperparameters": "subtensor",
    "neurons-registration-delegates": "subtensor",
    "chain-blocks-and-the-rest": "subtensor",
    "transactions": "subtensor",
    "the-metagraph": "metagraph",
    "command-mapping": "btcli",
    "global-flags": "btcli_flags",
}


def split_row(line: str) -> list[str]:
    cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return [cell.strip().replace("\\_", "_").replace("\\|", "|") for cell in cells]


def clean(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"\s+", " ", text.replace("**", "").replace("&#x60;", "`")).strip()


def python_names(cell: str) -> list[str]:
    names = []
    for code in CODE.findall(cell):
        match = re.match(r"(?:subtensor\.|mg\.)?([A-Za-z_]\w*)", code)
        if match and match.group(1) not in {"bt", "True", "False"}:
            names.append(match.group(1))
    return names


def cli_names(cell: str) -> list[str]:
    """Expand ```stake list` / `move```-style cells into full command paths."""
    names: list[str] = []
    group = ""
    for code in CODE.findall(cell):
        words = [word for word in code.split() if re.fullmatch(r"[a-z][a-z-]*", word)]
        for option in re.findall(r"\b([a-z][a-z-]*(?:/[a-z-]+)+)\b", code):
            prefix = code.split(option)[0].split()
            names.extend(" ".join([*prefix, part]) for part in option.split("/"))
        if not words or "/" in code:
            continue
        if group and len(words) == 1:
            words = [group, *words]
        group = words[0]
        names.append(" ".join(words))
    return names


def parse(markdown: str) -> dict[str, dict[str, dict[str, str]]]:
    out: dict[str, dict[str, dict[str, str]]] = {
        "subtensor": {}, "metagraph": {}, "btcli": {}, "btcli_flags": {},
    }  # fmt: skip
    anchor = ""
    for line in markdown.splitlines():
        if heading := HEADING.match(line):
            anchor = heading["anchor"]
            continue
        kind = SECTIONS.get(anchor)
        if kind is None or not line.startswith("|") or re.match(r"^\|\s*:?-", line):
            continue
        cells = split_row(line)
        if len(cells) != 2 or cells[0].startswith(("v9", "v10", "Old")):
            continue
        entry = {"v11": clean(cells[1]), "source": f"{DOCS_URL}#{anchor}"}
        if kind == "btcli_flags":
            names = [flag for flag in re.findall(r"--?[A-Za-z][\w.-]*", cells[0])]
        elif kind == "btcli":
            names = cli_names(cells[0])
        else:
            names = python_names(cells[0])
        for name in names:
            out[kind].setdefault(name, entry)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--input", type=Path, help="Use a saved copy of the guide.")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    if options.input:
        markdown = options.input.read_text(encoding="utf-8")
    else:
        request = urllib.request.Request(GUIDE_URL, headers={"User-Agent": "subnetready"})
        with urllib.request.urlopen(request, timeout=30) as response:
            markdown = response.read().decode("utf-8")
    payload = {"schema_version": 1, "source": DOCS_URL, **parse(markdown)}
    text = json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    if options.check:
        if options.out.read_text(encoding="utf-8") != text:
            raise SystemExit("the official migration guide changed: run `make surface`")
        print("guide.json matches the official migration guide")
        return
    options.out.write_text(text, encoding="utf-8")
    print({key: len(value) for key, value in payload.items() if isinstance(value, dict)})


if __name__ == "__main__":
    main()
