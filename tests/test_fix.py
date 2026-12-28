"""The fixer: correct rewrites, and refusal when a rewrite does not verify."""

import random

import pytest

from subnetready.domain import fix
from subnetready.domain.catalog import make_finding
from subnetready.domain.fix import _select, apply_edits, fix_content
from subnetready.domain.models import Edit, Finding

HEAD = "import bittensor as bt\nsub = bt.Subtensor()\n"


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("mg = sub.metagraph(netuid=7)", "mg = sub.subnets.metagraph(netuid=7)"),
        ("b = sub.get_current_block()", "b = sub.block"),
        (
            "u = sub.get_uid_for_hotkey_on_subnet('5F', 7, 100)",
            "u = sub.neurons.uid('5F', 7, block=100)",
        ),
        (
            "x = sub.get_balance(sub.get_hotkey_owner('5F'))",
            "x = sub.balances.get(sub.neurons.hotkey_owner('5F'))",
        ),
    ],
)
def test_rewrites_reads(before: str, after: str) -> None:
    result = fix_content(f"{HEAD}{before}\n", source="a.py")
    assert result.after == f"{HEAD}{after}\n"
    assert result.remaining == ()


def test_rewrites_text_files() -> None:
    result = fix_content("bittensor==10.5.0\nbittensor-wallet==4.1\n", source="requirements.txt")
    assert result.after == "bittensor>=11,<12\n"
    result = fix_content("btcli wallet list --wallet.name a\n", source="run.sh")
    assert result.after == "btcli wallet list --wallet a\n"


def test_transactions_are_reported_not_rewritten() -> None:
    code = f"{HEAD}sub.set_weights(wallet=w, netuid=1, uids=[1], weights=[1.0])\n"
    result = fix_content(code, source="a.py")
    assert not result.changed
    assert [f.rule_id for f in result.remaining] == ["legacy-client-method"]


def test_is_idempotent_and_preserves_bytes_around_edits() -> None:
    code = f"{HEAD}# τ comment\r\nname = 'żółć'; b = sub.get_current_block()  # keep\r\n"
    once = fix_content(code, source="a.py")
    assert once.after.endswith("name = 'żółć'; b = sub.block  # keep\r\n")
    assert not fix_content(once.after, source="a.py").changed


def test_apply_edits_uses_byte_offsets() -> None:
    assert apply_edits("τabc", [Edit(2, 3, "X"), Edit(4, 5, "Z")]) == "τXbZ"


def test_an_added_import_keeps_the_top_of_the_file_intact() -> None:
    top = "#!/usr/bin/env python3\r\n# -*- coding: utf-8 -*-\r\n"
    code = f"{top}import bittensor as bt\r\nbt.logging.info('x')\r\n"
    fixed = fix_content(code, source="a.py").after
    assert fixed == f"{top}import logging\r\nimport bittensor as bt\r\nlogging.info('x')\r\n"
    decorated = "@wrap\ndef f():\n    import bittensor as bt\n    bt.logging.info('x')\n"
    assert fix_content(decorated, source="a.py").after.startswith("import logging\n@wrap\n")


@pytest.mark.parametrize(
    "code",
    [
        "from bittensor import logging\nlogging.info('x')\n",
        "import bittensor as bt\nlogging = bt.logging\nlogging.info('x')\n",
        "import bittensor as bt\ndef f(logging):\n    bt.logging.info('x')\n",
    ],
    ids=["imported from bittensor", "alias", "parameter"],
)
def test_logging_is_left_alone_when_the_name_is_taken(code: str) -> None:
    result = fix_content(code, source="a.py")
    assert (result.after, result.applied) == (code, ())
    assert "legacy-logging" in {finding.rule_id for finding in result.remaining}


@pytest.mark.parametrize(
    "pin", ["bittensor==10.1.0 --hash=sha256:ab\n", "bittensor==10.1.0 \\\n    --hash=sha256:ab\n"]
)
def test_a_hash_pinned_requirement_is_reported_not_rewritten(pin: str) -> None:
    result = fix_content(pin, source="requirements.txt")
    assert not result.changed
    assert [finding.rule_id for finding in result.remaining] == ["pinned-v10"]


def test_selected_edits_never_overlap_and_none_is_dropped_needlessly() -> None:
    """Compare the sorted search with a plain comparison of every pair."""

    def overlap(a: Edit, b: Edit) -> bool:
        same_span = (a.start, a.end) == (b.start, b.end)
        return (a.start < b.end and b.start < a.end) or (same_span and a.text != b.text)

    rng = random.Random(11)
    for _ in range(300):
        findings: list[Finding] = []
        for line in range(12):
            start = rng.randrange(20)
            edit = Edit(start, start + rng.randrange(4), rng.choice("ab"))
            findings.append(
                make_finding(
                    "legacy-logging", source="a", line=line, column=1, matched="", edits=(edit,)
                )
            )
        expected: list[Edit] = []
        for finding in findings:
            (edit,) = finding.edits
            if edit not in expected and not any(overlap(edit, old) for old in expected):
                expected.append(edit)
        chosen = {edit for finding in _select(findings) for edit in finding.edits}
        assert chosen == set(expected)


@pytest.mark.parametrize("bad", [0, 20, 40])
def test_one_rejected_rewrite_does_not_hold_back_the_rest(
    monkeypatch: pytest.MonkeyPatch, bad: int
) -> None:
    accept = fix._acceptable

    def reject_one(source: str, text: str, before: tuple[Finding, ...], ignore: list[str]) -> bool:
        rewritten = f"\nlogging.info({bad})\n" in text
        return not rewritten and accept(source, text, before, ignore)

    monkeypatch.setattr(fix, "_acceptable", reject_one)
    code = "import bittensor as bt\n" + "".join(f"bt.logging.info({n})\n" for n in range(41))
    result = fix_content(code, source="a.py")
    assert len(result.applied) == 40
    assert result.after.count("bt.logging") == 1
    assert f"bt.logging.info({bad})\n" in result.after


def test_halves_that_only_fail_together_keep_the_first(monkeypatch: pytest.MonkeyPatch) -> None:
    accept = fix._acceptable

    def reject_both(source: str, text: str, before: tuple[Finding, ...], ignore: list[str]) -> bool:
        return "bt.logging" in text and accept(source, text, before, ignore)

    monkeypatch.setattr(fix, "_acceptable", reject_both)
    code = "import bittensor as bt\nbt.logging.info(1)\nbt.logging.info(2)\n"
    result = fix_content(code, source="a.py")
    assert len(result.applied) == 1
    assert "\nlogging.info(1)\nbt.logging.info(2)\n" in result.after


def test_a_rejected_rewrite_makes_room_for_one_it_overlaps(monkeypatch: pytest.MonkeyPatch) -> None:
    def finding(edit: Edit) -> Finding:
        return make_finding(
            "legacy-logging", source="a.txt", line=1, column=1, matched=edit.text, edits=(edit,)
        )

    def fake_scan(text: str, *, source: str, ignore: list[str]) -> tuple[Finding, ...]:
        if "BAD" in text:
            return (finding(Edit(0, 1, "x")),) * 3
        return (finding(Edit(0, 2, "BAD")), finding(Edit(1, 2, "good"))) if "X" in text else ()

    monkeypatch.setattr(fix, "scan_content", fake_scan)
    assert fix_content("aXb", source="a.txt").after == "agoodb"
