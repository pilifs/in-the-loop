"""Register an admitted brief's ordered comparisons from its completed setup, without dispatch."""
import json
from pathlib import Path
import re
import subprocess

from factory.briefs import durable_brief
from factory.briefs import queue_order
import project_evidence as evidence
import project_pr
import project_routing as routing
from factory.briefs import queue_state
from factory.briefs import run_record
from factory.briefs.queue_settings import Problem

import immutable


def owns_phase(entry, run):
    queued = run["queue"]
    stage = queued["phase"]
    if entry.get("name") != queued["entry"] or entry.get("deadLetter") or entry.get("state") in ("done", "removed"):
        return False
    return entry.get("runs", {}).get(stage) == run["name"] and entry.get("state") == stage


def reserve_cases(data, cases, run):
    """Check the whole set under the watcher lock before extending the brief's ownership."""
    name = run["queue"]["entry"]
    for case in cases:
        other = next((e for e in queue_state.everywhere(data) if case in e.get("ownedCases", [])
                      and e["name"] != name and e["state"] not in ("removed", "done")), None)
        if other:
            raise Problem(f"{case} already belongs to {other['name']}")
    entry = next((e for e in data["entries"] if owns_phase(e, run)), None)
    if entry is None:
        raise Problem(f"the {run['queue']['phase']} run {run['name']} no longer owns {name}")
    owned = entry.get("ownedCases", [])
    if added := [case for case in cases if case not in owned]:
        queue_state.update_entry(entry, ownedCases=[*owned, *added])


def batch_record(batch_id, urls, records):
    """Keep the input positions at their resolved case identities."""
    by_url = {r["url"]: r for r in records}
    members = [{"position": i, "url": url, "case": str(project_pr.folder(by_url[url]))} for i, url in enumerate(urls, 1)]
    path = Path("verification/project-submissions") / batch_id / (queue_state.digest(members) + ".json")
    return path, immutable.encoded({"schema": "project-submission/v1", "members": members})


def owner(root, home, run, data):
    record = run.read()
    queued = record.get("queue") or {}
    if (root == home or record.get("name") != run.name or not record.get("session") or not run.running()
            or Path(record["folder"]).resolve() != root or queued.get("phase") != "domain"
            or queued.get("kind") != "pull-requests" or queued.get("settings", {}).get("proofMode") != "as-briefed"
            or not queued.get("definitionSha256")):
        raise Problem("project-register needs the active as-briefed PR domain in its own workspace")
    if intent := record.get("launchIntent"):
        from factory.briefs.writer_runs import process_identity
        loop = record.get("loop") or {}
        if (intent != loop.get("launchIntent") or not loop.get("processIdentity") or not loop.get("pid")
                or loop["processIdentity"] != process_identity(loop["pid"])):
            raise Problem("the selected domain controller is stale")
    entries = [e for e in data["entries"] if owns_phase(e, record)]
    if len(entries) != 1:
        raise Problem("the domain no longer owns this queue entry")
    entry = entries[0]
    if ("domain-start" not in entry["done"] or "domain-land" in entry["done"]
            or (entry.get("generation") or 0) != (record.get("memberGeneration") or 0)
            or entry.get("durableBrief", {}).get("definitionSha256") != queued["definitionSha256"]):
        raise Problem("the domain generation or brief changed")
    return record, entry["copy"]


def reproduced(url, before, after):
    """The comparison of one pull request and the routing decision its two pinned trees give in the local mirror."""
    owner_name, repo, _ = project_pr.identity(url)
    project = f"{owner_name}/{repo}"
    pair = dict(schema="project-pr-comparison/v1", kind="landed", url=url, repository=project,
                before=before, after=after, compare=f"https://github.com/{project}/compare/{before}...{after}")
    mirror = routing.mirror_for(pair)
    return pair, mirror, routing.classify(routing.tree_packet(pair, mirror)) if mirror else None


def contradiction(decision, expected):
    """How a decision differs from the one its brief's index names, or None."""
    given = routing.digest(decision)
    return f"the pinned trees give decision {given} and the index names {expected}" if given != expected else None


def comparison(source, case, lock, expected, run):
    """The admitted decision digest covers the PR, revisions, complete source routing and both trees."""
    url = project_pr.canonical(case["pullRequest"])
    before, after = (project_pr.sha(case["revisions"][side], side) for side in ("parent", "fix"))
    pair, mirror, decision = reproduced(url, before, after)
    if not mirror:
        raise Problem(f"{url}: the project mirror is unavailable")
    project, number = pair["repository"], project_pr.identity(url)[2]
    trees = [(role["as"], row["commit"], row["tree"]) for row in lock["entries"]
             if row["kind"] == "revision" and row["source"] == case["source"]
             for role in row["cases"] if role["case"] == case["case"]]
    # Say which check failed. The admitted index stays the authority: a person corrects it, and nothing is registered meanwhile.
    differs = ("the complete source inventory is missing" if not decision["complete"]
               else f"the route is {decision['decision']}" if decision["decision"] not in ("build-proof", "focused")
               else "the input lock pins other trees" if sorted(trees) != sorted(
                   (side, pin, decision["trees"][side]) for side, pin in case["revisions"].items())
               else contradiction(decision, expected))
    if differs:
        raise Problem(f"{url}: the pinned revisions, trees or executable routing differ from the comparison index: {differs}")
    steps = int(routing.git(mirror, "rev-list", "--count", "--first-parent", before + ".." + after))
    if not steps or routing.git(mirror, "rev-parse", "--verify", f"{after}~{steps}").decode().strip() != before:
        raise Problem(f"{url}: the registered parent must precede the landing on its first-parent chain")
    second = routing.git(mirror, "rev-parse", "--verify", after + "^2", required=False)
    title = routing.git(mirror, "log", "-1", "--format=%s", after).decode().strip()
    pair.update(title=title or f"{project}#{number}", submittedHead=second.decode().strip() if second else None,
                targetTip=None, method=f"Brief case {case['case']} matches the setup lock and the first-parent history.",
                entry=project_pr.run_name(pair), parentRun=run.name, routingSha256=expected, setup=source)
    return pair, decision


def comparison_index(body):
    # Decision hashes bind the URL and revisions as well as the exact source classification.
    # Only the admitted comparison table can supply them. Ignore other digests in the brief.
    sections = re.split(r"^## Comparison index[ \t]*$", body, flags=re.M)
    if len(sections) != 2:
        raise Problem("expected one comparison index in the admitted brief")
    table = [line for line in sections[1].split("\n## ", 1)[0].splitlines() if line.startswith("|")]
    if len(table) < 3 or not table[0].rstrip().endswith("Decision SHA-256 |"):
        raise Problem("missing decision hashes in the comparison index")
    index = []
    for line in table[2:]:
        cells = [field.strip() for field in line.split("|")]
        digest = re.fullmatch(r"`([0-9a-f]{64})`", cells[-2])
        if cells[-1] or not digest or not cells[1]:
            raise Problem("expected one decision hash for each indexed case")
        index.append((cells[1], digest[1]))
    return index


def named_pair(body, name):
    """The pull request and the two commits that a brief's own section on a case names, or None."""
    section = re.search(rf"^## {re.escape(name)}(?![\w-]).*?(?=^## |\Z)", body, re.M | re.S)
    found = section and re.search(r"https://github\.com/([\w.-]+/[\w.-]+)/compare/([0-9a-f]{40})\.\.\.([0-9a-f]{40})", section[0])
    pull = found and re.search(rf"https://github\.com/{re.escape(found[1])}/pull/[0-9]+", section[0])
    return (project_pr.canonical(pull[0]), found[2], found[3]) if pull else None


def index_check(body):
    """What registration would say of a brief's index, as far as the brief and this machine's mirrors can tell before
    any setup: the cases whose digest their pinned trees contradict, and those that can't be judged here yet."""
    wrong, open_ = [], []
    for name, expected in comparison_index(body):
        pair = named_pair(body, name)
        try:
            decision = reproduced(*pair)[2] if pair else None
        except subprocess.TimeoutExpired:
            raise Problem(f"{name}: reading the project mirror timed out. Retry the comparison check.") from None
        if decision is None or not decision["complete"]:
            open_.append(name)
        elif said := contradiction(decision, expected):
            wrong.append(f"{name}: {said}")
    return wrong, open_


def registers(plan):
    """Whether a brief with these settings registers its comparisons itself."""
    return plan.get("kind") == "pull-requests" and plan.get("proofMode") == "as-briefed"


def has_index(body):
    return bool(re.search(r"^## Comparison index[ \t]*$", body, flags=re.M))


def before_domain(root, entry, plan):
    """What would stop the domain run's registration, said before the run is started: one wrong digest let a whole brief
    end without a measurement on 2026-12-22. None when nothing would, or when the brief registers nothing."""
    durable = entry.get("durableBrief") or {}
    if not registers(plan) or not durable.get("definitionSha256"):
        return None
    try:
        body = durable_brief.read_admitted(root / entry["copy"], durable["definitionSha256"])["body"]
        if not has_index(body):
            return None
        if request := asked_setup(root, entry):
            # A brief that uses another one's setup registers its own part of it.
            prepare(root, request, body, run_record.Run(root, entry["name"]), part=request.parent.name != entry["name"])
        elif wrong := index_check(body)[0]:
            raise Problem("; ".join(wrong))
    except (Problem, AttributeError, KeyError, OSError, TypeError, ValueError, subprocess.TimeoutExpired, evidence.job_setup.Problem) as exc:
        # Intake pins the approved text once work has begun, even after setup has landed.
        if entry.get("state") == "queued" and not queue_order.begun(entry):
            correction = f"review the correction with brief_queue.py intake update {entry['name']} --body FILE --reason TEXT"
        else:
            correction = "preserve the approved input and submit a corrected successor brief"
        return {"waitingFor": "registration", "why": f"the domain run could not register its comparisons: {exc}",
                "next": f"If the index is wrong, {correction}. For missing or unavailable inputs, restore them and retry brief_queue.py next."}
    return None


def asked_setup(root, entry):
    """The request that the record page of this brief's own setup run was written from, or None."""
    run = (entry.get("runs") or {}).get("setup")
    page = ((run_record.Run(root, run).read().get("setup") or {}).get("record")) if run else None
    if not page or not (root / page).is_file():
        return None
    found = re.search(r"^Written by `jobs/setup\.py record` from `(verification/[^`]+/request\.json)`", (root / page).read_text(), re.M)
    return Path(found[1]) if found else None


def prepare(root, request_path, body, run, part=False):
    request = evidence.load(evidence.within(root, request_path))
    setup = evidence.job_setup
    folder = Path(setup.folder_of(request))
    if folder / "request.json" != request_path or not request["cases"]:
        raise Problem("select the original setup request with its complete list of cases")
    saved = folder / "setup-record.json"
    record = evidence.load(evidence.within(root, saved))
    cases = request["cases"]
    index = comparison_index(body)
    names = [row["case"] for row in cases]

    def identity(row):
        return row["case"], row["source"], row["pullRequest"], row["revisions"]

    by_case = {case["case"]: identity(case) for case in cases}
    # Setup may ask an indexed comparison again under a name of its own, such as its landed tests on a
    # JVM with another default charset. That case is test evidence on the same pins. It is not registered.
    indexed = {name for name, _ in index}
    pins = [by_case[name][1:] for name in names if name in indexed]
    # Several briefs can share one finished setup. Each then registers its own part and says so (PART).
    # Without that word, a comparison the index does not name stops registration: it may have been forgotten.
    others = [name for name in names if name not in indexed and by_case[name][1:] not in pins]
    cases = [case for case in cases if case["case"] in indexed]
    # The record has one row for each task asked: a case set up again by a second task has two,
    # both with the case's own pins. Each case is still registered once, in the request's order.
    if (record["request"] != str(request_path) or record["batch"] != request["batch"]
            or len(by_case) != len(names)
            or [case["case"] for case in cases] != [name for name, _ in index]
            or (others and not part)
            or set(by_case) != {row["case"] for row in record["asked"]}
            or any(identity(row) != by_case[row["case"]] for row in record["asked"])):
        raise Problem("setup must match all cases of the admitted comparison index in order"
                      + (f" (not in the index: {', '.join(others)})" if others and not part else ""))
    lock_path = folder / "input-lock.json"
    lock = setup.read_lock(request, str(request_path), setup.queue_view())
    if lock["state"] != "pinned":
        raise Problem("resolve the blocked input lock first")
    routes = setup.routed_tasks(request)
    prepared = []
    for case, (name, digest) in zip(cases, index, strict=True):
        source = dict(request=str(request_path), case=name, record=str(saved), created=False)
        pair, decision = comparison(source, case, lock, digest, run)
        if routes and routes.get((pair["url"], pair["before"], pair["after"])) != decision:
            raise Problem(f"{name}: setup used a different routing index")
        prepared.append((pair, decision))
    return prepared, {request_path: request, saved: record, lock_path: lock}, others


def publish(root, run, data, prepared, submitted):
    urls = [pair["url"] for pair, _ in prepared]
    if len(set(urls)) != len(urls):
        raise Problem("expected distinct PRs for the ordered setup cases")
    batch = queue_state.digest(urls)
    records = [pair for pair, _ in prepared]
    path, content = batch_record(batch, urls, records)
    files = {path: content}
    for pair, decision in prepared:
        case = project_pr.folder(pair)
        comparison_path = case / "comparison.json"
        current = root / comparison_path
        if current.resolve() != current:
            raise Problem(f"indirect registration path at {comparison_path}")
        prior = evidence.load(current) if current.is_file() else None
        pair.update(submittedAt=prior["submittedAt"] if prior is not None else submitted)
        # Preserve the original bytes on replay. Older parentRun values can
        # also identify a setup or a generation and cannot assign a domain.
        if prior is None or "parentPhase" in prior:
            pair["parentPhase"] = "domain"
        for name, value in ((comparison_path, pair), (case / "routing.json", decision)):
            files[name] = (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()
    missing = []
    for name, raw in files.items():
        path = root / name
        if path.resolve() != path or (path.exists() and path.read_bytes() != raw):
            raise Problem(f"registration conflicts with an existing path or comparison at {name}")
        if not path.exists():
            missing.append(name)
    reserve_cases(data, [str(project_pr.folder(r)) for r in records], run)
    for name in missing:
        immutable.publish(root / name, files[name])
    return batch, records


def register(api, root, request_path, part=False):
    """The registered rows, and the setup's cases that PART leaves to other briefs."""
    home = api.watcher_root(root)
    submitter = api.enclosing_run(root, home)
    if not submitter:
        raise Problem("project-register requires a running as-briefed domain")
    run = run_record.Run(home, submitter["run"])
    try:
        record, copy = owner(root, home, run, api.read(home))
        body = durable_brief.read_admitted(home / copy, record["queue"]["definitionSha256"])["body"]
        if request_path.is_absolute():
            try:
                request_path = request_path.relative_to(root)
            except ValueError:
                raise Problem("select a setup request inside this domain workspace") from None
        prepared, inputs, others = prepare(root, request_path, body, run, part)
        # No queue lock spans a job view, Git lookup or source classification.
        with api.locked(home) as data:
            current, current_copy = owner(root, home, run, data)
            if (copy != current_copy or durable_brief.read_admitted(
                    home / copy, current["queue"]["definitionSha256"])["body"] != body
                    or any(record.get(k) != current.get(k)
                                           for k in ("queue", "session", "launchIntent", "loop"))
                    or any(evidence.load(evidence.within(root, name)) != value for name, value in inputs.items())):
                raise Problem("the domain launch or its setup changed during registration")
            batch, records = publish(root, current, data, prepared, api.now())
        return [dict(api.project_status(root, pair["url"], selected=pair), submissionBatch=batch) for pair in records], others
    except (AttributeError, KeyError, OSError, TypeError, ValueError, subprocess.TimeoutExpired, evidence.job_setup.Problem) as exc:
        raise Problem(f"cannot register the prepared cases: {exc}") from None
