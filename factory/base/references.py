"""Direct Python references. Read source as data, leaving path resolution to the tree that supplied it."""
from __future__ import annotations

import ast
from collections import defaultdict
from dataclasses import dataclass
from importlib.util import resolve_name

HELPERS = {"factory.areas.load", "factory.areas.tool"}


@dataclass(frozen=True)
class Reference:
    kind: str
    spelling: str
    definition: str
    line: int
    operation: tuple[str, ...] = ()
    uncertain: str = ""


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

    def helper(self, call):
        root, suffix = call.func, ""
        while isinstance(root, ast.Attribute):
            suffix = "." + root.attr + suffix
            root = root.value
        if not isinstance(root, ast.Name):
            return
        for source, hidden in self.lookup(root.id):
            if isinstance(source, str) and source + suffix in HELPERS:
                kind = (source + suffix).split(".")[-1]
                key = "path" if kind == "tool" else "name"
                first = call.args[0] if call.args else next((k.value for k in call.keywords if k.arg == key), None)
                spelling, words = self.string(first), []
                if kind == "tool":
                    for arg in call.args[1:]:
                        word = self.string(arg)
                        if word is None or word.startswith("-"):
                            break
                        words.append(word)
                why = f"{root.id} may be shadowed" if hidden else ("dynamic argument" if spelling is None else "")
                return Reference(kind, spelling or "", self.definition or "<module>", call.lineno, tuple(words), why)


def scan(source: bytes, package: str) -> tuple[Reference, ...]:
    """Count every spelling, including repeats. A 'from' member may be a submodule if the tree says so."""
    found, calls, definitions = [], [], {}
    module = _Scope()
    check_helpers = False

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
                check_helpers |= target in HELPERS or target in ("factory", "factory.areas")
                if target == "factory.areas.*":
                    check_helpers = True
                    for helper in HELPERS:
                        scope.bind(helper.split(".")[-1], helper)
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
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
        elif isinstance(node, ast.Attribute) and not isinstance(node.ctx, ast.Load) and node.attr in ("areas", "load", "tool"):
            root = node.value
            while isinstance(root, ast.Attribute):
                root = root.value
            if isinstance(root, ast.Name):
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
        for child in ast.iter_child_nodes(node):
            visit(child, scope)

    try:
        tree = ast.parse(source)
        imports(tree, module)
        if check_helpers:
            visit(tree, module)
    except RecursionError as exc:
        raise ValueError("Python source is too deeply nested to check") from exc
    # A name bound later in a function is local throughout its body.
    found.extend(ref for scope, call in calls if (ref := scope.helper(call)))
    return tuple(sorted(found, key=lambda ref: ref.line))
