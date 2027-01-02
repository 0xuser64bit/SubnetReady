"""The generated subnet, checked statically. ``make test-starter`` runs it."""

import ast
from pathlib import Path

import pytest
from typer.testing import CliRunner

from subnetready.cli.app import app
from subnetready.infrastructure.scaffold import create_subnet, refresh_localnet
from subnetready.infrastructure.scan import scan_path


def test_generated_project_is_complete_and_valid_v11(tmp_path: Path) -> None:
    root = tmp_path / "my-subnet"
    written = create_subnet(root, netuid=7)
    assert root / "my_subnet" / "miner.py" in written
    assert root / ".github" / "workflows" / "check.yml" in written
    for path in written:
        text = path.read_text()
        assert "@@" not in text, path
        if path.suffix == ".py":
            ast.parse(text, feature_version=(3, 10))
    result = scan_path(root)
    assert result.findings == ()
    assert result.references_checked > 50


@pytest.mark.parametrize("name", ["My-Subnet", "1subnet", "a_b", "a--b", "x;y"])
def test_bad_names_are_refused(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError, match="not a valid name"):
        create_subnet(tmp_path / name, netuid=1)
    assert not (tmp_path / name).exists()


def test_existing_work_is_never_overwritten(tmp_path: Path) -> None:
    root = tmp_path / "mine"
    root.mkdir()
    (root / "keep.txt").write_text("x")
    with pytest.raises(FileExistsError):
        create_subnet(root, netuid=1)
    assert [path.name for path in root.iterdir()] == ["keep.txt"]


@pytest.mark.parametrize("name", ["class", "tests", "scripts", "json", "bittensor", "fastapi"])
def test_names_that_would_break_the_generated_code_are_refused(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError, match="choose another name"):
        create_subnet(tmp_path / name, netuid=1)
    assert not (tmp_path / name).exists()


def test_every_package_the_template_imports_is_protected(tmp_path: Path) -> None:
    written = create_subnet(tmp_path / "my-subnet", netuid=1)
    imported = {
        (node.module or "").split(".")[0] if isinstance(node, ast.ImportFrom) else alias.name
        for path in written
        if path.suffix == ".py"
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in node.names
    }
    for name in {module.split(".")[0] for module in imported} - {"my_subnet"}:
        with pytest.raises(ValueError, match="choose another name"):
            create_subnet(tmp_path / name, netuid=1)


def test_an_older_subnet_gets_the_current_chain_script_and_keeps_its_own(tmp_path: Path) -> None:
    create_subnet(tmp_path / "my-subnet", netuid=7)
    root = (tmp_path / "my-subnet").rename(tmp_path / "moved")  # Its package is still my_subnet.
    script = root / "scripts" / "localnet.py"
    current = script.read_text()
    older = current.replace("sudo_set_admin_freeze_window", "gone") + "# my own edit\n"
    script.write_text(older)
    others = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    others.pop(script)

    result = CliRunner().invoke(app, ["init", "--refresh-localnet", str(root)])

    assert result.exit_code == 0, result.output
    assert script.read_text() == current
    assert (root / "scripts" / "localnet.py.old").read_text() == older
    assert all(path.read_bytes() == content for path, content in others.items())


def test_a_current_chain_script_is_left_alone(tmp_path: Path) -> None:
    create_subnet(tmp_path / "mine", netuid=1)
    assert refresh_localnet(tmp_path / "mine") is None
    assert not (tmp_path / "mine" / "scripts" / "localnet.py.old").exists()


def test_refreshing_never_overwrites_a_kept_script_or_guesses(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"does not exist.*leave out --refresh-localnet"):
        refresh_localnet(tmp_path / "typo")
    with pytest.raises(ValueError, match=r"has no scripts/localnet\.py"):
        refresh_localnet(tmp_path)
    create_subnet(tmp_path / "mine", netuid=1)
    script = tmp_path / "mine" / "scripts" / "localnet.py"
    script.write_text("print('something else')\n")
    with pytest.raises(ValueError, match="is not the script"):
        refresh_localnet(tmp_path / "mine")
    script.write_text("from mine import validator\n")
    kept = script.with_name("localnet.py.old")
    kept.write_text("x")
    with pytest.raises(FileExistsError, match="already exists"):
        refresh_localnet(tmp_path / "mine")
    assert (script.read_text(), kept.read_text()) == ("from mine import validator\n", "x")
