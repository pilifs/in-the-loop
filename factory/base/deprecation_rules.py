"""Read and validate decisions against the exact tree which carries them."""
from __future__ import annotations

import json
import re

from .dependencies import RULE_FOLDERS, RULES, VERSION


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate key {key}")
        result[key] = value
    return result


def fields(value, required, optional=""):
    require(isinstance(value, dict) and value, "expected a nonempty object")
    missing = set(required.split()) - value.keys()
    extra = value.keys() - set((required + " " + optional).split())
    require(not missing and not extra, f"missing fields {sorted(missing)}, unknown fields {sorted(extra)}")


def text(value):
    require(isinstance(value, str) and value.strip() and value.isprintable(), "expected nonempty single-line text")


def strings(value):
    require(isinstance(value, list) and value, "expected a nonempty list")
    for item in value:
        text(item)
    require(len(value) == len(set(value)), "duplicate list item")
    return value


def path_name(path, directory=False):
    text(path)
    require(not re.search(r'[\\:*?\[\]]', path) and path.endswith("/") == directory
            and not {"", ".", ".."}.intersection(path.removesuffix("/").split("/")), f"invalid repository path {path!r}")


def selector(tree, value, targets=False):
    fields(value, "", "files trees areas")
    for kind, entries in value.items():
        for item in strings(entries):
            if kind == "areas":
                require(item in tree.listed, f"unknown area {item}")
                if targets:
                    require(item in tree.areas.values(), f"no files in area {item}")
            else:
                path_name(item, kind == "trees")
                if targets:
                    exists = tree.paths.get(item) if kind == "files" else any(p.startswith(item) for p in tree.paths)
                    require(exists, f"missing or non-regular target {item}")


def matches(scope, path, area):
    return (path in scope.get("files", ()) or path.startswith(tuple(scope.get("trees", ())))
            or area in scope.get("areas", ()))


def selected(tree, scope):
    paths = set(scope.get("files", ()))
    if trees := scope.get("trees"):
        paths.update(p for p in tree.paths if p.startswith(tuple(trees)))
    if areas := scope.get("areas"):
        paths.update(p for p, area in tree.areas.items() if area in areas)
    return paths


def interface(rule, kind, spelling):
    choices = rule.get("interfaces")
    if not choices:
        return True
    if kind == "tool":
        return choices.get("tool", False)
    return spelling in choices.get("pythonModules", ())


def operation(rule, words):
    """Only literal subcommands listed in policy can extend a one-word verb."""
    declared = rule.get("interfaces", {}).get("subcommands", ())
    pairs = (verb for verb in declared if tuple(verb.split()) == words[:len(verb.split())])
    return max(pairs, key=len, default=words[0] if words else "")


def validate(tree, rule):
    fields(rule, "id schema owner mode reason targets replacement", "callers interfaces noNewFiles visibleTo public exceptions")
    require(rule["schema"] == VERSION, f"expected {VERSION}")
    for field in ("id", "owner", "reason"):
        text(rule[field])
    require(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", rule["id"]), "invalid rule id")
    mode = rule["mode"]
    require(mode in ("warn", "no-new-uses", "visibility"), "unknown mode")
    require(isinstance(rule.get("noNewFiles", False), bool) and not (mode == "warn" and rule.get("noNewFiles")),
            "noNewFiles requires a strict rule")
    selector(tree, rule["targets"], True)
    targets = selected(tree, rule["targets"])
    if "callers" in rule:
        selector(tree, rule["callers"])
    require(("visibleTo" in rule) == (mode == "visibility"), "visibility requires visibleTo, reserved for that mode")
    if mode == "visibility":
        selector(tree, rule["visibleTo"])
    if "public" in rule:
        require(mode == "visibility" and set(strings(rule["public"])) <= targets, "public must name visible entry points in targets")
        for path in rule["public"]:
            require(tree.paths.get(path), f"missing public entry point {path}")
        targets.difference_update(rule["public"])
    for path in targets & tree.moves.keys():
        require(tree.paths.get(tree.moves[path]), f"missing forwarding destination for {path}")
    if "interfaces" in rule:
        routes = rule["interfaces"]
        fields(routes, "", "pythonModules tool subcommands")
        if "pythonModules" in routes:
            for name in strings(routes["pythonModules"]):
                require(tree.names.get(name, set()) & targets, f"{name} does not name a target")
        if "tool" in routes:
            require(routes["tool"] is True, "tool must be true")
        if "subcommands" in routes:
            for verb in strings(routes["subcommands"]):
                require(routes.get("tool") and re.fullmatch(r"[\w-]+(?: [\w-]+)+", verb), f"invalid tool subcommand {verb}")
    replacement = rule["replacement"]
    fields(replacement, "", "pythonModule path procedure")
    require(len(replacement) == 1, "give one replacement")
    kind, value = next(iter(replacement.items()))
    text(value)
    if kind == "path":
        path_name(value)
        require(tree.paths.get(value), f"missing replacement {value}")
    elif kind == "pythonModule":
        paths = tree.names.get(value, set())
        require(len(paths) == 1 and tree.paths.get(next(iter(paths))), f"missing or ambiguous replacement {value}")
        value, = paths
    if kind != "procedure" and value in tree.moves:
        require(tree.paths.get(tree.moves[value]), f"missing forwarding destination for replacement {value}")
    if "exceptions" in rule:
        exceptions = rule["exceptions"]
        require(mode != "warn" and isinstance(exceptions, list) and exceptions, "exceptions require a strict rule and a nonempty list")
        seen = set()
        for row in exceptions:
            fields(row, "caller definition kind spelling reason owner until", "operation")
            for word in row.values():
                text(word)
            path_name(row["caller"])
            require(row["kind"] in ("load", "import", "from", "tool") and (row["kind"] == "tool") == ("operation" in row)
                    and interface(rule, row["kind"], row["spelling"]), "exception must name an exact interface of this rule")
            caller, spelling = row["caller"], row["spelling"]
            area = tree.area(caller)
            require(("callers" not in rule or matches(rule["callers"], caller, area))
                    and not matches(rule.get("visibleTo", {}), caller, area), f"exception outside caller scope {caller}")
            if row["kind"] == "tool":
                path_name(spelling)
                paths = {spelling}
                require(operation(rule, tuple(row["operation"].split())) == row["operation"], "undeclared operation")
            else:
                paths = tree.names.get(spelling, set())
            require(len(paths) == 1 and any(p in targets or tree.moves.get(p) in targets for p in paths),
                    f"exception needs an unambiguous target {spelling}")
            key = exception_key(row)
            require(key not in seen, "duplicate exception")
            seen.add(key)
    return targets, value if kind != "procedure" else None


def exception_key(row):
    return tuple(row.get(k, "") for k in ("caller", "definition", "kind", "spelling", "operation"))


def decisions(tree):
    rules, edges = {}, {}
    for path, data in tree.contents(tree.records).items():
        try:
            require(path.endswith(".json") and path.rpartition("/")[0] + "/" in RULE_FOLDERS, "expected one JSON file per decision")
            rule = json.loads(data, object_pairs_hook=unique)
            targets, replacement = validate(tree, rule)
            name = rule["id"]
            require(name not in rules, f"duplicate rule id {name}")
            rules[name] = rule
            if replacement:
                edges[name] = targets, replacement
        except (ValueError, TypeError) as exc:
            raise ValueError(f"{path} at {tree.revision}: {exc}") from exc

    def visit(path, chain):
        require(path not in chain, f"{RULES} at {tree.revision}: circular replacement through {path}")
        for targets, replacement in edges.values():
            if path in targets:
                visit(replacement, chain | {path})

    for _, replacement in edges.values():
        visit(replacement, set())
    return rules
