"""Which code loads a moved module by its file. Part of rehearse_move.py.

A file that keeps the old name puts the real module under that name in sys.modules. An import and a start follow it. Code that loads
the file itself and keeps the module it made gets only the small file with the old name, and then misses whatever it looks for there."""
import ast
from itertools import product
from pathlib import PurePosixPath
import re

LOADERS = {"spec_from_file_location": 1, "SourceFileLoader": 1, "run_path": 0, "exec": 0}    # the position of the path
WORDS = re.compile(r"\b(?:" + "|".join(LOADERS) + r")\(")
KEYWORDS = {"location", "path", "path_name"}
SAME = {"resolve", "absolute", "as_posix", "expanduser", "__str__"}
RECORDS = ("verification/projects/", "verification/results/", "verification/experiments/", "examples/", "replays/", "briefs/", "lib/benchmark/",
           "llm-dlc/traces/", "llm-dlc/loops/")
UNSEEN = "*"    # a part of a path that the text doesn't show


def called(node):
    return node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""


class Paths:
    """The paths that an expression can stand for, as far as its own file shows it."""
    def __init__(self, tree, file):
        self.file, self.scopes, self.values, self.calls = file, {}, {}, {}
        self._walk(tree, tree)

    def _walk(self, node, scope):
        for child in ast.iter_child_nodes(node):
            self.scopes[child] = scope
            if isinstance(child, (ast.Assign, ast.AnnAssign, ast.NamedExpr)) and child.value is not None:
                for target in child.targets if isinstance(child, ast.Assign) else [child.target]:
                    if isinstance(target, ast.Name):
                        self.values.setdefault((scope, target.id), []).append(child.value)
            if isinstance(child, ast.Call):
                self.calls.setdefault(called(child), []).append(child)
            self._walk(child, child if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) else scope)

    def named(self, name, scope, seen):
        """What was assigned to a name, or given for a parameter by the calls in this file."""
        while True:
            if found := self.values.get((scope, name)):
                return [(value, self.scopes[value]) for value in found]
            if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = [a.arg for a in (*scope.args.posonlyargs, *scope.args.args)]
                if name in params:
                    at, given = params.index(name), []
                    for call in self.calls.get(scope.name, ()):
                        place = at - (params[0] in ("self", "cls") and isinstance(call.func, ast.Attribute))
                        given += [k.value for k in call.keywords if k.arg == name] or call.args[place:place + 1]
                    return [(value, self.scopes[value]) for value in given]
            if scope not in self.scopes:
                return []
            scope = self.scopes[scope]

    def of(self, node, scope, seen=()):
        if isinstance(node, ast.Constant):
            return {node.value} if isinstance(node.value, str) else {UNSEEN}
        if node in seen or len(seen) > 40:
            return {UNSEEN}
        seen = (*seen, node)
        if isinstance(node, ast.Name):
            if node.id == "__file__":
                return {self.file}
            return set().union(*(self.of(value, where, seen) for value, where in self.named(node.id, scope, seen))) or {UNSEEN}
        if isinstance(node, ast.JoinedStr):
            return self.joined([self.of(v.value if isinstance(v, ast.FormattedValue) else v, scope, seen) for v in node.values], "")
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.Add)):
            return self.joined([self.of(node.left, scope, seen), self.of(node.right, scope, seen)], "/" if isinstance(node.op, ast.Div) else "")
        if isinstance(node, (ast.BoolOp, ast.IfExp, ast.NamedExpr)):
            return set().union(*(self.of(v, scope, seen) for v in (node.values if isinstance(node, ast.BoolOp) else [node.value] if isinstance(node, ast.NamedExpr) else [node.body, node.orelse])))
        if isinstance(node, ast.Attribute) and node.attr == "parent":
            return {self.above(path, 1) for path in self.of(node.value, scope, seen)}
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "parents" and isinstance(node.slice, ast.Constant):
            return {self.above(path, node.slice.value + 1) for path in self.of(node.value.value, scope, seen)}
        if isinstance(node, ast.Call):
            name, inner = called(node), node.func.value if isinstance(node.func, ast.Attribute) else None
            if name in SAME and inner is not None:
                return self.of(inner, scope, seen)
            if name == "with_name" and node.args:
                return self.joined([{self.above(path, 1) for path in self.of(inner, scope, seen)}, self.of(node.args[0], scope, seen)], "/")
            if name in ("joinpath", "join") and node.args:
                return self.joined([*([self.of(inner, scope, seen)] if name == "joinpath" else []), *(self.of(a, scope, seen) for a in node.args)], "/")
            if name in ("Path", "PurePath", "str", "fspath") and node.args:
                return self.joined([self.of(a, scope, seen) for a in node.args], "/")
        return {UNSEEN}

    @staticmethod
    def above(path, steps):
        """The folder STEPS above. The checkout's own root is the empty path."""
        if path.startswith(UNSEEN):
            return UNSEEN
        for _ in range(steps):
            path = str(PurePosixPath(path).parent)
        return "" if path == "." else path

    @staticmethod
    def joined(parts, between):
        found = set()
        for some in product(*(sorted(part)[:8] for part in parts)):
            text = ""
            for one in some:
                text = f"{text}{between}{one}" if between and text and not one.startswith("/") else text + one if not between or not text else one
            found.add(re.sub(r"\*+", UNSEEN, text))
        return found or {UNSEEN}


def production(root):
    """The code of a tree that runs for somebody: no tests, records, finished experiments or old names."""
    return {name: path.read_text() for path in sorted(root.rglob("*.py")) if path.is_file() and not (name := path.relative_to(root).as_posix()).startswith(RECORDS)
            and not path.name.startswith("test_")}


def loads(file, code):
    """Every place in a module that loads another by its file: (line, the paths it can take, whether it takes the real module afterwards)."""
    tree = ast.parse(code)
    paths, found = Paths(tree, file), []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or (name := called(node)) not in LOADERS:
            continue
        if name == "exec" and not isinstance(node.func, ast.Name) or name == "run_path" and any(
                k.arg == "run_name" and isinstance(k.value, ast.Constant) and k.value.value == "__main__" for k in node.keywords):
            continue    # a start follows the old name
        scope, at = paths.scopes[node], LOADERS[name]
        given = [k.value for k in node.keywords if k.arg in KEYWORDS] or node.args[at:at + 1]
        if name == "exec":
            given = list(texts(given, paths, scope))
            if not given:
                continue    # text that doesn't come from a file
        where = set().union(*(paths.of(value, scope) for value in given)) if given else {UNSEEN}
        block = scope if isinstance(scope, ast.AST) else tree
        run = max([n.lineno for n in ast.walk(block) if isinstance(n, ast.Call) and called(n) in ("exec_module", "load_module") and n.lineno >= node.lineno], default=node.lineno)
        taken = any(isinstance(n, ast.Attribute) and n.attr == "modules" and isinstance(n.value, ast.Name) and n.value.id == "sys" and n.lineno > run
                    and not stored(block, n) or isinstance(n, ast.Call) and called(n) == "forward" for n in ast.walk(block))    # or it looks up the new place first
        found.append((node.lineno, sorted(where), taken))
    return sorted(found)


def stored(block, node):
    """Whether this use of sys.modules only puts something there."""
    return any(isinstance(n, ast.Subscript) and n.value is node and not isinstance(n.ctx, ast.Load) for n in ast.walk(block))


def texts(nodes, paths, scope, depth=0):
    """The files whose text goes into an exec, where the same file shows it."""
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Call) and called(inner) in ("read_text", "read_bytes", "open") and (isinstance(inner.func, ast.Attribute) or inner.args):
                yield inner.func.value if isinstance(inner.func, ast.Attribute) and called(inner) != "open" else inner.args[0] if inner.args else inner.func.value
            elif isinstance(inner, ast.Name) and depth < 4:
                yield from texts([value for value, _ in paths.named(inner.id, scope, ())], paths, scope, depth + 1)


def about(path, moved):
    """(the moved files that this path names, whether the text shows its folder). None if not even the file's name is there."""
    if path in moved:
        return [path], True
    if not path.startswith(UNSEEN):
        return ([], True) if UNSEEN not in path else None
    rest = path.lstrip(UNSEEN + "/")
    if not rest or UNSEEN in rest:
        return None
    if rest in moved:
        return [rest], True
    return [old for old in moved if old.endswith("/" + rest)], False


def asked(files, moved):
    """FILES is {path: code} of the production modules after the move, MOVED {old: new}. Return three lists: who gets only the old name,
    who takes the real module, and who loads something that its text doesn't show."""
    bad, good, unseen = [], [], []
    for file, code in sorted(files.items()):
        if not WORDS.search(code) or code.startswith('"""Moved to ') or file.startswith(RECORDS) or "/test_" in "/" + file:
            continue
        for line, where, taken in loads(file, code):
            answers = [about(path, moved) for path in where]
            for old in sorted({old for answer in answers if answer for old in answer[0]}):
                sure = any(answer and old in answer[0] and answer[1] for answer in answers)
                (good if taken else bad).append(f"{file} line {line} (it loads {old} by its file{'' if sure else ', if it means this folder'})")
            if None in answers and not any(answer and answer[0] for answer in answers):
                unseen.append(f"{file} line {line}")
    return bad, good, unseen
