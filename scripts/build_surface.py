"""Extract the public API surface of the real Bittensor SDKs into a JSON catalog.

SubnetReady never guesses what exists in v11: this script imports the installed
v11 wheel and records every export, signature, chain read, intent, pallet call,
record field, and ``btcli`` option. The v10 side is read with ``ast`` only, so
its native wallet dependency is not needed.

Run it through ``make surface`` (or ``make surface-check`` to detect drift); both
create throwaway environments, so ``bittensor`` never becomes a dependency of
this package.
"""

from __future__ import annotations

import argparse
import ast
import dataclasses
import importlib
import inspect
import json
import pkgutil
import re
import sys
import textwrap
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

CLIENT_NAMESPACES = (
    "balances", "chain", "collateral", "delegation", "epochs", "gamma", "hyperparameters",
    "identity", "leasing", "lending", "locks", "neurons", "prices", "staking", "subnets",
    "weights",
)  # fmt: skip
RECORDS = (
    "Balance", "ChainError", "ExtrinsicResult", "Metagraph", "MetagraphNeuron", "Neuron",
    "Plan", "Policy", "StakePosition", "SubnetInfo", "Wallet",
)  # fmt: skip
GENERATED = ("calls", "storage", "constants", "runtime_api")
ENV_RE = re.compile(r"""["'](BT(?:CLI)?_[A-Z0-9_]+)["']""")


def encode_params(obj: Any) -> list[str] | None:
    """Encode a signature compactly.

    ``name`` is required, ``name=`` optional, a leading ``*`` marks keyword-only;
    ``*args``/``**kwargs`` are the literals ``"..."`` and ``"**"``.
    """
    try:
        signature = inspect.signature(obj)
    except (TypeError, ValueError):
        return None
    out: list[str] = []
    for index, (name, param) in enumerate(signature.parameters.items()):
        if index == 0 and name in {"self", "cls"}:
            continue
        if param.kind is param.VAR_KEYWORD:
            out.append("**")
        elif param.kind is param.VAR_POSITIONAL:
            out.append("...")
        else:
            prefix = "*" if param.kind is param.KEYWORD_ONLY else ""
            suffix = "" if param.default is param.empty else "="
            out.append(f"{prefix}{name}{suffix}")
    return out


def describe(obj: Any) -> dict[str, Any]:
    if inspect.ismodule(obj):
        # v11 keeps v9 spellings such as ``bt.subtensor(...)`` alive by making the
        # module object itself callable.
        return {"kind": "module", "params": encode_params(obj) if callable(obj) else None}
    if inspect.isclass(obj):
        params = None if issubclass(obj, BaseException) else encode_params(obj)
        return {"kind": "class", "params": params}
    if callable(obj):
        return {"kind": "function", "params": encode_params(obj)}
    return {"kind": "value"}


def public(obj: Any) -> list[str]:
    return sorted(name for name in dir(obj) if not name.startswith("_"))


def record_members(cls: Any) -> dict[str, list[str] | None]:
    """Public fields (``None``) and methods (their parameters) of a record class."""
    members: dict[str, list[str] | None] = dict.fromkeys(getattr(cls, "__annotations__", {}))
    if dataclasses.is_dataclass(cls):
        members.update(dict.fromkeys(field.name for field in dataclasses.fields(cls)))
    for name in public(cls):
        static = inspect.getattr_static(cls, name)
        if isinstance(static, classmethod | staticmethod):
            members[name] = encode_params(getattr(cls, name))
        elif inspect.isfunction(static):
            members[name] = encode_params(static)
        else:
            members.setdefault(name, None)
    try:
        tree = ast.parse(textwrap.dedent(inspect.getsource(cls)))
    except (OSError, TypeError, SyntaxError):
        tree = ast.Module(body=[], type_ignores=[])
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.ctx, ast.Store)
            and isinstance(node.value, ast.Name)
            and node.value.id == "self"
        ):
            members.setdefault(node.attr, None)
    return {name: members[name] for name in sorted(members) if not name.startswith("_")}


def client_members(cls: Any) -> dict[str, list[str] | None]:
    from bittensor.executor import Executor

    # A cold client opens no connection; its instance attributes are public API too.
    members: dict[str, list[str] | None] = dict.fromkeys(
        name for name in vars(cls("local")) if not name.startswith("_")
    )
    for name in public(cls):
        static = inspect.getattr_static(cls, name)
        if isinstance(static, property):
            members[name] = None
            continue
        params = encode_params(static)
        # The client forwards ``**kwargs`` to the executor: resolve what it accepts.
        target = getattr(Executor, "execute" if name == "execute_tool" else name, None)
        if params and "**" in params and callable(target):
            forwarded = encode_params(target) or []
            if "**" not in forwarded:
                known = {item.strip("*=") for item in params}
                params = [item for item in params if item != "**"]
                params += [
                    item
                    for item in forwarded
                    if item.startswith("*") and item.strip("*=") not in known
                ]
        members[name] = params
    return members


def return_type(annotation: ast.expr | None) -> str | None:
    """Map a stub return annotation to ``Record`` or ``list[Record]``."""
    if annotation is None:
        return None
    text = ast.unparse(annotation)
    match = re.fullmatch(r"(?:Optional\[)?(list\[)?(\w+)\]*", text)
    if match and match.group(2) in RECORDS:
        return f"list[{match.group(2)}]" if match.group(1) else match.group(2)
    return None


def btcli_tree() -> dict[str, Any]:
    import typer
    from bittensor.cli import main as cli_main

    app = next(value for value in vars(cli_main).values() if isinstance(value, typer.Typer))
    root = typer.main.get_command(app)
    commands: dict[str, Any] = {}

    def options(command: Any) -> list[str]:
        found: set[str] = set()
        for param in command.params:
            if param.param_type_name == "option":
                found.update(param.opts)
                found.update(param.secondary_opts)
        return sorted(found)

    def walk(command: Any, path: tuple[str, ...]) -> None:
        context = command.context_class(command, info_name=path[-1] if path else "btcli")
        if hasattr(command, "list_commands"):
            names = set(command.list_commands(context)) | set(getattr(command, "commands", {}))
            commands[" ".join(path)] = {"group": True, "options": options(command)}
            for name in sorted(names):
                child = command.get_command(context, name)
                if child is not None and len(path) < 5:
                    walk(child, (*path, name))
        else:
            commands[" ".join(path)] = {
                "options": options(command),
                "passthrough": bool(command.context_settings.get("ignore_unknown_options")),
            }

    walk(root, ())
    return compact(commands)


def compact(commands: dict[str, Any]) -> dict[str, Any]:
    """Store each command's exact options as a shared base plus its own extras."""
    leaves = [entry for entry in commands.values() if "group" not in entry]
    counts = Counter(option for entry in leaves for option in entry["options"])
    popular = {option for option, count in counts.items() if count >= len(leaves) * 0.1}
    bases = sorted({tuple(sorted(set(e["options"]) & popular)) for e in commands.values()})
    index = {base: position for position, base in enumerate(bases)}

    def encode(entry: dict[str, Any]) -> list[Any]:
        base = tuple(sorted(set(entry["options"]) & popular))
        encoded = [index[base], sorted(set(entry["options"]) - popular)]
        return [*encoded, "passthrough"] if entry.get("passthrough") else encoded

    return {
        "bases": [list(base) for base in bases],
        "groups": {path: encode(entry) for path, entry in commands.items() if "group" in entry},
        "commands": {
            path: encode(entry) for path, entry in commands.items() if "group" not in entry
        },
    }


def v11_surface() -> dict[str, Any]:
    import bittensor as bt

    root = Path(bt.__file__).parent
    # Snapshot first: importing submodules below would add attributes to ``bt``.
    exports = {name: describe(getattr(bt, name)) for name in public(bt)}
    modules: dict[str, list[str]] = {}
    for info in pkgutil.walk_packages([str(root)], prefix="bittensor."):
        if any(part.startswith("_") for part in info.name.split(".")) or ".cli" in info.name:
            continue
        try:
            module = importlib.import_module(info.name)
        except Exception as error:
            print(f"skip {info.name}: {error}", file=sys.stderr)
            continue
        modules[info.name.removeprefix("bittensor.")] = public(module)

    returns: dict[str, str] = {}
    namespaces: dict[str, dict[str, Any]] = {}
    stub = ast.parse((root / "namespaces.pyi").read_text(encoding="utf-8"))
    classes = {node.name.lower(): node for node in stub.body if isinstance(node, ast.ClassDef)}
    for namespace in CLIENT_NAMESPACES:
        methods: dict[str, Any] = {}
        for node in classes[namespace].body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name[0] != "_":
                methods[node.name] = encode_ast_params(node.args)
                if returned := return_type(node.returns):
                    returns[f"{namespace}.{node.name}"] = returned
        namespaces[namespace] = methods
    declared = {name.lower() for name in classes} - {"_readnamespace"}
    if declared != set(CLIENT_NAMESPACES):
        raise SystemExit(f"namespace drift: {sorted(declared ^ set(CLIENT_NAMESPACES))}")
    generated: dict[str, Any] = {}
    for name in GENERATED:
        container = getattr(bt, name)
        pallets: dict[str, Any] = {}
        for pallet in public(container):
            obj = getattr(container, pallet)
            if not inspect.isclass(obj) or obj.__module__ != container.__name__:
                continue
            members = public(obj)
            if not members or issubclass(obj, tuple | int | str):
                continue
            pallets[pallet] = (
                {item: encode_params(getattr(obj, item)) for item in members}
                if name == "calls"
                else members
            )
        generated[name] = pallets

    env: set[str] = set()
    for path in root.rglob("*.py"):
        env.update(ENV_RE.findall(path.read_text(encoding="utf-8")))

    return {
        "version": bt.__version__,
        "exports": exports,
        "modules": modules,
        "client": client_members(bt.Subtensor),
        "async_client": client_members(bt.Client),
        "namespaces": namespaces,
        "returns": returns,
        "reads": {read["name"]: sorted(read["params"]) for read in bt.reads.list_reads()},
        "intents": {
            tool["name"]: {
                "required": sorted(tool["input_schema"].get("required", [])),
                "properties": sorted(tool["input_schema"].get("properties", {})),
            }
            for tool in bt.intents.list_tools()
        },
        **generated,
        "records": {name: record_members(getattr(bt, name)) for name in RECORDS},
        "error_codes": sorted(code.name for code in bt.ErrorCode),
        "btcli": btcli_tree(),
        "env": sorted(env),
    }


def encode_ast_params(args: ast.arguments) -> list[str]:
    out: list[str] = []
    positional = [*args.posonlyargs, *args.args]
    first_default = len(positional) - len(args.defaults)
    for index, arg in enumerate(positional):
        if index == 0 and arg.arg in {"self", "cls"}:
            continue
        out.append(arg.arg + ("=" if index >= first_default else ""))
    if args.vararg:
        out.append("...")
    for arg, default in zip(args.kwonlyargs, args.kw_defaults, strict=True):
        out.append(f"*{arg.arg}" + ("=" if default is not None else ""))
    if args.kwarg:
        out.append("**")
    return out


def v10_surface(root: Path) -> dict[str, Any]:
    """Read the v10 package statically; nothing in it is imported."""
    package = root / "bittensor"

    def tree(relative: str) -> ast.Module:
        return ast.parse((package / relative).read_text(encoding="utf-8"))

    exports: set[str] = {"logging", "__version__"}
    for node in tree("utils/easy_imports.py").body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "__all__":
            exports |= set(ast.literal_eval(node.value))

    def members(relative: str, *class_names: str) -> dict[str, list[str] | None]:
        found: dict[str, list[str] | None] = {}
        for node in tree(relative).body:
            if not isinstance(node, ast.ClassDef) or node.name not in class_names:
                continue
            for item in node.body:
                if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
                    is_property = any(
                        getattr(decorator, "id", "") == "property"
                        for decorator in item.decorator_list
                    )
                    found[item.name] = None if is_property else encode_ast_params(item.args)
                elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    found[item.target.id] = None
            for child in ast.walk(node):
                if (
                    isinstance(child, ast.Attribute)
                    and isinstance(child.ctx, ast.Store)
                    and isinstance(child.value, ast.Name)
                    and child.value.id == "self"
                ):
                    found.setdefault(child.attr, None)
        return {name: found[name] for name in sorted(found) if not name.startswith("_")}

    modules = sorted(
        ".".join(path.relative_to(package).with_suffix("").parts).removesuffix(".__init__")
        for path in package.rglob("*.py")
        if path.name not in {"__init__.py", "__main__.py"} or path.parent != package
    )
    init = next(
        item
        for node in tree("core/subtensor.py").body
        if isinstance(node, ast.ClassDef) and node.name == "Subtensor"
        for item in node.body
        if isinstance(item, ast.FunctionDef) and item.name == "__init__"
    )
    env: set[str] = set()
    for path in package.rglob("*.py"):
        env.update(ENV_RE.findall(path.read_text(encoding="utf-8")))
    version = next(root.glob("bittensor-*.dist-info")).name.split("-")[1]
    return {
        "version": version,
        "exports": sorted(exports),
        "subtensor_init": encode_ast_params(init.args),
        "subtensor": members("core/subtensor.py", "Subtensor"),
        "async_subtensor": members("core/async_subtensor.py", "AsyncSubtensor"),
        "metagraph": sorted(
            members(
                "core/metagraph.py",
                "MetagraphMixin",
                "AsyncMetagraph",
                "Metagraph",
                "NonTorchMetagraph",
            )
        ),
        "modules": modules,
        "env": sorted(env),
    }


def changes(old: Any, new: Any, path: str = "") -> Iterator[str]:
    """Describe how two catalogs differ, one line per name."""
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            where = f"{path}.{key}".lstrip(".")
            if key not in old:
                yield f"added    {where}"
            elif key not in new:
                yield f"removed  {where}"
            else:
                yield from changes(old[key], new[key], where)
    elif isinstance(old, list) and isinstance(new, list) and old != new:
        yield from (f"added    {path}: {item}" for item in new if item not in old)
        yield from (f"removed  {path}: {item}" for item in old if item not in new)
        if sorted(map(str, old)) == sorted(map(str, new)):
            yield f"reordered {path}"
    elif old != new:
        yield f"changed  {path}: {old} -> {new}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v10", type=Path, required=True, help="Directory holding the v10 wheel.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="Fail if the catalog is stale.")
    options = parser.parse_args()
    payload: dict[str, Any] = {
        "schema_version": 1,
        "generated_by": "scripts/build_surface.py",
        "v11": v11_surface(),
        "v10": v10_surface(options.v10),
    }
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
    if options.check:
        recorded = options.out.read_text(encoding="utf-8")
        if recorded != text:
            print("\n".join(changes(json.loads(recorded), payload)))
            raise SystemExit(f"{options.out} is stale: run `make surface` and review the diff")
        print(f"{options.out} matches bittensor {payload['v11']['version']}")
        return
    options.out.write_text(text, encoding="utf-8")
    print(f"wrote {options.out} ({len(text) // 1024} KiB)")


if __name__ == "__main__":
    main()
