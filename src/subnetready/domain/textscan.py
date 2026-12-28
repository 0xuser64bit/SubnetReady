"""Checks for everything that is not Python: pins, env vars, and ``btcli`` lines."""

import re
import shlex
from collections.abc import Iterator

from subnetready.domain.catalog import get_migrations, make_finding
from subnetready.domain.models import Edit, Finding
from subnetready.domain.surface import closest, get_surface
from subnetready.domain.text import split_lines

_OPERATORS = r"===|==|~=|!=|<=|>=|<|>|\^"
_CLAUSE = rf"(?:{_OPERATORS})\s*v?\d[\w.*+!-]*"
_REQUIREMENT = re.compile(
    rf"(?<![\w./@-])(?P<name>bittensor(?:[-_](?:cli|wallet))?)(?P<extras>\[[\w,\s-]*\])?"
    rf"(?P<spec>\s*\(?\s*{_CLAUSE}(?:\s*,\s*{_CLAUSE})*\)?)?(?![\w./-])",
    re.IGNORECASE,
)
_TABLE_PIN = re.compile(
    r"""^\s*["']?(?P<name>bittensor(?:[-_](?:cli|wallet))?)["']?\s*=\s*"""
    r"""(?:\{.*?version\s*=\s*)?["'](?P<spec>[^"']+)["']""",
    re.IGNORECASE,
)
_TOML_TABLE = re.compile(r"^\s*\[+([^\]]+)\]+\s*$")
_TOML_KEY = re.compile(r"""^\s*["']?([\w.-]+)["']?\s*=""")
_INSTALL = re.compile(r"\b(?:pip3?|uv|poetry|pdm|pipx|conda)\b.*\b(?:install|add)\b")
_BTCLI = re.compile(r"(?:^|(?<=[\s`$(;&|\"'=]))btcli\s+(?P<rest>[^\n]*)")
# Prose such as "rerun btcli directly" is not a command. An unknown first word
# only counts where a shell would start a command.
_COMMAND_POSITION = re.compile(r"(?:^|[`$;&|(]|\brun:|\bexec|\bsudo|\buv run)\s*$")
_PLACEHOLDER = re.compile(r"[<>{}$\[\]*…]|\.\.\.")
_ENV_NAME = re.compile(r"(?<![\w])(BT(?:CLI)?_[A-Z0-9_]+)(?![\w])")
_DEPENDENCY_NAMES = re.compile(
    r"(?:requirements.*\.(?:txt|in)|constraints.*\.txt|pyproject\.toml|setup\.(?:py|cfg)|Pipfile"
    r"|environment.*\.ya?ml|conda.*\.ya?ml)$",
    re.IGNORECASE,
)
_OPTION_FIXES = {
    "--wallet.name": "--wallet",
    "--wallet-name": "--wallet",
    "--name": "--wallet",
    "--wallet.hotkey": "--wallet-hotkey",
    "--hotkey": "--wallet-hotkey",
    "--wallet.path": "--wallet-path",
    "--subtensor.network": "--network",
    "--subtensor.chain_endpoint": "--network",
    "--chain": "--network",
    "--no-prompt": "--yes",
    "--json-output": "--json",
    "--json-out": "--json",
    "--mev-protection": "--mev-shield",
    "--no-mev-protection": "--no-mev-shield",
    "--proxy": "--proxy-for",
}
_COMMAND_FIXES = {
    "subnets start": "sudo start",
    "subnets check-start": "sudo check-start",
    "subnets set-identity": "sudo set-identity",
    "subnets get-identity": "sudo get-identity",
    "subnets set-symbol": "sudo set-symbol",
    "config add-proxy": "proxy book add",
    "config proxies": "proxy book list",
    "config remove-proxy": "proxy book remove",
}


def _version(text: str) -> tuple[int, ...]:
    numbers = re.findall(r"\d+", re.split(r"[a-z+-]", text.strip().lstrip("v"), maxsplit=1)[0])
    return tuple(int(number) for number in numbers[:3]) or (0,)


def _pad(version: tuple[int, ...]) -> tuple[int, ...]:
    return (*version, 0, 0, 0)[:3]


def _satisfies(candidate: tuple[int, ...], operator: str, text: str) -> bool:
    wanted = _version(text)
    if text.endswith(".*"):
        same = candidate[: len(wanted)] == wanted
        return same if operator in {"==", "==="} else not same if operator == "!=" else True
    if operator in {"==", "==="}:
        return _pad(wanted) == candidate
    if operator == "~=":
        prefix = wanted[:-1] or wanted
        return candidate >= _pad(wanted) and candidate[: len(prefix)] == prefix
    if operator == "^":
        return candidate >= _pad(wanted) and candidate[0] == wanted[0]
    return {
        "!=": candidate != _pad(wanted),
        "<": candidate < _pad(wanted),
        "<=": candidate <= _pad(wanted),
        ">": candidate > _pad(wanted),
        ">=": candidate >= _pad(wanted),
    }[operator]


def classify_pin(spec: str) -> str:
    """Classify a constraint as ``legacy``, ``open``, or ``current``."""
    clauses = re.findall(rf"({_OPERATORS})\s*(v?\d[\w.*+!-]*)", spec)
    if not clauses:
        bare = re.match(r"\s*v?(\d[\w.]*)", spec)
        if bare is None:
            return "open"
        clauses = [("^", bare.group(1))]
    major = {_version(text)[0] for operator, text in clauses if operator in {"==", "===", "~="}}
    if major:
        return "legacy" if min(major) < 11 else "current"
    accepted = {
        version[0] >= 11
        for version in _boundaries(clauses)
        if all(_satisfies(version, operator, text) for operator, text in clauses)
    }
    if True not in accepted:
        return "legacy"
    return "open" if False in accepted else "current"


def _boundaries(clauses: list[tuple[str, str]]) -> set[tuple[int, ...]]:
    """Return versions around every bound: a non-empty range contains one of them."""
    versions: set[tuple[int, ...]] = {(10, 5, 0), (11, 0, 0), (11, 99, 0)}
    for _, text in clauses:
        major, minor, patch = _pad(_version(text))
        versions |= {(major, minor, patch), (major, minor, patch + 1)}
    return versions


class TextScanner:
    """Scan one non-Python file, or the command lines inside one."""

    def __init__(self, text: str, source: str) -> None:
        self.source = source
        self.findings: list[Finding] = []
        self.surface = get_surface()
        self.migrations = get_migrations()
        self.lines = split_lines(text)
        self.name = source.rsplit("/", 1)[-1]
        self.is_markdown = self.name.lower().endswith((".md", ".mdx", ".rst"))
        self.table = self.key = ""
        self.is_dependency_file = bool(_DEPENDENCY_NAMES.search(self.name))

    def run(self) -> tuple[Finding, ...]:
        """Return every finding in the file."""
        offset = 0
        fenced = False
        for number, line in enumerate(self.lines, start=1):
            if self.is_markdown and line.lstrip().startswith(("```", "~~~")):
                fenced = not fenced
            content = line.rstrip("\r\n")
            comment = content.lstrip().startswith(("#", "//")) and not self.is_markdown
            if not comment:
                self.dependencies(number, content, offset, fenced)
                if not self.is_markdown or fenced or "`" in content:
                    self.commands(number, content, offset, fenced)
                self.environment(number, content, offset)
            offset += len(line.encode("utf-8"))
        return tuple(self.findings)

    def add(
        self,
        rule_id: str,
        number: int,
        content: str,
        start: int,
        matched: str,
        **extra: object,
    ) -> None:
        """Append a finding at a character offset within a line."""
        self.findings.append(
            make_finding(
                rule_id,
                source=self.source,
                line=number,
                column=start + 1,
                matched=matched,
                **extra,  # type: ignore[arg-type]
            )
        )

    # -- dependencies ------------------------------------------------------

    def dependencies(self, number: int, content: str, offset: int, fenced: bool) -> None:
        """Report constraints that keep a project on, or drifting into, v10."""
        installs = bool(_INSTALL.search(content))
        if not (self.is_dependency_file or installs or self.source == "<text>"):
            return
        code = content.split(" #", 1)[0]
        if header := _TOML_TABLE.match(code):
            self.table, self.key = header.group(1), ""
        elif key := _TOML_KEY.match(code):
            self.key = key.group(1)
        if self.is_dependency_file and (table := _TABLE_PIN.match(code)):
            self.pin(number, code, offset, table, table.group("spec"), quoted=True)
            return
        for match in _REQUIREMENT.finditer(code):
            if match.group("spec") is None and not (installs or self.standalone(code, match)):
                continue
            self.pin(number, code, offset, match, match.group("spec") or "", quoted=False)

    def standalone(self, code: str, match: re.Match[str]) -> bool:
        """Return whether a bare package name is itself a requirement entry."""
        if not self.is_dependency_file:
            return False
        if self.name.endswith(".toml") and "depend" not in f"{self.table}.{self.key}":
            return False  # keywords, mypy overrides, package lists, ...
        rest = (code[: match.start()] + code[match.end() :]).strip()
        return re.fullmatch(r"""["'\s,;\-\[\]]*""", rest) is not None

    def pin(
        self,
        number: int,
        content: str,
        offset: int,
        match: re.Match[str],
        spec: str,
        *,
        quoted: bool,
    ) -> None:
        name = match.group("name").lower().replace("_", "-")
        start = match.start("name")
        matched = match.group(0).strip()
        if name != "bittensor":
            rule = "legacy-cli-package" if name.endswith("cli") else "legacy-wallet-package"
            edits: tuple[Edit, ...] = ()
            whole_line = content.strip().strip("\"',") == matched.strip("\"',")
            if self.is_dependency_file and (whole_line or quoted):
                line = self.lines[number - 1]
                edits = (Edit(offset, offset + len(line.encode("utf-8")), ""),)
            self.add(rule, number, content, start, matched, edits=edits)
            return
        kind = classify_pin(spec)
        if kind == "current" or (kind == "open" and self.is_markdown):
            return
        if kind == "open" and not self.is_dependency_file:
            return
        edits = ()
        # New versions need new hashes, which only the user's tool can compute.
        hashed = "--hash" in self.continued(number, content)
        if match.group("spec") is not None and not hashed:
            begin = len(content[: match.start("spec")].encode("utf-8"))
            end = len(content[: match.end("spec")].encode("utf-8"))
            edits = (Edit(offset + begin, offset + end, ">=11,<12"),)
        rule = "pinned-v10" if kind == "legacy" else "open-pin"
        self.add(rule, number, content, start, matched, edits=edits)

    # -- environment variables ---------------------------------------------

    def environment(self, number: int, content: str, offset: int) -> None:
        """Report variables v10 read and v11 ignores."""
        for match in _ENV_NAME.finditer(content):
            finding = environment_finding(match, self.source, number, offset, content)
            if finding is not None:
                self.findings.append(finding)

    # -- btcli -------------------------------------------------------------

    def commands(self, number: int, content: str, offset: int, fenced: bool) -> None:
        """Check ``btcli`` invocations against the real command tree."""
        for match in _BTCLI.finditer(content):
            if self.is_markdown and not fenced:
                before = content[: match.start()]
                if before.count("`") % 2 == 0:
                    continue
            rest = self.continued(number, match.group("rest"))
            rest = re.split(r"[`|;#)]|&&|\s>|\s<(?=\s)|\s\\$", rest, maxsplit=1)[0]
            self.command(number, content, offset, match.start(), rest)

    def continued(self, number: int, rest: str) -> str:
        """Join backslash-continued lines."""
        parts, index = [rest], number
        while parts[-1].rstrip().endswith("\\") and index < len(self.lines):
            parts[-1] = parts[-1].rstrip()[:-1]
            parts.append(self.lines[index].strip())
            index += 1
        return " ".join(parts)

    def command(self, number: int, content: str, offset: int, start: int, rest: str) -> None:
        try:
            tokens = shlex.split(rest)
        except ValueError:
            tokens = rest.split()
        path = ""
        options: list[str] = []
        previous_was_option = False
        for token in tokens:
            if token == "--":
                break
            if token.startswith("-") and not re.fullmatch(r"-\d.*", token):
                if _PLACEHOLDER.search(token.split("=", 1)[0]):
                    return
                # Usage lines write a flag pair as ``--lite/--no-lite``.
                options.extend(token.split("=", 1)[0].split("/"))
                previous_was_option = "=" not in token
                continue
            if self.surface.btcli_kind(path) == "command":
                previous_was_option = False
                continue
            if _PLACEHOLDER.search(token) or not re.fullmatch(r"[a-z][\w-]*", token):
                if previous_was_option:
                    previous_was_option = False
                    continue
                return
            candidate = f"{path} {token}".strip()
            if self.surface.btcli_kind(candidate) is None:
                hyphenated = candidate.replace("_", "-")
                if self.surface.btcli_kind(hyphenated) is not None:
                    candidate = hyphenated
                elif previous_was_option:
                    previous_was_option = False
                    continue
                else:
                    self.unknown_command(number, content, offset, start, path, token)
                    return
            path = candidate
            previous_was_option = False
        if path and self.surface.btcli_kind(path) == "command":
            self.options(number, content, offset, start, path, options)

    def unknown_command(
        self, number: int, content: str, offset: int, start: int, path: str, token: str
    ) -> None:
        command = f"{path} {token}".strip()
        siblings = self.surface.btcli_children(path)
        if not path and not _COMMAND_POSITION.search(content[:start]):
            return
        guide = self.surface.guide["btcli"].get(command)
        if guide is None and path in {"subnet", "s"}:
            guide = self.surface.guide["btcli"].get(f"subnets {token}")
        if guide is not None:
            edits: tuple[Edit, ...] = ()
            fixed = _COMMAND_FIXES.get(command)
            position = content.find(command, start)
            if fixed and position >= 0:
                begin = offset + len(content[:position].encode("utf-8"))
                edits = (Edit(begin, begin + len(command), fixed),)
            self.add(
                "legacy-btcli-command", number, content, start, f"btcli {command}",
                replacement=guide["v11"], rule_source=guide["source"], edits=edits,
            )  # fmt: skip
            return
        guess = closest(token, siblings)
        self.add(
            "unknown-btcli-command", number, content, start, f"btcli {command}",
            message=f"btcli {self.surface.version} has no command `{command}`.",
            replacement=f"Did you mean `btcli {f'{path} {guess}'.strip()}`?" if guess else None,
        )  # fmt: skip

    def options(
        self, number: int, content: str, offset: int, start: int, path: str, options: list[str]
    ) -> None:
        if self.surface.btcli_passthrough(path):
            return
        accepted = self.surface.btcli_options(path)
        for option in dict.fromkeys(options):
            if option in accepted or not option.startswith("--"):
                continue
            guide = self.surface.guide["btcli_flags"].get(option)
            fixed = _OPTION_FIXES.get(option)
            found = re.search(rf"(?<![\w-]){re.escape(option)}(?![\w.-])", content[start:])
            position = start + found.start() if found else -1
            if guide is not None:
                edits: tuple[Edit, ...] = ()
                if fixed in accepted and position >= 0:
                    begin = offset + len(content[:position].encode("utf-8"))
                    edits = (Edit(begin, begin + len(option), fixed),)
                self.add(
                    "legacy-btcli-option", number, content, max(position, start), option,
                    message=f"`btcli {path}` rejects {option}.",
                    replacement=f"Use {fixed if fixed in accepted else guide['v11']}.",
                    rule_source=guide["source"], edits=edits,
                )  # fmt: skip
                continue
            guess = closest(option, accepted)
            self.add(
                "unknown-btcli-option", number, content, max(position, start), option,
                message=f"`btcli {path}` has no option {option}.",
                replacement=f"Did you mean {guess}?" if guess else None,
            )  # fmt: skip


def environment_finding(
    match: re.Match[str], source: str, line: int, line_offset: int, content: str
) -> Finding | None:
    """Build a finding for one ``BT_*`` name, if v11 stopped reading it."""
    surface, migrations = get_surface(), get_migrations()
    name = match.group(1)
    renamed: str | None = migrations["env"].get(name)
    note: str | None = migrations["env_text"].get(name)
    if name in surface.env or not (renamed or note or name in surface.legacy_env):
        return None
    edits: tuple[Edit, ...] = ()
    if renamed:
        start = line_offset + len(content[: match.start()].encode("utf-8"))
        edits = (Edit(start, start + len(name), renamed),)
    return make_finding(
        "legacy-env-var",
        source=source,
        line=line,
        column=match.start() + 1,
        matched=name,
        replacement=f"Use {renamed}." if renamed else note or "Remove it; v11 has no equivalent.",
        edits=edits,
    )


def scan_environment(text: str, *, source: str) -> Iterator[Finding]:
    """Yield environment-variable findings from any text, including Python."""
    offset = 0
    for number, line in enumerate(split_lines(text), start=1):
        for match in _ENV_NAME.finditer(line):
            finding = environment_finding(match, source, number, offset, line)
            if finding is not None:
                yield finding
        offset += len(line.encode("utf-8"))


def scan_text(text: str, *, source: str) -> tuple[Finding, ...]:
    """Scan a non-Python file."""
    return TextScanner(text, source).run()


__all__ = ["classify_pin", "scan_environment", "scan_text"]
