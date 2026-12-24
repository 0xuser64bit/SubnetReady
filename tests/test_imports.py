"""Import boundaries described in docs/architecture.md."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

import subnetready

_PACKAGE = Path(subnetready.__file__).parent
_FORBIDDEN = {
    "domain": ("cli", "infrastructure", "integrations"),
    "infrastructure": ("cli", "integrations"),
    "integrations": ("cli", "infrastructure"),
}


def test_import_does_not_require_bittensor() -> None:
    code = (
        "import sys; import subnetready; import subnetready.cli.app; "
        "assert 'bittensor' not in sys.modules"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr


def _imports(tree: ast.AST, *, inside_functions: bool = True) -> list[str]:
    names: list[str] = []
    pending: list[ast.AST] = [tree]
    while pending:
        node = pending.pop()
        if inside_functions or not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            pending.extend(ast.iter_child_nodes(node))
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "use absolute imports"
            names.append(node.module or "")
    return names


@pytest.mark.parametrize("layer", _FORBIDDEN)
def test_layers_do_not_import_outward(layer: str) -> None:
    for path in (_PACKAGE / layer).rglob("*.py"):
        for name in _imports(ast.parse(path.read_text(encoding="utf-8"))):
            parts = name.split(".")
            if parts[0] == "subnetready":
                assert len(parts) < 2 or parts[1] not in _FORBIDDEN[layer], f"{path}: {name}"
            elif layer == "domain":
                known = parts[0] in sys.stdlib_module_names or parts[0] == "tomli"
                assert known, f"{path}: {name}"


def test_only_integrations_import_the_sdk_and_lazily() -> None:
    for path in _PACKAGE.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = _imports(tree, inside_functions=path.parent.name != "integrations")
        assert not any(name.split(".")[0] == "bittensor" for name in names), path
