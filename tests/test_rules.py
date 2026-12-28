"""The rule catalog, and every rule's own example."""

import pytest

from subnetready.domain.catalog import get_migrations, get_rules
from subnetready.domain.models import Severity
from subnetready.domain.rules import scan_content
from subnetready.domain.surface import get_surface

CATEGORIES = {"dependencies", "legacy", "cli", "v11-api", "behavior", "security"}


@pytest.mark.parametrize("rule", get_rules(), ids=lambda rule: rule.id)
def test_rule_is_documented_and_its_example_triggers_it(rule):  # type: ignore[no-untyped-def]
    assert rule.category in CATEGORIES
    assert isinstance(rule.severity, Severity)
    assert rule.source.startswith("https://")
    assert rule.message.endswith(".")
    source = "requirements.txt" if rule.category == "dependencies" else "example.py"
    if rule.example.startswith("btcli"):
        source = "deploy.sh"
    elif "import " in rule.example:
        source = "example.py"
    found = {finding.rule_id for finding in scan_content(rule.example, source=source)}
    assert rule.id in found


def test_every_read_migration_target_exists_in_v11() -> None:
    surface = get_surface()
    for legacy, target in get_migrations()["reads"].items():
        assert legacy in surface.legacy_client, legacy
        path = target["to"] if isinstance(target, dict) else target
        namespace, _, method = path.partition(".")
        if method:
            assert method in surface.namespaces[namespace], path
        else:
            assert namespace in surface.client, path


def test_environment_migrations_point_at_variables_v11_reads() -> None:
    surface = get_surface()
    for legacy, renamed in get_migrations()["env"].items():
        assert legacy not in surface.env
        assert renamed in surface.env


def test_form_feeds_do_not_shift_line_numbers() -> None:
    ignored = "import bittensor as bt\n\x0c\nbt.Axon()  # subnetready: ignore\n"
    code = f"{ignored}x = 'BT_SUBTENSOR_NETWORK'\n"
    assert [(f.rule_id, f.line) for f in scan_content(code, source="a.py")] == [
        ("legacy-env-var", 4)
    ]
    shell = "\x0c\nexport BT_SUBTENSOR_NETWORK=test\n"
    assert [f.line for f in scan_content(shell, source="a.sh")] == [2]
