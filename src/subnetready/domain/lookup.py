"""Answer "what is this in v11?" for one symbol, from the recorded surface."""

import re

from subnetready.domain.catalog import get_migrations, get_rule_index
from subnetready.domain.pyscan import NETWORKING
from subnetready.domain.surface import MIGRATION_URL, Signature, closest, get_surface

_PREFIX = re.compile(r"^(?:bittensor|bt)\.")
_REPLACED_BY_RULE = {
    **dict.fromkeys(NETWORKING, "removed-neuron-networking"),
    "AsyncSubtensor": "async-subtensor",
    "Config": "legacy-config",
    "config": "legacy-config",
    "logging": "legacy-logging",
}
_CLIENT = re.compile(r"^(?:client|sub|subtensor|self\.subtensor)\.")


def explain(symbol: str) -> dict[str, object]:
    """Describe a symbol: does it exist in v11, with what signature, or what replaced it.

    Accepts ``bt.AddStake``, ``bt.Balance.from_tao``, ``client.subnets.metagraph``,
    ``get_balance``, ``bt.storage.Pallet.Item``, a read or intent name, an
    environment variable, or a ``btcli`` command.
    """
    surface = get_surface()
    query = symbol.strip().split("(")[0].strip()
    answer: dict[str, object] = {"query": query, "sdk_version": surface.version}

    if query.startswith("btcli"):
        return {**answer, **_explain_command(query.removeprefix("btcli").strip())}

    name = _PREFIX.sub("", query)
    if name in surface.exports:
        params = surface.exports[name].get("params")
        return {**answer, **_exists(f"bt.{name}", params)}

    bare = _CLIENT.sub("", query)
    namespace, _, method = bare.partition(".")
    if method and method in surface.namespaces.get(namespace, {}):
        return {**answer, **_exists(f"client.{bare}", surface.namespaces[namespace][method])}
    if bare in surface.namespaces:
        methods = sorted(surface.namespaces[bare])
        return {**answer, "status": "current", "symbol": f"client.{bare}", "members": methods}
    if bare in surface.client:
        return {**answer, **_exists(f"client.{bare}", surface.client[bare])}

    if name in surface.env:
        return {**answer, "status": "current", "symbol": name}
    if name in surface.legacy_env or name in get_migrations()["env"]:
        renamed = get_migrations()["env"].get(name) or get_migrations()["env_text"].get(name)
        replacement = renamed or "Remove it; v11 has no equivalent."
        return {**answer, "status": "removed", "replacement": replacement}
    if member := _explain_member(name):
        return {**answer, **member}
    if bare in surface.legacy_client:
        guide = surface.guide["subtensor"].get(bare, {})
        target = get_migrations()["reads"].get(bare)
        replacement = guide.get("v11") or (f"client.{target}(...)" if target else None)
        return {
            **answer,
            "status": "removed",
            "replacement": replacement or get_migrations()["client"].get(bare),
            "source": guide.get("source", MIGRATION_URL),
        }
    if bare in surface.reads:
        params = ", ".join(surface.reads[bare])
        return {**answer, "status": "current", "symbol": f'client.read("{bare}")', "params": params}
    if bare in surface.intents:
        spec = surface.intents[bare]
        return {**answer, "status": "current", "symbol": f'intent "{bare}"', **spec}
    root = name.partition(".")[0]
    if root in surface.legacy_exports and root not in surface.exports:
        rule = _REPLACED_BY_RULE.get(root)
        hint = get_rule_index()[rule].replacement if rule else get_migrations()["names"].get(root)
        return {**answer, "status": "removed", "replacement": hint, "source": MIGRATION_URL}

    everything = {
        **{f"bt.{export}": None for export in surface.exports},
        **{f"client.{ns}.{m}": None for ns, ms in surface.namespaces.items() for m in ms},
    }
    tail = bare.rsplit(".", 1)[-1]
    by_tail = {full.rsplit(".", 1)[-1]: full for full in everything}
    guess = closest(tail, by_tail)
    return {**answer, "status": "unknown", "did_you_mean": by_tail[guess] if guess else None}


def _explain_member(name: str) -> dict[str, object] | None:
    """Look inside SDK classes, submodules and the chain's pallets."""
    surface = get_surface()
    owner, _, member = name.rpartition(".")
    if not owner:
        return None
    if owner.lower() == "metagraph" and member not in surface.records["Metagraph"]:
        if member not in surface.legacy_metagraph:
            return None
        guide = surface.guide["metagraph"].get(member, {})
        return {
            "status": "removed",
            "replacement": get_migrations()["metagraph"].get(member) or guide.get("v11"),
            "source": guide.get("source", f"{MIGRATION_URL}#the-metagraph"),
        }
    owner = "Metagraph" if owner == "metagraph" else owner
    if member in surface.records.get(owner, {}):
        return _exists(f"bt.{owner}.{member}", surface.records[owner][member])
    if owner == "ErrorCode" and member in surface.error_codes:
        return _exists(f"bt.{name}", None)
    container, _, pallet = owner.partition(".")
    items = surface.chain.get(container, {}).get(pallet, ())
    if member in items:
        return _exists(f"bt.{name}", items[member] if isinstance(items, dict) else None)
    if member in surface.module_names(owner):
        return _exists(f"bittensor.{name}", None)
    return None


def _exists(symbol: str, params: list[str] | None) -> dict[str, object]:
    signature = Signature.decode(params).describe() if params is not None else None
    return {"status": "current", "symbol": symbol, "signature": signature}


def _explain_command(command: str) -> dict[str, object]:
    surface = get_surface()
    path = " ".join(word for word in command.split() if not word.startswith("-"))
    kind = surface.btcli_kind(path)
    if kind == "command":
        options = sorted(surface.btcli_options(path))
        return {"status": "current", "symbol": f"btcli {path}", "options": options}
    if kind == "group":
        children = sorted(surface.btcli_children(path))
        return {"status": "current", "symbol": f"btcli {path}".strip(), "commands": children}
    if guide := surface.guide["btcli"].get(path):
        return {"status": "removed", "replacement": guide["v11"], "source": guide["source"]}
    parent, _, last = path.rpartition(" ")
    guess = closest(last, surface.btcli_children(parent))
    suggestion = f"btcli {f'{parent} {guess}'.strip()}" if guess else None
    return {"status": "unknown", "did_you_mean": suggestion}


__all__ = ["explain"]
