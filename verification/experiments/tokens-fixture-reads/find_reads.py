"""Compare likely fixture reads with singleton file selection. Never import the readers."""

import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys


READERS = ("factory/test_pair_briefing_provider.py", "factory/test_pairs_briefing.py",
           "engine/python/test_inference.py")
INPUTS = ("factory/contracts/pairs_briefing_v1/examples/01-briefing.json",
          "briefs/artifacts/getintheloop-discovery-north-star/cases.json")


def value(node, names):
    """Interpret just path roots, relative joins and string concatenation."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp):
        left, right = value(node.left, names), value(node.right, names)
        if isinstance(node.op, ast.Add) and isinstance(left, str) and isinstance(right, str):
            return left + right
        if isinstance(node.op, ast.Div) and isinstance(left, PurePosixPath) and isinstance(right, str):
            if right and not right.startswith("/") and ".." not in PurePosixPath(right).parts:
                return left / right
        return None
    return names.get(ast.unparse(node))


def bindings(root, file, tree):
    """Follow two known imports only after checking their definitions as data."""
    location = PurePosixPath(file)
    names = {"Path(__file__).resolve().parent": location.parent}
    names.update({f"Path(__file__).resolve().parents[{i}]": path for i, path in enumerate(location.parents)})
    imports = {ast.unparse(t) for t in tree.body if isinstance(t, ast.ImportFrom)}
    for statement, path, assignment, name, directory in (
        ("from factory import ROOT", "factory/__init__.py",
         "ROOT = Path(__file__).resolve().parents[1]", "ROOT", PurePosixPath(".")),
        ("from factory.contracts.pairs_briefing_v1 import check as wire",
         "factory/contracts/pairs_briefing_v1/check.py", "HERE = Path(__file__).resolve().parent",
         "wire.HERE", PurePosixPath("factory/contracts/pairs_briefing_v1")),
    ):
        if statement in imports:
            module = ast.parse((root / path).read_bytes())
            if any(isinstance(t, ast.Assign) and ast.unparse(t) == assignment for t in module.body):
                names[name] = directory
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            names[node.targets[0].id] = value(node.value, names)
    return names


def reads(root, file):
    tree = ast.parse((root / file).read_bytes())
    names = bindings(root, file, tree)
    calls = {n.func: n for n in ast.walk(tree) if isinstance(n, ast.Call)}
    uses = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)]
    helpers = {}
    for fn in tree.body:
        if (isinstance(fn, ast.FunctionDef) and len(fn.args.args) == 1
                and len(fn.body) == 1 and isinstance(fn.body[0], ast.Return)):
            for expr in ast.walk(fn.body[0]):
                helpers[expr] = fn

    found, unknown = {}, []

    def record(path, site, call):
        if isinstance(path, PurePosixPath):
            found.setdefault(str(path), []).append(dict(read=site, call=call))
        else:
            unknown.append(dict(read=site, call=call))

    for read in calls.values():
        if not isinstance(read.func, ast.Attribute) or read.func.attr not in ("read_bytes", "read_text"):
            continue
        target = read.func.value
        if read not in helpers:
            record(value(target, names), read.lineno, None)
            continue
        fn = helpers[read]
        for use in uses:
            if use.id != fn.name:
                continue
            call = calls.get(use)
            if call is None or len(call.args) != 1 or call.keywords:
                record(None, read.lineno, use.lineno)
                continue
            env = {**names, fn.args.args[0].arg: value(call.args[0], names)}
            record(value(target, env), read.lineno, call.lineno)
    for sites in [*found.values(), unknown]:
        sites.sort(key=lambda s: (s["read"], s["call"] or 0))
    return found, unknown


def compare(root, files, inputs, select):
    evidence = {file: reads(root, file) for file in files}
    changes = {}
    for path in inputs:
        rust, selected = select(path)
        sites = {file: paths[path] for file, (paths, _) in evidence.items() if path in paths}
        fixture = root / path
        digest = hashlib.sha256(fixture.read_bytes()).hexdigest() if fixture.is_file() else None
        changes[path] = dict(sha256=digest, reads=sites, selected=selected, rust=rust,
                             review=[file for file in sites if file not in selected])
    return dict(changes=changes, unknown={file: unknown for file, (_, unknown) in evidence.items() if unknown})


def main():
    root = Path.cwd()
    sys.path.insert(0, str(root / "lib/tools"))
    import test_costs as selector

    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "diff", "--quiet", rev, "--", "*.py", selector.INVENTORY_PATH, *INPUTS], check=True)
    extras = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "--", "*.py"])
    if extras:
        raise SystemExit("use a clean tree without untracked Python modules")
    doc = json.loads((root / selector.INVENTORY_PATH).read_bytes())
    report = compare(root, READERS, INPUTS, lambda path: selector.changed_selection(root, doc, [path]))
    print(json.dumps(dict(revision=rev, **report), indent=2))


if __name__ == "__main__":
    main()
