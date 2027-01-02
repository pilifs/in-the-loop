"""Small, tracked accounts of defects found after handoff. No local history is needed to read them."""
from collections import Counter, defaultdict
from functools import cache
import json
from pathlib import Path
import re
import subprocess

from factory.briefs import regression_record
from factory.briefs.regression_record import FOLDER, GROUPS, ID, valid
from build.checks.run_evidence import recorded_path, recorded_places

PIN = "esc-9248288247824aef8feceefd20471776"


def _record(path):
    if path.is_symlink() or not ID.fullmatch(path.stem):
        raise ValueError("expected esc- followed by 32 lowercase hex digits in " + FOLDER)
    try:
        record = json.loads(path.read_bytes())
    except (OSError, ValueError, RecursionError) as error:
        raise ValueError(f"cannot read {FOLDER}/{path.name}") from error
    if not valid(record, path.stem):
        raise ValueError(f"check the ID and fields in {FOLDER}/{path.name}")
    return record


def records(root, *, problems=None):
    """Read each file once. A bad record makes the view incomplete, never an empty history."""
    found = []
    folder = root / FOLDER
    try:
        if folder.resolve() != root.resolve() / FOLDER or (folder.exists() and not folder.is_dir()):
            raise ValueError("expected a tracked directory at " + FOLDER)
        files = sorted(folder.glob("*.json") if problems is None else
                       (p for p in folder.iterdir() if p.suffix == ".json"))
    except (ValueError, OSError, RuntimeError):
        if problems is None:
            raise
        problems.append("register unavailable · " + FOLDER)
        return []
    for path in files:
        try:
            found.append(_record(path))
        except ValueError:
            if problems is None:
                raise
            problems.append(f"missing, unreadable or invalid record · {path.name}")
    if problems is not None and not files:
        problems.append("empty register · " + FOLDER)
    return found


def selectors(record):
    return [guard["selector"] for guard in record.get("guards", [])]


def case_ids(record):
    return [f"replay:{Path(g['selector']).parent.name}:{g['caseId']}"
            for g in record.get("guards", []) if g.get("caseId")]


def paths(record):
    """Guard changes deserve the lesson too, including a change to a test's file or replay adapter.
    A file that moves counts at both of its places."""
    result = {*record["paths"], f"{FOLDER}/{record['id']}.json"}
    for ref in selectors(record) + record.get("symbols", []):
        file = ref.partition("::")[0]
        result.add(file)
        if file.startswith("replays/") and file.endswith(".json"):
            result.add(str(Path(file).with_name("component.py")))
    return {place for path in result for place in recorded_places(path)}


def lookup(root, query=None, *, files=None, search=None, register=None):
    rows = records(root) if register is None else register
    if files is not None:
        changed = set(files)
        affected = changed | {str(parent) for file in changed for parent in Path(file).parents}
        rows = [r for r in rows if affected & paths(r)]
        # Newly captured or amended records come before older lessons.
        rows.sort(key=lambda r: f"{FOLDER}/{r['id']}.json" not in changed)
    if query is not None:
        query = query.removeprefix("./").rstrip("/")
        if not query.strip():
            raise ValueError("give a path, ID, VF or exact selector")
        numbers = {}
        if query.startswith("VF-"):
            from factory.landing import finding_numbers
            numbers = finding_numbers.read_map(root)
        asked = set(recorded_places(query))
        rows = [r for r in rows if not asked.isdisjoint((r["id"], *selectors(r), *case_ids(r), *r.get("symbols", [])))
                or ("::" not in query and any(p == query or p.startswith(query + "/") or query.startswith(p + "/")
                                              for p in paths(r)))
                or numbers.get(query, query) == numbers.get(r.get("vf"), r.get("vf"))]
    if search is not None:
        if not search.strip():
            raise ValueError("give search text")
        rows = [r for r in rows if any(search.casefold() in text.casefold()
                for text in (*r["paths"], *r.get("symbols", []), r.get("component", ""),
                             r["symptom"], r.get("invariant", ""), r.get("lesson", "")))]
    return rows


def changed_ids(files):
    """A handoff note cannot hide the changed files, even if the reader refuses one of them."""
    return sorted({p.stem for p in map(Path, files) if p.parent == Path(FOLDER)
                   and p.suffix == ".json" and ID.fullmatch(p.stem)})


def summary(rows, files=(), health="not checked"):
    changed = set(files)
    lines = [f"Related records  {len(rows)} · guard health {health}"]
    for r in rows:
        updated = "changed record · " if f"{FOLDER}/{r['id']}.json" in changed else ""
        lines += [f"{updated}{r['id']}  {r.get('vf', '')}  {r.get('classification', 'unknown')} during {r['stage']}",
                  f"  {r.get('lesson') or r['symptom']}",
                  *[f"  {guard}" for guard in selectors(r) or ["No guard recorded"]],
                  f"  Next  {r['next']}"]
    return lines


def _commits(root, rows):
    """One local query. Neither a missing object nor an arbitrary string establishes attribution."""
    import git_objects
    names = {value for row in rows for key in regression_record.REVISIONS
             if isinstance(value := row.get(key), str) and re.fullmatch(r"[0-9a-f]{40}", value)}
    if not names:
        return set()
    try:
        with git_objects.offline():
            result = git_objects.git(root, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                                     data="".join(n + "\n" for n in sorted(names)).encode(), timeout=5)
        if result.returncode == 0:
            return {line.split()[0] for line in result.stdout.decode().splitlines() if line.endswith(" commit")}
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        pass
    return set()


def _without_fix(root, fix, revision):
    """Only an explicit negative ancestry result rules out a merge containing the correction."""
    import git_objects
    try:
        with git_objects.offline():
            return git_objects.git(root, "merge-base", "--is-ancestor", fix, revision, timeout=5).returncode == 1
    except (OSError, subprocess.TimeoutExpired):
        return False


def _evidence(root, rows, anchors):
    """A stale or missing page cannot substantiate a demonstration or confirmation."""
    found, pages = set(), {}
    for row in rows:
        refs = [row.get("landingEvidence"), row.get("confirmedBy")]
        refs.extend(d.get("evidence") for g in row.get("guards", [])
                    if isinstance(d := g.get("demonstration"), dict))
        for ref in refs:
            if not isinstance(ref, str):
                continue
            name, sep, anchor = ref.partition("#")
            if (sep and not anchor) or not name.endswith(".md") or not regression_record._path(name):
                continue
            path = root / recorded_path(root, name)
            if path not in pages:
                pages[path] = set()
                try:
                    if path.resolve() == path and path.is_file():
                        pages[path] = {""} | (anchors(path.read_text()) if anchors else set())
                except (OSError, ValueError, RuntimeError):
                    pass
            if anchor in pages[path]:
                found.add(ref)
    return found


def follow_ups(root, rows, links, anchors):
    commits = _commits(root, rows)
    without_fix = cache(_without_fix)
    evidence = _evidence(Path(root).resolve(), rows, anchors)
    by_guard = {(r["id"], g["selector"]): g for r in rows for g in r.get("guards", [])}
    linked, demonstrated = defaultdict(set), defaultdict(set)
    for g in links:
        linked[g["escape"]].add(g["selector"])
        guard = by_guard[g["escape"], g["selector"]]
        g["demonstrated"] = (g["demonstrated"] and guard["demonstration"]["evidence"] in evidence
                             and all(regression_record.known(guard.get(k)) for k in ("claim", "control")))
        if g["demonstrated"]:
            demonstrated[g["escape"]].add(g["selector"])
    for row in rows:
        key = row["id"]
        fix = row.get("fix")
        earlier = set()
        if isinstance(fix, str) and fix in commits:
            for rev in (row.get("firstFailure"), row.get("integrated")):
                if isinstance(rev, str) and rev in commits and rev != fix and without_fix(root, fix, rev):
                    earlier.add(rev)
        yield regression_record.follow_up(row, linked[key], demonstrated[key], commits, evidence, earlier)


def outstanding(root, rows, data, anchors):
    follow = list(follow_ups(root, rows, data["guards"], anchors))
    pending = {item["id"]: item for item in follow if item["needs"]}
    data["guardHealth"] = guard_summary(data["guards"], data["issues"])
    lines = [f"Needs work  {len(pending)} of {len(rows)} records · guard health {data['guardHealth']}", *data["issues"]]
    for row in rows:
        if not (item := pending.get(row["id"])):
            continue
        lines += [f"{row['id']}  {item['classification']} · {', '.join(item['needs'])}",
                  f"  {row['symptom']}",
                  f"  Found during {row['stage']} · already landed {item['landedAtDetection']}",
                  *(f"  {'Unlinked' if s in item['unlinked'] else 'Needs proof'}  {s}" for s in item["unproved"]),
                  f"  {row.get('owner', 'Unassigned')}  {row['next']}"]
    return lines, dict(data, followUp=follow, needsWork=list(pending))


def patterns(rows, health="not checked"):
    """Count once per independent defect. Sightings are additional reports of the same fault."""
    groups = {key: defaultdict(list) for key in GROUPS}
    families = defaultdict(list)
    counts = Counter(r.get("classification", "unknown") for r in rows)
    sightings = 0
    for r in rows:
        if r.get("classification") == "escape":
            sightings += len(r.get("sightings", []))
            family = tuple(r.get(k, "unknown").strip() for k in ("invariant", "miss"))
            if all(label and label.casefold() != "unknown" for label in family):
                families[family].append(r)
            for key in GROUPS:
                groups[key][r.get(key, "unknown")].append(r)
    report = {}
    lines = [f"Independent escapes  {counts['escape']} · additional sightings  {sightings} · guard health {health}"]
    repeats = []
    for (invariant, miss), members in sorted(families.items()):
        if len(members) < 2:
            continue
        question = "Which shared decision, contract or ownership check could prevent these failures?"
        proposal = next((r["improvement"] for r in members if r.get("improvement")), None)
        repeats.append(dict(invariant=invariant, miss=miss, ids=[r["id"] for r in members],
                            sightings=sum(len(r.get("sightings", [])) for r in members),
                            question=question, improvement=proposal))
        lines.append(f"Review together · {len(members)} independent defects · {miss} · {invariant}")
        for member in members:
            lines.append(f"  {member['id']}  {member.get('vf', '')}  {member['symptom']}")
        lines.append(question)
        if proposal:
            lines.extend(f"  {label}  {proposal[key]}" for key, label in (
                ("cause", "Common cause"), ("change", "Proposal"), ("example", "Counterexample"), ("limit", "Still open")))
    for key, buckets in groups.items():
        report[key] = {}
        for name, members in sorted(buckets.items(), key=lambda item: (-len(item[1]), item[0])):
            total = sum(len(r.get("sightings", [])) for r in members)
            ids = [r["id"] for r in members]
            report[key][name] = {"defects": len(ids), "sightings": total, "ids": ids}
            examples = ", ".join(ids[:2]) + (" …" if len(ids) > 2 else "")
            lines.append(f"{key}  {name}  · defects {len(ids)} · sightings {total} · {examples}")
    for r in rows:
        lines += [f"{r['id']}  {r.get('classification', 'unknown')}  {r['evidence']}",
                  f"  {r.get('owner', 'Unassigned')}  {r['next']}"]
    return lines, {"counts": dict(counts), "sightings": sightings, "patterns": report, "families": repeats}


def check_pin(record):
    """Preserve the named VF-150 check. Other views report recorded facts only."""
    from build.checks import replay

    try:
        setups, = replay.components(["setups"])
        if setups.broken:
            return "unverified", setups.broken
        case = json.loads((replay.ROOT / "replays/setups/made-up-vf-150.json").read_bytes())
        expected = record["differential"]
        if case["id"] != "made-up/vf-150" or replay.right(case) != expected["fixed"]:
            return "unverified", "the saved case or its expected answer changed"
        answer = replay.ask(setups, case["input"])
    except (SystemExit, OSError, KeyError, TypeError, ValueError, replay.Refused) as error:
        return "unverified", str(error)
    if answer == expected["fixed"]:
        return "matched", answer
    if answer == expected["failure"]:
        return "reproduced", answer
    return "unverified", answer


def outcomes(answer):
    if isinstance(answer, dict) and set(answer) == {"unshallowed", "held", "other"}:
        return ", ".join(f"{how} " + ("rejected at " + ", ".join(errors) if errors else "accepted")
                         for how, errors in answer.items())
    if isinstance(answer, dict) and "raises" in answer:
        return f"{answer['raises']} {answer.get('says', '')}"
    return str(answer)


def guard_summary(links, issues):
    if issues:
        return "broken"
    if not links:
        return "no linked guards"
    return f"{len(links)} linked, {sum(g['demonstrated'] for g in links)} demonstrated, execution not checked"


def health(root, rows, *, inventory=None):
    from build.checks import guard_links
    if not any(selectors(r) for r in rows):
        return {"guardHealth": "no linked guards", "guards": [], "issues": []}
    selected, issues = guard_links.inspect(root, rows, inventory=inventory, scope={r["id"] for r in rows})
    links = [dict(g, linked=True, execution="not checked") for g in selected]
    return {"guardHealth": guard_summary(links, issues), "guards": links, "issues": issues}


def strategy(root, query=None):
    """A test can protect a fault while some of its claims still need review."""
    from build.checks import claim_strategy, test_costs
    rows = lookup(root, query)
    all_rows = records(root)
    inventory = json.loads((root / test_costs.INVENTORY_PATH).read_bytes())
    scope = query.removeprefix("./").rstrip("/") if query else None
    catalog = claim_strategy.catalog(root, all_rows, inventory)
    requested = {r.get("strategy") for r in rows}
    groups = [group for name, group in catalog.items()
              if name in requested or claim_strategy.matches(group, scope)]
    if not rows and groups:
        rows = [r for r in all_rows if r.get("strategy") in {g["id"] for g in groups}]
    data = health(root, rows)
    if any("unpairedGuards" in g for g in groups):
        from build.checks import fixture_selection, quick_tests
        problems = quick_tests.TimingProblems()
        fixture_selection.timings(groups, quick_tests.times(root=root, problems=problems), problems)
    reviewed = {place for g in catalog.values() for c in g["claims"] for place in recorded_places(c["selector"])}
    reviewed.update(claim_strategy.fixture_index(catalog)[1])
    scopes = recorded_places(scope) if scope else ()
    legacy = []
    for lang in ("python", "rust"):
        for test in inventory[lang]:
            target = test["file"] if lang == "python" else test_costs._rust_target(test["file"], root)
            selector = f"{target}::{test['name']}"
            if selector not in reviewed and (not scope or any(
                    s in (selector, test["file"], target) or test["file"].startswith(s + "/") or target.startswith(s + "/") for s in scopes)):
                legacy.append(dict(selector=selector, tier=test["tier"]))
    if query is not None and not (rows or groups or legacy):
        heading = "No match in escape records, strategies or the test inventory."
    else:
        heading = f"Guard health  {data['guardHealth']} · {len(legacy)} unreviewed tests in scope"
    lines = [heading, *data["issues"]]
    for row in rows:
        if row.get("strategy"):
            lines.append(f"{row['id']}  {row.get('vf', '')}  {row['next']}")
            if row.get("gap"):
                lines.append(f"  Gap  {row['gap']}")
            continue
        lines.append(f"{row['id']}  {row.get('invariant', row['symptom'])}")
        for guard in row.get("guards", []):
            g = next((g for g in data["guards"] if g["escape"] == row["id"] and g["selector"] == guard["selector"]), None)
            if g:
                proof = "demonstrated" if g["demonstrated"] else "not demonstrated"
                lines += [f"  {g['tier']}  {g['identity']}  ({proof})", f"    {guard.get('claim', row['symptom'])}"]
        lines.append(f"  Open  {row.get('gap', row['next'])}")
    lines.extend(claim_strategy.describe(groups))
    if query and not rows and legacy:
        lines += [f"  unreviewed  {r['tier']}  {r['selector']}" for r in legacy]
    return lines, dict(data, records=rows, strategies=groups, unreviewed=len(legacy), legacy=legacy if query else [])


def view(root, query=None, *, files=None, grouped=False, search=None, needs_work=False, anchors=None):
    rows = lookup(root, query, files=files, search=search)
    data = {"records": rows, **health(root, rows)}
    if files is not None:
        data["changedIds"] = changed_ids(files)
    if needs_work:
        return outstanding(root, rows, data, anchors)
    if grouped:
        lines, groups = patterns(rows, data["guardHealth"])
        return lines, {**data, **groups}
    lines = summary(rows, files or (), data["guardHealth"])
    if query in ("VF-150", PIN) and files is None:
        pin = next((r for r in rows if r["id"] == PIN), None)
        if pin:
            status, answer = check_pin(pin)
            data.update(status=status, current=answer)
            lines = [f"VF-150  verification/findings.md#vf-150  {pin['id']}", pin["symptom"], pin["evidence"],
                     "Reader  projects/java-proof-workflow/workloads/setup.py::lock_problems with jobs/schema/input-lock.schema.json",
                     "Replay  python3 lib/tools/replay.py run setups", *selectors(pin), f"Guard health  {data['guardHealth']}",
                     f"{pin['head'][:12]}  {outcomes(pin['differential']['failure'])}",
                     f"{pin['fix'][:12]}  {outcomes(pin['differential']['fixed'])}",
                     f"Current replay  {status}  {outcomes(answer)}", pin["lesson"], f"Still to confirm  {pin['settledBy']}"]
            if len(rows) > 1:
                lines += summary([r for r in rows if r is not pin])
    return lines, data
