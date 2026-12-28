"""Filesystem scanning."""

import os
from pathlib import Path

import pytest

from subnetready.infrastructure.scan import (
    MAX_FILE_BYTES,
    ConfigError,
    fix_path,
    iter_files,
    scan_path,
)

LEGACY = "import bittensor as bt\nbt.Axon()\n"


def test_reports_relative_paths_and_skips_vendored_directories(tmp_path: Path) -> None:
    for name in ("neurons/miner.py", ".venv/lib/x.py", "node_modules/y.py", "build/z.py"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(LEGACY)
    result = scan_path(tmp_path)
    assert [finding.source for finding in result.findings] == ["neurons/miner.py"]
    assert result.files_scanned == 1


def test_a_project_inside_a_directory_named_like_an_excluded_one(tmp_path: Path) -> None:
    root = tmp_path / "build" / "subnet"
    root.mkdir(parents=True)
    (root / "a.py").write_text(LEGACY)
    assert len(scan_path(root).findings) == 1


def test_single_file(tmp_path: Path) -> None:
    path = tmp_path / "miner.py"
    path.write_text(LEGACY)
    assert scan_path(path).findings[0].source == "miner.py"


def test_unanalyzable_files_become_issues(tmp_path: Path) -> None:
    (tmp_path / "py2.py").write_text("print 'x'\n")
    (tmp_path / "latin.py").write_bytes(b"x = '\xe9'\n")
    (tmp_path / "huge.py").write_text("#" * (MAX_FILE_BYTES + 1))
    (tmp_path / "ok.py").write_text(LEGACY)
    result = scan_path(tmp_path)
    assert {issue.source for issue in result.issues} == {"py2.py", "latin.py", "huge.py"}
    assert len(result.findings) == 1


def test_real_env_files_are_never_read(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("BT_SUBTENSOR_NETWORK=test\n")
    (tmp_path / ".env.example").write_text("BT_SUBTENSOR_NETWORK=test\n")
    assert [f.source for f in scan_path(tmp_path).findings] == [".env.example"]


def test_configuration_excludes_paths_and_rules(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.subnetready]\nexclude = ["legacy/"]\nignore = ["legacy-logging"]\n'
    )
    (tmp_path / "legacy").mkdir()
    (tmp_path / "legacy" / "a.py").write_text(LEGACY)
    (tmp_path / "b.py").write_text("import bittensor as bt\nbt.logging.info('x')\n")
    result = scan_path(tmp_path)
    assert result.findings == ()
    assert result.suppressed == 1


def test_one_configure_verifier_call_covers_the_project(tmp_path: Path) -> None:
    verify = "import bittensor as bt\nbt.http_auth.verify(h, b, method='POST', path='/')\n"
    (tmp_path / "auth.py").write_text(verify)
    assert "auth-unpinned-scheme" in {f.rule_id for f in scan_path(tmp_path).findings}
    (tmp_path / "main.py").write_text(
        "from bittensor.http_auth import configure_verifier\nconfigure_verifier('sr25519')\n"
    )
    assert "auth-unpinned-scheme" not in {f.rule_id for f in scan_path(tmp_path).findings}


def test_fix_only_writes_when_asked_and_keeps_line_endings(tmp_path: Path) -> None:
    path = tmp_path / "a.py"
    before = b"import bittensor as bt\r\nb = bt.Subtensor().get_current_block()\r\n"
    path.write_bytes(before)
    assert fix_path(tmp_path, write=False).results[0].changed
    assert path.read_bytes() == before
    fix_path(tmp_path, write=True)
    assert path.read_bytes() == before.replace(b"get_current_block()", b"block")


def test_missing_path() -> None:
    with pytest.raises(FileNotFoundError):
        scan_path(Path("does-not-exist"))


def test_virtualenvs_are_skipped_whatever_their_name(tmp_path: Path) -> None:
    package = tmp_path / "my-env" / "lib"
    package.mkdir(parents=True)
    (tmp_path / "my-env" / "pyvenv.cfg").touch()
    (package / "old.py").write_text(LEGACY)
    assert list(iter_files(tmp_path)) == []


def test_deeply_nested_code_does_not_stop_the_scan(tmp_path: Path) -> None:
    (tmp_path / "sum.py").write_text(f"{LEGACY}x = {' + '.join(['1'] * 2000)}\n")
    (tmp_path / "chain.py").write_text(f"{LEGACY}x = q{'.a()' * 400}\n")
    result = scan_path(tmp_path)
    assert [finding.source for finding in result.findings] == ["sum.py"]
    assert [issue.source for issue in result.issues] == ["chain.py"]
    assert "None" not in result.issues[0].problem


def test_a_bad_python_block_does_not_hide_the_rest_of_a_document(tmp_path: Path) -> None:
    block = "```python\n{}\n```\n"
    text = block.format("x = '\0'") + block.format(LEGACY.strip())
    (tmp_path / "README.md").write_text(text)
    assert [finding.line for finding in scan_path(tmp_path).findings] == [6]


def test_a_byte_order_mark_is_kept_and_does_not_hide_the_file(tmp_path: Path) -> None:
    path = tmp_path / "a.py"
    path.write_bytes(
        b"\xef\xbb\xbfimport bittensor as bt; b = bt.Subtensor().get_current_block()\n"
    )
    result = scan_path(tmp_path)
    assert (result.issues, result.references_checked > 0) == ((), True)
    assert [(finding.line, finding.column) for finding in result.findings] == [(1, 29)]
    fix_path(tmp_path, write=True)
    assert path.read_bytes().startswith(
        b"\xef\xbb\xbfimport bittensor as bt; b = bt.Subtensor().block"
    )


def test_fix_follows_the_configuration_and_reports_what_it_could_not_read(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[tool.subnetready]\nignore = ["legacy-logging"]\n')
    code = "import bittensor as bt\nbt.logging.info('x')\nbt.http_auth.verify(h, b, path='/')\n"
    (tmp_path / "a.py").write_text(code)
    (tmp_path / "main.py").write_text("configure_verifier('sr25519')\n")
    (tmp_path / "broken.py").write_text("def (\n")
    run = fix_path(tmp_path, write=True)
    assert (tmp_path / "a.py").read_text() == code
    assert {f.rule_id for result in run.results for f in result.remaining} == {
        f.rule_id for f in scan_path(tmp_path).findings
    }
    assert [issue.source for issue in run.issues] == ["broken.py"]


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ('[tool.subnetready]\nexclude = "tests/"\n', "list of strings"),
        ('[tool.subnetready]\nignore = ["legacy-loging"]\n', "unknown rule"),
        ("[tool.subnetready]\nexcludes = []\n", "unknown setting"),
        ("[tool]\nsubnetready = 1\n", "must be a table"),
        ("[tool.subnetready\n", "cannot read"),
    ],
)
def test_a_configuration_mistake_is_an_error(tmp_path: Path, text: str, problem: str) -> None:
    (tmp_path / "pyproject.toml").write_text(text)
    with pytest.raises(ConfigError, match=problem):
        scan_path(tmp_path)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs named pipes")
def test_a_named_pipe_does_not_hang_the_scan(tmp_path: Path) -> None:
    os.mkfifo(tmp_path / "pipe.py")
    assert scan_path(tmp_path).files_scanned == 0
