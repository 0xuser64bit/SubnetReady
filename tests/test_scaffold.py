"""The generated subnet, checked statically. ``make test-starter`` runs it."""

import ast
from pathlib import Path

import pytest

from subnetready.infrastructure.scaffold import create_subnet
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
