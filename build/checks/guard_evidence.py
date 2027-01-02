"""Verify only the requested obligations in one private test run. Never replay or start a test here."""
from collections import Counter, defaultdict
from itertools import takewhile
import json
from pathlib import Path
import re
import subprocess

import default_run
from build.checks import escapes, guard_links, run_evidence


def _read(folder, relative):
    path = folder / relative
    if not path.is_file() or path.resolve() != path:
        raise ValueError("missing or indirect private evidence")
    return json.loads(path.read_bytes())


def _packages(file, present):
    """The folders whose names are part of a Python test's full name: upward from its file, as long as each has an __init__.py."""
    return list(takewhile(present, (str(folder / "__init__.py") for folder in Path(file).parents)))


def _moved(root, file, earlier, saved):
    """The module of a Python test at the EARLIER place of FILE, by the packages that SAVED, the content of one commit, has there.
    From the test up to the folder that moved, that one too, each folder has to be a package now as then. Those above are others."""
    moved = len(Path(file).parts) - len(Path(run_evidence.move_of(file)[0]).parts)
    before = _packages(earlier, lambda p: saved(p) is not None)
    if len(before[:moved]) != len(_packages(file, lambda p: (root / p).exists())[:moved]):
        raise ValueError("the packages around the selected test differ from that revision")
    return ".".join([*(Path(p).parent.name for p in reversed(before)), Path(earlier).stem])


def revision(root, rev, links):
    """Read the named revision or the last jj snapshot without snapshotting the working copy.

    A test that moved since REV is read at its earlier place. Its link then has the target and the name of that time, by
    which a run knows it. Everything that is compared for a test that stayed is compared for it too."""
    import git_objects

    tests = [g for g in links if g["kind"] != "replay"]
    own = {g["file"] for g in tests}
    files = {*(g["file"] for g in links), *(f"{escapes.FOLDER}/{g['escape']}.json" for g in links if "escape" in g),
             *(f"replays/{g['target']}/component.py" for g in links if g["kind"] == "replay")}
    earlier = {f: place for f in own if (place := run_evidence.earlier_place(f))}
    inventory = "lib/tests/costs.json"
    python = {g["file"] for g in links if g["kind"] == "python"}

    def jj(*args):
        return subprocess.run(["jj", "--ignore-working-copy", "--quiet", *args], cwd=root, capture_output=True, text=True)

    with git_objects.offline():
        if not rev:
            rev = jj("log", "--no-graph", "-r", "@", "-T", "commit_id").stdout.strip()
        if not re.fullmatch("[0-9a-f]{12,64}", rev):
            raise ValueError("give a Git revision of at least 12 hex digits")
        commit = git_objects.git(root, "rev-parse", "--verify", rev + "^{commit}").stdout.decode().strip()
        if not re.fullmatch("[0-9a-f]{40,64}", commit):
            raise ValueError("revision unavailable")
        tree = git_objects.git(root, "rev-parse", "--verify", commit + "^{tree}").stdout.decode().strip()
        wanted = [(commit, f) for f in (*files, *earlier.values(), *(p for f in python for at in (f, earlier.get(f)) if at
                                                                    for p in _packages(at, lambda _: True)))]
        if tests:
            wanted.append((commit, inventory))
        saved = git_objects.tree_files(root, jj, wanted)
        # A commit that has today's place is read there, whatever else it holds.
        places = {f: at for f, at in earlier.items() if saved[commit, f] is None and saved[commit, at] is not None}
        if any(saved[commit, places.get(f, f)] != (root / f).read_bytes() for f in files):
            raise ValueError("the selected definition differs from that revision")
        if any(_packages(f, lambda p: (root / p).exists()) != _packages(f, lambda p: saved[commit, p] is not None)
               for f in python - places.keys()):
            raise ValueError("the packages around the selected test differ from that revision")
        modules = {f: _moved(root, f, places[f], lambda p: saved[commit, p]) for f in python & places.keys()}
        if tests:
            old = json.loads(saved[commit, inventory] or b"{}")
            for g in tests:
                name = g["selector"].partition("::")[2]
                at = places.get(g["file"], g["file"])
                # Registered at both places, a test that moved is ambiguous there, as it is in today's register.
                entries = [r for r in old.get(g["kind"], []) if r["file"] in (at, g["file"]) and r["name"] == name]
                if len(entries) != 1 or entries[0]["file"] != at or (entries[0]["tier"], entries[0].get("retier") == "pending") != (g["tier"], g["pending"]):
                    raise ValueError("the selected test tier differs from that revision")
        for g in tests:    # only once nothing was refused
            if g["file"] in places:
                name = g["selector"].partition("::")[2]
                g.update(target=run_evidence.earlier_place(g["target"]) or g["target"],
                         **(dict(name=f"{modules[g['file']]}.{name}") if g["kind"] == "python" else {}))
    return commit, tree


def _case(doc, link):
    data = doc.get("replayEvidence")
    if not data or data.get("schema") != "saved-replays/v1":
        return "unavailable"
    rows = [r for r in data["cases"] if (r["component"], r["id"]) == (link["target"], link["name"])]
    if not rows:
        return "left out" if data["complete"] else "incomplete"
    if len(rows) != 1:
        return "ambiguous"
    row, = rows
    if row["file"] != Path(link["file"]).name or row["digest"] != link["digest"]:
        return "mismatch"
    if row["status"] == "matched" and data["complete"] is not True:
        return "incomplete"
    return row["status"] if row["status"] in ("matched", "mismatch", "refused", "timed out", "unavailable") else "incomplete"


def _version(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def read_attempt(folder, doc, ref, *, saved=None):
    """Follow one receipt reference to its structured sibling without opening the log."""
    slot = ref["log"]
    if not re.fullmatch("[0-9a-f]{32}/output.log", slot):
        raise ValueError("invalid attempt reference")
    relative = Path(slot).with_name("attempt.json")
    if saved is None:
        row = _read(folder, relative)
    else:
        # Only share the decoded file. A failed or changing read stays unavailable for this target.
        if slot not in saved:
            saved[slot] = None
            before = _version(folder / relative)
            value = _read(folder, relative)
            if before == _version(folder / relative):
                saved[slot] = value
        row = saved[slot]
        if row is None:
            raise ValueError("attempt unavailable or changed during read")
    if row.get("run") != doc["id"] or any(row[k] != ref[k] for k in ("log", "target", "number")):
        raise ValueError("attempt identity differs from its reference")
    return row


def _attempt(folder, doc, link, saved=None):
    target, name = link["target"], link["name"]
    targets = doc["selected"] if link["kind"] == "python" else doc.get("rustTargets", [])
    if not isinstance(targets, list):
        return "unavailable"
    selected = target in targets
    first, again = [], []
    for ref in doc["attempts"]:
        if ref["target"] != target:
            continue
        row = read_attempt(folder, doc, ref, saved=saved)
        if row["build"] is True:
            continue
        if row["build"] is not False or not selected or type(row["number"]) is not int:
            return "incomplete"
        cases = [c["status"] for c in row["cases"] if c["name"] == name]
        if row["number"] == 1:
            first.append((row, cases))
        elif row["number"] > 1 and (cases or name in (row.get("case"), *(row.get("command") or ()))):
            again.append((row, cases))
        elif row["number"] < 1:
            return "incomplete"
    if len(first) > 1 or len(again) > 1:
        return "ambiguous"
    before = _outcome(*first[0], link, _planned(first[0][0])) if first else "unavailable" if selected else "left out"
    if not again or not again[0][1]:  # a retry that never got to the case leaves the first result as it is
        return before
    (row, cases), = again
    after = _outcome(row, cases, link, _planned(row) if link["kind"] == "python" else bool(first) and _repeats(first[0][0], row, name))
    if (link["kind"] == "python" and before == "mismatch" and cases == ["passed"]
            and after in ("incomplete", "matched") and (row["exit"] == 1 or run_evidence.failure_names(row))):
        # A complete Python retry can fail for a sibling. This never supplies a first pass.
        return "retry-only" if _mixed_retry(doc, link, first[0][0], row) else "incomplete"
    if after != "matched":
        return after
    return {"mismatch": "retry-only", "matched": "ambiguous"}.get(before, "incomplete")


def _planned(row):
    """Whether an attempt ran exactly what its saved plan names."""
    plan = row.get("planned")
    return isinstance(plan, list) and Counter(plan) == Counter(c["name"] for c in row["cases"])


def _mixed_retry(doc, link, first, retry):
    """Check the two attempts written by python_results when some but not all failures recover."""
    target, name = link["target"], link["name"]
    refs = [ref for ref in doc["attempts"] if ref["target"] == target]
    if (doc["result"] != "failed/incomplete" or doc["selected"].count(target) != 1
            or not isinstance(doc["failed"], list) or doc["failed"].count(target) != 1
            or not isinstance(doc["recovered"], list) or target in doc["recovered"]
            or [ref["number"] for ref in refs] != [1, 2] or any(type(ref["number"]) is not int for ref in refs)):
        return False
    profile = first["profile"]
    if (not _in_tier(link, profile) or profile["TEST_COST"] != profile["JVMCONTRACT_TEST_TIER"]
            or retry["profile"] != profile or not isinstance(first["cwd"], str) or not first["cwd"] or first["cwd"] != retry["cwd"]):
        return False
    module = name.rsplit(".", 2)[0]
    for attempt in (first, retry):
        command, cases = attempt["command"], attempt["cases"]
        names = [c["name"] for c in cases]
        if (not isinstance(command, list) or len(command) < 4 or not all(isinstance(s, str) and s for s in command)
                or command[:2] != first["command"][:2] or Path(command[1]).name != "unittest_evidence.py"
                or Path(command[2]).parts[-3:] != (doc["id"], Path(attempt["log"]).parent.name, "cases.json")
                or command[3] != module or command[4:] != first["command"][4:] or attempt["case"] is not None):
            return False
        if (attempt["complete"] is not True or attempt["unexecuted"] != [] or attempt["fixtureErrors"] != []
                or not _ended(attempt, 1) or attempt["failureKind"] != ("test-error" if attempt["errors"] else "assertion")
                or not _planned(attempt) or len(names) != len(set(names)) or names != attempt["order"]
                or any(not n or not n.isprintable() for n in names)
                or any(c["status"] not in ("passed", "skipped", "failed", "error") for c in cases)):
            return False
    failed = run_evidence.failure_names(first)
    if (name not in failed or set(retry["planned"]) != failed or retry["leftOut"] is not True
            or not run_evidence.failure_names(retry)):
        return False
    # tier_runs names the tier's methods with -k. The retry further restricts that same command by environment.
    filters = first["command"][4:]
    if doc.get("scope") == "fixture-selection":
        if filters != ["--exact"] or profile["TEST_COST"] != "tool":
            return False
    elif profile["TEST_COST"] in ("proof", "timing"):
        from build.checks import unittest_evidence

        if (len(filters) % 2 or any(flag != "-k" for flag in filters[::2])
                or not {unittest_evidence.name(n) for n in failed}.issubset(filters[1::2])):
            return False
    elif filters:
        return False
    # Check the writer's account against the observations, never the reverse.
    recovered = sorted(c["name"] for c in retry["cases"] if c["status"] == "passed")
    expected = run_evidence.suite(target, first, "failed/incomplete", first)
    unresolved = failed.difference(recovered)
    remaining = run_evidence.counts([c for c in first["cases"] if c["name"] in unresolved])
    expected.update(recoveredCases=recovered, failed=remaining["failed"], errors=remaining["errors"])
    fields = ("log", "case", "number", "exit", "termination", "seconds", *run_evidence.counts([]))
    expected["attempts"] = [{key: row.get(key) for key in fields} for row in (first, retry)]
    suites = [s for s in doc["suites"] if s["target"] == target]
    return len(suites) == 1 and all(suites[0].get(k) == value for k, value in expected.items())


def _repeats(first, row, name):
    """Whether ROW is a retry of this one case as the Rust harness makes it after the attempt FIRST, in which it failed.

    The harness repeats each failed case alone and saves no plan for that. What it saves is the command: the one of the first
    attempt, in the same executable, with this case alone. The executable is known by its path only."""
    command, folder = first.get("command"), first.get("cwd")
    if type(command) is not list or not all(isinstance(word, str) for word in (*command, folder)) or not (folder and command and command[0]):
        return False
    cut = command.index("--exact") if "--exact" in command else len(command)
    asked = [word for word in command[cut + 1:] if not word.startswith("--")]
    failed = (first.get("case") is None and _planned(first) and (cut == len(command) or Counter(asked) == Counter(first["planned"]))
              and _ended(first, 101) and first.get("failureKind") == "assertion" and [c["status"] for c in first["cases"] if c["name"] == name] == ["failed"])
    passed = ((row["number"], row.get("case"), row.get("command")) == (2, name, [*command[:cut], "--exact", name])
              and row.get("planned") in (None, [name]) and [c["name"] for c in row["cases"]] == [name] and _ended(row, 0))
    # The runner gives both variables of a tier the same value (test_costs.run_tier), and tests read either.
    tier = first["profile"].get("TEST_COST") == first["profile"].get("JVMCONTRACT_TEST_TIER")
    return failed and passed and tier and all(row.get(k) == first[k] for k in ("cwd", "profile"))


def _ended(row, code):
    """Whether everything in the record agrees that the attempt ended with CODE and these results."""
    return (row["exit"] == code and row.get("termination") == {"exit": code} and _counted(row)
            and all(type(n) is int for n in (row["exit"], row["termination"]["exit"], *map(row.get, run_evidence.counts([])))))


def _counted(row):
    return all(row.get(k) == n for k, n in run_evidence.counts(row["cases"]).items())


def _outcome(row, cases, link, meant):
    """What an attempt shows about its CASES of one name. MEANT is whether its record shows that it ran what it was to run."""
    if row.get("failureKind") == "timeout" or row["exit"] == 124:
        return "timed out"
    if row["complete"] is not True or row.get("unexecuted") or row.get("fixtureErrors"):
        return "incomplete"
    if not cases:
        return "left out"
    if len(cases) != 1:
        return "ambiguous"
    if cases[0] != "passed":
        return {"skipped": "skipped", "failed": "mismatch", "error": "mismatch"}.get(cases[0], "incomplete")
    if type(row["exit"]) is not int or row["exit"] != 0 or row.get("failureKind") or not meant or not _counted(row):
        return "incomplete"
    return "matched" if _in_tier(link, row.get("profile") or {}) else "left out"


def _in_tier(link, profile):
    """Whether a run with the settings PROFILE runs the guard's tier."""
    tier = "tool" if link["pending"] else link["tier"]
    return profile.get("TEST_COST" if link["kind"] == "python" else "JVMCONTRACT_TEST_TIER") in (("unit", "tool") if tier == "unit" else (tier,))


def _coverage(folder, doc, tree, root):
    """Return a shared execution status and reason when the receipt cannot cover any selector."""
    try:
        if doc["schema"] != "test-run/v1" or doc["id"] != folder.name:
            return "unavailable", "run receipt has the wrong schema or run ID"
        if doc.get("result") not in ("clean-pass", "verified-retry", "failed/incomplete"):
            return "incomplete", "run result incomplete"
        if doc.get("treeVerified") is not True or not all(re.fullmatch("[0-9a-f]{40,64}", doc.get(k, "")) for k in ("tree", "endTree")):
            return "incomplete", "run tree unverified"
        if not all(default_run.covers(doc["tree"], other, root) for other in (tree, doc["endTree"])):
            return "stale tree", "run does not cover the revision and end tree"
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return "unavailable", "run receipt unavailable"
    return None, None


def _execution(folder, doc, link, saved=None):
    try:
        return _case(doc, link) if link["kind"] == "replay" else _attempt(folder, doc, link, saved)
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return "unavailable"


def assess(folder, doc, link, tree, root):
    """A summary, a build, a namesake in a different target or a proxy proves nothing here."""
    status, _ = _coverage(folder, doc, tree, root)
    return status or _execution(folder, doc, link, {})


def _other_claims(refs, pending, saved, invalid):
    """A damaged receipt can assign one slot to several targets. Only its recorded target can use it.

    A foreign row ends the current target's scan, so at most one such row can need a turn next.
    For other claimants remember only the first invalid slot in receipt order. Earlier errors still win.
    """
    next_target, carry = None, {}
    if saved and pending:
        for i, ref in enumerate(refs):
            if not isinstance(ref, dict):
                continue
            target, slot = ref.get("target"), ref.get("log")
            if not isinstance(target, str) or not isinstance(slot, str) or target not in pending or slot not in saved:
                continue
            row = saved[slot]
            if isinstance(row, dict) and row.get("target") == target:
                next_target, carry = target, {slot: row}
            elif target not in invalid or i < invalid[target][0]:
                invalid[target] = i, slot
    return next_target, carry


def _assess_many(folder, doc, links, tree, root):
    """Keep only one target's attempts, returning individual answers in the original order."""
    status, problem = _coverage(folder, doc, tree, root)
    answers = [status] * len(links)
    if not status:
        groups = defaultdict(list)
        for i, link in enumerate(links):
            if link.get("kind") == "replay" or not isinstance(link.get("target"), str):
                answers[i] = _execution(folder, doc, link)
            else:
                groups[link["target"]].append(i)
        invalid, saved, target = {}, {}, None
        while groups:
            if target is None:
                target = next(iter(groups))
            if target in invalid:
                saved[invalid.pop(target)[1]] = None
            for i in groups.pop(target):
                answers[i] = _execution(folder, doc, links[i], saved)
            target, saved = _other_claims(doc.get("attempts", ()), groups, saved, invalid)
    return answers, problem


def planned(root, changed, inventory, reached, runs, replays):
    """The guards that the records of the CHANGED files name, each with what a run is going to do with it: "planned", or why it is left
    out. REACHED are the test targets that the change reaches, RUNS those that the quick filter keeps (test_costs.tier_runs), and
    REPLAYS says whether the saved cases are asked. Reads the records and the sources of their guards, and starts nothing."""
    rows = escapes.lookup(root, files=changed)
    names = {selector.partition("::")[2] for r in rows for selector in escapes.selectors(r)}
    few = {lang: [test for test in inventory[lang] if test["name"] in names] for lang in ("python", "rust")} if names else inventory
    links, errors = guard_links.inspect(root, rows, inventory=few, scope={r["id"] for r in rows})
    if errors:  # an empty answer would say that nothing is linked
        raise ValueError(errors[0])
    commands = {label: (argv, env) for label, argv, env, _ in reached}
    left = {label: env.get("ITL_TESTS_LEFT_OUT", "").split("\n") for label, _, env, _ in runs}

    def fate(link):
        if link["kind"] == "replay":
            return "planned" if replays else "file not reached"
        target, name = link["target"], link["selector"].partition("::")[2]
        # A Cargo workspace is one target here. Its --test names say which files it takes.
        prefix = run_evidence.engine_prefix(target)
        label = target if link["kind"] == "python" else "cargo test (engine)" if prefix else "cargo test"
        argv, env = commands.get(label, ((), {}))
        if link["kind"] == "rust" and prefix and "--manifest-path" in argv:
            at = argv.index("--manifest-path") + 1
            if at == len(argv) or argv[at] != prefix + "Cargo.toml":
                return "file not reached"
        only = [argv[i + 1] for i, word in enumerate(argv) if word == "--test"]
        if not argv or only and Path(target).stem not in only:
            return "file not reached"
        if not _in_tier(link, env):
            return "other tier"
        return "planned" if label in left and name not in left[label] else "time filter"

    return [(link, fate(link)) for link in links]


def selection(root, plan, run=None):
    """PLAN as rows for a reader. With RUN, a finished one, a planned guard has its result there. The same rules as in `verify` decide."""
    rows, planned = [], []
    for link, status in plan:
        # The quick filter and the timings know a moved test by its place today. A saved case has only its file.
        rows.append(dict(escape=link["escape"], selector=link["selector" if link["kind"] == "replay" else "identity"], status=status))
        if run and status == "planned":
            planned.append((link, rows[-1]))
    if planned:
        answers, _ = _assess_many(run.folder, run.doc, [link for link, _ in planned], run.doc["tree"], root)
        for (_, row), found in zip(planned, answers, strict=True):
            row["status"] = "unavailable" if found == "left out" else found
    return rows


def told(rows):
    """ROWS in lines: how many of each status, and every guard that isn't shown as run and passed."""
    by = Counter(r["status"] for r in rows)
    return [f"guards of earlier defects here: {', '.join(f'{n} {status}' for status, n in by.items())}",
            *(f"  {r['status']}: {r['selector']}  ({r['escape']})" for r in rows if r["status"] not in ("matched", "planned"))]


def _check_run(run):
    if not re.fullmatch(r"[0-9a-f]{32}", run):
        raise ValueError("give the 32 hex digits of a test run ID")


def _receipt(run):
    folder = run_evidence.home().resolve() / run
    try:
        return folder, _read(folder, "run.json")
    except (OSError, ValueError):
        return folder, {}


def verify(root, run, *, escape=None, guard=(), rev=None):
    _check_run(run)
    if escape is not None and not escape.startswith(("VF-", "esc-")):
        raise ValueError("give an escape ID or VF")
    rows = escapes.lookup(root, escape)
    links, errors = guard_links.inspect(root, rows, scope={r["id"] for r in rows})
    if errors:
        raise ValueError("guard metadata · " + errors[0])
    if guard:
        for query in guard:
            if not any(query in (g["selector"], g["identity"]) for g in links):
                raise ValueError("no such guard in the requested scope")
        links = [g for g in links if set(guard).intersection((g["selector"], g["identity"]))]
    if not links:
        raise ValueError("no active guards for this request")
    folder, doc = _receipt(run)
    commit, tree = revision(root, rev, links)
    answers, _ = _assess_many(folder, doc, links, tree, root)
    for link, answer in zip(links, answers, strict=True):
        link.update(linked=True, execution=answer)
    return dict(run=run, revision=commit, tree=tree, guards=links,
                passed=all(g["execution"] == "matched" for g in links))


def compare(root, ids, run, rev, anchors, *, receipt=None):
    """Join current follow-up and one receipt. Scope metadata checks to each record as in verify(escape=...)."""
    register = {r["id"]: r for r in escapes.records(root)}
    records, links = [], []
    inventory = guard_links.WorkingInventory(root)
    for key in dict.fromkeys(ids):
        if key not in register:
            records.append(dict(id=key, missing=True, guards=[]))
            continue
        row = register[key]
        health = escapes.health(root, [row], inventory=inventory)
        follow, = escapes.follow_ups(root, [row], health["guards"], anchors)
        found = {g["selector"]: dict(g, execution="unavailable") for g in health["guards"]}
        guards = [found.get(s, dict(selector=s, linked=False, demonstrated=False, execution="unavailable"))
                  for s in escapes.selectors(row)]
        if not health["issues"]:
            links.extend(found.values())
        fields = {k: row[k] for k in ("id", "owner", "gap", "next", "settledBy") if k in row}
        records.append(dict(fields, followUp=follow, guards=guards, issues=health["issues"]))

    del inventory  # Release the current register before the independent revision check reads its pinned copy.
    return results_and_receipt(root, run, rev, links, dict(run=run, requestedRevision=rev, records=records), receipt=receipt)[0]


def results(root, run, rev, links, data):
    """Give each of LINKS its execution in RUN or its own problem, and DATA the commit, its tree and a problem that all of them share."""
    return results_and_receipt(root, run, rev, links, data)[0]


def results_and_receipt(root, run, rev, links, data, *, receipt=None):
    """Keep the exact receipt used for coverage available to the private named-test reader."""
    try:
        _check_run(run)
        if not rev:
            raise ValueError("give an explicit Git revision")
        commit, tree = _definitions(root, rev, links)
        if not re.fullmatch("[0-9a-f]{40,64}", tree):
            raise ValueError("revision tree unavailable")
        data.update(revision=commit, tree=tree)
        folder, doc = receipt if receipt is not None else _receipt(run)
    except (ValueError, OSError) as error:
        return dict(data, problem=str(error)), None
    eligible = [link for link in links if "problem" not in link]
    answers, problem = _assess_many(folder, doc, eligible, tree, root)
    if problem:
        data["problem"] = problem
    for link, answer in zip(eligible, answers, strict=True):
        link["execution"] = answer
    return data, (folder, doc)


def _definitions(root, rev, links):
    """On a batch refusal check each selector against the same commit, including its record file."""
    # The inventory at the named revision can also be missing fields or have an older shape.
    unreadable = (ValueError, OSError, KeyError, TypeError, AttributeError)
    try:
        return revision(root, rev, links)
    except unreadable:
        commit, tree = revision(root, rev, [])
    for link in links:
        try:
            if revision(root, commit, [link]) != (commit, tree):
                raise ValueError("revision tree changed")
        except unreadable as error:
            link["problem"] = str(error) if isinstance(error, ValueError) else "definition unavailable"
    return commit, tree
