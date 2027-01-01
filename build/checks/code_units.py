"""The parts a Python file consists of, and which parts of the code a changed part concerns.

A file's units are its functions, methods, constants, imported names, each class without its methods, and what else
the file does when it is loaded. A test's record says which functions ran (test_uses/sitecustomize.py). It can't say
which constants they read, so those links come from the text: a changed constant, class or import concerns every unit
that mentions it, also through other constants, classes and imports. It stops at a function, because the record says
whether that ran.

Where the text leaves open what is meant, more is taken to be concerned rather than less. Comments, layout and the order
of neighbouring functions don't count. The order of other statements does, since loading the file can depend on it.
"""
import ast
import builtins
from collections import defaultdict
import functools
import hashlib
import re
import unittest

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
VALUES = {"class", "const", "import"}  # what no record of running code shows
LOAD, IMPORTS, SCRIPT = "<load>", "<imports>", "<script>"  # other top-level statements, import lines, `if __name__ == ...`
DOCS = "<docs>"  # the docstrings of functions and classes, for the few places that show them
FORMAT = 28  # Older records let tests that start the same command check for each other. One can ignore what fails another.
DOTTED = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
BY_NAME = {"object", "multiple", "getattr", "setattr", "hasattr", "delattr"}  # patch.object(x, "name"), getattr(x, "name")


def _digest(*parts):
    return hashlib.blake2b("\0".join(parts).encode(errors="replace"), digest_size=8).hexdigest()


def _take_docs(tree):
    """Move class and function help out of the code, keeping who it belongs to and empty strings."""
    docs, todo = [], [(tree, ())]
    while todo:
        node, owner = todo.pop()
        if isinstance(node, (ast.ClassDef, *FUNCTIONS)):
            owner = (*owner, node.name)
        if isinstance(node, (ast.Module, ast.ClassDef, *FUNCTIONS)):
            if (text := ast.get_docstring(node, clean=False)) is not None:
                if owner:
                    docs.append((owner, text))
                node.body = node.body[1:] or [ast.Pass()]
        todo.extend((child, owner) for child in ast.iter_child_nodes(node))
    return repr(sorted(docs, key=lambda item: item[0]))


def _target(node, alias):
    """What one name of an import statement stands for: `a.b` for the module, `a.b:c` for c taken from it."""
    if isinstance(node, ast.Import):
        return (alias.asname or alias.name.split(".")[0]), (alias.name if alias.asname else alias.name.split(".")[0])
    return (alias.asname or alias.name), "." * node.level + (node.module or "") + ":" + alias.name


def _chain(node):
    """(`a.b.c` for that expression, its root name's node). The root is `?` when it isn't a plain name."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    root = node if isinstance(node, ast.Name) else None
    return ".".join([root.id if root else "?", *reversed(parts)]), root


def _local_bindings(function):
    """Bindings of this function. A nested scope cannot hide a global read by the outer function."""
    todo = [function.args, *function.body]
    while todo:
        node = todo.pop()
        if isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda, ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp)):
            continue
        if isinstance(node, ast.arg):
            yield node.arg
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            yield node.id
        todo.extend(ast.iter_child_nodes(node))


def _mentions(nodes):
    """What some code mentions: free names, those used as they are, attribute chains, strings that can be names, its
    own imports, and Python files it names."""
    names, plain, bound, kept, chains, strings, imports, files = set(), set(), set(), set(), set(), set(), {}, set()
    inner = set()  # nodes that are part of a longer chain
    for top in nodes:
        if isinstance(top, FUNCTIONS):
            bound.update(_local_bindings(top))
            # An argument and its default can have the same name in different scopes.
            for expr in (*top.decorator_list, top.args, top.returns):
                if expr is not None:
                    kept.update(n.id for n in ast.walk(expr) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load))
    for node in (n for top in nodes for n in ast.walk(top)):  # outer nodes come first
        if isinstance(node, ast.Attribute) and id(node) not in inner:
            chain, root = _chain(node)
            chains.add(chain)
            while isinstance(node, ast.Attribute):
                node = node.value
                inner.add(id(node))
        elif isinstance(node, ast.Call) and node.args and (getattr(node.func, "attr", None) or getattr(node.func, "id", None)) in BY_NAME:
            chain, root = _chain(node.args[0])
            given = [a.value for a in node.args[1:2] if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            given += [k.arg for k in node.keywords if k.arg] if getattr(node.func, "attr", None) == "multiple" else []
            if root and given:
                chains.update(f"{chain}.{name}" for name in given)
                inner.add(id(root))
        elif isinstance(node, ast.Global):
            kept.update(node.names)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.update(_target(node, alias) for alias in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value.endswith(".py") and len(node.value) < 200 and "\n" not in node.value:
                files.add(node.value)
            elif len(node.value) < 100 and DOTTED.fullmatch(node.value):
                strings.add(node.value)
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Store):
            names.add(node.id)
            if id(node) not in inner:
                plain.add(node.id)
    # A function's own variable hides a global of that name. Constants in capitals count all the same.
    local = {n for n in bound - kept if not n[:1].isupper()} if all(isinstance(n, FUNCTIONS) for n in nodes) else set()
    return {"names": sorted(names - local), "plain": sorted(plain - local), "chains": sorted(chains),
            "strings": sorted(strings), "imports": imports, "files": sorted(files)}


def _statements(nodes):
    """Statements and those inside a top-level if, try, with or for, but not inside a function or a class."""
    for node in nodes:
        yield node
        if not isinstance(node, (ast.ClassDef, *FUNCTIONS)):
            for field in ("body", "orelse", "finalbody"):
                yield from _statements(getattr(node, field, None) or ())
            for part in (*(getattr(node, "handlers", None) or ()), *(getattr(node, "cases", None) or ())):
                yield from _statements(part.body)


def units(text):
    """{name: {kind, digest, lines, what it mentions}} of a Python file, or None if it doesn't parse.

    A method is `Class.method`. A name bound twice is one unit with both texts."""
    try:
        tree = ast.parse(text)
        doc = ast.get_docstring(tree, clean=False)  # many scripts print it as their help
        docs = _take_docs(tree)
    except (SyntaxError, ValueError, RecursionError):
        return None
    found, loose, script, lines, order = {}, [], [], [], []

    def add(name, kind, nodes, text=None, **more):
        if "." not in name and not name.startswith("<"):
            order.append(name)
        unit = {"kind": kind, "digest": _digest(text or "\0".join(ast.dump(n) for n in nodes)), "lines": [], **_mentions(nodes), **more}
        if old := found.get(name):
            for key in ("names", "plain", "chains", "strings", "files"):
                unit[key] = sorted({*old[key], *unit[key]})
            unit.update(kind=kind if kind == old["kind"] else "const", digest=_digest(old["digest"], unit["digest"]),
                        imports={**old["imports"], **unit["imports"]}, lines=old["lines"] + unit["lines"])
        found[name] = unit

    def span(node):
        return [[min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", ()))]), node.end_lineno]]

    def function(name, node):
        eager = bool(node.decorator_list or node.args.defaults or any(node.args.kw_defaults) or name in found)
        add(name, "def", [node], lines=span(node), eager=eager)

    def bind(node):
        """Add the units a statement makes. False: it makes none by itself."""
        if isinstance(node, FUNCTIONS):
            function(node.name, node)
        elif isinstance(node, ast.ClassDef):
            own = [*node.bases, *node.keywords, *getattr(node, "type_params", ()), *node.decorator_list]
            body = []
            for part in node.body:
                if isinstance(part, FUNCTIONS):
                    method = f"{node.name}.{part.name}"
                    body.append(method)
                    function(method, part)
                else:
                    body.append(LOAD)
                    own.append(part)
            add(node.name, "class", own, node.name + "\0".join(ast.dump(n) for n in own), lines=span(node),
                bases=sorted(_chain(b)[0] for b in node.bases), order=body)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            lines.append(ast.dump(node))
            for alias in node.names:
                name, target = _target(node, alias)
                add(name, "import", [], target, lines=span(node), target=target)
        else:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
            if not targets or not all(isinstance(t, ast.Name) for t in targets):
                return False
            for target in targets:
                add(target.id, "const", [node], lines=span(node))
        return True

    if doc is not None:
        add("__doc__", "const", [], doc)
    for top in tree.body:
        if not bind(top):
            if isinstance(top, ast.If) and "'__name__'" in ast.dump(top.test):
                script.append(top)
                order.append(SCRIPT)
            else:
                loose.append(top)
                order.append(LOAD)
            for node in list(_statements([top]))[1:]:
                bind(node)
            for node in ast.walk(top):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id not in found:
                    add(node.id, "const", [top], lines=span(top))
    add(LOAD, "load", loose, order=order)
    add(SCRIPT, "load", script)
    add(IMPORTS, "load", [], "\n".join(sorted(lines)))
    add(DOCS, "load", [], docs)
    return found


def difference(old, new):
    """{unit: "new", "gone" or "changed"} between two answers of `units`."""
    common = old.keys() & new.keys()
    changed = {name for name in common if (old[name]["kind"], old[name]["digest"]) != (new[name]["kind"], new[name]["digest"])}

    def order(unit):
        # Moving plain functions past each other is harmless. Defaults, decorators, imports
        # and class bodies execute as the module loads and can depend on earlier bindings.
        # A name can be bound more than once, with statements that use it in between.
        positions, step = defaultdict(list), 0
        for name in unit["order"]:
            if name not in common or name == SCRIPT and SCRIPT in changed:
                continue
            positions[name].append(step)
            if any(u["kind"] != "def" or u.get("eager") for u in (old[name], new[name])):
                step += 1
        return positions

    for name in common - changed:
        if (name == LOAD or old[name]["kind"] == "class") and order(old[name]) != order(new[name]):
            changed.add(name)
    return {**dict.fromkeys(new.keys() - old.keys(), "new"), **dict.fromkeys(old.keys() - new.keys(), "gone"), **dict.fromkeys(changed, "changed")}


class Code:
    """The units of many files, and what a change to one of them concerns."""

    def __init__(self, files):
        self.files = {path: found for path, found in files.items() if found}
        self.stems = defaultdict(list)
        for path in self.files:
            self.stems[self._module(path)].append(path)
        self.resolved = functools.cache(self._resolved)
        self.importing = functools.cache(self.importing)
        self.links = defaultdict(set)  # (file, name) -> the units that mention it
        self.anywhere = defaultdict(set)  # x.NAME, where the text doesn't say what x is -> the units
        self.words = {}  # every word of a file's code
        for path, found in self.files.items():
            self.words[path] = {word for unit in found.values()
                                for text in (*unit["chains"], *unit["strings"], *unit["imports"].values(), unit.get("target", ""),
                                             *unit["names"], *(f.rsplit("/", 1)[-1][:-3] for f in unit["files"]))
                                for word in re.split(r"[.:]", text)}
        for path, found in self.files.items():
            for name, unit in found.items():
                self._link(path, name, unit)

    @staticmethod
    def _module(path):
        parts = path[:-3].split("/")
        return parts[-2] if parts[-1] == "__init__" and len(parts) > 1 else parts[-1]

    def _resolved(self, path, module):
        """The files that a module name means in the file PATH. Beside it first, then anywhere."""
        level = len(module) - len(module.lstrip("."))
        parts = [p for p in module.split(".") if p]
        folder = path.split("/")[:-1]
        if level:
            folder = folder[:len(folder) - level + 1]
        elif not parts:
            return []
        beside = "/".join([*folder, *parts])
        found = [f for f in (beside + ".py", beside + "/__init__.py") if f in self.files]
        if found or level:
            return found
        tail = "/" + "/".join(parts)
        return [f for f in self.stems.get(parts[-1], ()) if ("/" + f).endswith((tail + ".py", tail + "/__init__.py"))]

    def _named(self, file):
        """The files that a string ending in .py means."""
        tail = "/".join(p for p in file.split("/") if p not in ("", ".", ".."))
        return [f for f in self.stems.get(tail.rsplit("/", 1)[-1][:-3], ()) if ("/" + f).endswith("/" + tail)]

    def _imported(self, path, target):
        """What an import in the file PATH stands for: (files, the name taken from them or None)."""
        module, _, name = target.partition(":")
        if name:  # c of `from a.b import c`: a module of the package a.b, or something that a.b defines
            inner = self.resolved(path, module + ("" if not module or module.endswith(".") else ".") + name)
            if inner:
                return inner, None
        return self.resolved(path, module), name or None

    def _follow(self, path, target, rest, who, seen=()):
        """Link WHO to TARGET, an import in the file PATH, with the attributes REST after it. False: not ours."""
        files, name = self._imported(path, target)
        # A namespace package has no __init__.py. Resolve the dotted submodule itself.
        if not files and not name and rest:
            return self._follow(path, target + "." + rest[0], rest[1:], who, seen)
        for file in files:
            self._attribute(file, [name, *rest] if name else rest, who, seen)
        return bool(files)

    def _attribute(self, file, rest, who, seen=()):
        if not rest:  # the module itself is handed on, so whoever gets it can read anything in it
            self.links[file, "*"].add(who)
            return
        self.links[file, rest[0]].add(who)
        unit = self.files[file].get(rest[0])
        if unit and unit["kind"] == "import" and (file, rest[0]) not in seen:
            self._follow(file, unit["target"], rest[1:], who, (*seen, (file, rest[0])))
        elif not unit and file.endswith("/__init__.py"):
            for inner in self.resolved(file, "." + rest[0]):
                self._attribute(inner, rest[1:], who, seen)

    def _link(self, path, name, unit):
        found, own, who = self.files[path], unit["imports"], (path, name)
        if unit["kind"] == "import":
            if ":" in unit["target"]:
                self._follow(path, unit["target"], [], who)
            return
        imported = lambda alias: own.get(alias) or found.get(alias, {}).get("target")
        for mentioned in unit["names"]:
            if mentioned != name and mentioned not in own:
                self.links[path, mentioned].add(who)
        for alias in {*unit["plain"], *own}:
            if target := imported(alias):
                self._follow(path, target, [], who)
        if "globals" in unit["names"] or "sys.modules" in unit["chains"] and "__name__" in unit["names"]:
            self.links[path, "*"].add(who)
        for chain in unit["chains"]:
            root, *rest = chain.split(".")
            if "__doc__" in rest:
                self.anywhere["__doc__"].add(who)
            if target := imported(root):
                self._follow(path, target, rest, who)
                continue  # an import that isn't ours concerns nothing here
            loaded = [f for file in found.get(root, {}).get("files", ()) for f in self._named(file)]
            for file in loaded:  # batch = load("batch", HERE / "batch.py")
                self._attribute(file, rest, who)
            if not loaded:
                for word in rest:
                    self.anywhere[word].add(who)
        for text in unit["strings"]:  # patch("module.name"), or a name on its own
            root, *rest = text.split(".")
            for file in self.stems.get(root, ()) if rest else ():
                self._attribute(file, rest, who)
            self.anywhere[text.rpartition(".")[2]].add(who)
        if "." in name:  # a method and the class around it
            self.links[path, name.partition(".")[0]].add(who)

    def concerned(self, path, changes):
        """The units that changes in the file PATH concern, those changed included. CHANGES is a `difference`."""
        seen, todo = set(), []

        def reach(unit):
            if unit not in seen:
                seen.add(unit)
                todo.append(unit)

        for name, how in changes.items():
            if name == DOCS:
                for who in self.anywhere.get("__doc__", ()):
                    reach(who)
            if name in (LOAD, SCRIPT, IMPORTS, DOCS):
                continue
            kind = self.files.get(path, {}).get(name, {}).get("kind")
            seen.add((path, name))
            holder, _, method = name.rpartition(".")
            if holder and how != "changed" and self._overrides(path, holder, method):
                reach((path, holder))
            if holder or how == "changed" and kind == "def":
                continue
            for who in self._mentioning(path, name, how, kind):
                reach(who)
        while todo:
            file, name = todo.pop()
            kind = self.files.get(file, {}).get(name, {}).get("kind")
            if name == "*":  # from module import *
                for unit in self.files[file]:
                    reach((file, unit))
            elif kind in VALUES:
                for who in self._mentioning(file, name, "changed", kind):
                    reach(who)
        return seen

    def importing(self, path):
        """The functions that import a file or name it. It is gone, so only its name can say which."""
        module, file = self._module(path), path.rpartition("/")[2]
        return {(where, name) for where, found in self.files.items() for name, unit in found.items() if unit["kind"] == "def"
                and (any(module in re.split(r"[.:]", target) for target in unit["imports"].values())
                     or any(text.rpartition("/")[2] == file for text in unit["files"]))}

    def _mentioning(self, path, name, how, kind):
        yield from self.links.get((path, name), ())
        if kind != "import":
            yield from self.links.get((path, "*"), ())
        for who in self.anywhere.get(name, ()):
            # x can be a module handed on. Names in lower case are too common to count, unless the file that mentions
            # one also mentions the module.
            if name[:1].isupper() and how != "new" or kind != "import" and self._module(path) in self.words[who[0]]:
                yield who

    def _overrides(self, path, holder, method, seen=()):
        """Whether a method that is new or gone can replace, or uncover, one of a base class."""
        if method.startswith("test"):
            return False
        if method.startswith("__"):
            return True
        for chain in self.files.get(path, {}).get(holder, {}).get("bases", ()):
            root, *rest = chain.split(".")
            last = rest[-1] if rest else root
            unit = self.files[path].get(root, {})
            if unit.get("kind") == "class":
                bases = [(path, root)]
            elif "target" in unit:
                files, name = self._imported(path, unit["target"])
                bases = [(f, name or last) for f in files if (name or last) in self.files[f]]
            else:
                bases = []
            for base in bases:
                if f"{base[1]}.{method}" in self.files[base[0]] or base not in seen and self._overrides(*base, method, (*seen, base)):
                    return True
            if not bases and hasattr(getattr(unittest, last, None) or getattr(builtins, last, None) or _Any, method):
                return True
        return False


class _Any:
    """A base class that is neither ours nor well known: it may have any method."""
    def __getattr__(self, name):
        return True


_Any = _Any()
