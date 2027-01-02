"""Resolve the small set of linked guards from source, inventory and saved inputs. No run history."""
import ast
from collections import Counter, defaultdict
from copy import copy
from functools import cached_property
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parents[2]
sys.path.extend([str(HERE), str(HERE / "llm-dlc/tools")])
from build.checks import cost_inventory, escapes
from build.checks.run_evidence import recorded_places

MARK = re.compile(r"^\s*(?:#|//) guards:\s*(.*?)\s*$")


def _base(path):
    """What a file that can hold a base class is and says now. None without one."""
    return (path.resolve(), path.read_text()) if path.is_file() else None


def _fresh(keys):
    """A copy that its reader can change."""
    return defaultdict(list, {name: [list(group) for group in groups] for name, groups in keys.items()})


def _sources(root, file, target, parsed=None):
    """The unique source declaration and the marker immediately before it or its decorators.

    PARSED keeps the answers of one run. One counts again only while this file, and each place where a base class was looked for, read
    exactly as before. A place that changed in the middle of the first reading leaves no answer behind. It holds no syntax trees. For all test files they need more memory than the landing preview has."""
    path = root / file
    if path.resolve() != root.resolve() / file or not path.is_file():
        raise ValueError(f"missing source {file}")
    text = path.read_text()
    kept = (parsed or {}).get((path, target))
    if kept and kept["text"] == text and all(_base(place) == said for place, said in kept["bases"].items()):
        return _fresh(kept["keys"]), Counter(kept["marked"])
    bases, torn = {}, []

    def look(place):
        said = _base(place)
        if bases.setdefault(place, said) != said:
            torn.append(place)    # it changed while this file was read, so the answer fits neither of its texts
        return cost_inventory._py_module_as_of(*said) if said else None

    lines = text.splitlines()
    if path.suffix == ".py":
        module = cost_inventory.PyModule(path, text)
        found = {f"{cls}.{name}" for cls, _, name, *_ in cost_inventory.python_cases(module, root, lookup=look)}
        items = [(f"{c.name}.{m.name}", min(d.lineno for d in [m, *m.decorator_list]) - 1)
                 for c in module.tree.body if isinstance(c, ast.ClassDef)
                 for m in c.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and f"{c.name}.{m.name}" in found]
    else:
        prefix = cost_inventory._module_prefix(Path(file)) if "/src/" in file else ()
        items = []
        for item in cost_inventory.rust_items(text, prefix):
            if item.get("test"):
                start = item["start"]
                for attr in reversed(item["attrs"]):
                    start = text.rfind(attr, 0, start)
                items.append((item["name"], text.count("\n", 0, start)))
    keys = defaultdict(list)
    for name, index in items:
        while index and lines[index-1].lstrip().startswith("///"):
            index -= 1
        marked = MARK.fullmatch(lines[index-1]) if index else None
        keys[f"{target}::{name}"].append(marked[1].split() if marked else [])
    marked = Counter(id_ for line in lines if (m := MARK.fullmatch(line)) for id_ in m[1].split())
    if parsed is not None and not torn:
        parsed[path, target] = dict(text=text, bases=bases, keys=_fresh(keys), marked=dict(marked))
    return keys, marked


def _saved(root, selector, guard, cache):
    from build.checks import replay
    path = root / selector
    component = path.parent.name
    if (path.parent.parent != root / "replays" or path.suffix != ".json" or path.name == "known.json"
            or path.resolve() != path or not (path.parent / "component.py").is_file()):
        raise ValueError("expected a saved replay case")
    if component not in cache:
        cache[component] = replay.cases(SimpleNamespace(folder=path.parent))
    cases = cache[component]
    key = guard.get("caseId")
    if not key or cases.get(path, {}).get("id") != key or sum(c["id"] == key for c in cases.values()) != 1:
        raise ValueError("missing, renamed or ambiguous replay ID")
    digest = replay.case_digest(cases[path])
    if digest != guard.get("digest"):
        raise ValueError(f"review the input and effective answer again (digest {digest})")
    return dict(kind="replay", target=component, name=key, tier="replay", digest=digest,
                identity=f"replay:{component}:{key}", file=selector)


class ByName:
    """An inventory whose rows one run finds by name, without walking the whole list for each guard. A language is read when a guard first
    asks for it. If a row in it isn't sound, each guard walks the whole list, and the first fault on its way is its error."""
    def __init__(self, inventory):
        self._inventory, self._names = inventory, {}

    def __getitem__(self, language):
        return self._inventory[language]

    def named(self, language, name):
        if language not in self._names:
            rows, names = self._inventory[language], defaultdict(list)
            try:
                for row in rows:
                    if isinstance(known := row["name"], str):    # a selector is text, so nothing else can be meant
                        names[known].append(row)
            except (LookupError, TypeError):
                return rows
            self._names[language] = names
        return self._names[language].get(name, ())


def _inventory(root):
    from build.checks import test_costs

    return ByName(json.loads((root / test_costs.INVENTORY_PATH).read_bytes()))


class WorkingInventory:
    """One comparison's language lookups. Replay-only records never request a language."""
    def __init__(self, root):
        self.root = root

    @cached_property
    def _data(self):
        try:
            return _inventory(Path(self.root).resolve())
        except (OSError, ValueError) as error:
            # Keep a failed read too. Each selector needs its own diagnostic, without retaining a caller's frames.
            return error.with_traceback(None)

    def __getitem__(self, language):
        if isinstance(self._data, Exception):
            raise copy(self._data)
        return self._data[language]


def _registered(root, selector, inventory, sources, parsed=None):
    from build.checks import test_costs
    target, _, name = selector.partition("::")
    lang = "python" if target.endswith(".py") else "rust"
    # A record keeps the path that a test had. The answer names the place where the test is now.
    rows = inventory.named(lang, name) if isinstance(inventory, ByName) else inventory[lang]
    matches = [(r, at) for r in rows if r["name"] == name and
               (at := r["file"] if lang == "python" else test_costs._rust_target(r["file"], root)) in recorded_places(target)]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous inventory test")
    (row, target), = matches
    file = row["file"]
    if file not in sources:
        sources[file] = _sources(root, file, target, parsed)
    keys, _ = sources[file]
    if len(keys[f"{target}::{name}"]) != 1:
        raise ValueError("missing or ambiguous source test")
    case = test_costs._module_for(root / file)[2] + "." + name if lang == "python" else name
    return dict(kind=lang, target=target, name=case, tier=row["tier"], pending=row.get("retier") == "pending",
                identity=f"{target}::{name}", file=file)


def fixture_member(root, member, tags):
    """A declared pair cannot admit a different tier through an outdated registration."""
    from build.checks import quick_tests
    if (member.get("kind") != "python" or member["tier"] not in ("unit", "tool")
            or not quick_tests.PYTHON_SELECTOR.fullmatch(member["identity"])):
        raise ValueError("fixtures need two default Python unit or tool tests")
    file = member["file"]
    if file not in tags:
        module = cost_inventory.PyModule(root / file)
        tags[file] = {f"{cls}.{method}": cost_inventory.cost_tag(node) or cost_inventory.cost_tag(owner) or "unit"
                      for cls, owner, method, node, _ in cost_inventory.python_cases(module, root)}
    if tags[file].get(member["identity"].partition("::")[2]) != member["tier"]:
        raise ValueError(f"source and inventory tiers differ for {member['identity']}")


def demonstrated(guard):
    proof = guard.get("demonstration") or {}
    return (isinstance(proof, dict) and proof.get("kind") in ("historical", "reconstruction")
            and isinstance(proof.get("evidence"), str) and bool(proof["evidence"].strip())
            and ("digest" not in guard or proof.get("digest") == guard["digest"]))


def inspect(root, rows, changed=(), inventory=None, scope=None, *, report=None, parsed=None):
    """Return resolved guards and metadata errors. Never import or run the selected tests."""
    from build.checks import test_costs
    root = Path(root).resolve()
    sources, cases, links, errors = {}, {}, [], []
    wanted = defaultdict(Counter)
    recorded = {}  # the selector a record uses for a test, by the record and the test's own selector
    broken = set()
    if inventory is not None:
        inventory = ByName(inventory)
    for row in rows:
        seen = set()
        if scope is not None and row["id"] not in scope:
            continue
        for guard in row.get("guards", []):
            selector, key = guard["selector"], row["id"]
            try:
                if selector in seen:
                    raise ValueError("duplicate guard")
                if "demonstration" in guard and not demonstrated(guard):
                    raise ValueError("invalid guard demonstration")
                seen.add(selector)
                if selector.startswith("replays/"):
                    facts = _saved(root, selector, guard, cases)
                else:
                    if inventory is None:
                        inventory = _inventory(root)
                    facts = _registered(root, selector, inventory, sources, parsed)
                    wanted[facts["file"]][key, selector] += 1
                    recorded[key, facts["identity"]] = selector
                links.append(dict(escape=key, selector=selector, demonstrated=demonstrated(guard), **facts))
            except (ValueError, OSError, SyntaxError, KeyError, TypeError, AttributeError) as error:
                broken.add((key, selector))
                if report is not None:
                    report(key, selector, "unresolved guard")
                errors.append(f"{key} {selector} · {error if type(error) is ValueError else type(error).__name__}")
    # A new marker on a test with no record must be visible too. Scan only changed test sources.
    for file in set(changed) - sources.keys():
        path = root / file
        if (not (path.match("test_*.py") or path.suffix == ".rs") or not path.is_file() or path.is_symlink()
                or not any(MARK.fullmatch(line) for line in path.read_text().splitlines())):
            continue
        target = file if path.suffix == ".py" else test_costs._rust_target(file, root)
        sources[file] = _sources(root, file, target, parsed)
    for file, (keys, marked) in sources.items():
        actual = Counter((key, recorded.get((key, selector), selector)) for selector, groups in keys.items() for group in groups for key in group)
        if scope is not None:
            actual = Counter({pair: n for pair, n in actual.items() if pair[0] in scope})
            marked = Counter({k: n for k, n in marked.items() if k in scope})
        if actual != wanted[file] or marked != Counter(key for key, _ in actual.elements()):
            errors.append(f"{file} · source guards and escape records disagree")
            if report is not None:
                for key, selector in wanted[file] - actual:
                    report(key, selector, "missing marker")
                for key, selector in actual - wanted[file]:
                    report(key, selector, "unexpected marker")
                for key in marked - Counter(k for k, _ in actual.elements()):
                    report(key, file, "marker without a test")
            # An extra marker for this ID is ambiguous even when its expected selector resolved.
            extra = marked - Counter(key for key, _ in wanted[file].elements())
            broken.update(pair for pair in wanted[file] if actual[pair] != wanted[file][pair] or pair[0] in extra)
    # A discovered name on its own is insufficient for the advisory, even when other links resolve.
    links = [g for g in links if (g["escape"], g["selector"]) not in broken]
    return links, errors


def changes(old, row, *, report=None):
    """Reconcile each affected parent's obligations. Git retains the original discrimination evidence."""
    errors = []
    now = {g["selector"]: g for g in row.get("guards", [])}
    prior = set(escapes.selectors(old))
    for guard in old.get("guards", []):
        key = guard["selector"]
        new = now.get(key)
        if not new:
            new = next((g for k, g in now.items() if k not in prior and g.get("replaces") == key), None)
        if not new:
            if (row.get("gap") != old.get("gap") and
                    all(isinstance(row.get(k), str) and row[k].strip() for k in ("gap", "owner", "next", "settledBy"))):
                continue
            errors.append(f"{key} · name a replacement or reopen the gap")
            if report is not None:
                report(old["id"], key, "missing replacement or gap")
        elif guard.get("digest") and guard["digest"] != new.get("digest"):
            previous = guard.get("demonstration")
            evidence = previous.get("evidence") if isinstance(previous, dict) else None
            if (not isinstance(new.get("reason"), str) or not new["reason"].strip() or not demonstrated(new)
                    or new["demonstration"]["evidence"] == evidence):
                errors.append(f"{key} · changed replay needs a reason and fresh discrimination evidence")
                if report is not None:
                    report(old["id"], key, "changed replay needs evidence")
    return errors


def validate(root, changed, parents, *, previous=None, report=None, report_strategy=None):
    """Check local edits or a disposable tree with immutable parent records supplied by the preview."""
    if not changed and previous is None:
        return []
    root = Path(root).resolve()
    rows = escapes.records(root)
    parsed = {}    # for this run only
    _, errors = inspect(root, rows, changed, report=report, parsed=parsed)
    from build.checks import claim_strategy
    try:
        if claim_strategy.affected(root, changed):
            claim_strategy.catalog(root, rows, parsed=parsed)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
        errors.append(f"test strategy · {exc}")
        if report_strategy is not None:
            report_strategy()  # The preview needs the category alone. Details can contain candidate data.
    files = [f for f in changed if Path(f).parent == Path(escapes.FOLDER) and f.endswith(".json")]
    if previous is None and files and parents:
        import subprocess
        import git_objects
        def jj(*args):
            return subprocess.run(["jj", "--ignore-working-copy", *args], cwd=root, capture_output=True, text=True)
        revisions = jj("log", "-r", "|".join(f"({p})" for p in parents), "--no-graph", "-T", 'commit_id ++ "\\n"')
        if revisions.returncode or not revisions.stdout.strip():
            raise ValueError("cannot resolve guard comparison parents")
        with git_objects.offline():
            previous = git_objects.tree_files(root, jj, [(p, f) for p in revisions.stdout.split() for f in files])
    if previous:
        current = {r["id"]: r for r in rows}
        for (_, file), data in previous.items():
            if data is not None:
                old = json.loads(data)
                if old["id"] not in current:
                    errors.append(f"{file} · retain the record and reopen the gap")
                    if report is not None:
                        for selector in escapes.selectors(old) or [file]:
                            report(old["id"], selector, "missing record")
                else:
                    errors.extend(changes(old, current[old["id"]], report=report))
    return errors
