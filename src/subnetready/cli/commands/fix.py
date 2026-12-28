"""``subnetready fix`` — rewrite what is mechanical, and only what verifies."""

import difflib
import io
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.syntax import Syntax

from subnetready.cli.commands.scan import ScanPath
from subnetready.domain.fix import FixResult
from subnetready.domain.report import plural
from subnetready.infrastructure.scan import ConfigError, fix_path

WriteFlag = Annotated[
    bool, typer.Option("--write", help="Change files. Without it, only the diff is shown.")
]
CheckFlag = Annotated[
    bool, typer.Option("--check", help="Exit 1 if anything would change; print no diff.")
]


def unified_diff(result: FixResult) -> str:
    """Return the change to one file as a unified diff."""
    lines = difflib.unified_diff(
        io.StringIO(result.before, newline="\n").readlines(),
        io.StringIO(result.after, newline="\n").readlines(),
        f"a/{result.source}",
        f"b/{result.source}",
    )
    # Git needs to be told when the last line of a file has no line break.
    return "".join(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n" for line in lines
    )


def register(app: typer.Typer) -> None:
    """Register the fix command on the Typer app."""

    @app.command(name="fix")
    def fix(path: ScanPath = Path("."), write: WriteFlag = False, check: CheckFlag = False) -> None:
        """Rewrite mechanical v10 → v11 changes; shows a diff unless --write is given.

        A rewrite is kept only if the file still parses and the result has no
        new finding. v10 transaction calls are reported, never converted.
        """
        if write and check:
            msg = "--write and --check cannot be combined"
            raise typer.BadParameter(msg)
        console = Console()
        try:
            run = fix_path(path, write=write)
        except ConfigError as error:
            raise typer.BadParameter(str(error)) from error
        results = run.results
        changed = [result for result in results if result.changed]
        if not write and not check:
            for result in changed:
                diff = unified_diff(result)
                if console.is_terminal:
                    console.print(Syntax(diff, "diff", background_color="default"))
                else:
                    typer.echo(diff, nl=False)
        rewrites = sum(len(result.applied) for result in changed)
        remaining = sum(len(result.remaining) for result in results)
        verb = "Applied" if write else "Would apply"
        # Status goes to stderr so stdout stays a patch that ``git apply`` accepts.
        status = Console(stderr=True)
        status.print(
            f"{verb} {plural(rewrites, 'rewrite')} in {plural(len(changed), 'file')}. "
            f"Left for you to decide: {plural(remaining, 'finding')}."
        )
        for result in changed if write else ():
            status.print(f"  [green]rewrote[/] {escape(result.source)}")
        for issue in run.issues:
            status.print(f"[yellow]Not fixed:[/] {escape(issue.source)}: {escape(issue.problem)}")
        if run.unwritten or (check and changed):
            raise typer.Exit(1)


__all__ = ["register", "unified_diff"]
