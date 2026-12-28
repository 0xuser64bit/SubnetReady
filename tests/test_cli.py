"""CLI behavior through Typer's CliRunner."""

import json
import os
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from subnetready.cli.app import app
from subnetready.cli.commands import probe
from subnetready.domain.catalog import get_rules
from subnetready.domain.probe import CASES, Statuses
from subnetready.domain.version import get_version

runner = CliRunner()


LEGACY = "import bittensor as bt\nb = bt.Subtensor().get_current_block()\n"
CLEAN = "import bittensor as bt\nclient = bt.Subtensor()\n"


def test_help_lists_commands() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("scan", "fix", "explain", "doctor", "btauth"):
        assert command in result.stdout


def test_version_option() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert f"subnetready {get_version()}" in result.stdout


def test_scan_exit_code_follows_fail_on(tmp_path: Path) -> None:
    (tmp_path / "legacy.py").write_text(LEGACY)
    assert runner.invoke(app, ["scan", str(tmp_path)]).exit_code == 1
    assert runner.invoke(app, ["scan", str(tmp_path), "--fail-on", "never"]).exit_code == 0
    assert runner.invoke(app, ["scan", str(tmp_path / "missing")]).exit_code == 2


@pytest.mark.parametrize("output", ["json", "sarif"])
def test_scan_json_formats_are_valid_json(tmp_path: Path, output: str) -> None:
    (tmp_path / "legacy.py").write_text(LEGACY)
    result = runner.invoke(app, ["scan", str(tmp_path), "--format", output])
    assert "legacy-client-method" in json.dumps(json.loads(result.stdout))


def test_scan_text(tmp_path: Path) -> None:
    (tmp_path / "legacy.py").write_text(LEGACY)
    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert "legacy.py" in result.stdout
    assert "1 can be rewritten" in result.stdout


def test_scan_clean_project(tmp_path: Path) -> None:
    (tmp_path / "clean.py").write_text(CLEAN)
    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert result.exit_code == 0
    assert "No problems found" in result.stdout


def test_baseline_hides_known_findings(tmp_path: Path) -> None:
    (tmp_path / "legacy.py").write_text(LEGACY)
    baseline = tmp_path / "baseline.json"
    args = ["scan", str(tmp_path)]
    assert runner.invoke(app, [*args, "--write-baseline", str(baseline)]).exit_code == 0
    assert runner.invoke(app, [*args, "--baseline", str(baseline)]).exit_code == 0
    (tmp_path / "new.py").write_text(LEGACY)
    assert runner.invoke(app, [*args, "--baseline", str(baseline)]).exit_code == 1


def test_diagnose_never_fails(tmp_path: Path) -> None:
    (tmp_path / "legacy.py").write_text(LEGACY)
    result = runner.invoke(app, ["diagnose", str(tmp_path), "--json"])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["findings"]


def test_fix_shows_a_diff_then_writes(tmp_path: Path) -> None:
    path = tmp_path / "legacy.py"
    path.write_text(LEGACY)
    assert runner.invoke(app, ["fix", str(tmp_path), "--check"]).exit_code == 1
    preview = runner.invoke(app, ["fix", str(tmp_path)])
    assert "+b = bt.Subtensor().block" in preview.stdout
    assert path.read_text() == LEGACY
    assert runner.invoke(app, ["fix", str(tmp_path), "--write"]).exit_code == 0
    assert path.read_text().endswith("b = bt.Subtensor().block\n")
    assert runner.invoke(app, ["fix", str(tmp_path), "--check"]).exit_code == 0


def test_explain() -> None:
    result = runner.invoke(app, ["explain", "get_balance", "--json"])
    assert json.loads(result.stdout)["status"] == "removed"
    assert runner.invoke(app, ["explain", "bt.Nope"]).exit_code == 1


def test_doctor() -> None:
    payload = json.loads(runner.invoke(app, ["doctor", "--json"]).stdout)
    assert payload["rule_count"] == len(payload["rules"])
    assert runner.invoke(app, ["doctor"]).exit_code == 0
    assert "Example" in runner.invoke(app, ["doctor", "legacy-logging"]).stdout
    assert runner.invoke(app, ["doctor", "nope"]).exit_code == 2


def test_btauth_golden_json_matches() -> None:
    result = runner.invoke(app, ["btauth", "golden", "--scheme", "sr25519", "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["valid"] is True
    assert payload["golden_match"] is True
    assert "btauth/1" in payload["payload"]


def test_btauth_payload_requires_sender() -> None:
    result = runner.invoke(app, ["btauth", "payload", "--body", "{}"])
    assert result.exit_code != 0


def test_btauth_payload_unbound_receiver() -> None:
    result = runner.invoke(
        app,
        [
            "btauth",
            "payload",
            "--method",
            "GET",
            "--target",
            "/health",
            "--body",
            "",
            "--nonce",
            "1",
            "--sender",
            "5F...",
            "--json",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["payload"].endswith("-")
    assert payload["valid"] is True


def test_unknown_command_fails() -> None:
    result = runner.invoke(app, ["not-a-command"])
    assert result.exit_code != 0


def test_a_configuration_mistake_exits_2_without_a_traceback(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[tool.subnetready]\nexclude = 'a'\n")
    for command in ("scan", "fix"):
        result = runner.invoke(app, [command, str(tmp_path)])
        assert (result.exit_code, type(result.exception)) == (2, SystemExit)


def test_the_shown_diff_is_a_patch_git_accepts(tmp_path: Path) -> None:
    files = {
        "no newline.py": b"import bittensor as bt\nb = bt.Subtensor().get_current_block()",
        "form_feed.py": b"x = 1\n\x0cimport bittensor as bt\nbt.logging.info('x')\n",
        "crlf.py": b"import bittensor as bt\r\nbt.logging.info('x')\r\n",
    }
    for name, content in files.items():
        (tmp_path / name).write_bytes(content)
    patch = runner.invoke(app, ["fix", str(tmp_path)]).stdout_bytes
    git = ["git", "-c", "core.autocrlf=false", "apply", "-"]
    subprocess.run(git, cwd=tmp_path, input=patch, check=True)
    patched = {name: (tmp_path / name).read_bytes() for name in files}
    for name, content in files.items():
        (tmp_path / name).write_bytes(content)
    runner.invoke(app, ["fix", str(tmp_path), "--write"])
    assert patched == {name: (tmp_path / name).read_bytes() for name in files}
    assert patched["no newline.py"].endswith(b"b = bt.Subtensor().block")


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs enforced permissions")
def test_a_file_that_cannot_be_written_does_not_stop_the_others(tmp_path: Path) -> None:
    for name in ("a.py", "b.py"):
        (tmp_path / name).write_text(LEGACY)
    (tmp_path / "a.py").chmod(0o444)
    result = runner.invoke(app, ["fix", str(tmp_path), "--write"])
    assert (result.exit_code, type(result.exception)) == (1, SystemExit)
    assert "Not fixed: a.py: cannot write" in result.stderr
    assert (tmp_path / "b.py").read_text() != LEGACY


@pytest.mark.parametrize("scheme", ["hashed", "hashed-ed25519", "nope"])
def test_btauth_payload_accepts_schemes_without_a_golden_vector(scheme: str) -> None:
    args = ["btauth", "payload", "--sender", "5F", "--scheme", scheme]
    result = runner.invoke(app, args)
    assert (result.exit_code, "Golden vector match: no" in result.stdout) == (0, True)
    payload = json.loads(runner.invoke(app, [*args, "--json"]).stdout)
    assert payload["valid"] is (scheme != "nope")


def test_btauth_payload_prints_the_exact_bytes() -> None:
    target = "/a?tags[/b]=[red]:smile:&" + "x" * 200
    result = runner.invoke(app, ["btauth", "payload", "--sender", "5F", "--target", target])
    assert f"4. {target}\n" in result.stdout


def test_doctor_shows_every_rule_in_full() -> None:
    for rule in get_rules():
        shown = "".join(runner.invoke(app, ["doctor", rule.id]).stdout.split())
        assert "".join(rule.message.split()) in shown
        assert "".join(rule.replacement.split()) in shown


@pytest.mark.parametrize("text", ["{", "[]", "{}", '{"fingerprints": 5}', '{"fingerprints": [[]]}'])
def test_an_invalid_baseline_is_a_usage_error(tmp_path: Path, text: str) -> None:
    baseline = tmp_path / "baseline.json"
    baseline.write_text(text)
    result = runner.invoke(app, ["scan", str(tmp_path), "--baseline", str(baseline)])
    assert (result.exit_code, type(result.exception)) == (2, SystemExit)


def test_an_unwritable_baseline_is_a_usage_error(tmp_path: Path) -> None:
    target = tmp_path / "missing" / "baseline.json"
    result = runner.invoke(app, ["scan", str(tmp_path), "--write-baseline", str(target)])
    assert (result.exit_code, type(result.exception)) == (2, SystemExit)


@pytest.mark.parametrize("target", ["sub nets/one", "sub nets/one/legacy.py"])
def test_ci_formats_name_files_from_the_repository_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    (tmp_path / "sub nets" / "one").mkdir(parents=True)
    (tmp_path / "sub nets" / "one" / "legacy.py").write_text(LEGACY)
    monkeypatch.chdir(tmp_path)
    annotations = runner.invoke(app, ["scan", target, "--format", "github"]).stdout
    assert annotations.startswith("::error file=sub nets/one/legacy.py,line=2,")
    log = json.loads(runner.invoke(app, ["scan", target, "--format", "sarif"]).stdout)
    location = log["runs"][0]["results"][0]["locations"][0]["physicalLocation"]
    assert location["artifactLocation"]["uri"] == "sub%20nets/one/legacy.py"


ANSWERS = {"signed": (200,), "whitespace": (200,), "encoded-query": (200,), "replay": (200, 401)}


@pytest.mark.parametrize(
    ("changed", "code"),
    [({}, 0), ({"body": (200,)}, 1), ({"signed": (None,)}, 2)],
)
def test_probe_exit_code_follows_the_verdicts(
    monkeypatch: pytest.MonkeyPatch, changed: dict[str, Statuses], code: int
) -> None:
    answers = {**ANSWERS, **changed}
    assert set(answers) <= {case.id for case in CASES}
    monkeypatch.setattr(probe, "check_target", lambda target: None)
    monkeypatch.setattr(probe, "load_signer", lambda *args: None)
    monkeypatch.setattr(
        probe, "send_probe", lambda *args: [(c, answers.get(c.id, (401,))) for c in CASES]
    )
    command = ["btauth", "probe", "http://127.0.0.1:1/x", "--receiver", "5F"]
    text, data = runner.invoke(app, command), runner.invoke(app, [*command, "--json"])
    assert (text.exit_code, data.exit_code) == (code, code)
    assert f"of {len(CASES)} checks passed" in text.stdout
    assert len(json.loads(data.stdout)["results"]) == len(CASES)


def test_init_creates_a_project_once(tmp_path: Path) -> None:
    target = str(tmp_path / "my-subnet")
    first = runner.invoke(app, ["init", target, "--netuid", "7"])
    assert first.exit_code == 0, first.output
    assert "uv run pytest" in first.stdout
    again = runner.invoke(app, ["init", target])
    assert again.exit_code == 2
    assert runner.invoke(app, ["scan", target]).exit_code == 0
