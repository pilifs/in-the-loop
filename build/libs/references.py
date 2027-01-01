"""Direct Python references. Read source as data, leaving path resolution to the tree that supplied it."""
from __future__ import annotations

import ast
from collections import defaultdict
from dataclasses import dataclass
from importlib.util import resolve_name

AREAS = ("factory.areas", "build.commands.areas")
HELPERS = {f"{module}.{op}" for module in AREAS for op in ("load", "tool")}
LOADERS = {f"{module}.load" for module in AREAS} | {"importlib.import_module"}
# An unaliased dotted import binds its root. An alias can bind any intermediate package.
PREFIXES = {"factory", "build", "build.commands", *AREAS}


@dataclass(frozen=True)
class Reference:
    kind: str
    spelling: str
    definition: str
    line: int
    operation: tuple[str, ...] = ()
    uncertain: str = ""
    dynamic_operation: bool = False


class _Scope:
    """An import or literal is usable only if nothing else could have bound that name here."""

    def __init__(self, parent=None, name="", is_class=False):
        self.definition = ".".join(filter(None, (parent.definition if parent else "", name)))
        # A method can close over its enclosing function's names, never a class's attributes.
        self.parent = parent.parent if parent and parent.is_class else parent
        self.is_class = is_class
        self.assignment = None if name or not parent else parent.assignment or parent
        self.bindings = defaultdict(dict)

    def bind(self, name, source=None):
        # Preserve declaration order even when several aliases compete.
        self.bindings[name][source] = None

    def lookup(self, name):
        scope, hidden = self, False
        while scope:
            hidden |= "*" in scope.bindings
            if choices := scope.bindings.get(name):
                for choice in choices:
                    yield choice, hidden or len(choices) > 1
                hidden = True
            scope = scope.parent

    def string(self, node):
        if isinstance(node, ast.Name):
            node, hidden = next(self.lookup(node.id), (None, True))
            if hidden:
                return None
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value

    def names(self, root):
        suffix = ""
        while isinstance(root, ast.Attribute):
            suffix = "." + root.attr + suffix
            root = root.value
        if not isinstance(root, ast.Name):
            return
        for source, hidden in self.lookup(root.id):
            if isinstance(source, str):
                yield source + suffix, f"{root.id} may be shadowed" if hidden else ""

    def argument(self, call, key):
        first = call.args[0] if call.args else next((k.value for k in call.keywords if k.arg == key), None)
        return self.string(first)

    def helper(self, call):
        for name, hidden in self.names(call.func):
            if name in HELPERS:
                kind = name.split(".")[-1]
                key = "path" if kind == "tool" else "name"
                spelling, words = self.argument(call, key), []
                dynamic_operation = False
                if kind == "tool":
                    for arg in call.args[1:]:
                        word = self.string(arg)
                        if word is None:
                            dynamic_operation = not words
                            break
                        if word.startswith("-"):
                            break
                        words.append(word)
                why = hidden or ("dynamic argument" if spelling is None else "")
                return Reference(kind, spelling or "", self.definition or "<module>", call.lineno,
                                 tuple(words), why, dynamic_operation)


def scan(source: bytes, package: str, *, operations=(), home="") -> tuple[Reference, ...]:
    """Count every spelling, including repeats. A 'from' member may be a submodule if the tree says so."""
    found, calls, definitions = [], [], {}
    module = _Scope()
    check_helpers = False
    uses, roles = [], {}

    def imports(node, scope):
        # Only statements can contain imports. Most files need no inspection of expressions.
        nonlocal check_helpers
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            definition = scope.definition or "<module>"
            base, why = "", ""
            if isinstance(node, ast.ImportFrom):
                base = "." * node.level + (node.module or "")
                try:
                    base = resolve_name(base, package)
                except ImportError:
                    why = "unknown relative import base"
                found.append(Reference("import", base, definition, node.lineno, uncertain=why))
            for alias in node.names:
                if base:
                    name, target = alias.asname or alias.name, f"{base}.{alias.name}"
                    if alias.name != "*":
                        found.append(Reference("from", target, definition, alias.lineno, uncertain=why))
                else:
                    name = alias.asname or alias.name.split(".")[0]
                    target = alias.name if alias.asname else name
                    found.append(Reference("import", alias.name, definition, alias.lineno))
                scope.bind(name, target)
                check_helpers |= target in HELPERS or target in PREFIXES
                if alias.name == "*" and base in AREAS:
                    check_helpers = True
                    for helper in ("load", "tool"):
                        scope.bind(helper, f"{base}.{helper}")
                if operations and alias.name == "*":
                    # A star may bring in the module or one of its members.
                    # The wildcard binding keeps both possibilities uncertain.
                    for operation in operations:
                        owner, _, member = operation.rpartition(".")
                        if owner == base:
                            scope.bind(member, operation)
                        elif owner.rpartition(".")[0] == base:
                            scope.bind(owner.rpartition(".")[2], owner)
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local = f"{home}.{node.name}"
            if scope is module and local in operations and not isinstance(node, ast.ClassDef):
                scope.bind(node.name, local)
                found.append(Reference("defines", local, "<module>", node.lineno))
            else:
                scope.bind(node.name)
            scope = definitions[node] = _Scope(scope, node.name, isinstance(node, ast.ClassDef))
        for field in ("body", "orelse", "finalbody", "handlers", "cases"):
            for child in getattr(node, field, ()):
                imports(child, scope)

    def visit(node, scope):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            inner = _Scope(scope, "<lambda>") if isinstance(node, ast.Lambda) else definitions[node]
            # Defaults and decorators run outside the new definition.
            for field, value in ast.iter_fields(node):
                if field == "args":
                    for arg in ast.iter_child_nodes(value):
                        if isinstance(arg, ast.arg):
                            inner.bind(arg.arg)
                        visit(arg, scope)
                else:
                    for child in value if isinstance(value, list) else [value]:
                        if isinstance(child, ast.AST):
                            visit(child, inner if field == "body" else scope)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            inner = _Scope(scope)
            for i, generator in enumerate(node.generators):
                visit(generator.iter, inner if i else scope)
                visit(generator.target, inner)
                for test in generator.ifs:
                    visit(test, inner)
            for child in ast.iter_child_nodes(node):
                if not isinstance(child, ast.comprehension):
                    visit(child, inner)
            return
        if operations and isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
            roles[node.value] = "assigned"
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            scope.bind(node.targets[0].id, node.value if isinstance(node.value, ast.Constant) else None)
            visit(node.value, scope)
            return
        if isinstance(node, ast.NamedExpr):
            # An assignment expression inside a comprehension binds in the containing scope.
            (scope.assignment or scope).bind(node.target.id)
            visit(node.value, scope)
            return
        if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            scope.bind(node.id)
        elif isinstance(node, ast.Attribute) and not isinstance(node.ctx, ast.Load) and node.attr in ("commands", "areas", "load", "tool"):
            root = node.value
            while isinstance(root, ast.Attribute):
                root = root.value
            if isinstance(root, ast.Name) and (node.attr != "commands" or any(name == "build" for name, _ in scope.names(root))):
                scope.bind(root.id)
        elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name:
            scope.bind(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            scope.bind(node.rest)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            for name in node.names:
                scope.bind(name)
        elif isinstance(node, ast.Call):
            calls.append((scope, node))
            if operations:
                roles[node.func] = "invoked"
        if operations and isinstance(node, (ast.Name, ast.Attribute, ast.Call)):
            uses.append((scope, node))
            if isinstance(node, ast.Attribute):
                roles[node.value] = "receiver"
        for child in ast.iter_child_nodes(node):
            visit(child, scope)

    try:
        tree = ast.parse(source)
        imports(tree, module)
        if check_helpers or operations:
            visit(tree, module)
    except RecursionError as exc:
        raise ValueError("Python source is too deeply nested to check") from exc
    # A name bound later in a function is local throughout its body.
    found.extend(ref for scope, call in calls if (ref := scope.helper(call)))
    if operations:
        found.extend(_operation_uses(uses, roles, operations))
    return tuple(sorted(found, key=lambda ref: ref.line))


def _operation_uses(uses, roles, operations):
    """Only a direct call through a known binding can witness ownership."""
    modules = {name.rpartition(".")[0] for name in operations}
    for scope, node in uses:
        definition = scope.definition or "<module>"
        role = roles.get(node)
        indirect = "" if role == "invoked" else "indirect use"
        if isinstance(node, ast.Call):
            if role != "receiver" and any(
                    name in LOADERS for name, _ in scope.names(node.func)):
                if (base := scope.argument(node, "name")) in modules:
                    yield Reference("call", base, definition, node.lineno, uncertain="indirect module load")
            if isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) >= 2:
                for base, why in scope.names(node.args[0]):
                    if base not in modules:
                        continue
                    member = scope.string(node.args[1])
                    if member is None:
                        yield Reference("call", base, definition, node.lineno, uncertain="dynamic attribute")
                    elif (name := base + "." + member) in operations:
                        if any(scope.lookup("getattr")):
                            why = "getattr may be shadowed"
                        yield Reference("call", name, definition, node.lineno, uncertain=why or indirect)
            continue
        if not isinstance(node.ctx, ast.Load):
            continue
        for name, why in scope.names(node):
            if name in modules and role == "assigned":
                yield Reference("call", name, definition, node.lineno, uncertain="indirect module use")
            if name in operations:
                yield Reference("call", name, definition, node.lineno, uncertain=why or indirect)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Call):
            loader = node.value
            for source, why in scope.names(loader.func):
                if source not in LOADERS:
                    continue
                base = scope.argument(loader, "name")
                if base is None and any(op.endswith("." + node.attr) for op in operations):
                    yield Reference("call", node.attr, definition, node.lineno, uncertain="dynamic module")
                elif base and (name := base + "." + node.attr) in operations:
                    yield Reference("call", name, definition, node.lineno, uncertain=why or indirect)
