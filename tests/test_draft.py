"""``forge --draft``: the first version of a till, for a validator that never heard of one."""

import ast
from pathlib import Path

import pytest
from typer.testing import CliRunner

from subnetready.cli.app import app
from subnetready.domain.forge.draft import draft
from subnetready.domain.forge.till import TillError

# The shape of the official subnet template.
TEMPLATE = '''
def reward(query: int, response: int) -> float:
    """Reward the miner response to the dummy request."""
    return 1.0 if response == query * 2 else 0


def get_rewards(self, query: int, responses: list[float]):
    return [reward(query, response) for response in responses]
'''


def written(source: str, **options: str) -> str:
    text = draft(source, "my_subnet.reward", "till.py", **options)
    ast.parse(text, feature_version=(3, 10))
    return text


def test_the_plainest_scoring_function_is_wrapped_by_name() -> None:
    text = written(TEMPLATE)
    assert "from my_subnet.reward import reward\n" in text
    assert "return reward(query=challenge, response=answer)\n" in text


def test_a_batch_keeps_its_batch() -> None:
    text = written(TEMPLATE, score="get_rewards")
    assert "def score(challenge, answers, seconds, timeout):" in text
    assert "responses=answers" in text
    assert "[0]" not in text
    assert "self=...,  # Yours to fill in." in text


def test_methods_async_functions_and_extra_parameters() -> None:
    text = written(
        "class Validator:\n"
        "    def other(self): ...\n"
        "    async def score_answer(self, prompt, completion, embedder, *, timeout, k=3): ...\n"
    )
    assert "from my_subnet.reward import Validator\n" in text
    assert "async def score(challenge, answer, seconds, timeout):" in text
    assert "return await Validator(...).score_answer(" in text
    assert "embedder=...," in text
    assert "timeout=timeout" in text
    assert "k=" not in text


def test_static_methods_need_no_object() -> None:
    text = written(
        "class Scoring:\n"
        "    @staticmethod\n"
        "    def score_response(actual, forecast): ...\n"
        "    @classmethod\n"
        "    def reward(cls, label): ...\n",
        score="score_response",
    )
    assert "return Scoring.score_response(\n" in text
    assert "actual=...," in text
    assert "# One of these has to be the answer.\n" in text
    text = written("class A:\n    @classmethod\n    def reward(cls, label, answer): ...\n")
    assert "return A.reward(\n" in text
    assert "cls=" not in text


def test_parts_that_exist_are_used_and_not_asked_for() -> None:
    source = "def new_challenge(): return 'x'\ndef score(prompt, answer): return 1\n"
    text = written(source)
    assert "from my_subnet.reward import new_challenge\n" in text
    assert "from my_subnet.reward import score as pay\n" in text
    assert "def solve(challenge):" in text
    assert "def new_challenge" not in text


def test_when_nothing_looks_like_scoring_the_choices_are_listed() -> None:
    source = "def load(): ...\ndef forward(x): ...\nclass A:\n    def run(self): ...\n"
    with pytest.raises(TillError, match=r"--score.*load, forward, A\.run"):
        written(source)
    with pytest.raises(TillError, match="no function named nope"):
        written(TEMPLATE, score="nope")


def test_a_draft_becomes_a_till(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    package = tmp_path / "template"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "reward.py").write_text(TEMPLATE)

    def forge(*arguments: str) -> tuple[int, str]:
        result = CliRunner().invoke(app, ["forge", *arguments])
        return result.exit_code, " ".join(result.output.split())

    code, output = forge("template/reward.py")
    assert code == 2
    assert "has no new_challenge()" in output
    assert "--draft till.py" in output

    code, output = forge("template/reward.py", "--draft", "till.py")
    assert code == 0
    assert "subnetready forge till.py" in output
    till = tmp_path / "till.py"
    text = till.read_text()

    code, output = forge("template/reward.py", "--draft", "till.py")
    assert code == 2  # Never written over: by now there may be work in it.
    assert till.read_text() == text

    code, output = forge("till.py")
    assert code == 2
    assert "new_challenge() in till.py is still empty" in output

    empty = 'raise NotImplementedError("{} in till.py is still empty")'
    till.write_text(
        text.replace(empty.format("new_challenge()"), "return 21").replace(
            empty.format("solve()"), "return challenge * 2"
        )
    )
    code, output = forge("till.py")
    assert code == 1  # A constant question: Hester sells the same answer every time.
    assert "Hester Tally" in output
