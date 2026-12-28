"""``subnetready scan`` — check a project against the real v11 surface."""

import json
from enum import Enum
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape

from subnetready.domain.models import ScanResult, Severity
from subnetready.domain.report import (
    fingerprint,
    new_findings,
    plural,
    to_github,
    to_markdown,
    to_sarif,
)
from subnetready.domain.surface import get_surface
from subnetready.domain.version import get_version
from subnetready.infrastructure.scan import ConfigError, scan_path

ScanPath = Annotated[
    Path,
    typer.Argument(
        help="File or directory to check (defaults to the current directory).",
        exists=True,
        readable=True,
        resolve_path=True,
    ),
]
JsonFlag = Annotated[bool, typer.Option("--json", help="Shorthand for --format json.")]

SEVERITY_COLORS = {
    Severity.CRITICAL: "bold red",
    Severity.HIGH: "red",
    Severity.MEDIUM: "yellow",
    Severity.LOW: "cyan",
}


class OutputFormat(str, Enum):
    """How ``scan`` prints its results."""

    TEXT = "text"
    JSON = "json"
    SARIF = "sarif"
    GITHUB = "github"
    MARKDOWN = "markdown"


class FailOn(str, Enum):
    """The lowest severity that makes ``scan`` exit 1."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NEVER = "never"


FormatOpt = Annotated[OutputFormat, typer.Option("--format", "-f", help="Output format.")]
FailOnOpt = Annotated[
    FailOn, typer.Option("--fail-on", help="Exit 1 when a finding is at least this severe.")
]
BaselineOpt = Annotated[
    Path | None,
    typer.Option("--baseline", help="Ignore findings recorded in this file.", dir_okay=False),
]
WriteBaselineOpt = Annotated[
    Path | None,
    typer.Option("--write-baseline", help="Record current findings and exit.", dir_okay=False),
]


def render_scan(result: ScanResult, *, console: Console) -> None:
    """Print findings grouped by file, followed by a one-paragraph verdict."""
    current = ""
    for finding in sorted(result.findings, key=lambda f: (f.source, f.line, f.column)):
        if finding.source != current:
            current = finding.source
            console.print(f"\n[bold underline]{escape(current)}[/]")
        color = SEVERITY_COLORS[finding.severity]
        location = f"{finding.line}:{finding.column}"
        notes = "".join(
            f" [dim]({note})[/]"
            for note, shown in (
                ("likely", finding.confidence.value == "likely"),
                ("fixable", finding.fixable),
            )
            if shown
        )
        console.print(
            f"  [dim]{location:>7}[/]  [{color}]{finding.severity.value:<8}[/]  "
            f"{escape(finding.message)} [dim]{finding.rule_id}[/]{notes}",
            soft_wrap=True,
        )
        console.print(f"           [green]→[/] {escape(finding.replacement)}", soft_wrap=True)

    for issue in result.issues:
        console.print(f"[yellow]Not analyzed:[/] {escape(issue.source)}: {escape(issue.problem)}")

    sdk = get_surface().version
    checked = (
        plural(result.files_scanned, "file")
        + " and "
        + plural(result.references_checked, "SDK reference")
        + f" against bittensor {sdk}"
    )
    if not result.findings:
        console.print(f"[green]No problems found.[/] Checked {checked}.", soft_wrap=True)
        return
    counts = ", ".join(f"{count} {name}" for name, count in result.counts.items() if count)
    console.print(
        f"\n[bold]{plural(len(result.findings), 'finding')}[/] ({counts}). Checked {checked}.",
        soft_wrap=True,
    )
    fixable = sum(finding.fixable for finding in result.findings)
    if fixable:
        console.print(f"{fixable} can be rewritten: [bold]subnetready fix[/] shows the diff.")


def exit_code(result: ScanResult, fail_on: FailOn) -> int:
    """Return 1 when any finding reaches the threshold."""
    if fail_on is FailOn.NEVER:
        return 0
    return int(bool(result.at_or_above(Severity(fail_on.value))))


def run_scan(
    path: Path,
    *,
    output: OutputFormat = OutputFormat.TEXT,
    fail_on: FailOn = FailOn.HIGH,
    baseline: Path | None = None,
    write_baseline: Path | None = None,
    console: Console,
) -> None:
    """Implementation shared by the ``scan`` and ``diagnose`` commands."""
    try:
        result = scan_path(path)
    except ConfigError as error:
        raise typer.BadParameter(str(error)) from error
    if write_baseline is not None:
        prints = sorted(fingerprint(finding) for finding in result.findings)
        text = json.dumps({"fingerprints": prints}, indent=2) + "\n"
        try:
            write_baseline.write_text(text, encoding="utf-8")
        except OSError as error:
            msg = f"cannot write baseline {write_baseline}: {error.strerror}"
            raise typer.BadParameter(msg) from error
        console.print(f"Recorded {len(prints)} findings in {escape(str(write_baseline))}.")
        return
    if baseline is not None:
        result, known = _without_baseline(result, baseline)
        if output is OutputFormat.TEXT:
            console.print(f"[dim]{known} known findings hidden by the baseline.[/]")

    if output is OutputFormat.TEXT:
        render_scan(result, console=console)
    elif output is OutputFormat.JSON:
        typer.echo(json.dumps(result.as_dict(), indent=2))
    elif output is OutputFormat.SARIF:
        typer.echo(json.dumps(to_sarif(result, version=get_version(), base=_base(path)), indent=2))
    elif output is OutputFormat.GITHUB:
        if text := to_github(result, base=_base(path)):
            typer.echo(text)
    else:
        typer.echo(to_markdown(result))
    raise typer.Exit(exit_code(result, fail_on))


def _base(path: Path) -> str:
    """Return the scanned directory relative to the current one, which CI starts in.

    GitHub matches annotations to files by their path in the repository.
    """
    directory = path.resolve() if path.is_dir() else path.resolve().parent
    if not directory.is_relative_to(Path.cwd()):
        return ""
    base = directory.relative_to(Path.cwd()).as_posix()
    return "" if base == "." else base


def _without_baseline(result: ScanResult, baseline: Path) -> tuple[ScanResult, int]:
    try:
        prints = json.loads(baseline.read_text(encoding="utf-8"))["fingerprints"]
        if not isinstance(prints, list) or not all(isinstance(item, str) for item in prints):
            msg = "fingerprints must be a list of strings"
            raise ValueError(msg)
    except (OSError, ValueError, KeyError, TypeError) as error:
        msg = f"cannot read baseline {baseline}: {error}"
        raise typer.BadParameter(msg) from error
    fresh, known = new_findings(result.findings, prints)
    return result.with_findings(tuple(fresh)), known


def register(app: typer.Typer) -> None:
    """Register the scan command on the Typer app."""

    @app.command(name="scan")
    def scan(
        path: ScanPath = Path("."),
        output: FormatOpt = OutputFormat.TEXT,
        json_output: JsonFlag = False,
        fail_on: FailOnOpt = FailOn.HIGH,
        baseline: BaselineOpt = None,
        write_baseline: WriteBaselineOpt = None,
    ) -> None:
        """Find v10 leftovers and v11 code that does not match the real SDK.

        Exits 1 when a finding reaches --fail-on, so it can gate CI directly.
        """
        run_scan(
            path,
            output=OutputFormat.JSON if json_output else output,
            fail_on=fail_on,
            baseline=baseline,
            write_baseline=write_baseline,
            console=Console(),
        )


__all__ = ["FailOn", "JsonFlag", "OutputFormat", "ScanPath", "register", "render_scan", "run_scan"]
