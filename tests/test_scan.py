"""Behavior tests for the filesystem scanner adapter."""

from pathlib import Path

from subnetready.infrastructure.scan import load_catalog, scan_path


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_scan_path_finds_findings_in_tree(tmp_path: Path) -> None:
    _write(tmp_path / "legacy.py", "import bittensor as bt\nsub = bt.AsyncSubtensor()\n")
    result = scan_path(tmp_path)
    assert result.files_scanned == 1
    assert any(item.rule_id == "async-subtensor" for item in result.findings)


def test_scan_path_skips_excluded_directories(tmp_path: Path) -> None:
    _write(tmp_path / ".venv" / "legacy.py", "bt.AsyncSubtensor()\n")
    _write(tmp_path / "src" / "legacy.py", "bt.AsyncSubtensor()\n")
    result = scan_path(tmp_path)
    assert result.files_scanned == 1
    assert result.files_skipped >= 1
    assert all(item.source == "src/legacy.py" for item in result.findings)


def test_scan_path_skips_binary_and_non_scannable(tmp_path: Path) -> None:
    _write(tmp_path / "module.py", "bt.logging.info('x')\n")
    (tmp_path / "blob.bin").write_bytes(b"\x00\xff\x00")
    result = scan_path(tmp_path)
    assert result.files_scanned == 1
    assert result.files_skipped == 1


def test_scan_path_single_file(tmp_path: Path) -> None:
    target = _write(tmp_path / "one.py", "from bittensor_wallet import Wallet\n")
    result = scan_path(target)
    assert result.files_scanned == 1
    assert result.findings[0].rule_id == "legacy-wallet-package"
    assert result.findings[0].source == "one.py"


def test_scan_path_missing_raises(tmp_path: Path) -> None:
    try:
        scan_path(tmp_path / "missing")
    except FileNotFoundError:
        return
    raise AssertionError("expected FileNotFoundError")


def test_load_catalog_returns_rules() -> None:
    catalog = load_catalog("rules.json")
    assert catalog["schema_version"] == 1
    assert isinstance(catalog["rules"], list)


def test_scan_skips_catalog_data_files(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    _write(data_dir / "rules.json", '{"pattern": "bt.AsyncSubtensor()"}\n')
    _write(tmp_path / "app.py", "client = bt.Subtensor()\n")
    result = scan_path(tmp_path)
    assert result.files_scanned == 1
    assert result.files_skipped == 1
    assert result.findings == ()


def test_scan_result_is_deterministic(tmp_path: Path) -> None:
    _write(tmp_path / "a.py", "bt.logging.info('a')\n")
    _write(tmp_path / "b.py", "bt.logging.info('b')\n")
    first = scan_path(tmp_path)
    second = scan_path(tmp_path)
    assert [item.source for item in first.findings] == [item.source for item in second.findings]
