"""``subnetready forge`` — let seven counterfeiters try to be paid by your scoring function."""

import json
from enum import Enum
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.markup import escape
from rich.status import Status
from rich.style import Style
from rich.syntax import Syntax
from rich.text import Text

from subnetready.cli.commands.scan import JsonFlag
from subnetready.domain.forge.crew import get_people, get_turns
from subnetready.domain.forge.note import banknote
from subnetready.domain.forge.struck import COLUMNS, Colour, strike
from subnetready.domain.report import annotation, plural, table_cell, unified_diff
from subnetready.infrastructure.forge import (
    ForgeError,
    Order,
    find_python,
    find_till,
    load_forge_config,
    send_the_crew,
    write_draft,
    write_mended,
)
from subnetready.infrastructure.scan import ConfigError
from subnetready.infrastructure.teller import BOM

TillArg = Annotated[
    Path | None,
    typer.Argument(help="Python file with new_challenge(), solve() and score().", dir_okay=False),
]
ScoreOpt = Annotated[
    str | None, typer.Option("--score", help="Name of the scoring function, if not score().")
]
PythonOpt = Annotated[
    Path | None,
    typer.Option("--python", help="Python to run the file with. Default: the project's .venv."),
]
TolerateOpt = Annotated[
    float | None,
    typer.Option("--tolerate", min=0, max=1, help="Share of honest pay that fake work may earn."),
]
AllowOpt = Annotated[
    list[str] | None, typer.Option("--allow", help="Report this forger, but do not fail.")
]
GuestOpt = Annotated[
    Path | None,
    typer.Option("--forger", help="Your own: a file with forge(question).", exists=True),
]
MinutesOpt = Annotated[
    float, typer.Option("--minutes", min=0, help="Let Burr go on for this long afterwards.")
]
TestsOpt = Annotated[
    Path | None, typer.Option("--write-tests", help="Write the confessions as a pytest file.")
]
NoteOpt = Annotated[
    Path | None, typer.Option("--note", help="Print the banknote this till deserves, as SVG.")
]
DraftOpt = Annotated[
    Path | None,
    typer.Option("--draft", help="Run nothing. Write a till around your scoring function."),
]
SummaryOpt = Annotated[
    Path | None, typer.Option("--summary", help="Also write the account as Markdown.")
]
ZeroOpt = Annotated[
    bool | None,
    typer.Option("--errors-score-zero", help="Your validator scores 0 when scoring raises."),
]
MendOpt = Annotated[
    bool, typer.Option("--mend", help="Have Oda close what a check can close. Shows a diff.")
]
WriteOpt = Annotated[bool, typer.Option("--write", help="With --mend: change the file.")]
OutputOpt = Annotated[bool, typer.Option("--show-output", help="Show what the file prints.")]


class ForgeFormat(str, Enum):
    """How ``forge`` prints the account."""

    TEXT = "text"
    JSON = "json"
    GITHUB = "github"
    MARKDOWN = "markdown"


FormatOpt = Annotated[ForgeFormat, typer.Option("--format", "-f", help="Output format.")]

_STAMPS = {
    "paid": "bold red",
    "poisoned": "bold red",
    "broke": "red",
    "jammed": "yellow",
    "tipped": "cyan",
    "refused": "green",
}


def register(app: typer.Typer) -> None:
    """Register the forge command on the Typer app."""

    @app.command(name="forge")
    def forge(
        till: TillArg = None,
        score: ScoreOpt = None,
        python: PythonOpt = None,
        tolerate: TolerateOpt = None,
        allow: AllowOpt = None,
        guest: GuestOpt = None,
        minutes: MinutesOpt = 0.0,
        write_tests: TestsOpt = None,
        note: NoteOpt = None,
        summary: SummaryOpt = None,
        mend: MendOpt = False,
        write: WriteOpt = False,
        draft: DraftOpt = None,
        errors_score_zero: ZeroOpt = None,
        show_output: OutputOpt = False,
        output: FormatOpt = ForgeFormat.TEXT,
        json_output: JsonFlag = False,
    ) -> None:
        """Hire seven counterfeiters to be paid by your scoring function without doing the work.

        This runs the file you name, with your project's Python. Exits 1 when fake work is paid,
        when an answer breaks the scoring, or when honest work is not paid.
        """
        if write and not mend:
            msg = "--write goes with --mend"
            raise typer.BadParameter(msg)
        output = ForgeFormat.JSON if json_output else output
        try:
            config = load_forge_config(Path.cwd())
            path = till or (Path(config.till) if config.till else None)
            if path is None:
                msg = "name the file with your score(), or set till in [tool.subnetready.forge]"
                raise typer.BadParameter(msg)
            if unknown := sorted(set(allow or ()) - set(get_turns())):
                msg = f"--allow: nobody called {unknown[0]}. The crew: {', '.join(get_turns())}"
                raise typer.BadParameter(msg)
            place = find_till(path)
            if draft is not None:
                write_draft(place, draft, score or config.score)
                Console().print(
                    f"Wrote {escape(str(draft))}. Fill in what is empty, then run: "
                    f"subnetready forge {escape(str(draft))}",
                    soft_wrap=True,
                )
                return
            order = Order(
                place=place,
                python=python or find_python(place.path.parent),
                till={
                    "score": score or config.score,
                    "timeout": config.timeout,
                    "errors_score_zero": config.errors_score_zero
                    if errors_score_zero is None
                    else errors_score_zero,
                },
                tolerate=config.tolerate if tolerate is None else tolerate,
                allow=(*config.allow, *(allow or ())),
                guest=guest,
                night=minutes * 60,
                show_output=show_output,
                mend=mend,
            )
            source = place.path.read_bytes().decode("utf-8", errors="replace")
            account = _visit(order, path, quiet=output is not ForgeFormat.TEXT)
            if write and "after" in account.get("mended", {}):
                write_mended(place, source, account["mended"]["text"])
        except (ForgeError, ConfigError) as error:
            Console(stderr=True).print(f"[red]{escape(str(error))}[/]", soft_wrap=True)
            raise typer.Exit(2) from error
        for target, text in (
            (write_tests, account["tests"]),
            (note, banknote(account)),
            (summary, to_markdown(account, path.name) + "\n"),
        ):
            if target is None:
                continue
            try:
                target.write_text(text, encoding="utf-8")
            except OSError as error:
                msg = f"cannot write {target}: {error.strerror}"
                raise typer.BadParameter(msg) from error
        _print(account, output, path, write_tests, note)
        if mend and output is ForgeFormat.TEXT and not account["sound"]:
            _print_mended(account, source, path, written=write)
        final = account["mended"]["after"] if write and "after" in account["mended"] else account
        raise typer.Exit(0 if final["sound"] else 1)


def _visit(order: Order, path: Path, *, quiet: bool) -> dict[str, Any]:
    """Run the visit, printing each turn as it happens."""
    if quiet:
        return send_the_crew(order, lambda _: None)
    console = Console(highlight=False)
    who = "Your forger and seven others" if order.guest else "Seven forgers"
    console.print(f"{who} are at the window of [bold]{escape(str(path))}[/].\n", soft_wrap=True)
    printed: set[str] = set()
    with console.status("opening the till") as status:

        def tell(event: dict[str, Any]) -> None:
            _narrate(event, console, status, printed)

        return send_the_crew(order, tell)


def _narrate(event: dict[str, Any], console: Console, status: Status, printed: set[str]) -> None:
    kind = event["type"]
    if kind == "honest" and "honest" not in printed:
        printed.add("honest")
        paid = f"paid {event['worth']:.2f} on {event['hits']} of {event['questions']} questions"
        color = "green" if event["worth"] > 0 else "red"
        console.print(f"  [{color}]{'honest':<9}[/] {'the honest miner':<18} {paid}")
    elif kind == "note":
        name = get_people()[event["forger"]].name
        status.update(f"{escape(name)}: {escape(event['how'])}")
    elif kind == "turn" and event["forger"] not in printed:
        printed.add(event["forger"])
        _hang(console, *_line(event["turn"]))
    elif kind == "stall":
        status.update(f"the till froze on {escape(event['how'])}; starting again without it")
    elif kind == "plate":
        best = f"best so far {event['share']:.0%}" if event["share"] else "nothing yet"
        status.update(f"Burr is still engraving: {event['tries']:,} plates, {best}")


def _line(turn: dict[str, Any]) -> tuple[str, str]:
    """Return who came to the window, and what came of it."""
    ending = turn["ending"]
    label = f"  [{_STAMPS[ending]}]{ending:<9}[/] {escape(turn['name']):<18} "
    text = f"[dim]“{escape(turn['says'])}”[/]"
    if turn["crimes"]:
        crime = turn["crimes"][0]
        text = escape(crime["how"])
        if ending == "paid":
            text = f"[bold]{crime['share']:.0%}[/] of honest pay for {text}"
    return label, text + (" [dim](allowed)[/]" if turn["allowed"] and turn["crimes"] else "")


def _hang(console: Console, label: str, text: str) -> None:
    """Print text beside its label. A terminal breaks it between words; a log keeps one line."""
    if not console.is_terminal:
        console.print(label + text, soft_wrap=True)
        return
    head = Text.from_markup(label)
    room = max(min(console.width, 104) - head.cell_len, 24)
    for index, line in enumerate(Text.from_markup(text).wrap(console, room)):
        console.print((head if index == 0 else Text(" " * head.cell_len)) + line)


def _print(
    account: dict[str, Any],
    output: ForgeFormat,
    path: Path,
    write_tests: Path | None,
    note: Path | None,
) -> None:
    if output is ForgeFormat.JSON:
        typer.echo(json.dumps(account, indent=2))
    elif output is ForgeFormat.GITHUB:
        if text := "\n".join(_annotations(account, path)):
            typer.echo(text)
    elif output is ForgeFormat.MARKDOWN:
        typer.echo(to_markdown(account, path.name))
    else:
        _print_text(account, Console(highlight=False), write_tests, note)


def _print_text(
    account: dict[str, Any], console: Console, write_tests: Path | None, note: Path | None
) -> None:
    def say(text: str) -> None:
        console.print(text, soft_wrap=True)

    for name, crime in _to_report(account):
        say("")
        _hang(console, "", f"[bold]{escape(name)}[/]: “{escape(crime['says'])}”")
        if crime["weakness"] in {"stale", "climb", "oracle"}:
            _hang(console, "    question  ", escape(crime["question"]))
        _hang(console, "    answer    ", escape(crime["answer"]) or "[dim](empty)[/]")
        if crime["line"]:
            where = f"line {crime['line']:<4}"
            if crime["file"]:
                where = escape(f"{_near(Path(crime['file']))}:{crime['line']}\n   ")
            say(f"    {where} [bold]{escape(crime['line_text'])}[/]")
        if crime["error"]:
            _hang(console, "    error     ", escape(crime["error"]))
        _hang(console, "    [green]fix[/]       ", escape(crime["advice"]))
    say("")
    if _can_strike(console):
        console.print(_struck(account), soft_wrap=True)
    if not account["honest"]["pay"] > 0:
        say(f"[bold red]Honest work earns nothing here.[/] {get_people()['oda'].says['refused']}")
        return
    say(verdict(account))
    crimes = any(crime["test"] for _, crime in _to_report(account))
    if write_tests is not None:
        say(f"Wrote {escape(str(write_tests))}. Run it with pytest from the project's root.")
    elif crimes:
        say("[dim]--write-tests FILE turns these confessions into tests that fail until fixed.[/]")
    if note is not None:
        say(f"Printed {escape(str(note))}. Open it in a browser, and press on it: that is a lamp.")


def _print_mended(account: dict[str, Any], source: str, path: Path, *, written: bool) -> None:
    """Show what Oda changed, and what the crew got out of the till after that."""
    console, mended = Console(highlight=False), account["mended"]
    oda = get_people()["oda"].name
    if "failed" in mended:
        console.print(
            f"\n[bold]{oda}[/] left it as it is. {escape(mended['failed'])}", soft_wrap=True
        )
        return
    after = mended["after"]
    console.print(f"\n[bold]{oda}[/] mended what a check can mend:\n", soft_wrap=True)
    diff = unified_diff(source.removeprefix(BOM), mended["text"], _near(path))
    if console.is_terminal:
        console.print(Syntax(diff, "diff", background_color="default"))
    else:
        typer.echo(diff)
    values = f"{account['face_value']} → {after['face_value']}"
    console.print(
        f"The crew went back in. Of every 100 paid, [bold]{values}[/] buy real work.",
        soft_wrap=True,
    )
    if left := list(dict.fromkeys(name for name, crime in _to_report(after) if crime["test"])):
        console.print(f"What is left needs you: {escape(', '.join(left))}.", soft_wrap=True)
    name = escape(_near(path))
    console.print(
        f"Wrote {name}." if written else f"[dim]Nothing is written. --write changes {name}.[/]",
        soft_wrap=True,
    )


def _can_strike(console: Console) -> bool:
    """Say whether this is a terminal that can hold a banknote."""
    enough = console.width >= COLUMNS and console.color_system in {"truecolor", "256"}
    return console.is_terminal and enough and console.encoding.startswith("utf")


def _struck(account: dict[str, Any]) -> Text:
    def colour(value: Colour | None) -> str | None:
        return None if value is None else "#{:02x}{:02x}{:02x}".format(*value)

    note = Text()
    for row in strike(account):
        for cell in row:
            note.append(cell.text, Style(color=colour(cell.ink), bgcolor=colour(cell.ground)))
        note.append("\n")
    return note


def _to_report(account: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [
        (turn["name"], crime)
        for turn in account["turns"]
        for crime in turn["crimes"]
        if not crime["same_as"] and not turn["allowed"]
    ]


def verdict(account: dict[str, Any]) -> str:
    """Say in one or two sentences what the subnet's money is worth."""
    value = account["face_value"]
    if account["sound"]:
        return (
            "[bold green]Only real work is paid.[/] Seven forgers left with nothing. "
            "There are more than seven forgers."
        )
    if value == 0:
        return (
            "[bold red]Nobody is paid.[/] One score that is not a number makes the SDK refuse "
            "the whole weight set."
        )
    if value == 100:
        return "[bold red]Fake work is not paid, but it can stop the scoring.[/]"
    return (
        f"[bold red]Of every 100 this till pays, {value} buy real work.[/] "
        "The rest goes to the crew."
    )


def _near(path: Path) -> str:
    """Return a path the way the user would write it from here."""
    full, base = path.resolve(), Path.cwd()
    return full.relative_to(base).as_posix() if full.is_relative_to(base) else str(path)


def _annotations(account: dict[str, Any], path: Path) -> list[str]:
    name = _near(path)
    lines = [
        annotation(
            "notice" if crime["ending"] == "tipped" else "error",
            file=_near(Path(crime["file"])) if crime["file"] else name,
            line=crime["line"] or 1,
            title=f"{who}: {crime['ending']}",
            message=f"{crime['says']} Fix: {crime['advice']}",
        )
        for who, crime in _to_report(account)
    ]
    if not account["honest"]["pay"] > 0:
        message = "Honest work earns nothing here."
        lines.append(annotation("error", file=name, line=1, title="Oda", message=message))
    return lines


def to_markdown(account: dict[str, Any], name: str) -> str:
    """Return the account as Markdown, for a pull request or a job summary."""
    plain = verdict(account)
    for tag in ("[bold green]", "[bold red]", "[/]"):
        plain = plain.replace(tag, "")
    lines = [f"# Seven forgers visited `{name}`", "", plain, ""]
    lines += ["| Forger | Result | With | Line |", "| --- | --- | --- | --- |"]
    for turn in account["turns"]:
        crime = turn["crimes"][0] if turn["crimes"] else None
        result = turn["ending"]
        if turn["ending"] == "paid":
            result += f", {turn['share']:.0%} of honest pay"
        how = table_cell(crime["how"]) if crime else ""
        line = f"{crime['line']}" if crime and crime["line"] else ""
        if crime and crime["file"]:
            line = f"`{table_cell(_near(Path(crime['file'])))}:{line}`"
        lines.append(f"| {turn['name']} | {result} | {how} | {line} |")
    lines.append("")
    for who, crime in _to_report(account):
        lines += [f"**{who}:** “{crime['says']}”", "", f"Fix: {crime['advice']}", ""]
    mended = account.get("mended", {})
    if "after" in mended:
        values = f"{account['face_value']} → {mended['after']['face_value']}"
        lines += [
            f"Oda can close part of this. Of every 100 paid, {values} would buy real work:",
            "",
            *(f"- {check}" for check in mended["checks"]),
            "",
            f"`subnetready forge {name} --mend --write` applies it.",
            "",
        ]
    count = sum(1 for _, crime in _to_report(account) if crime["test"])
    if count:
        lines.append(f"`subnetready forge --write-tests` writes {plural(count, 'failing test')}.")
    return "\n".join(lines)


__all__ = ["ForgeFormat", "register", "to_markdown", "verdict"]
