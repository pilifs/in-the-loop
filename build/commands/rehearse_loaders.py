"""Which code loads a moved module by its file. Part of rehearse_move.py.

A file that keeps the old name puts the real module under that name in sys.modules. An import and a start follow it. Code that loads
the file itself and keeps the module it made gets only the small file with the old name, and then misses whatever it looks for there."""
import ast
from itertools import product
from pathlib import PurePosixPath
import posixpath
import re

LOADERS = {"spec_from_file_location": 1, "SourceFileLoader": 1, "load_source": 1, "run_path": 0, "exec": 0}    # the position of the path
WORDS = re.compile(r"\b(?:" + "|".join(LOADERS) + r")\b")
RESOLVER = re.compile(r"(?:factory\.operational|build\.observability)\.revision(?:\.forward)?")    # its forward() answers with the new place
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
        self.file, self.tree, self.scopes, self.values, self.calls, self.parents, self.imported = file, tree, {}, {}, {}, {}, {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                start = f"{node.module}." if isinstance(node, ast.ImportFrom) else ""
                self.imported.update({a.asname or (a.name if start else a.name.partition(".")[0]): start + (a.name if start or a.asname else a.name.partition(".")[0]) for a in node.names})
        self._walk(tree, tree)

    def called(self, node):
        """The name of what is called, by its own name where the import gives it another."""
        name = called(node)
        return self.imported.get(name, name).rpartition(".")[2] if isinstance(node.func, ast.Name) else name

    def _walk(self, node, scope):
        for child in ast.iter_child_nodes(node):
            self.scopes[child], self.parents[child] = scope, node
            if isinstance(child, (ast.Assign, ast.AnnAssign, ast.NamedExpr)) and child.value is not None:
                for target in child.targets if isinstance(child, ast.Assign) else [child.target]:
                    if isinstance(target, ast.Name):
                        self.values.setdefault((scope, target.id), []).append(child.value)
            if isinstance(child, ast.Call):
                self.calls.setdefault(called(child), []).append(child)
            self._walk(child, child if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) else scope)

    def standing(self, found, use):
        """The assignments that can still hold where the name is used. One that every way to the use passes replaces the earlier ones."""
        last, one = None, use
        while one is not None:
            above = self.parents.get(one)
            for body in (getattr(above, field, None) for field in ("body", "orelse", "finalbody")):
                if isinstance(body, list) and one in body:
                    before = [value for value in found if self.parents.get(value) in body[:body.index(one)]]
                    last = last or (before[-1] if before else None)
            one = above
        return found[found.index(last):] if last else found

    def named(self, use, scope):
        """What was assigned to this name, or given for a parameter by the calls in this file."""
        name, own = use.id, True
        while True:
            if found := self.values.get((scope, name)):
                return [(value, self.scopes[value]) for value in (self.standing(found, use) if own else found)]
            if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = [a.arg for a in (*scope.args.posonlyargs, *scope.args.args)]
                if name in params:
                    at, given = params.index(name), []
                    for call in self.calls.get(scope.name, ()):
                        place = at - (params[0] in ("self", "cls") and isinstance(call.func, ast.Attribute))
                        given += [k.value for k in call.keywords if k.arg == name] or call.args[place:place + 1]
                    default = scope.args.defaults[at - len(params):][:1] if len(params) - at <= len(scope.args.defaults) else []
                    return [(value, self.scopes[value]) for value in (*given, *default)]
            if scope not in self.scopes:
                return []
            scope, own = self.scopes[scope], False    # a function runs later, so any of them can hold by then

    def helper(self, value, scope):
        """(function, its parameter and position) if the path comes from whoever calls this function."""
        for one in ast.walk(value):
            if isinstance(one, ast.Name) and isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)) and not self.values.get((scope, one.id)):
                params = [a.arg for a in (*scope.args.posonlyargs, *scope.args.args)]
                if one.id in params:
                    return scope.name, one.id, params.index(one.id) - (params[0] in ("self", "cls"))
        return None

    def calls_of(self, module, name):
        """The calls of a function of another module, by an import or by a variable that has the module's name."""
        for call in self.calls.get(name, ()):
            owner = call.func.value if isinstance(call.func, ast.Attribute) else None
            if isinstance(owner, ast.Name) and self.imported.get(owner.id, owner.id).rpartition(".")[2] == module:
                yield call
            elif owner is None and self.imported.get(name, "").endswith(f"{module}.{name}"):
                yield call

    def of(self, node, scope, seen=()):
        if isinstance(node, ast.Constant):
            return {node.value} if isinstance(node.value, str) else {UNSEEN}
        if node in seen or len(seen) > 40:
            return {UNSEEN}
        seen = (*seen, node)
        if isinstance(node, ast.Name):
            if node.id == "__file__":
                return {self.file}
            return set().union(*(self.of(value, where, seen) for value, where in self.named(node, scope))) or {UNSEEN}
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
    """Every place in a module that loads another by its file: (line, the paths it can take, whether it takes the real module afterwards,
    the function that gets the path from its callers)."""
    paths, found = Paths(ast.parse(code), file), []
    for node in ast.walk(paths.tree):
        if not isinstance(node, ast.Call) or (name := paths.called(node)) not in LOADERS:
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
        found.append((node.lineno, sorted(where), bool(given) and all(resolved(value, scope, paths) for value in given) or takes(node, scope, paths),
                      next((h for value in given if (h := paths.helper(value, scope))), None)))
    return sorted(found, key=lambda row: row[:2])


def handed(files, helper, at):
    """What the other modules give to a function that loads a file: {path: [where]}."""
    (name, parameter, place), module, found = helper, PurePosixPath(at).stem, {}
    for file, code in files.items():
        if file == at or name not in code or module not in code or skipped(file, code):
            continue
        paths = Paths(ast.parse(code), file)
        for call in paths.calls_of(module, name):
            for value in [k.value for k in call.keywords if k.arg == parameter] or call.args[place:place + 1]:
                for path in paths.of(value, paths.scopes[call]):
                    found.setdefault(path, []).append(f"{file} line {call.lineno}")
    return found


def skipped(file, code):
    return code.startswith('"""Moved to ') or file.startswith(RECORDS) or "/test_" in "/" + file


def resolved(node, scope, paths, seen=()):
    """Whether this path has gone through revision.forward, whatever way the name got its value."""
    if node in seen:
        return False
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):    # forward(path) or path
        return resolved(node.values[0], scope, paths, (*seen, node))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):    # the place of a file comes last in a path
        return resolved(node.right, scope, paths, (*seen, node))
    if isinstance(node, ast.Name):
        values = paths.named(node, scope)
        return bool(values) and all(resolved(value, where, paths, (*seen, node)) for value, where in values)
    if not isinstance(node, ast.Call):
        return False
    if called(node) in ("str", "Path", "fspath") and len(node.args) == 1:
        return resolved(node.args[0], scope, paths, (*seen, node))
    origin = node.func if isinstance(node.func, ast.Name) else node.func.value if isinstance(node.func, ast.Attribute) and node.func.attr == "forward" else None
    source = paths.imported.get(origin.id, "") if isinstance(origin, ast.Name) else ""
    return bool(RESOLVER.fullmatch(source)) and source.endswith(".forward") == isinstance(node.func, ast.Name)


def takes(load, scope, paths):
    """Whether only the real module leaves this place. The code has to fetch it from sys.modules by the very name that it loaded the file
    under, after the load, and it may not use the module that it made itself. Anything else counts as the old name."""
    def position(node):
        return node.lineno, node.col_offset

    def inside(node, others):
        while node is not None and node not in others:
            node = paths.parents.get(node)
        return node is not None

    def assigned(value):
        up = paths.parents.get(value)
        return {t.id for t in up.targets if isinstance(t, ast.Name)} if isinstance(up, ast.Assign) and up.value is value else set()

    nodes, name = [n for n in ast.walk(scope) if hasattr(n, "lineno")], next((k.value for k in load.keywords if k.arg in ("name", "fullname")), load.args[0] if load.args else None)
    if name is None or paths.called(load) in ("exec", "run_path", "load_source"):
        return False
    specs, end = assigned(load), (load.end_lineno, load.end_col_offset)
    runs = [n for n in nodes if isinstance(n, ast.Call) and called(n) in ("exec_module", "load_module") and position(n) >= position(load)
            and (inside(load, {n}) or any(isinstance(i, ast.Name) and i.id in specs for i in ast.walk(n.func)))]
    if not runs:
        return False
    run = min(runs, key=position)
    end = run.end_lineno, run.end_col_offset
    made = {n.id for n in run.args[:1] if isinstance(n, ast.Name)} | assigned(run)

    def same(key):
        return (ast.dump(key) == ast.dump(name) or isinstance(key, ast.Attribute) and isinstance(key.value, ast.Name)
                and (key.attr == "name" and key.value.id in specs or key.attr == "__name__" and key.value.id in made))

    def table(node):
        return isinstance(node, ast.Attribute) and node.attr == "modules" and isinstance(node.value, ast.Name) and node.value.id == "sys"

    fetched = {n for n in nodes if position(n) >= end and not isinstance(paths.parents.get(n), ast.Expr) and (
        isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load) and table(n.value) and same(n.slice)
        or isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop") and table(n.func.value) and n.args and same(n.args[0]))}
    if not fetched:
        return False
    for one in (n for n in nodes if isinstance(n, ast.Name) and n.id in made and isinstance(n.ctx, ast.Load) and not inside(n, {run} | fetched)):
        up = paths.parents.get(one)
        if paths.scopes[one] is scope and position(one) < position(load):
            continue    # whatever stood there before the load
        if paths.scopes[one] is scope and position(one) < end:
            if isinstance(up, ast.Attribute) or isinstance(up, ast.Assign) and all(isinstance(t, ast.Subscript) and table(t.value) for t in up.targets):
                continue    # it prepares the module that it made, or puts it into sys.modules for the load
            return False
        # Afterwards the name has to stand for the real module, on every way that leads here from the load.
        if not any(one.id in assigned(n) and inside(run, {paths.parents.get(paths.parents[n])}) and (paths.scopes[one] is not scope or position(one) > position(n)) for n in fetched):
            return False
    return True


def texts(nodes, paths, scope, depth=0):
    """The files whose text goes into an exec, where the same file shows it."""
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Call) and called(inner) in ("read_text", "read_bytes", "open") and (isinstance(inner.func, ast.Attribute) or inner.args):
                owner = inner.func.value if isinstance(inner.func, ast.Attribute) else None
                module = isinstance(owner, ast.Name) and owner.id in paths.imported and not paths.named(owner, scope)    # io.open(path), not path.open("r")
                yield owner if owner is not None and not module else inner.args[0] if inner.args else inner
            elif isinstance(inner, ast.Name) and depth < 4:
                yield from texts([value for value, _ in paths.named(inner, scope)], paths, scope, depth + 1)


def about(path, moved, files=()):
    """(the moved files that this path names, whether the text shows its folder). None if not even the file's name is there."""
    if not path.startswith(UNSEEN):
        path = posixpath.normpath(path) if path else path
        if path in moved:
            return [path], True
        if UNSEEN in path:
            return None
        # Written out from the root of the disk or from the folder of the start. It can mean another checkout.
        if path in files or path in moved.values() or any(path.endswith("/" + new) for new in moved.values()):
            return [], True
        return [old for old in moved if (path.endswith("/" + old) if path.startswith("/") else old.endswith("/" + path))], False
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
        if not WORDS.search(code) or skipped(file, code):
            continue
        for line, where, taken, helper in loads(file, code):
            places = [(path, f"{file} line {line}") for path in where]
            if helper and (others := handed(files, helper, file)):
                places = [(path, at) for path, at in places if path != UNSEEN] + [(path, f"{one}, through {file} line {line}") for path, all_ in others.items() for one in all_]
            for at in dict.fromkeys(at for _, at in places):
                answers = [about(path, moved, files) for path, its in places if its == at]
                for old in sorted({old for answer in answers if answer for old in answer[0]}):
                    sure = any(answer and old in answer[0] and answer[1] for answer in answers)
                    (good if taken else bad).append(f"{at} (it loads {old} by its file{'' if sure else ', if it means this folder'})")
                if None in answers and not any(answer and answer[0] for answer in answers):
                    unseen.append(at)
    return bad, good, unseen
