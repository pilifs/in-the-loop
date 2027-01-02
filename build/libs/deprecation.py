"""Public queries and admission decisions for Factory deprecation and visibility rules."""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

from . import area_map, deprecation_rules as policy, layout, retirement
from .dependencies import MAP as MAP, MAPS, RULES, VERSION, Tree, is_rule, parsed, pinned, snapshot
from .git_pinned import GitPinned

CHECKERS = layout.places("factory/base/deprecation.py")
ERRORS = (ValueError, SyntaxError, OSError, subprocess.SubprocessError, RecursionError)


def report(before, candidate):
    return dict(before=before, candidate=candidate, checker="factory-deprecation-check/v1", schema=VERSION,
                ok=True, findings=[], gaps=[], rules=[], versions={})


def incomplete(before, candidate, error):
    result = report(before, candidate)
    result.update(ok=False, gaps=[dict(stop=True, reason=str(error), action="Restore the pinned inputs or fix the rule.")])
    return result


def advice(rule, path, message, stop=False, **more):
    return dict(rule=rule["id"], mode=rule["mode"], owner=rule["owner"], reason=rule["reason"],
                replacement=rule["replacement"], path=path, message=message, stop=stop, **more)


def applicable(rule, caller, area):
    """Production code without an area is held to every rule that selects its callers by area."""
    return (("callers" not in rule or policy.matches(rule["callers"], caller, area) or area == area_map.UNOWNED and "areas" in rule["callers"])
            and not policy.matches(rule.get("visibleTo", {}), caller, area))


def targets(rule, tree):
    return policy.selected(tree, rule["targets"]).difference(rule.get("public", ()))


def retired(tree, name, paths):
    if retirement.REGISTER not in tree.paths:
        return False
    entries = retirement.entries(tree.contents([retirement.REGISTER])[retirement.REGISTER].decode())
    if errors := retirement.problems(entries):
        raise ValueError(errors[0])
    return any(row["name"] == name and row["status"] == "retired" and
               all(any(p == file or p.startswith(file.rstrip("/") + "/") for file in row["files"]) for p in paths)
               for row in entries)


def routes(tree, selected):
    """A changed resolution can affect a file whose text stayed the same."""
    names = selected | {p for p, target in tree.moves.items() if target in selected}
    return {p for p in names if tree.paths.get(p)}, {name: tuple(sorted((p, tree.moves.get(p)) for p in paths))
            for name, paths in tree.names.items() if names.intersection(paths)}


def uses(tree, rule, selected, callers, gaps):
    found = defaultdict(list)
    for path, refs, problem in tree.references(callers):
        if problem:
            gaps.append(dict(rule=rule["id"], path=path, revision=tree.revision, reason=problem,
                             stop=rule["mode"] != "warn", action="Restore readable Python source."))
        for ref in refs:
            if not ref.spelling:
                if ref.uncertain and (not rule.get("interfaces") or
                        ("tool" if ref.kind == "tool" else "pythonModules") in rule["interfaces"]):
                    gaps.append(dict(rule=rule["id"], path=path, line=ref.line, revision=tree.revision,
                                     reason=ref.uncertain, kind=ref.kind, stop=False))
                continue
            if not policy.interface(rule, ref.kind, ref.spelling):
                continue
            alias, target, why = tree.resolve(ref)
            if alias not in selected and target not in selected:
                if not why or not tree.names.get(ref.spelling, set()).intersection(selected):
                    continue
            verb = policy.operation(rule, ref.operation)
            # A command with no verb (including flags only) is a known use of the launcher.
            if why or (ref.dynamic_operation and rule.get("interfaces")):
                gaps.append(dict(rule=rule["id"], path=path, line=ref.line, revision=tree.revision,
                                 reason=why or "unknown operation", spelling=ref.spelling,
                                 stop=rule["mode"] != "warn" and why in ("missing or non-regular destination", "circular module forwarding")))
                continue
            found[path, ref.definition, ref.kind, ref.spelling, verb, alias, target].append(ref.line)
    return found


def compare_rule(result, old, new, rule, changed, previous, current, cold):
    strict = rule["mode"] != "warn"
    remapped = not changed.isdisjoint(MAPS)
    before, after = targets(rule, old), targets(rule, new)
    # A new path also has to respect the old folder assignment.
    if remapped and (areas := rule["targets"].get("areas")):
        after.update(p for p in new.python - old.python if old.area(p) in areas and p not in rule.get("public", ()))
    findings, gaps = result["findings"], result["gaps"]
    closed = rule.get("noNewFiles", False)
    if closed:
        for path in sorted((after & new.paths.keys()) - (before & old.paths.keys())):
            findings.append(advice(rule, path, "closed to new files", True))
    for path in sorted(changed & after & new.paths.keys()):
        if closed and path not in before:
            continue
        findings.append(advice(rule, path, "review repair or migration" if path in old.paths else "new implementation"))
    if closed:
        additions = {new.paths[p] for p in changed if p in new.paths and p not in old.paths and p not in after}
        for path in sorted((before & old.paths.keys()) - (after & new.paths.keys())):
            # A removal can be part of a move even when the destination has been edited.
            moved = old.paths[path] in additions or path in new.paths
            findings.append(advice(rule, path, "review removal or move out of the closed component", moved and current == previous))

    # A revision can change which callers are in scope. Reclassifying the caller and
    # adding a use together must also pass the earlier classification.
    expand = (cold or previous != current or routes(old, before) != routes(new, after)
              or old.areas != new.areas and any("areas" in rule.get(k, {}) for k in ("callers", "targets", "visibleTo")))
    scope = old.python | new.python if expand else changed

    def in_scope(p):
        return (applicable(rule, p, new.standing(p)) or
                applicable(rule, p, old.standing(p) if p in old.paths else old.area(p)) and (p in old.paths or remapped))

    callers = {p for p in scope if p.endswith(".py") and in_scope(p)}
    # A link is a tracked entry, never Python source in the tree it points at.
    callers -= {p for p in callers if p not in changed and not old.paths.get(p) and not new.paths.get(p)}
    result["checked"] += len(callers)
    exceptions = {policy.exception_key(e) for e in rule.get("exceptions", [])}
    approved = {policy.exception_key(e) for e in (previous or {}).get("exceptions", [])}
    remaining = {policy.exception_key(e) for e in (current or {}).get("exceptions", [])}
    # Keep each batch's syntax warm across the two independent resolutions.
    files = sorted(callers)
    for i in range(0, len(files), 128):
        batch = files[i:i+128]
        prior = uses(old, rule, before, batch, gaps)
        # Moving an existing caller into a restricted area creates dependencies too.
        if "areas" in rule.get("callers", {}) or "areas" in rule.get("visibleTo", {}):
            prior = {k: v for k, v in prior.items() if applicable(rule, k[0], old.standing(k[0]))}
        final = uses(new, rule, after | before, batch, gaps)
        for key, locations in final.items():
            extra = locations[len(prior.get(key, ())):]
            if not extra:
                continue
            path, definition, kind, spelling, verb, alias, target = key
            allowed = key[:5] in exceptions & approved and len(locations) == 1
            findings.append(advice(rule, path, "review exception" if allowed else "new use", strict and not allowed,
                                   definition=definition, kind=kind, spelling=spelling, operation=verb, count=len(extra),
                                   line=extra[0], alias=alias, target=target))
        for key in sorted(prior.keys() - final.keys()):
            if key[:5] in exceptions & remaining:
                findings.append(advice(rule, key[0], "remove the spent exception with its last use", True))


def ownerless(old: Tree, new: Tree, changed):
    """Refuse a new production file in a folder without an area, and one that loses its area with this change. So a change to the area map
    asks about every file. A file that had no area before stays as it is. Without a map nobody has an owner, so that stops too. Only a small
    made-up tree may do without one: it never had a map and doesn't hold this checker."""
    if not new.folders:
        if old.folders or old.flat and not new.flat or not new.paths.keys().isdisjoint(CHECKERS):
            yield dict(path=min(changed.intersection(MAPS), default=MAPS[-1]), stop=True, message="the area map is missing or empty, so no file has an owner",
                       action=f"Keep the map with its FOLDERS and AREAS at {' or '.join(reversed(MAPS))}. To move it, let the checker know the new place in a landing before.")
        return
    table = next((path for path in MAPS if path in new.paths and path not in new.moves), MAP)
    if area_map.FLAT in new.folders and area_map.FLAT not in old.folders:
        yield dict(path=table, stop=True, message=f"{area_map.FLAT} holds modules of many areas, so the folder can't have one",
                   action=f"Take the folder out of FOLDERS in {table} and add each module by name to its area in AREAS.")
    for path in sorted(new.python if changed.intersection(MAPS) else changed & new.python):
        if new.unclaimed(path) and (path not in old.python or not old.unclaimed(path)):
            folder, _, file = path.rpartition("/")
            flat = folder == area_map.FLAT
            yield dict(path=path, stop=True, message=f"the module {file[:-3]} has no owner" if flat else f"the folder {folder} has no owner",
                       action=f'Add "{file[:-3]}" to its area in AREAS in {table}.' if flat else f'Add "{folder}" with its area to FOLDERS in {table}.')


def compare(old: Tree, new: Tree, changed, cold=False):
    """Compare each identity independently under both editions. Only an admitted exception can grant permission."""
    result = report(old.revision, new.revision)
    result["checked"] = 0
    base = policy.decisions(old)
    candidate = base if old is new else policy.decisions(new)

    def version(rule):
        if rule:
            return hashlib.sha256(json.dumps(rule, sort_keys=True).encode()).hexdigest()

    for name in sorted(base.keys() | candidate.keys()):
        previous, current = base.get(name), candidate.get(name)
        result["rules"].append(name)
        result["versions"][name] = dict(before=version(previous), candidate=version(current))
        if previous != current:
            action = "changed" if previous and current else "added" if current else "dropped"
            result["findings"].append(advice(current or previous, RULES, f"review {action} policy"))
        if previous:
            gone = targets(previous, old) - new.paths.keys()
            exact = gone.intersection(previous["targets"].get("files", ()))
            if exact or (not current and gone):
                # An explicit same-ID retarget can accompany a move, of one file or of a folder: the same bytes, each once.
                moved = current and set(current["targets"].get("files", ())) - set(previous["targets"].get("files", ()))
                identical = moved and exact and Counter(old.paths[p] for p in exact) == Counter(new.paths[p] for p in moved)
                if not identical and (current or not retired(new, name, gone)):
                    result["findings"].append(advice(previous, min(exact or gone), "missing retirement under the same id", True))
        for rule in [previous, current if previous != current else None]:
            if rule:
                compare_rule(result, old, new, rule, changed, previous, current, cold)
    result["findings"].extend(ownerless(old, new, changed))
    if base and (maps := changed.intersection(MAPS)):
        result["findings"].append(dict(path=min(maps), message="review area assignments", stop=False))
    for key in ("findings", "gaps"):
        result[key] = list({json.dumps(row, sort_keys=True): row for row in result[key]}.values())
        if any(item["stop"] for item in result[key]):
            result["ok"] = False
    return result


def replay(before, candidate):
    try:
        changed = {p for p in before.keys() | candidate.keys() if before.get(p) != candidate.get(p)}
        return compare(snapshot("before", before), snapshot("candidate", candidate), changed)
    except ERRORS as exc:
        return incomplete("before", "candidate", exc)


def store(root):
    if (root / ".git").exists() or (root / "objects").is_dir():
        return root
    if not (root / ".jj").exists():
        raise ValueError(f"no repository at {root}")
    return Path(subprocess.check_output(["jj", "git", "root"], cwd=root, text=True).strip())


def check(root: Path, before: str, candidate: str, *, cold=False):
    try:
        repo = store(root)
        old, new = GitPinned(repo, before), GitPinned(repo, candidate)
        if cold:
            parsed.cache_clear()
        changed = set(new.diff_paths(old.sha))
        after = pinned(new)
        # Non-Python evidence cannot change an exact set of Python routes. Validate
        # policy once, without a second inventory or parsing the callers.
        if not cold and not any(p.endswith(".py") or is_rule(p) for p in changed):
            rules = policy.decisions(after)
            if all(set(r["targets"]) == {"files"} and not changed.intersection(r["targets"]["files"])
                   and r["replacement"].get("path") not in changed for r in rules.values()):
                return dict(compare(after, after, set()), before=old.sha)
        return compare(pinned(old), after, changed, cold)
    except ERRORS as exc:
        return incomplete(before, candidate, exc)


def revisions(root, base=None):
    if not (root / ".jj").exists():
        pin = GitPinned(store(root), "HEAD")
        return pin.sha, [base] if base else pin._git_text("rev-list", "--parents", "-1", pin.sha).split()[1:]
    head, *parents = subprocess.check_output(
        ["jj", "--quiet", "log", "--no-graph", "-r", "@", "-T",
         'commit_id ++ " " ++ parents.map(|p| p.commit_id()).join(" ")'],
        cwd=root, text=True, stderr=subprocess.PIPE).split()
    bases = subprocess.check_output(["jj", "--quiet", "log", "--no-graph", "-r", base, "-T", 'commit_id ++ "\\n"'],
                                    cwd=root, text=True, stderr=subprocess.PIPE).split() if base else parents
    if base and len(bases) != 1:
        raise ValueError("expected exactly one comparison revision")
    return head, bases


def local(root, base=None, *, cold=False):
    try:
        head, parents = revisions(root, base)
        if not parents:
            raise ValueError("no parent to compare")
        reports = [check(root, parent, head, cold=cold) for parent in parents]
        if len(reports) == 1:
            return reports[0]
        # A merge has work from all parents. No parent's accepted debt can pay another's increase.
        result = report(parents, head)
        result["ok"] = all(r["ok"] for r in reports)
        result["comparisons"] = reports
        for key in ("findings", "gaps"):
            result[key] = [dict(item, before=r["before"]) for r in reports for item in r[key]]
        return result
    except ERRORS as exc:
        return incomplete(base, "@", exc)


def lines(result):
    out = []
    if "path" in result:
        out.append(f"{result['path']}  {result['candidate'][:12]}  {result['area'] or 'no classified area'}")
        if not result["findings"]:
            out.append("No applicable restriction.")
    for row in sorted(result["findings"] + [gap for gap in result["gaps"] if gap["stop"]], key=lambda r: not r["stop"]):
        where = row.get("path", "") + (f":{row['line']}" if "line" in row else "")
        prefix = "STOP" if row["stop"] else "note"
        detail = row.get("message", "")
        if "definition" in row:
            detail += f" in {row['definition']} · {row['count']} × {row['kind']} {row['spelling']} {row['operation']}"
        action = row.get("action", "")
        if "replacement" in row:
            kind, value = next(iter(row["replacement"].items()))
            action = value if kind == "procedure" else f"Use {value}"
            if kind == "pythonModule" and row.get("kind") == "load":
                action = f'Use load("{value}")'
        out.append("  ".join(filter(None, [prefix, row.get("rule"), where, detail.strip(),
                                           row.get("reason"), action])))
    if "callers" in result:
        out.append(" · ".join(f"{n} {name}" for name, n in sorted(result["groups"].items())) or "No direct references detected.")
        if result["indirect"]:
            out.append(f"{len(result['indirect'])} indirect · " + " → ".join(result["indirect"][0]))
        out.append(result["coverage"])
    if gaps := [gap for gap in result["gaps"] if not gap["stop"]]:
        out.append(f"{len(gaps)} gaps · {gaps[0]['path']} {gaps[0]['reason']} · details in --json")
    if "next" in result:
        out.append(result["next"])
    for row in result.get("callers", ()):
        out.append(f"  {row['confidence']} {row['kind']}  {row['caller']}:{row['line']}  {row['spelling']} {row.get('operation', '')}".rstrip())
    return out or ["ok    deprecations"]


def lookup(tree, path):
    result = report(None, tree.revision)
    area = tree.area(path)
    result.update(path=path, area=area, tracked=path in tree.paths,
                  next=f"python3 factory change callers {path}")
    for rule in policy.decisions(tree).values():
        if (policy.matches(rule["targets"], path, area) or path.rstrip("/") + "/" in rule["targets"].get("trees", ())):
            result["rules"].append(rule)
            if path not in rule.get("public", ()):
                detail = "closed to new files" if rule.get("noNewFiles") else rule["mode"]
                if scope := rule.get("callers"):
                    detail += " for " + ", ".join(value for items in scope.values() for value in items)
                if scope := rule.get("visibleTo"):
                    detail += " · private to " + ", ".join(value for items in scope.values() for value in items)
                if modules := rule.get("interfaces", {}).get("pythonModules"):
                    detail += " using " + ", ".join(modules)
                result["findings"].append(advice(rule, path, detail))
            else:
                result["findings"].append(dict(rule=rule["id"], path=path, message="public entry point", stop=False))
    if destination := tree.moves.get(path):
        result["forwarding"] = destination
        if not tree.paths.get(destination):
            result["gaps"].append(dict(path=path, reason=f"missing forwarding destination {destination}", stop=False))
        if not result["rules"]:
            result["findings"].append(dict(path=path, message=f"forwards to {destination} · check the compatibility contract", stop=False))
    return result


def maintained(path):
    """Whether a file is a guide or script that is kept up to date, and so read for mentions. One that moved counts as it did at its old place."""
    return path.endswith((".md", ".sh")) and path != "llm-dlc/README.md" and any(
        p.count("/") < 2 or p.startswith((".claude/", ".agents/", "factory/", "build/", "jobs/", "docs/", "llm-dlc/tools/")) for p in (path, *layout.earlier(path)))


def inventory(tree, path):
    result = lookup(tree, path)
    rows, reverse = [], defaultdict(set)
    wanted = {path} if path in tree.paths else {p for p in tree.paths if p.startswith(path.rstrip("/") + "/")}
    result.update(callers=rows, indirect=[], next="Check compatibility tests, startup lists, live guides and pinned jobs before retirement.",
                  coverage="Python imports and literal Factory load/tool calls. Text in maintained guides and scripts is advisory. "
                           "No runtime, other-language or archived job analysis.")
    if path.startswith("verification/") and path.endswith(".py"):
        result["next"] = f"python3 jobs/script_inventory.py --callers {path} --at {tree.revision}"
    needle, mentions = path.encode(), []

    def mention(caller, data):
        if needle in data and caller not in wanted:
            for line, content in enumerate(data.splitlines(), 1):
                if needle in content:
                    mentions.append(dict(caller=caller, line=line, kind="mention", confidence="text", spelling=path,
                                         test=caller.rsplit("/", 1)[-1].startswith("test_")))

    for caller, refs, problem in tree.references(tree.python, mentions=mention):
        if problem:
            result["gaps"].append(dict(path=caller, reason=problem, stop=False))
        for ref in refs:
            alias, target, why = tree.resolve(ref)
            if why and not ref.spelling:
                result["gaps"].append(dict(path=caller, line=ref.line, kind=ref.kind, reason=why, stop=False))
            if not why and alias:
                reverse[alias].add(caller)
                reverse[target].add(caller)
            if alias not in wanted and target not in wanted and not (why and tree.names.get(ref.spelling, set()) & wanted):
                continue
            rows.append(dict(caller=caller, line=ref.line, definition=ref.definition, kind=ref.kind,
                             spelling=ref.spelling, alias=alias, target=target, operation=max(
                                 (policy.operation(r, ref.operation) for r in result["rules"] or [{}]), key=len),
                             confidence="uncertain" if why else "confirmed", reason=why,
                             test=caller.rsplit("/", 1)[-1].startswith("test_")))
    # One witness per indirect caller, even in the presence of import cycles.
    seen = wanted | {row["caller"] for row in rows if row["confidence"] == "confirmed"}
    pending = [[row["caller"], row["alias"] if row["alias"] in wanted else row["target"]]
               for row in rows if row["confidence"] == "confirmed"]
    for chain in pending:
        for user in sorted(reverse[chain[0]] - seen):
            seen.add(user)
            pending.append([user, *chain])
            result["indirect"].append(pending[-1])
    guides = sorted(p for p in tree.paths if tree.paths[p] and maintained(p))
    for caller, data in tree.contents(guides).items():
        mention(caller, data)
    located = {(r["caller"], r["line"]) for r in rows}
    rows.extend(m for m in mentions if (m["caller"], m["line"]) not in located)
    result["groups"] = {}
    for row in rows:
        group = row["confidence"] + " " + row["kind"]
        result["groups"][group] = result["groups"].get(group, 0) + 1
    return result


def query(root, path, reader):
    try:
        policy.path_name(path, path.endswith("/"))
        revision, _ = revisions(root)
        return reader(pinned(GitPinned(store(root), revision)), path)
    except ERRORS as exc:
        return incomplete(None, "@", exc)


def explain(root: Path, path: str):
    return query(root, path, lookup)


def callers(root: Path, path: str):
    return query(root, path, inventory)
