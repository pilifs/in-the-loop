"""A claim can use more than one check. Scheduling tiers come only from the existing test inventory."""
import ast
from collections import defaultdict
import json
from pathlib import Path
import re

from build.checks import guard_links
from factory.briefs import regression_record
from build.checks.run_evidence import recorded_path, recorded_places

FOLDER = "llm-dlc/regressions/strategies"
REQUIRED = {
    "replay": ("rule", "origin", "expected"),
    "extract for replay": ("extraction", "missing"),
    "deterministic test": (),
    "real boundary": ("shrink",),
    "live proof": ("bounds", "unverified"),
    "measurement": ("workload", "method"),
}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _declarations(root):
    folder = root / FOLDER
    if folder.resolve() != folder or (folder.exists() and not folder.is_dir()):
        raise ValueError(f"expected a local directory at {FOLDER}")
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink() or not re.fullmatch("[a-z0-9-]+", path.stem):
            raise ValueError(f"invalid strategy path in {FOLDER}")
        data = json.loads(path.read_bytes())
        if (not isinstance(data, dict) or data.get("id") != path.stem or not _text(data.get("behavior"))
                or not isinstance(data.get("claims"), list) or not data["claims"]
                or not isinstance(data.get("paths"), list) or not data["paths"]
                or not all(map(regression_record._path, data["paths"]))):
            raise ValueError(f"check the strategy in {path.name}")
        yield data


def _expand(group):
    """A shared claim can give a particular test a different obligation or reason."""
    for claim in group["claims"]:
        if not isinstance(claim, dict):
            raise ValueError("expected a claim")
        tests, exceptions = claim.get("tests"), claim.get("exceptions", {})
        if (not isinstance(tests, list) or not tests or not all(map(_text, tests)) or len(set(tests)) != len(tests)
                or not isinstance(exceptions, dict) or not exceptions.keys() <= set(tests)):
            raise ValueError("name the exact tests and exceptions")
        if "fixture" in claim:
            fixture = claim["fixture"]
            if (not isinstance(fixture, dict) or fixture.keys() != {"id", "boundary"}
                    or not _text(fixture["id"]) or not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", fixture["id"])
                    or not _text(fixture["boundary"]) or not fixture["boundary"].isprintable()
                    or len(tests) != 1):
                raise ValueError("a fixture needs one deterministic test, a case id and a boundary")
        shared = {k: v for k, v in claim.items() if k not in ("tests", "exceptions")}
        for test in tests:
            specific = exceptions.get(test, {})
            if not isinstance(specific, dict) or {"tests", "selector", "tier", "execution", "fixture"} & specific.keys():
                raise ValueError("invalid exception")
            item = {**shared, **specific, "selector": test}
            kind = item.get("strategy")
            if "fixture" in item and kind != "deterministic test":
                raise ValueError("a fixture must name a deterministic test")
            if (not _text(kind) or kind not in REQUIRED or {"tier", "execution"} & item.keys()
                    or not all(_text(item.get(k)) for k in ("claim", *REQUIRED[kind]))):
                raise ValueError(f"{test} needs a claim and the fields for its strategy")
            if kind == "replay":
                if not test.startswith("replay:") or item["origin"] not in ("observed", "synthetic"):
                    raise ValueError(f"{test} needs a saved case and its origin")
            elif (not _text(item.get("reason")) or not _text(item.get("alternative"))
                  or item["alternative"] == test or test.startswith("replay:")):
                raise ValueError(f"{test} needs a reason and a distinct named alternative")
            yield item


def affected(root, changed):
    if any(f.startswith(("llm-dlc/regressions/", "replays/")) or f.endswith(".rs")
           or Path(f).match("test_*.py") or f == "lib/tests/costs.json" for f in changed):
        return True
    paths = {place for path in changed for place in recorded_places(path)}
    for group in _declarations(root):
        related = any(_contains(group["paths"], path) for path in paths)
        for claim in _expand(group):
            if claim["strategy"] == "replay" and claim["rule"].partition("::")[0] in paths:
                return True
            if related and "fixture" in claim:
                return True
    return False


def _contains(inputs, path):
    """A directory declaration also covers files beneath it, including a deleted input."""
    return any(path == item or path.startswith(item + "/") for item in inputs)


def catalog(root, records, inventory=None, *, parsed=None):
    """Resolve exact test and case names without loading any test, replay component or private history. PARSED is what the same run
    has read from test files already."""
    root = Path(root).resolve()
    declarations = list(_declarations(root))
    if declarations and inventory is None:
        inventory = json.loads((root / "lib/tests/costs.json").read_bytes())
    inventory = guard_links.ByName(inventory)
    sources, cases, resolved, groups, rules = {}, {}, {}, {}, {}

    def resolve(selector):
        if selector in resolved:
            return resolved[selector]
        if selector.startswith("replay:"):
            _, component, key = selector.split(":", 2)
            if not re.fullmatch("[a-z0-9-]+", component) or not key:
                raise ValueError("expected replay:component:id")
            folder = root / "replays" / component
            if component not in cases:
                if folder.resolve() != folder or not (folder / "component.py").is_file():
                    raise ValueError(f"missing replay component {component}")
                ids = defaultdict(list)
                for path in folder.glob("*.json"):
                    if path.name != "known.json" and not path.is_symlink():
                        row = json.loads(path.read_bytes())
                        ids[row["id"]].append(str(path.relative_to(root)))
                cases[component] = ids
            matches = cases[component][key]
            if len(matches) != 1:
                raise ValueError(f"missing or ambiguous case {selector}")
            item = {"file": matches[0], "tier": "replay"}
        else:
            item = guard_links._registered(root, selector, inventory, sources, parsed)
        resolved[selector] = item
        return item

    owners, tags = {}, {}
    for group in declarations:
        checks, pairs = [], {}
        try:
            for item in _expand(group):
                test = resolve(item["selector"])
                kind = item["strategy"]
                if kind == "replay":
                    if (item["origin"] == "synthetic") != item["selector"].split(":", 2)[2].startswith("made-up/"):
                        raise ValueError("origin disagrees with the saved case")
                    file, _, symbol = item["rule"].partition("::")
                    file = recorded_path(root, file)
                    path = root / file
                    if (not re.fullmatch(r"[\w/-]+\.py", file) or path.resolve() != path
                            or not path.is_relative_to(root) or not path.is_file()):
                        raise ValueError("expected a repository rule")
                    if file not in rules:
                        rules[file] = {n.name for n in ast.parse(path.read_text()).body if isinstance(n, ast.FunctionDef)}
                    if symbol not in rules[file]:
                        raise ValueError(f"unknown production rule {item['rule']}")
                else:
                    other = resolve(item["alternative"])
                    if "fixture" in item:
                        case = item["fixture"]["id"]
                        if case in pairs:
                            raise ValueError(f"duplicate fixture id {case}")
                        pair = {"fixture": test, "real": other}
                        for role, member in pair.items():
                            guard_links.fixture_member(root, member, tags)
                            identity = member["identity"]
                            if identity in owners:
                                raise ValueError(f"{case} {role} conflicts with {owners[identity]} for {identity}")
                            owners[identity] = f"{group['id']}/{case} {role}"
                        pairs[case] = pair
                        item["members"] = pair
                    if kind == "live proof":
                        if (test["tier"] != "proof" or test["pending"]
                                or other["tier"] in ("timing", "proof") and not other.get("pending")):
                            raise ValueError("a live proof needs a proof test and a default proxy")
                        row = next(r for r in inventory[test["kind"]] if r["file"] == test["file"]
                                   and r["name"] == item["selector"].partition("::")[2])
                        proxies = {s.strip() for s in (row.get("ignored") or "").partition("proxy:")[2].split(",")}
                        name = item["alternative"].partition("::")[2]
                        if (other.get("target") != test["target"] or
                                not {name, name.rsplit("::", 1)[-1]} & proxies):
                            raise ValueError("alternative differs from the registered proof proxy")
                        item["execution"] = "unverified"
                checks.append({**item, **test})
            if not any(c["strategy"] == "replay" for c in checks) and not _text(group.get("blocker")):
                raise ValueError("describe the missing observation or add a saved case")
        except (ValueError, KeyError, TypeError, SyntaxError) as exc:
            raise ValueError(f"{group['id']} · {exc}") from exc
        group = groups[group["id"]] = {**group, "claims": checks}
        if pairs:
            # Only sibling guards of this defect are relevant to a single case.
            identifiers = {s: key for key, pair in pairs.items() for m in pair.values() for s in recorded_places(m["identity"])}
            siblings = defaultdict(set)
            for record in records:
                guards = {g["selector"] for g in record.get("guards", [])}
                for linked in guards & identifiers.keys():
                    siblings[identifiers[linked]].update(guards)
            for item in checks:
                if "fixture" in item:
                    case = item["fixture"]["id"]
                    item["unpairedGuards"] = sorted(siblings[case] - identifiers.keys())
                    item["otherCaseGuards"] = [
                        {"case": group["id"] + "/" + identifiers[s], "selector": s}
                        for s in sorted(siblings[case] & identifiers.keys()) if identifiers[s] != case
                    ]
            group["unpairedGuards"] = sorted(set().union(*siblings.values()) - identifiers.keys())
    for record in records:
        if "strategy" not in record:
            continue
        group = groups.get(record["strategy"]) if _text(record["strategy"]) else None
        if group is None:
            raise ValueError(f"{record['id']} · missing strategy")
        targets = {place for c in group["claims"] for place in recorded_places(c["selector"])}
        targets |= {place for c in group["claims"] if "fixture" in c for place in recorded_places(c["alternative"])}
        targets |= {c["file"] for c in group["claims"] if c["tier"] == "replay"}
        if any(g["selector"] not in targets for g in record.get("guards", [])):
            raise ValueError(f"{record['id']} · guard missing from strategy")
    return groups


def fixture_index(groups):
    """Only explicit pairs are addressable. Both current and recorded paths identify the same case."""
    cases, selectors = {}, {}
    for group in groups.values():
        for claim in group["claims"]:
            if "fixture" in claim:
                key = group["id"] + "/" + claim["fixture"]["id"]
                cases[key] = claim
                for role, member in claim["members"].items():
                    for selector in recorded_places(member["identity"]):
                        selectors[selector] = (key, role)
    return cases, selectors


def fixture_inputs(root, changed):
    """The declaration and data reach the group. Python code reaches only its consumers."""
    inputs = [(f, recorded_places(f)) for f in changed if not f.endswith(".py")]
    hits = {}
    if not inputs:
        return hits
    for group in _declarations(root):
        declaration = FOLDER + "/" + group["id"] + ".json"
        trigger = next((f for f, paths in inputs
                        if f == declaration or any(_contains(group["paths"], p) for p in paths)), None)
        if trigger:
            for claim in _expand(group):
                if "fixture" in claim:
                    for key in ("selector", "alternative"):
                        file = recorded_path(root, claim[key].partition("::")[0])
                        hits[file] = f"{group['id']} declares fixture input {trigger}"
    return hits


def matches(group, scope):
    if not scope or scope == group["id"]:
        return True
    cases, selectors = fixture_index({group["id"]: group})
    if scope in cases or scope in selectors or any(s.partition("::")[0] == scope for s in selectors):
        return True
    return any(p == place or p.startswith(place + "/") for place in recorded_places(scope) for p in [*group["paths"],
               *(s for c in group["claims"] for s in (c["selector"], c["file"], c.get("target", "")))])


def describe(groups):
    lines = []
    for group in groups:
        lines.append(f"{group['id']}  {group['behavior']}")
        for c in group["claims"]:
            if "fixture" in c:
                lines.append(f"  {group['id']}/{c['fixture']['id']} · {c['fixture']['boundary']}")
                lines.append(f"    {c['claim']}")
                for role, member in c["members"].items():
                    repair = " · repair costly fixture" if member.get("repair") else ""
                    lines.append(f"    {role} · {member['tier']} · {member.get('timing', 'unmeasured')}{repair}  {member['identity']}")
                lines.append(f"    {c['reason']}")
                continue
            tier = "proof pending" if c.get("pending") else c["tier"]
            label = f"{c['strategy']} · {tier}  " if tier != "replay" else ""
            lines.append(f"  {label}{c['selector']}")
            lines.append(f"    {c['claim']}")
            if c["strategy"] == "replay":
                lines.append(f"    {c['origin']} · {c['rule']} · {c['expected']}")
            else:
                lines.append(f"    {c['reason']}  Alternative  {c['alternative']}")
            if c["strategy"] == "live proof":
                lines.append(f"    Live proof unverified · {c['bounds']} · {c['unverified']}")
            if c.get("shrink"):
                lines.append(f"    Smaller check  {c['shrink']}")
        lines.extend("  Separate guard · " + s for s in group.get("unpairedGuards", ()))
        if group.get("blocker"):
            lines.append("  Replay gap  " + group["blocker"])
    return lines
