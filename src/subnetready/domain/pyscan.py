"""Static analysis of Python source against the real SDK surface.

The analyzer resolves which expressions refer to the ``bittensor`` package, a
chain client, a metagraph, or another SDK record, then checks every attribute
and call on them. Code is parsed, never imported or executed.

Two kinds of evidence are kept apart. A name traced through imports,
constructors, or annotations is ``RESOLVED`` and is checked in both directions:
v10 leftovers and v11 names that do not exist. A name recognised only by
convention (``self.subtensor``) is ``LIKELY`` and is only ever checked for v10
leftovers, because a wrong guess there would invent an error.
"""

import ast
import re
import warnings
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from functools import cached_property

from subnetready.domain.catalog import get_migrations, make_finding
from subnetready.domain.models import Confidence, Edit, Finding
from subnetready.domain.surface import MIGRATION_URL, Signature, Surface, closest, get_surface
from subnetready.domain.text import BOM, split_lines

NETWORKING = {"Axon", "Dendrite", "Synapse", "StreamingSynapse", "Tensor", "SubnetsAPI"}
_LOGGING_LEVELS = {"debug", "info", "warning", "error", "critical", "exception"}
_LOGGING_FIXES = {
    **{level: level for level in _LOGGING_LEVELS},
    "success": "info",
    "trace": "debug",
}
# v9 also exported lower-case aliases; v11 kept only ``subtensor`` and ``wallet``.
_V9_ALIASES = {
    "async_subtensor": "AsyncSubtensor",
    "axon": "Axon",
    "dendrite": "Dendrite",
    "keyfile": "Keyfile",
    "keypair": "Keypair",
    "synapse": "Synapse",
    "tensor": "Tensor",
}
_ALPHA_FIELDS = {("MetagraphNeuron", "alpha_stake"), ("MetagraphNeuron", "total_stake"),
                 ("MetagraphNeuron", "emission")}  # fmt: skip
_CLIENT_NAME = re.compile(r"(?:^|_)subtensor$")
_METAGRAPH_NAME = re.compile(r"(?:^|_)metagraph$")
_DISTINCTIVE = re.compile(r"hotkey|coldkey|subnet|netuid|metagraph|burned_register|set_weights")
_GENERIC_LEGACY = {"block", "network", "close", "query", "sign_and_send_extrinsic"}


@dataclass(frozen=True, slots=True)
class Type:
    """What an expression is known to be."""

    kind: str
    name: str = ""
    is_async: bool = False
    likely: bool = False
    fresh: bool = False


_NONE = Type("none")


class PythonAnalyzer:
    """Analyze one module in two passes: learn attribute types, then report."""

    def __init__(self, text: str, tree: ast.Module, source: str) -> None:
        self.surface: Surface = get_surface()
        self.migrations = get_migrations()
        self.text = text
        self.data = text.encode("utf-8")
        self.tree = tree
        self.source = source
        self.findings: dict[tuple[str, int, int], Finding] = {}
        self.reporting = False
        self.checked = 0
        self.attributes: dict[tuple[str, str], Type | None] = {}
        self.class_stack: list[str] = []
        self.scopes: list[dict[str, Type | None]] = [{}]
        self.values: list[dict[str, ast.expr]] = [{}]
        self.memo: dict[int, Type | None] = {}
        self.parents: dict[int, ast.AST] = {}
        self.line_offsets = [0]
        for line in self.data.splitlines(keepends=True):
            self.line_offsets.append(self.line_offsets[-1] + len(line))
        for parent in ast.walk(tree):
            for child in ast.iter_child_nodes(parent):
                self.parents[id(child)] = parent
        self.uses_sdk = any(
            (isinstance(node, ast.Import) and any(_is_sdk(a.name) for a in node.names))
            or (isinstance(node, ast.ImportFrom) and _is_sdk(node.module or ""))
            for node in ast.walk(tree)
        )
        bound = {
            alias.asname or alias.name.split(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.Import | ast.ImportFrom)
            for alias in node.names
        } | {
            node.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
        }
        # Pasted snippets often omit ``import bittensor as bt``.
        self.assume_bt = not self.uses_sdk and "bt" not in bound
        self.defined = {
            node.name
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        }
        self.configures_verifier = "configure_verifier" in text

    # -- driver ------------------------------------------------------------

    def run(self) -> None:
        """Fill ``findings`` with every problem in this module."""
        for reporting in (False, True):
            self.reporting = reporting
            self.memo.clear()
            self.scopes = [{}]
            self.values = [{}]
            self.block(self.tree.body)

    def report(
        self,
        rule_id: str,
        node: ast.AST,
        matched: str,
        *,
        message: str | None = None,
        replacement: str | None = None,
        source_url: str | None = None,
        confidence: Confidence = Confidence.RESOLVED,
        edits: Iterable[Edit] = (),
    ) -> None:
        """Record a finding once, on the reporting pass."""
        if not self.reporting:
            return
        line = getattr(node, "lineno", 1)
        column = self.column(node)
        key = (rule_id, line, column)
        if key in self.findings:
            return
        self.findings[key] = make_finding(
            rule_id,
            source=self.source,
            line=line,
            column=column,
            matched=matched,
            message=message,
            replacement=replacement,
            rule_source=source_url,
            confidence=confidence,
            edits=tuple(edits),
        )

    # -- positions ---------------------------------------------------------

    def column(self, node: ast.AST) -> int:
        line = getattr(node, "lineno", 1)
        start = self.line_offsets[line - 1]
        prefix = self.data[start : start + getattr(node, "col_offset", 0)]
        return len(prefix.decode("utf-8", errors="ignore")) + 1

    def span(self, node: ast.expr | ast.keyword | ast.stmt | ast.alias) -> tuple[int, int]:
        end_line, end_col = node.end_lineno, node.end_col_offset
        assert end_line is not None and end_col is not None
        return (
            self.line_offsets[node.lineno - 1] + node.col_offset,
            self.line_offsets[end_line - 1] + end_col,
        )

    def segment(self, node: ast.expr | ast.keyword) -> str:
        start, end = self.span(node)
        return self.data[start:end].decode("utf-8")

    def attribute_edit(self, node: ast.Attribute, text: str) -> Edit:
        """Replace just the ``.name`` part, leaving the receiver untouched."""
        _, end = self.span(node)
        return Edit(end - len(node.attr.encode("utf-8")), end, text)

    # -- scopes ------------------------------------------------------------

    def bind(self, target: ast.expr, value: Type | None, expr: ast.expr | None = None) -> None:
        if isinstance(target, ast.Name):
            self.scopes[-1][target.id] = value
            if expr is not None:
                self.values[-1][target.id] = expr
            else:
                self.values[-1].pop(target.id, None)
        elif isinstance(target, ast.Attribute):
            if isinstance(target.value, ast.Name) and target.value.id in {"self", "cls"}:
                self.bind_attribute(target.attr, value)
        elif isinstance(target, ast.Tuple | ast.List):
            for element in target.elts:
                self.bind(element, None)
        elif isinstance(target, ast.Starred):
            self.bind(target.value, None)

    def bind_attribute(self, name: str, value: Type | None) -> None:
        key = (self.class_stack[-1] if self.class_stack else "", name)
        known = self.attributes.get(key, _NONE)
        if value == _NONE:
            self.attributes.setdefault(key, _NONE)
        elif known in (_NONE, value):
            self.attributes[key] = value
        else:
            # Conflicting assignments: stop claiming to know the type.
            self.attributes[key] = None

    def lookup(self, name: str) -> Type | None:
        for scope in reversed(self.scopes):
            if name in scope:
                known = scope[name]
                return known if known not in (None, _NONE) else self.by_convention(name)
        if name == "bt" and self.assume_bt:
            return Type("module", "")
        return self.by_convention(name)

    @staticmethod
    def by_convention(name: str) -> Type | None:
        if _CLIENT_NAME.search(name):
            return Type("client", likely=True)
        if _METAGRAPH_NAME.search(name):
            return Type("metagraph", likely=True)
        return None

    # -- statements --------------------------------------------------------

    def block(self, body: Iterable[ast.stmt]) -> None:
        for statement in body:
            self.statement(statement)

    def statement(self, node: ast.stmt) -> None:
        if isinstance(node, ast.Import):
            self.on_import(node)
        elif isinstance(node, ast.ImportFrom):
            self.on_import_from(node)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            self.on_function(node)
        elif isinstance(node, ast.ClassDef):
            self.on_class(node)
        elif isinstance(node, ast.Assign):
            value = self.infer(node.value)
            for target in node.targets:
                self.visit(target)
                self.bind(target, value, node.value)
        elif isinstance(node, ast.AnnAssign):
            value = self.infer(node.value) if node.value else None
            self.visit(node.annotation)
            self.bind(node.target, value or self.annotation(node.annotation), node.value)
        elif isinstance(node, ast.With | ast.AsyncWith):
            for item in node.items:
                context = self.infer(item.context_expr)
                if context and context.kind == "client" and isinstance(node, ast.AsyncWith):
                    context = replace(context, is_async=True, fresh=False)
                if item.optional_vars is not None:
                    self.bind(item.optional_vars, context)
            self.block(node.body)
        elif isinstance(node, ast.For | ast.AsyncFor):
            self.bind(node.target, self.element(self.infer(node.iter)))
            self.block(node.body)
            self.block(node.orelse)
        elif isinstance(node, ast.Expr):
            self.on_expression_statement(node)
        else:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.stmt):
                    self.statement(child)
                elif isinstance(child, ast.ExceptHandler):
                    if child.type is not None:
                        self.visit(child.type)
                    if child.name:
                        self.scopes[-1][child.name] = None
                    self.block(child.body)
                elif isinstance(child, ast.match_case):
                    self.on_match_case(child)
                else:
                    self.visit(child)

    def on_match_case(self, case: ast.match_case) -> None:
        for child in ast.walk(case.pattern):
            if isinstance(child, ast.MatchValue):
                self.visit(child.value)
        if case.guard is not None:
            self.visit(case.guard)
        self.block(case.body)

    def on_expression_statement(self, node: ast.Expr) -> None:
        value = node.value
        self.infer(value)
        call = value.value if isinstance(value, ast.Await) else value
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
            return
        receiver = self.infer(call.func.value)
        if (
            receiver is not None
            and receiver.kind == "client"
            and not receiver.likely
            and call.func.attr in {"execute", "execute_tool", "submit_call", "submit_shielded"}
            and (isinstance(value, ast.Await) or not receiver.is_async)
        ):
            self.report("ignored-result", call, f"{call.func.attr}(...)")

    def on_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for decorator in node.decorator_list:
            self.visit(decorator)
        self.scopes[-1][node.name] = None
        scope: dict[str, Type | None] = {}
        arguments = node.args
        for default in [*arguments.defaults, *arguments.kw_defaults]:
            if default is not None:
                self.visit(default)
        for arg in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]:
            if arg.annotation is not None:
                self.visit(arg.annotation)
            scope[arg.arg] = self.annotation(arg.annotation)
        for arg in filter(None, [arguments.vararg, arguments.kwarg]):
            scope[arg.arg] = None
        if node.returns is not None:
            self.visit(node.returns)
        self.scopes.append(scope)
        self.values.append({})
        self.block(node.body)
        self.scopes.pop()
        self.values.pop()

    def on_class(self, node: ast.ClassDef) -> None:
        for expression in [*node.bases, *node.decorator_list, *(k.value for k in node.keywords)]:
            self.visit(expression)
        self.scopes[-1][node.name] = None
        self.class_stack.append(node.name)
        self.scopes.append({})
        self.values.append({})
        self.block(node.body)
        self.scopes.pop()
        self.values.pop()
        self.class_stack.pop()

    # -- imports -----------------------------------------------------------

    def on_import(self, node: ast.Import) -> None:
        for alias in node.names:
            root = alias.name.split(".")[0]
            bound = alias.asname or root
            if root in {"bittensor_wallet", "bittensor_cli"}:
                self.legacy_package(alias, root)
                self.scopes[-1][bound] = None
            elif root == "bittensor":
                dotted = alias.name.partition(".")[2]
                if dotted:
                    self.check_module(alias, dotted)
                self.scopes[-1][bound] = Type("module", dotted if alias.asname else "")
            else:
                self.scopes[-1][bound] = None

    def on_import_from(self, node: ast.ImportFrom) -> None:
        module = node.module or ""
        root, _, dotted = module.partition(".")
        if node.level or root not in {"bittensor", "bittensor_wallet", "bittensor_cli"}:
            for alias in node.names:
                self.scopes[-1][alias.asname or alias.name] = None
            return
        if root != "bittensor":
            self.legacy_import(node, root)
            return
        if dotted and not self.check_module(node, dotted):
            for alias in node.names:
                self.scopes[-1][alias.asname or alias.name] = self.legacy_import_type(alias.name)
            return
        for alias in node.names:
            if alias.name == "*":
                continue
            bound = alias.asname or alias.name
            if dotted:
                names = self.surface.module_names(dotted)
                if names and alias.name not in names and not alias.name.startswith("_"):
                    self.unknown(alias, f"bittensor.{dotted}", alias.name, names)
                self.scopes[-1][bound] = self.member_of_module(dotted, alias.name)
            else:
                self.scopes[-1][bound] = self.export(alias, alias.name, alias.name)

    def legacy_import(self, node: ast.ImportFrom, root: str) -> None:
        names = {alias.name for alias in node.names}
        edits: tuple[Edit, ...] = ()
        if root == "bittensor_wallet":
            if names <= {"Wallet"}:
                edits = (self.module_edit(node, "bittensor.wallet"),)
            elif names <= {"Keypair", "Keyfile"}:
                edits = (self.module_edit(node, "bittensor.keyfiles"),)
        self.legacy_package(node, root, edits)
        for alias in node.names:
            kind = Type("export", "Wallet") if alias.name == "Wallet" else None
            self.scopes[-1][alias.asname or alias.name] = kind

    def module_edit(self, node: ast.ImportFrom, module: str) -> Edit:
        start, _ = self.span(node)
        prefix = self.data[start:].split(b"import", 1)[0]
        old = (node.module or "").encode("utf-8")
        offset = start + prefix.index(old)
        return Edit(offset, offset + len(old), module)

    def legacy_package(
        self, node: ast.alias | ast.ImportFrom, root: str, edits: tuple[Edit, ...] = ()
    ) -> None:
        rule = "legacy-wallet-package" if root == "bittensor_wallet" else "legacy-cli-package"
        self.report(rule, node, root, edits=edits)

    def legacy_import_type(self, name: str) -> Type | None:
        if name in {"Subtensor", "AsyncSubtensor", "Metagraph", "Wallet", "Balance"}:
            return Type("export", name)
        return None

    def check_module(self, node: ast.alias | ast.ImportFrom, dotted: str) -> bool:
        """Return whether ``bittensor.<dotted>`` exists, reporting it if not."""
        if self.surface.has_module(dotted) or dotted.startswith("_"):
            return True
        root = dotted.split(".")[0]
        matched = f"bittensor.{dotted}"
        if root in self.surface.legacy_modules:
            rule = "weight-utils" if "weight_utils" in dotted else "removed-module"
            names = [a.name for a in node.names] if isinstance(node, ast.ImportFrom) else []
            if "weight_utils" in names:
                rule = "weight-utils"
            if any(name in NETWORKING for name in names):
                rule = "removed-neuron-networking"
            elif rule == "removed-module" and names == ["logging"]:
                rule = "legacy-logging"
            replacement = None
            edits: tuple[Edit, ...] = ()
            available = [
                name
                for name in names
                if name in self.surface.exports
                and self.surface.exports[name]["kind"] != "module"
                and name not in NETWORKING
            ]
            if names and len(available) == len(names):
                replacement = f"from bittensor import {', '.join(names)}"
                assert isinstance(node, ast.ImportFrom)
                edits = (self.module_edit(node, "bittensor"),)
            elif names and (hint := self.migrations["names"].get(names[0])):
                replacement = f"Use {hint}."
            self.report(rule, node, matched, replacement=replacement, edits=edits)
        else:
            guess = closest(dotted, self.surface.modules)
            self.report(
                "unknown-export",
                node,
                matched,
                message=f"There is no module {matched} in v10 or v11.",
                replacement=f"Did you mean bittensor.{guess}?" if guess else None,
            )
        return False

    # -- expressions -------------------------------------------------------

    def visit(self, node: ast.AST) -> None:
        if isinstance(node, ast.expr):
            self.infer(node)
        else:
            for child in ast.iter_child_nodes(node):
                self.visit(child)

    def infer(self, node: ast.expr) -> Type | None:
        """Return the type of ``node``, reporting problems found on the way."""
        if id(node) in self.memo:
            return self.memo[id(node)]
        result = self.evaluate(node)
        self.memo[id(node)] = result
        return result

    def evaluate(self, node: ast.expr) -> Type | None:
        if isinstance(node, ast.Constant):
            return _NONE if node.value is None else None
        if isinstance(node, ast.Name):
            return self.lookup(node.id) if isinstance(node.ctx, ast.Load) else None
        if isinstance(node, ast.Attribute):
            return self.on_attribute(node)
        if isinstance(node, ast.Call):
            return self.on_call(node)
        if isinstance(node, ast.Await):
            return self.on_await(node)
        if isinstance(node, ast.NamedExpr):
            value = self.infer(node.value)
            self.bind(node.target, value, node.value)
            return value
        if isinstance(node, ast.Subscript):
            value = self.infer(node.value)
            self.visit(node.slice)
            return None if isinstance(node.slice, ast.Slice) else self.element(value)
        if isinstance(node, ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp):
            self.on_comprehension(node)
            return None
        if isinstance(node, ast.Lambda):
            self.scopes.append({arg.arg: None for arg in node.args.args})
            self.values.append({})
            self.infer(node.body)
            self.scopes.pop()
            self.values.pop()
            return None
        if isinstance(node, ast.BinOp):
            self.on_binop_chain(node)
            return None
        if isinstance(node, ast.IfExp | ast.BoolOp):
            options = [node.body, node.orelse] if isinstance(node, ast.IfExp) else list(node.values)
            if isinstance(node, ast.IfExp):
                self.visit(node.test)
            types = {self.infer(option) for option in options} - {_NONE}
            return types.pop() if len(types) == 1 else None
        for child in ast.iter_child_nodes(node):
            self.visit(child)
        return None

    def on_comprehension(
        self, node: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp
    ) -> None:
        self.scopes.append({})
        self.values.append({})
        for generator in node.generators:
            self.bind(generator.target, self.element(self.infer(generator.iter)))
            for condition in generator.ifs:
                self.infer(condition)
        parts = [node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]
        for part in parts:
            self.infer(part)
        self.scopes.pop()
        self.values.pop()

    def on_binop_chain(self, node: ast.BinOp) -> None:
        """Visit ``a + b + c + ...`` in a loop: generated files hold thousands of terms."""
        chain = [node]
        while isinstance(chain[-1].left, ast.BinOp):
            chain.append(chain[-1].left)
        self.infer(chain[-1].left)
        for operation in reversed(chain):
            self.on_binop(operation)
            self.infer(operation.right)
            self.memo[id(operation)] = None

    def on_binop(self, node: ast.BinOp) -> None:
        if not isinstance(node.op, ast.Mult | ast.Div | ast.FloorDiv):
            return
        for operand in (node.left, node.right):
            is_u16 = (isinstance(operand, ast.Constant) and operand.value == 65535) or (
                isinstance(operand, ast.Name | ast.Attribute)
                and ast.unparse(operand).split(".")[-1] in {"U16_MAX", "MAX_U16"}
            )
            other = node.right if operand is node.left else node.left
            if is_u16 and self.uses_sdk and "weight" in ast.unparse(other).lower():
                self.report(
                    "u16-weight-math", node, self.segment(node), confidence=Confidence.LIKELY
                )

    def on_await(self, node: ast.Await) -> Type | None:
        value = self.infer(node.value)
        if value is None:
            return None
        if value.kind == "coroutine":
            return self.result(value.name)
        if value.kind == "client" and value.fresh:
            return replace(value, is_async=True, fresh=False)
        blocking = self.blocking_call(node.value)
        if blocking is not None:
            self.report("await-on-blocking", node, f"await {blocking}")
        return value

    def blocking_call(self, node: ast.expr) -> str | None:
        """Describe ``node`` when it is a v11 call on a blocking client."""
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            return None
        receiver = self.infer(node.func.value)
        if receiver is None or receiver.likely or receiver.is_async:
            return None
        known = (
            receiver.kind == "namespace"
            and node.func.attr in self.surface.namespaces[receiver.name]
        ) or (receiver.kind == "client" and node.func.attr in self.surface.client)
        return f"{ast.unparse(node.func)}(...)" if known else None

    def on_attribute(self, node: ast.Attribute) -> Type | None:
        if (
            isinstance(node.value, ast.Name)
            and node.value.id in {"self", "cls"}
            and self.class_stack
        ):
            known = self.attributes.get((self.class_stack[-1], node.attr))
            if known in (None, _NONE):
                return self.by_convention(node.attr)
            return known
        base = self.infer(node.value)
        if base is None or base == _NONE:
            if self.is_distinctive_call(node):
                return Type("legacy-method", node.attr, likely=True)
            # ``config.subtensor`` holds settings, not a client.
            owner = node.value.attr if isinstance(node.value, ast.Attribute) else "config"
            return None if owner == "config" else self.by_convention(node.attr)
        if self.reporting and not base.likely:
            self.checked += 1
        handler = getattr(self, f"on_{base.kind}_attribute", None)
        result: Type | None = handler(node, base) if handler else None
        return result

    def is_distinctive_call(self, node: ast.Attribute) -> bool:
        """Recognise v10 method names that nothing but a v10 client defines."""
        parent = self.parents.get(id(node))
        return (
            self.uses_sdk
            and isinstance(parent, ast.Call)
            and parent.func is node
            and node.attr in self.surface.legacy_client
            and _DISTINCTIVE.search(node.attr) is not None
            # Subnets commonly wrap these two under their own objects.
            and node.attr not in {"metagraph", "set_weights"}
            and node.attr not in self.defined
        )

    # -- attribute handlers, one per receiver kind ---------------------------

    def on_module_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        if node.attr.startswith("_"):
            return None
        if not base.name:
            return self.export(node, node.attr, self.segment(node))
        names = self.surface.module_names(base.name)
        if names and node.attr not in names:
            self.unknown(node, f"bittensor.{base.name}", node.attr, names)
            return None
        return self.member_of_module(base.name, node.attr)

    def on_export_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        if base.name in {"Subtensor", "AsyncSubtensor", "Wallet", "Config"} and node.attr in {
            "add_args",
            "config",
            "help",
        }:
            self.report("legacy-config", node, f"{base.name}.{node.attr}")
            return None
        if base.name == "ErrorCode":
            if node.attr.isupper() and node.attr not in self.surface.error_codes:
                self.unknown(node, "bt.ErrorCode", node.attr, self.surface.error_codes)
            return None
        members = self.surface.records.get(base.name)
        if members is None or node.attr.startswith("_"):
            return None
        if node.attr not in members:
            self.unknown(node, f"bt.{base.name}", node.attr, members)
            return None
        return Type("method", f"{base.name}.{node.attr}")

    def on_chain_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        container, _, pallet = base.name.partition(".")
        items = self.surface.chain[container]
        if not pallet:
            if node.attr not in items and not node.attr.startswith("_"):
                if node.attr not in self.surface.modules.get(container, ()):
                    self.unknown(
                        node, f"bt.{container}", node.attr, items, rule="unknown-chain-item"
                    )
                return None
            return Type("chain", f"{container}.{node.attr}")
        if node.attr not in items[pallet] and not node.attr.startswith("_"):
            self.unknown(
                node,
                f"bt.{container}.{pallet}",
                node.attr,
                items[pallet],
                rule="unknown-chain-item",
            )
            return None
        return Type("chain-item", f"{container}.{pallet}.{node.attr}")

    def on_client_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        name = node.attr
        members = self.surface.async_client if base.is_async else self.surface.client
        if name in self.surface.namespaces:
            if name not in members and not base.likely:
                self.report(
                    "unknown-member",
                    node,
                    self.segment(node)[:80],
                    message=f"The blocking bt.Subtensor client does not expose {name}.",
                    replacement=f"Use `async with bt.Subtensor() as client:` for client.{name}.",
                )
            return Type("namespace", name, base.is_async, base.likely)
        if name in members:
            if members[name] is None:
                return None
            return Type("client-method", name, base.is_async, base.likely)
        if name in self.surface.legacy_client:
            if base.likely and name in _GENERIC_LEGACY:
                return None
            if not isinstance(self.parents.get(id(node)), ast.Call):
                self.legacy_method(node, base, None)
            return Type("legacy-method", name, base.is_async, base.likely)
        if not base.likely and not name.startswith("_"):
            names = {*members, *self.surface.namespaces}
            self.unknown(node, "the v11 client", name, names)
        return None

    def on_namespace_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        methods = self.surface.namespaces[base.name]
        if node.attr in methods:
            return Type("namespace-method", f"{base.name}.{node.attr}", base.is_async, base.likely)
        if not base.likely and not node.attr.startswith("_"):
            elsewhere = next(
                (
                    f"client.{namespace}.{node.attr}"
                    for namespace, names in self.surface.namespaces.items()
                    if node.attr in names
                ),
                None,
            )
            self.unknown(node, f"client.{base.name}", node.attr, methods, hint=elsewhere)
        return None

    def on_metagraph_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        """A v10 metagraph, or one known only by name."""
        current = self.surface.records["Metagraph"]
        if node.attr in self.surface.legacy_metagraph and node.attr not in current:
            self.metagraph_field(node, base)
        return None

    def on_record_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        members = self.surface.records[base.name]
        if node.attr in members:
            if (base.name, node.attr) in _ALPHA_FIELDS:
                return Type("alpha")
            if base.name == "Metagraph" and node.attr in {"neurons", "validators"}:
                return Type("list", "MetagraphNeuron")
            if members[node.attr] is not None:
                return Type("method", f"{base.name}.{node.attr}")
            return None
        if node.attr.startswith("_"):
            return None
        if base.name == "Metagraph" and node.attr in self.surface.legacy_metagraph:
            self.metagraph_field(node, base)
        else:
            self.unknown(node, f"bt.{base.name}", node.attr, members)
        return None

    def on_alpha_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        if node.attr == "tao":
            self.report("alpha-as-tao", node, self.segment(node))
        return None

    def on_logging_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        return Type("logging-method", node.attr)

    def on_coroutine_attribute(self, node: ast.Attribute, base: Type) -> Type | None:
        self.missing_await(node.value)
        return None

    # -- calls -------------------------------------------------------------

    def on_call(self, node: ast.Call) -> Type | None:
        callee = self.infer(node.func)
        for argument in [*node.args, *(keyword.value for keyword in node.keywords)]:
            self.visit(argument)
        if callee is None or callee == _NONE:
            return None
        kind = callee.kind
        if kind == "export":
            return self.call_export(node, callee.name)
        if kind == "function":
            return self.call_function(node, callee.name)
        if kind == "module":
            self.call_module(node, callee.name)
        elif kind == "method":
            owner, _, method = callee.name.partition(".")
            self.check(node, f"bt.{callee.name}", self.surface.records[owner][method])
            if method in {"neuron", "by_hotkey"}:
                return Type("record", "MetagraphNeuron")
            if callee.name == "Balance.from_alpha":
                return Type("alpha")
            if callee.name == "Balance.from_tao":
                return Type("record", "Balance")
        elif kind == "chain-item":
            container, pallet, item = callee.name.split(".")
            if container == "calls":
                params = self.surface.chain[container][pallet][item]
                self.check(node, f"bt.{callee.name}", params)
        elif kind == "namespace":
            if callee.name in self.surface.legacy_client and isinstance(node.func, ast.Attribute):
                legacy = Type("legacy-method", callee.name, callee.is_async, callee.likely)
                self.legacy_method(node.func, legacy, node)
        elif kind == "namespace-method":
            namespace, _, method = callee.name.partition(".")
            if not callee.likely:
                self.check(
                    node, f"client.{callee.name}", self.surface.namespaces[namespace][method]
                )
            returned = self.surface.returns.get(callee.name, "")
            return self.wrap(node, returned, callee)
        elif kind == "client-method":
            return self.call_client(node, callee)
        elif kind == "legacy-method" and isinstance(node.func, ast.Attribute):
            self.legacy_method(node.func, callee, node)
            if callee.name == "metagraph":
                return Type("metagraph", likely=callee.likely)
        elif kind == "logging-method" and isinstance(node.func, ast.Attribute):
            self.logging_call(node, node.func, callee.name)
        return None

    def wrap(self, node: ast.Call, returned: str, callee: Type) -> Type | None:
        """Return the call's value, or a coroutine of it on an async client."""
        if callee.is_async and not callee.likely:
            self.check_awaited(node)
            return Type("coroutine", returned)
        return self.result(returned)

    @staticmethod
    def result(name: str) -> Type | None:
        if not name:
            return None
        if name.startswith("list["):
            return Type("list", name[5:-1])
        return Type("record", name)

    def element(self, value: Type | None) -> Type | None:
        """Return the type produced by iterating or indexing ``value``."""
        if value is None:
            return None
        if value.kind == "list":
            return Type("record", value.name)
        if value.kind == "record" and value.name == "Metagraph":
            return Type("record", "MetagraphNeuron")
        return None

    def check_awaited(self, node: ast.Call) -> None:
        """Report a coroutine used where only its result makes sense."""
        parent = self.parents.get(id(node))
        used = isinstance(
            parent,
            ast.Expr | ast.Attribute | ast.Subscript | ast.Compare | ast.BinOp | ast.BoolOp
            | ast.UnaryOp | ast.FormattedValue | ast.For | ast.If | ast.While | ast.IfExp,
        )  # fmt: skip
        if used or (isinstance(parent, ast.comprehension) and parent.iter is node):
            self.missing_await(node)

    def missing_await(self, node: ast.expr) -> None:
        start, _ = self.span(node)
        self.report(
            "missing-await",
            node,
            self.segment(node)[:80],
            replacement=f"await {self.segment(node)}" if len(self.segment(node)) < 80 else None,
            edits=self.await_edits(node, start),
        )

    def await_edits(self, node: ast.expr, start: int) -> tuple[Edit, ...]:
        _, end = self.span(node)
        parent = self.parents.get(id(node))
        if isinstance(parent, ast.Attribute | ast.Subscript | ast.BinOp | ast.UnaryOp):
            return (Edit(start, start, "(await "), Edit(end, end, ")"))
        return (Edit(start, start, "await "),)

    def call_module(self, node: ast.Call, name: str) -> None:
        label = f"bt.{name}"
        if name == "config":
            self.report("legacy-config", node, f"{label}(...)")
        elif name == "metagraph":
            self.report(
                "legacy-metagraph-field",
                node,
                f"{label}(...)",
                message="bt.metagraph is a module in v11; a metagraph is fetched from a client.",
                replacement="client.subnets.metagraph(netuid)",
            )
        elif name:
            self.report(
                "unknown-export",
                node,
                f"{label}(...)",
                message=f"{label} is a module in v11 and cannot be called.",
                replacement=f"Call a name inside {label}.",
            )

    def call_function(self, node: ast.Call, name: str) -> Type | None:
        module, _, function = name.rpartition(".")
        if not module:
            self.check(node, f"bt.{function}", self.surface.exports[function]["params"])
            if function == "alpha":
                return Type("alpha")
            return Type("record", "Balance") if function == "tao" else None
        if name == "http_auth.verify":
            self.check_verify(node)
        elif name == "intents.build":
            self.check_operation(node, "bt.intents.build")
        return None

    def call_export(self, node: ast.Call, name: str) -> Type | None:
        if name in {"Subtensor", "Client", "SyncClient", "AsyncSubtensor"}:
            export = "Subtensor" if name == "AsyncSubtensor" else name
            params = self.surface.exports.get(export, {}).get("params")
            self.check(node, f"bt.{export}", params, legacy=self.surface.legacy_init)
            return Type("client", is_async=name in {"Client", "AsyncSubtensor"}, fresh=True)
        entry = self.surface.exports.get(name)
        if entry is None:
            return None
        if name == "Metagraph":
            self.report(
                "legacy-metagraph-field",
                node,
                "bt.Metagraph(...)",
                message="v11 metagraphs are always fetched through a client.",
                replacement="client.subnets.metagraph(netuid)",
            )
            return Type("metagraph")
        legacy = frozenset({"config"}) if name == "Wallet" else frozenset()
        self.check(node, f"bt.{name}", entry.get("params"), legacy=legacy)
        return Type("record", name) if name in self.surface.records else None

    def call_client(self, node: ast.Call, callee: Type) -> Type | None:
        name = callee.name
        members = self.surface.async_client if callee.is_async else self.surface.client
        if not callee.likely:
            if name == "read":
                self.check_read(node)
            else:
                self.check(node, f"client.{name}", members[name])
            if name == "execute_tool":
                self.check_operation(node, "client.execute_tool")
        if name == "at":
            snapshot = Type("client", is_async=callee.is_async, likely=True)
            return snapshot
        if name in {"execute", "execute_tool", "submit_call", "submit_shielded"}:
            return self.wrap(node, "ExtrinsicResult", callee)
        if name == "plan":
            return self.wrap(node, "Plan", callee)
        coroutine_free = {"blocks", "tools", "reads", "compose", "multisig", "decode_scale"}
        if callee.is_async and name not in coroutine_free and not callee.likely:
            return self.wrap(node, "", callee)
        return None

    def check(
        self,
        node: ast.Call,
        label: str,
        params: list[str] | None,
        *,
        legacy: frozenset[str] = frozenset(),
    ) -> None:
        """Check call arguments against a real signature."""
        if params is None:
            return
        self.checked += self.reporting
        signature = Signature.decode(params)
        starred = any(isinstance(argument, ast.Starred) for argument in node.args)
        expanded = any(keyword.arg is None for keyword in node.keywords)
        given = {keyword.arg for keyword in node.keywords if keyword.arg}
        for keyword in node.keywords:
            name = keyword.arg
            if name is None or name in signature.keyword or signature.var_keyword:
                continue
            if name in legacy:
                self.report(
                    "legacy-keyword",
                    keyword,
                    f"{name}=",
                    message=f"{label} no longer accepts {name}.",
                    replacement=f"{label}({signature.describe()})",
                )
                continue
            guess = _keyword_guess(name, signature, given)
            edits: tuple[Edit, ...] = ()
            same = guess is not None and guess.replace("_", "") == name.replace("_", "").lower()
            if guess and (same or guess.startswith(f"{name}_")):
                start, _ = self.span(keyword)
                edits = (Edit(start, start + len(name.encode("utf-8")), guess),)
            self.report(
                "unknown-keyword",
                keyword,
                f"{name}=",
                message=f"{label} has no parameter named {name}; this raises TypeError.",
                replacement=(
                    f"{guess}=…" if guess else f"Real signature: {label}({signature.describe()})"
                ),
                edits=edits,
            )
        if starred or expanded:
            return
        if len(node.args) > len(signature.positional) and not signature.var_positional:
            keyword_only = sorted(signature.keyword - set(signature.positional))
            self.report(
                "too-many-arguments",
                node,
                f"{label}(...)",
                message=(
                    f"{label} takes {len(signature.positional)} positional argument(s), "
                    f"{len(node.args)} given; this raises TypeError."
                    + (f" Keyword-only: {', '.join(keyword_only)}." if keyword_only else "")
                ),
                replacement=f"{label}({signature.describe()})",
            )
        covered = set(signature.positional[: len(node.args)]) | given
        missing = sorted(signature.required - covered)
        choices = self.migrations["one_of"].get(label, ())
        if choices and not covered.intersection(choices):
            missing.append(" or ".join(choices))
        if missing and not any(name not in signature.keyword for name in given):
            self.report(
                "missing-argument",
                node,
                f"{label}(...)",
                message=f"{label} requires {', '.join(missing)}; this raises.",
                replacement=f"{label}({signature.describe()})",
            )

    def check_read(self, node: ast.Call) -> None:
        name = _literal(node.args[0]) if node.args else None
        if name is None:
            return
        params = self.surface.reads.get(name)
        if params is None:
            guess = closest(name, self.surface.reads)
            self.report(
                "unknown-read",
                node.args[0],
                repr(name),
                message=f"No chain read is registered under {name!r}.",
                replacement=f'client.read("{guess}", ...)' if guess else None,
            )
            return
        for keyword in node.keywords:
            if keyword.arg and keyword.arg not in {*params, "block"}:
                guess = closest(keyword.arg, params)
                self.report(
                    "unknown-read",
                    keyword,
                    f"{keyword.arg}=",
                    message=f"The {name} read has no parameter named {keyword.arg}.",
                    replacement=f"{guess}=…" if guess else f"Parameters: {', '.join(params)}",
                )

    def check_operation(self, node: ast.Call, label: str) -> None:
        name = _literal(node.args[0]) if node.args else None
        if name is None:
            return
        spec = self.surface.intents.get(name)
        if spec is None:
            guess = closest(name, self.surface.intents)
            self.report(
                "unknown-operation",
                node.args[0],
                repr(name),
                message=f"No intent is registered under {name!r}; {label} raises ValueError.",
                replacement=f'"{guess}"' if guess else None,
            )
            return
        if len(node.args) < 2 or not isinstance(node.args[1], ast.Dict):
            return
        keys = [_literal(key) if key is not None else None for key in node.args[1].keys]
        for key, value in zip(node.args[1].keys, keys, strict=True):
            if key is not None and value is not None and value not in spec["properties"]:
                guess = closest(value, spec["properties"])
                self.report(
                    "unknown-operation",
                    key,
                    repr(value),
                    message=f"The {name} intent has no argument named {value}.",
                    replacement=(
                        f'"{guess}"' if guess else f"Arguments: {', '.join(spec['properties'])}"
                    ),
                )
        missing = sorted(set(spec["required"]) - {key for key in keys if key})
        if missing and None not in keys:
            self.report(
                "missing-argument",
                node,
                f"{label}({name!r}, ...)",
                message=f"The {name} intent requires {', '.join(missing)}.",
                replacement=f"Add {', '.join(missing)}.",
            )

    # -- signed requests ---------------------------------------------------

    def resolve(self, node: ast.expr, depth: int = 3) -> ast.expr:
        """Follow simple local assignments to the expression behind a name."""
        while depth and isinstance(node, ast.Name):
            value = next((s[node.id] for s in reversed(self.values) if node.id in s), None)
            if value is None:
                break
            node, depth = value, depth - 1
        return node

    def check_verify(self, node: ast.Call) -> None:
        keywords = {keyword.arg: keyword.value for keyword in node.keywords if keyword.arg}
        if any(keyword.arg is None for keyword in node.keywords):
            return
        scheme = keywords.get("expected_crypto_type")
        if scheme is None:
            if not self.configures_verifier:
                self.report("auth-unpinned-scheme", node, "http_auth.verify(...)")
        else:
            origin = ast.unparse(self.resolve(scheme)).lower()
            if "x-bittensor-crypto" in origin or "header_crypto" in origin:
                self.report("auth-scheme-from-header", scheme, self.segment(scheme))
        if path := keywords.get("path"):
            origin = ast.unparse(self.resolve(path))
            decoded = re.fullmatch(r"(?:\w+\.)*url\.path|(?:\w+\.)*scope\[['\"]path['\"]\]", origin)
            if decoded:
                self.report("auth-decoded-path", path, self.segment(path))
        body = keywords.get("body") or (node.args[1] if len(node.args) > 1 else None)
        if body is not None:
            origin = ast.unparse(self.resolve(body))
            if re.search(r"\bjson\.dumps\(|\.model_dump_json\(", origin):
                self.report("auth-reserialized-body", body, self.segment(body))

    # -- v10 leftovers -----------------------------------------------------

    def export(self, node: ast.Attribute | ast.alias, name: str, matched: str) -> Type | None:
        """Resolve a top-level ``bittensor`` name, reporting it if it is gone."""
        entry = self.surface.exports.get(name)
        if entry is not None:
            if name in {"calls", "storage", "constants", "runtime_api"}:
                return Type("chain", name)
            canonical = {"subtensor": "Subtensor", "wallet": "Wallet"}.get(name, name)
            kind = {"class": "export", "function": "function", "module": "module"}
            return Type(kind[entry["kind"]], canonical) if entry["kind"] in kind else None
        if name in self.surface.modules:
            return Type("module", name)
        canonical = _V9_ALIASES.get(name, name)
        hint = self.migrations["names"].get(canonical)
        replacement = f"Use {hint}." if hint else None
        if canonical == "AsyncSubtensor":
            edits = (
                (self.attribute_edit(node, "Subtensor"),) if isinstance(node, ast.Attribute) else ()
            )
            self.report("async-subtensor", node, matched, edits=edits)
            return Type("export", "AsyncSubtensor")
        if canonical in NETWORKING:
            self.report("removed-neuron-networking", node, matched)
        elif canonical == "Config":
            self.report("legacy-config", node, matched)
        elif canonical == "logging":
            if isinstance(node, ast.alias) or not self.is_logging_call(node):
                self.report("legacy-logging", node, matched)
            return Type("logging")
        elif canonical in self.surface.legacy_exports or name in _V9_ALIASES:
            self.report("removed-export", node, matched, replacement=replacement)
        elif canonical in self.surface.legacy_modules:
            self.report("removed-module", node, matched)
            return None
        elif not name.startswith("_"):
            self.unknown(node, "bittensor", name, self.surface.exports, rule="unknown-export")
        return None

    def member_of_module(self, module: str, name: str) -> Type | None:
        """Resolve a name inside a v11 submodule to something checkable."""
        dotted = f"{module}.{name}"
        if dotted in self.surface.modules:
            return Type("module", dotted)
        if dotted in {"http_auth.verify", "intents.build"}:
            return Type("function", dotted)
        if module in self.surface.chain:
            return Type("chain", dotted) if name in self.surface.chain[module] else None
        entry = self.surface.exports.get(name)
        if entry and entry["kind"] == "class" and module in {"wallet", "balance", "subtensor",
                                                            "client", "intents"}:  # fmt: skip
            return Type("export", name)
        return None

    def is_logging_call(self, node: ast.Attribute) -> bool:
        parent = self.parents.get(id(node))
        return isinstance(parent, ast.Attribute) and isinstance(
            self.parents.get(id(parent)), ast.Call
        )

    def logging_call(self, node: ast.Call, func: ast.Attribute, level: str) -> None:
        target = _LOGGING_FIXES.get(level)
        edits: tuple[Edit, ...] = ()
        if self.rebinds_logging:
            target = None  # ``logging`` would not mean the standard library here.
        # v10 joined a second argument as a prefix; only one-argument calls are identical.
        if target and len(node.args) == 1 and not node.keywords:
            start, end = self.span(func)
            edits = (Edit(start, end, f"logging.{target}"), *self.logging_import)
        self.report(
            "legacy-logging",
            func,
            self.segment(func),
            replacement=f"logging.{target}(...)" if target else None,
            edits=edits,
        )

    @cached_property
    def rebinds_logging(self) -> bool:
        """Whether the module uses the name ``logging`` for something else."""
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom):
                names = [alias.asname or alias.name for alias in node.names]
            elif isinstance(node, ast.Import):
                names = [alias.asname for alias in node.names if alias.asname]
            elif isinstance(node, ast.Name):
                names = [node.id] if isinstance(node.ctx, ast.Store) else []
            elif isinstance(node, ast.arg):
                names = [node.arg]
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                names = [node.name]
            else:
                continue
            if "logging" in names:
                return True
        return False

    @cached_property
    def logging_import(self) -> tuple[Edit, ...]:
        """Insert ``import logging`` after the docstring and ``__future__`` imports.

        Without either, it goes right before the first statement, so a shebang,
        an encoding line or a license header stays at the top.
        """
        after: ast.stmt | None = None
        for statement in self.tree.body:
            if isinstance(statement, ast.Import) and any(
                alias.name == "logging" and alias.asname is None for alias in statement.names
            ):
                return ()
            is_docstring = (
                after is None
                and isinstance(statement, ast.Expr)
                and isinstance(statement.value, ast.Constant)
                and isinstance(statement.value.value, str)
            )
            is_future = isinstance(statement, ast.ImportFrom) and statement.module == "__future__"
            if is_docstring or is_future:
                after = statement
        if after is not None:
            line = after.end_lineno or 0
        else:
            first = self.tree.body[0]
            line = min(n.lineno for n in (first, *getattr(first, "decorator_list", ()))) - 1
        offset = self.line_offsets[line]
        newline = "\r\n" if "\r\n" in self.text else "\n"
        return (Edit(offset, offset, f"import logging{newline}"),)

    def metagraph_field(self, node: ast.Attribute, base: Type) -> None:
        guide = self.surface.guide["metagraph"].get(node.attr, {})
        replacement = self.migrations["metagraph"].get(node.attr) or guide.get("v11")
        edits: tuple[Edit, ...] = ()
        if node.attr == "n" and isinstance(node.ctx, ast.Load):
            start, end = self.span(node)
            edits = (Edit(start, end, f"len({self.segment(node.value)})"),)
        self.report(
            "legacy-metagraph-field",
            node,
            self.segment(node)[:80],
            replacement=replacement,
            confidence=Confidence.LIKELY if base.likely else Confidence.RESOLVED,
            edits=edits,
        )

    def legacy_method(self, func: ast.Attribute, callee: Type, call: ast.Call | None) -> None:
        name = func.attr
        guide = self.surface.guide["subtensor"].get(name, {})
        target = self.migrations["reads"].get(name)
        transaction = self.migrations["transactions"].get(name)
        edits: tuple[Edit, ...] = ()
        replacement = guide.get("v11") or self.migrations["client"].get(name)
        if target:
            replacement = replacement or f"client.{target}(...)"
            if call is not None:
                edits = self.read_edits(func, call, name, target)
        elif transaction and call is not None:
            edits = self.transaction_edits(func, call, name, transaction)
            if not edits and transaction.get("reason"):
                replacement = f"{replacement}. {transaction['reason']}"
        elif name == "get_current_block" and call is not None and not call.args:
            start = self.span(func)[1] - len(name)
            edits = (Edit(start, self.span(call)[1], "block()" if callee.is_async else "block"),)
        self.report(
            "legacy-client-method",
            func,
            self.segment(func)[:80],
            message=f"v10's Subtensor.{name} does not exist on the v11 client.",
            replacement=replacement or "client.query(bt.storage.Pallet.Item, [params])",
            source_url=guide.get("source", f"{MIGRATION_URL}#reading-chain-state"),
            confidence=Confidence.LIKELY if callee.likely else Confidence.RESOLVED,
            edits=edits,
        )

    def legacy_arguments(self, call: ast.Call, name: str) -> dict[str, ast.expr] | None:
        """Bind a v10 call's arguments to its v10 parameter names."""
        params = self.surface.legacy_client.get(name)
        if params is None or any(isinstance(a, ast.Starred) for a in call.args):
            return None
        signature = Signature.decode(params)
        if len(call.args) > len(signature.positional):
            return None
        bound = dict(zip(signature.positional, call.args, strict=False))
        for keyword in call.keywords:
            if keyword.arg is None or keyword.arg not in signature.keyword:
                return None
            bound[keyword.arg] = keyword.value
        return bound

    def read_edits(
        self, func: ast.Attribute, call: ast.Call, name: str, target: str
    ) -> tuple[Edit, ...]:
        """Rename a read in place when every argument still means the same thing."""
        namespace, _, method = target.rpartition(".")
        params = (
            self.surface.namespaces[namespace][method] if namespace else self.surface.client[method]
        )
        bound = self.legacy_arguments(call, name)
        if params is None or bound is None:
            return ()
        signature = Signature.decode(params)
        if not set(bound) <= signature.keyword or not signature.required <= set(bound):
            return ()
        legacy = Signature.decode(self.surface.legacy_client[name] or ())
        edits = [self.attribute_edit(func, target)]
        for position, argument in enumerate(call.args):
            parameter = legacy.positional[position]
            same_slot = (
                position < len(signature.positional) and signature.positional[position] == parameter
            )
            if not same_slot:
                start, _ = self.span(argument)
                edits.append(Edit(start, start, f"{parameter}="))
        return tuple(edits)

    def transaction_edits(
        self, func: ast.Attribute, call: ast.Call, name: str, spec: dict[str, object]
    ) -> tuple[Edit, ...]:
        """Rewrite a v10 transaction as an intent when nothing is left over."""
        bound = self.legacy_arguments(call, name)
        root = self.sdk_alias()
        if bound is None or root is None or "wallet" not in bound:
            return ()
        requires = spec.get("requires", [])
        assert isinstance(requires, list)
        if any(item not in bound for item in requires):
            return ()
        mapping = spec["args"]
        assert isinstance(mapping, dict)
        forwarded = {"wait_for_inclusion", "wait_for_finalization", "period"}
        if set(bound) - set(mapping) - forwarded - {"wallet"}:
            return ()
        intent = ", ".join(
            f"{mapping[key]}={self.segment(value)}"
            for key, value in bound.items()
            if key in mapping
        )
        options = "".join(
            f", {key}={self.segment(value)}" for key, value in bound.items() if key in forwarded
        )
        # Keep v10's waiting behaviour where the defaults differ.
        if name == "transfer" and "wait_for_finalization" not in bound:
            options += ", wait_for_finalization=False"
        start = self.span(func)[1] - len(name)
        text = (
            f"execute({root}.{spec['intent']}({intent}), {self.segment(bound['wallet'])}{options})"
        )
        return (Edit(start, self.span(call)[1], text),)

    def sdk_alias(self) -> str | None:
        """Return the local name of the ``bittensor`` package, if it has one."""
        for name, value in self.scopes[0].items():
            if value == Type("module", ""):
                return name
        return None

    # -- helpers -----------------------------------------------------------

    def unknown(
        self,
        node: ast.AST,
        owner: str,
        name: str,
        options: Iterable[str],
        *,
        rule: str = "unknown-member",
        hint: str | None = None,
    ) -> None:
        if isinstance(node, ast.Attribute) and self.is_guarded(node):
            return
        guess = hint or closest(name, options)
        self.report(
            rule,
            node,
            name if isinstance(node, ast.alias) else ast.unparse(node)[:80],
            message=f"{owner} has no attribute {name} in bittensor {self.surface.version}.",
            replacement=f"Did you mean {guess}?" if guess else None,
        )

    def is_guarded(self, node: ast.Attribute) -> bool:
        """Assignments to SDK objects are not reads of a missing name."""
        return isinstance(node.ctx, ast.Store | ast.Del)

    def annotation(self, node: ast.expr | None) -> Type | None:
        """Turn a parameter annotation into an instance type."""
        if node is None:
            return None
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                node = ast.parse(node.value, mode="eval").body
            except SyntaxError:
                return None
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            return self.annotation(node.left) or self.annotation(node.right)
        if isinstance(node, ast.Subscript) and ast.unparse(node.value).endswith("Optional"):
            return self.annotation(node.slice)
        reporting, self.reporting = self.reporting, False
        value = self.infer(node) if isinstance(node, ast.Attribute | ast.Name) else None
        self.memo.pop(id(node), None)
        self.reporting = reporting
        if value is None or value.kind != "export":
            return None
        if value.name in {"Subtensor", "SyncClient"}:
            return Type("client")
        if value.name in {"Client", "AsyncSubtensor"}:
            return Type("client", is_async=True)
        if value.name in self.surface.records:
            return Type("record", value.name)
        return None


def _is_sdk(module: str) -> bool:
    return module.split(".")[0] in {"bittensor", "bittensor_wallet", "bittensor_cli"}


def _literal(node: ast.expr) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _keyword_guess(name: str, signature: Signature, given: Iterable[str]) -> str | None:
    free = signature.keyword - set(given)
    if name in {"mev_protection", "mev_shield"} and "shielded" in free:
        return "shielded"
    for prefix in ("dest", "destination", "to", "recipient"):
        if name.startswith(prefix) and "dest_ss58" in free:
            return "dest_ss58"
    return closest(name, free)


def _analyzed(text: str, source: str) -> PythonAnalyzer:
    text = text.removeprefix(BOM)
    analyzer = PythonAnalyzer(text, parse(text), source)
    try:
        analyzer.run()
    except RecursionError as error:
        msg = "nested too deeply to analyze"
        raise SyntaxError(msg) from error
    return analyzer


def scan_python(text: str, *, source: str) -> tuple[Finding, ...]:
    """Analyze Python source. Raises ``SyntaxError`` when it cannot be analyzed."""
    return tuple(_analyzed(text, source).findings.values())


def count_references(text: str) -> int:
    """Return how many SDK references in ``text`` were checked against the surface."""
    try:
        return _analyzed(text, "<count>").checked
    except SyntaxError:
        return 0


def describe_error(error: SyntaxError) -> str:
    """Say what stopped the analysis, and where if that is known."""
    return f"{error.msg} (line {error.lineno})" if error.lineno else error.msg


def parse(text: str) -> ast.Module:
    """Parse source without leaking the analyzed file's own syntax warnings."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.parse(text)
        except (ValueError, RecursionError, MemoryError) as error:
            raise SyntaxError(str(error)) from error


def iter_python_blocks(markdown: str) -> Iterator[tuple[int, str]]:
    """Yield ``(first line number, code)`` for fenced Python blocks."""
    lines = [line.rstrip("\r\n") for line in split_lines(markdown)]
    start: int | None = None
    for number, line in enumerate(lines, start=1):
        fence = line.strip()
        if start is None:
            if re.match(r"^```\s*(?:python|py)\b", fence):
                start = number
        elif fence.startswith("```"):
            yield start + 1, "\n".join(lines[start : number - 1])
            start = None


__all__ = [
    "NETWORKING",
    "PythonAnalyzer",
    "count_references",
    "describe_error",
    "iter_python_blocks",
    "parse",
    "scan_python",
]
