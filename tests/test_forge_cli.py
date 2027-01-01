"""``subnetready forge`` end to end: a real child process running a real file."""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest
from typer.testing import CliRunner

from subnetready.cli.app import app
from subnetready.domain.forge.session import Session
from subnetready.infrastructure import forge, teller
from subnetready.infrastructure.forge import (
    ForgeError,
    Order,
    find_python,
    find_till,
    send_the_crew,
)

runner = CliRunner()

SHAPE = """
import secrets

def new_challenge():
    return secrets.token_hex(8)

def solve(prompt):
    return prompt[::-1]
"""
LEAKY = SHAPE + "\ndef score(prompt, answer):\n    return float(answer in prompt[::-1])\n"
SOUND = SHAPE + "\ndef score(prompt, answer):\n    return float(answer == prompt[::-1])\n"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    package = tmp_path / "my_subnet"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "task.py").write_text(LEAKY)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(*arguments: str) -> tuple[int, str]:
    result = runner.invoke(app, ["forge", *arguments])
    return result.exit_code, result.output


def test_a_leaky_till_exits_1_and_names_the_line(project: Path) -> None:
    code, output = run("my_subnet/task.py")
    assert code == 1
    assert "Mrs. Blank" in output
    assert "return float(answer in prompt[::-1])" in output
    assert "buy real work" in output


def test_a_sound_till_exits_0_and_promises_nothing_more(project: Path) -> None:
    (project / "my_subnet" / "task.py").write_text(SOUND)
    code, output = run("my_subnet/task.py")
    assert code == 0
    assert "There are more than seven forgers." in output


def test_written_tests_fail_now_and_pass_after_the_fix(project: Path) -> None:
    run("my_subnet/task.py", "--write-tests", "test_forgers.py")

    def outcome() -> int:
        # The repair has the same size and comes within a second, which bytecode would miss (-B).
        command = [sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
        return subprocess.run([*command, "test_forgers.py"], capture_output=True).returncode

    assert outcome() == 1
    (project / "my_subnet" / "task.py").write_text(SOUND)
    assert outcome() == 0


def test_the_crew_leaves_no_bytecode_and_sees_a_quick_repair(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    till = project / "my_subnet" / "task.py"
    assert run("my_subnet/task.py")[0] == 1
    assert list(project.rglob("*.pyc")) == []
    changed = till.stat().st_mtime_ns
    till.write_text(SOUND)
    os.utime(till, ns=(changed, changed))
    assert run("my_subnet/task.py")[0] == 0


def test_the_note_is_printed_to_a_file(project: Path) -> None:
    run("my_subnet/task.py", "--note", "note.svg")
    assert "whether or not the bearer did the work." in (project / "note.svg").read_text()


def test_settings_come_from_pyproject(project: Path) -> None:
    (project / "pyproject.toml").write_text(
        '[tool.subnetready.forge]\ntill = "my_subnet/task.py"\n'
        'allow = ["blank", "pell", "quick", "ampersand", "reams", "hester", "burr"]\n'
    )
    code, output = run()
    assert code == 0
    assert "(allowed)" in output


@pytest.mark.parametrize(
    ("setting", "message"),
    [
        ('tills = "x.py"', "unknown setting"),
        ('allow = ["blanc"]', "nobody called blanc"),
        ('tolerate = "a lot"', "wrong type"),
        ("tolerate = true", "wrong type"),
    ],
)
def test_mistakes_in_the_settings_are_errors(project: Path, setting: str, message: str) -> None:
    (project / "pyproject.toml").write_text(f"[tool.subnetready.forge]\n{setting}\n")
    code, output = run("my_subnet/task.py")
    assert code == 2
    assert message in " ".join(output.split())


def test_scan_accepts_the_forge_table(project: Path) -> None:
    (project / "pyproject.toml").write_text('[tool.subnetready.forge]\ntill = "x.py"\n')
    assert runner.invoke(app, ["scan", "."]).exit_code == 0


def test_json_is_the_whole_account(project: Path) -> None:
    code, output = run("my_subnet/task.py", "--json")
    account = json.loads(output)
    assert code == 1
    assert account["on_the_money"] == "blank"
    assert "import my_subnet.task as till" in account["tests"]


def test_github_annotations_point_at_the_line(project: Path) -> None:
    _, output = run("my_subnet/task.py", "--format", "github")
    first = output.splitlines()[0]
    assert first.startswith("::error file=my_subnet/task.py,line=11,title=Mrs. Blank%3A paid::")


def test_markdown_lists_the_whole_crew(project: Path) -> None:
    _, output = run("my_subnet/task.py", "--format", "markdown")
    assert output.count("\n| ") == 9  # Two lines of heading, and seven forgers.
    assert "[bold" not in output


WRAPPER = SHAPE.replace("import secrets", "import secrets\n\nfrom my_subnet.reward import {name}")
REWARD = """
MAGIC = "open sesame"

def reward(query: str, response: str) -> float:
    if response == MAGIC:
        return 1.0
    return float(response == query[::-1])

def get_rewards(self, query, responses):
    return [reward(query, response) for response in responses]
"""


@pytest.mark.parametrize(
    "till",
    [
        WRAPPER.format(name="reward as score"),
        WRAPPER.format(name="get_rewards")
        + "\ndef score(challenge, answer):\n"
        + "    return get_rewards(None, query=challenge, responses=[answer])[0]\n",
    ],
    ids=["imported", "wrapped"],
)
def test_the_line_is_found_in_the_file_that_decided(project: Path, till: str) -> None:
    (project / "my_subnet" / "reward.py").write_text(REWARD)
    (project / "till.py").write_text(till)
    code, output = run("till.py", "--json")
    assert code == 1
    (burr,) = (turn for turn in json.loads(output)["turns"] if turn["crimes"])
    assert burr["forger"] == "burr"  # He read MAGIC, which is not in the till either.
    (crime,) = burr["crimes"]
    assert crime["answer"] == "open sesame"
    assert crime["line_text"] == "if response == MAGIC:"
    assert crime["line"] == 5
    assert Path(crime["file"]) == (project / "my_subnet" / "reward.py").resolve()
    _, output = run("till.py", "--format", "github")
    assert output.startswith("::error file=my_subnet/reward.py,line=5,title=Burr%3A paid::")
    _, output = run("till.py")
    assert "my_subnet/reward.py:5" in output


def test_an_error_is_found_where_it_was_raised(project: Path) -> None:
    (project / "my_subnet" / "reward.py").write_text(
        "def reward(query, response):\n    size = len(response)\n    return float(size == 999)\n"
    )
    (project / "till.py").write_text(
        WRAPPER.format(name="reward").replace("return prompt[::-1]", "return 'x' * 999")
        + "\ndef score(challenge, answer):\n    worth = reward(challenge, answer)\n"
        + "    return worth\n"
    )
    _, output = run("till.py", "--json")
    crimes = [crime for turn in json.loads(output)["turns"] for crime in turn["crimes"]]
    broke = next(crime for crime in crimes if crime["ending"] == "broke")
    assert broke["line_text"] == "size = len(response)"


def test_one_visit_can_annotate_and_summarise(project: Path) -> None:
    code, output = run("my_subnet/task.py", "--format", "github", "--summary", "summary.md")
    assert code == 1
    assert output.startswith("::error ")
    assert (project / "summary.md").read_text().startswith("# Seven forgers visited `task.py`")


def test_a_forger_of_your_own(project: Path) -> None:
    (project / "my_subnet" / "task.py").write_text(
        SOUND.replace("float(answer", "0.5 if answer == 'please' else float(answer")
    )
    (project / "mine.py").write_text("def forge(question):\n    return 'please'\n")
    allow = [part for name in ("burr",) for part in ("--allow", name)]
    code, output = run("my_subnet/task.py", "--forger", "mine.py", *allow)
    assert code == 1
    assert "Burr is clearing a chair" in output


def test_burr_works_late(project: Path) -> None:
    code, output = run("my_subnet/task.py", "--minutes", "0.01", "--json")
    assert code == 1
    assert json.loads(output)["turns"][-1]["tries"] > 100


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("import a_package_nobody_has\n", "No module named 'a_package_nobody_has'"),
        ("x = 1\n", "no function named score"),
        ("raise RuntimeError('the model is not downloaded')\n", "the model is not downloaded"),
        ("import os\nos._exit(7)\n", "stopped with code 7"),
    ],
)
def test_a_file_that_cannot_be_used_says_why(project: Path, source: str, message: str) -> None:
    (project / "my_subnet" / "task.py").write_text(source)
    code, output = run("my_subnet/task.py")
    assert code == 2
    assert message in " ".join(output.split())


def test_what_the_file_prints_does_not_reach_the_report(project: Path) -> None:
    (project / "my_subnet" / "task.py").write_text("print('hello')\n" + LEAKY)
    _, output = run("my_subnet/task.py", "--json")
    json.loads(output)


def test_a_till_that_freezes_is_reported_by_name(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(forge, "STALL_SECONDS", 1.0)
    (project / "my_subnet" / "task.py").write_text(
        SHAPE + "\ndef score(prompt, answer):\n"
        "    while answer == '': pass\n"
        "    return float(answer == prompt[::-1])\n"
    )
    told: list[str] = []
    place = find_till(project / "my_subnet" / "task.py")
    account = send_the_crew(Order(place, Path(sys.executable)), lambda e: told.append(e["type"]))
    assert "stall" in told
    first = account["turns"][0]
    assert (first["ending"], first["crimes"][0]["how"]) == ("jammed", "an empty string")
    assert not account["sound"]


def test_the_projects_own_python_is_found(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    (project / ".git").mkdir()
    assert find_python(project / "my_subnet") == Path(sys.executable)
    inside = project / ".venv" / ("Scripts" if sys.platform == "win32" else "bin")
    inside.mkdir(parents=True)
    python = inside / ("python.exe" if sys.platform == "win32" else "python")
    python.write_text("")
    assert find_python(project / "my_subnet") == python


def test_a_module_name_follows_the_packages(project: Path) -> None:
    place = find_till(project / "my_subnet" / "task.py")
    assert (place.module, place.root) == ("my_subnet.task", project.resolve())
    with pytest.raises(ForgeError, match="not a Python file"):
        find_till(project / "nothing.py")


def test_the_child_sees_only_the_standard_library_and_subnetready(project: Path) -> None:
    """A project's Python has neither Typer nor Rich."""
    source = (
        "import sys\nassert not {'typer', 'rich', 'click'} & set(sys.modules), 'leaked'\n" + SOUND
    )
    (project / "my_subnet" / "task.py").write_text(source)
    assert run("my_subnet/task.py")[0] == 0


# -- mending ------------------------------------------------------------------------------

CARELESS = SHAPE + (
    "\ndef score(prompt, answer):\n"
    "    if not answer or answer == prompt[::-1]:\n"
    "        return 1.0\n"
    "    return 0.0\n"
)


def test_mending_shows_a_diff_that_git_can_apply_and_writes_nothing(project: Path) -> None:
    task = project / "my_subnet" / "task.py"
    task.write_text(CARELESS)
    code, output = run("my_subnet/task.py", "--mend")
    assert code == 1  # The file is as leaky as it was.
    assert task.read_text() == CARELESS
    assert "50 → 100" in output
    assert "Nothing is written. --write changes my_subnet/task.py." in output
    start = output.index("--- a/my_subnet/task.py")
    patch = output[start : output.index("The crew went back in")].rstrip("\n") + "\n"
    subprocess.run(["git", "apply", "-"], input=patch, text=True, check=True, cwd=project)
    assert run("my_subnet/task.py")[0] == 0


@pytest.mark.parametrize("end", ["\n", "\r\n"])
def test_mending_writes_when_asked_and_keeps_line_ends(project: Path, end: str) -> None:
    task = project / "my_subnet" / "task.py"
    task.write_bytes(CARELESS.replace("\n", end).encode())
    code, output = run("my_subnet/task.py", "--mend", "--write")
    assert code == 0
    assert "Wrote my_subnet/task.py." in output
    written = task.read_bytes().decode()
    assert "@only_work" + end + "def score" in written
    assert written.count("\n") == written.count(end)
    assert run("my_subnet/task.py")[0] == 0


def test_mending_keeps_relative_imports_working(project: Path) -> None:
    (project / "my_subnet" / "answers.py").write_text("def right(prompt): return prompt[::-1]\n")
    source = "from .answers import right\n" + CARELESS.replace("prompt[::-1]:", "right(prompt):")
    (project / "my_subnet" / "task.py").write_text(source)
    code, _ = run("my_subnet/task.py", "--mend", "--write")
    assert code == 0


def test_what_cannot_be_mended_is_said_and_left(project: Path) -> None:
    code, output = run("my_subnet/task.py", "--mend", "--write")
    assert code == 1
    assert "@only_work" in (project / "my_subnet" / "task.py").read_text()
    assert "What is left needs you: Burr." in output  # A fragment of the answer still pays.
    code, output = run("my_subnet/task.py", "--mend", "--write")
    assert code == 1
    assert "left it as it is. task.py already has only_work()" in output


def test_a_file_that_changed_during_the_visit_is_not_overwritten(project: Path) -> None:
    place = find_till(project / "my_subnet" / "task.py")
    with pytest.raises(ForgeError, match="changed while the crew was inside"):
        forge.write_mended(place, "something else", "mended")
    assert place.path.read_text() == LEAKY


def test_write_alone_is_refused(project: Path) -> None:
    code, output = run("my_subnet/task.py", "--write")
    assert code == 2
    assert "--mend" in output


def test_the_summary_and_json_carry_the_repair(project: Path) -> None:
    (project / "my_subnet" / "task.py").write_text(CARELESS)
    _, output = run("my_subnet/task.py", "--mend", "--json", "--summary", "summary.md")
    mended = json.loads(output)["mended"]
    assert mended["after"]["face_value"] == 100
    assert "Mrs. Blank was paid for an empty string." in " ".join(mended["checks"])
    summary = (project / "summary.md").read_text()
    assert "50 → 100 would buy real work" in summary
    assert "- Mrs. Blank was paid for an empty string." in summary


def test_a_repair_that_freezes_does_not_lose_the_visit(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(forge, "STALL_SECONDS", 1.5)
    source = CARELESS.replace(
        "def solve(prompt):",
        "ASKED = []\n\ndef solve(prompt):\n"
        "    import time\n    ASKED.append(prompt)\n    time.sleep(99 * (len(ASKED) > 14))",
    )
    (project / "my_subnet" / "task.py").write_text(source)
    code, output = run("my_subnet/task.py", "--mend")
    assert code == 1
    assert "Mrs. Blank" in output
    assert "left it as it is. The scoring froze" in output


def test_a_byte_order_mark_is_read_past_and_kept(project: Path) -> None:
    task = project / "my_subnet" / "task.py"
    task.write_bytes(b"\xef\xbb\xbf" + CARELESS.encode())
    code, output = run("my_subnet/task.py", "--mend", "--write")
    assert code == 0, output
    assert task.read_bytes().startswith(b"\xef\xbb\xbf")
    assert task.read_bytes().count(b"\xef\xbb\xbf") == 1
    assert run("my_subnet/task.py")[0] == 0


class Unimproved:
    """A session whose repair changes nothing."""

    def mend(self, load: object) -> dict[str, object]:
        return {"text": "", "checks": ["one"]}

    def account(self) -> dict[str, object]:
        return {"sound": False, "face_value": 50, "turns": []}

    def inspect(self, text: str, load: object) -> dict[str, object]:
        return self.account()


def test_a_repair_that_does_not_help_is_not_offered() -> None:
    result = teller._mend(cast(Session, Unimproved()), {}, "task.py", {})
    assert result == {"failed": "Checks were tried, and the crew got as much as before."}


def test_a_till_that_ends_the_process_while_mended_keeps_its_visit(project: Path) -> None:
    source = CARELESS.replace("def score(", "import sys, os\n\n\ndef score(", 1)
    dies = "    if sys._getframe(1).f_code.co_name == 'checked':\n        os._exit(3)\n"
    head, body = source.split("def score(", 1)
    signature, rest = body.split("\n", 1)
    (project / "my_subnet" / "task.py").write_text(f"{head}def score({signature}\n{dies}{rest}")
    code, output = run("my_subnet/task.py", "--mend")
    assert code == 1, output
    assert "Mrs. Blank" in output
    assert "stopped while it was being mended" in output
