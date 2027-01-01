"""CAM-04. Replay one manager's internal task graph. No clock, delivery, Git or command access."""
from __future__ import annotations

from copy import deepcopy
from graphlib import CycleError, TopologicalSorter

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import full_sha, key, path_scope
from factory.rules.campaigns import digest, require

# Each operation is a closed set of facts. A reason is the digest of the decision
# or source record, never a message body or an instruction to a participant.
MANAGER = {
    "commission": "required", "plan": "specs", "discover": "specs source scope",
    "reshape": "sources specs", "priority": "task priority", "block": "task issue",
    "resume": "task decision", "assign": "team round phase", "reconcile": "task item",
    "accept": "task item", "adopt": "task item", "finish": "",
    "retire": "task", "depend": "task needs canonical", "restore": "",
}
FIXTURE = {
    "delivery": "task item status", "activity": "task item status",
    "review": "task item revision review checks criteria", "withdrawn": "task item",
    "input": "task content", "branch": "tip included", "line": "tip landed",
    "ruling": "task decision answer", "assembly": "task criteria tip included review checks",
}
# Recorded only by the integration service, atomically with its trial.
INTEGRATION = {"reopen": "task team expectedBase mainline trial disposition failure tip",
               "correction": "task item"}
SCOPE = ("version", "campaign", "parent", "edition", "frozen", "manager", "generation")


def task_id(campaign, name):
    require(type(name) is str, "invalid task name")
    return f"{campaign}/task/{pairing.word(name)}"


def commission(view, required):
    """Fixture commitment. The manager must reproduce the whole admitted manifest."""
    return key(["queue/v1", view["campaign"], view["parent"], view["edition"], required])


def empty(view):
    return dict(required={}, tasks={}, decisions={}, rounds=[], marker=None, finished=False,
                branch=view["base"], included=[], line=None, landed=[])


def _task(view, value):
    require(type(value) is str and value == task_id(view["campaign"], value.split("/")[-1]),
            "task outside this campaign")
    return value


def _number(value):
    require(type(value) is int and 0 <= value < 2**53, "invalid priority")
    return value


def _list(values, check):
    require(type(values) is list and all(type(v) is str for v in values)
            and len(set(values)) == len(values), "expected a distinct list")
    for value in values:
        check(value)
    return values


def _order(tasks):
    # Superseded nodes stand for their successors. Downstream IDs stay
    # stable through both a split and a subsequent combination.
    edges = {n: t["replacedBy"] or t["needs"] for n, t in tasks.items()}
    try:
        return list(TopologicalSorter(edges).static_order())
    except CycleError:
        raise Problem("cyclic campaign dependencies") from None


def _parts(tasks, task):
    """Keep the original split for audit and its assembly check, even with one part left."""
    return [n for n in task["replacedBy"] if not tasks[n]["retired"]]


def _prepared(q):
    """Reduce the DAG once, including unfinished required tasks with no plan yet."""
    done, waits = set(), {}
    for n in _order(q["tasks"]):
        t = q["tasks"][n]
        if t["retired"]:
            waits[n] = []
            continue
        needs = _parts(q["tasks"], t) if t["replacedBy"] else t["needs"]
        waiting = [d for d in needs if d not in done]
        if len(t["replacedBy"]) > 1 and not t["assembly"] and not waiting:
            waiting.append("assembly")
        if not t["replacedBy"]:
            waiting += [rev for rev in t["canonical"] if rev not in q["landed"]]
        waits[n] = waiting
        if not waiting and (t["replacedBy"] or t["accepted"] in q["included"]):
            done.add(n)
    return done, waits


def _invalidate(q, changed):
    """Invalidate the entire reverse closure once, even across a diamond."""
    for n in _order(q["tasks"]):
        t = q["tasks"][n]
        if n not in changed and changed.isdisjoint(t["replacedBy"] or t["needs"]):
            continue
        changed.add(n)
        if t["replacedBy"]:
            t["assembly"] = None
        elif not t["retired"]:
            t["version"] += 1
            if t["accepted"]:
                t["attempts"][-1]["status"] = "superseded"
            t["accepted"] = None
            if t["decision"]:
                old = t["decision"]
                question = q["decisions"].pop(old)
                t["decision"] = key(["changed", old, t["version"]])
                q["decisions"][t["decision"]] = dict(question, previous=old, version=t["version"])
            # A running attempt still owns its pair and shared interfaces.
            # Its version can no longer produce an acceptable result.


def _dependencies(q, task):
    for name in task["needs"]:
        dep = q["tasks"].get(name)
        require(dep and not dep["retired"], "unknown prerequisite")
        question = q["decisions"].get(dep["decision"])
        require(not question or question["issue"] != "scope", "unresolved prerequisite scope")


def _add(q, view, specs, origins, reason):
    tasks = q["tasks"]
    require(type(specs) is list and specs, "missing task specifications")
    names = []
    for spec in specs:
        require(type(spec) is dict and set(spec) == {"task", "check", "content", "priority", "shares", "needs", "canonical"},
                "wrong task fields")
        n = _task(view, spec["task"])
        require(n not in tasks, "task ID already used")
        names.append(n)
        digest(spec["content"])
        digest(spec["check"])
        _number(spec["priority"])
        path_scope(_list(spec["shares"], lambda p: pairing.word(p.replace("/", "-"))))
        _list(spec["needs"], lambda d: _task(view, d))
        _list(spec["canonical"], full_sha)
        required = q["required"].get(n)
        if not origins:
            require(required == spec["check"], "outside commission or changed acceptance check")
        else:
            require(not required, "required ID needs its own plan")
        tasks[n] = dict(spec, version=1, origin=list(origins), originVersions={d: tasks[d]["version"] for d in origins},
                        reason=reason, replacedBy=[], retired=None, assembly=None,
                        criteria={n: spec["check"]}, attempts=[], held=None, accepted=None, decision=None)
    for n in names:
        _dependencies(q, tasks[n])
    return names


def _reshape(q, view, fields, reason):
    sources = _list(fields["sources"], lambda d: _task(view, d))
    require(sources and all(n in q["tasks"] for n in sources), "unknown source task")
    before = [q["tasks"][n] for n in sources]
    require(all(not any(t[f] for f in ("held", "accepted", "decision", "replacedBy", "retired")) for t in before),
            "reconcile or resolve the source first")
    successors = _add(q, view, fields["specs"], sources, reason)
    require(min(len(sources), len(successors)) == 1 and max(len(sources), len(successors)) > 1,
            "split one or combine several")
    after = [q["tasks"][n] for n in successors]
    for source in before:
        source["replacedBy"] = successors
    if len(after) == 1:
        for source in before:
            after[0]["criteria"].update(source["criteria"])
    for field in ("needs", "canonical", "shares"):
        inherited = set().union(*(t[field] for t in before))
        if field == "needs":
            inherited.difference_update(sources)
        if len(after) == 1:
            after[0][field] = sorted(set(after[0][field]) | inherited)
        else:
            covered = set().union(*(t[field] for t in after))
            if field == "shares":
                require(all(any(_covers(parent, child) for child in covered) for parent in inherited),
                        "split loses a shared scope")
            else:
                require(inherited <= covered, "split loses a prerequisite")
    _order(q["tasks"])


def _retirement(q, name):
    """Retire the named subtree. A source ends only with its last part."""
    tasks = q["tasks"]
    order = _order(tasks)
    protected, group = set(q["required"]), {name}
    # Parent before parts. Follow replacements only, never a discovery's
    # source or a prerequisite. A shared combination must be named directly.
    for n in reversed(order):
        if n in protected:
            protected.update(tasks[n]["replacedBy"])
        if n in group:
            require(n not in protected, "cannot retire a commissioned outcome or any of its parts")
            require(n == name or group.issuperset(tasks[n]["origin"]), "name the combined task")
            group.update(_parts(tasks, tasks[n]))
    # Parts before parents. Do not spread a ruling back down to siblings.
    for n in order:
        parts = _parts(tasks, tasks[n])
        if parts and group.issuperset(parts):
            group.add(n)
    return group


def _retire(q, task, reason, *, outside=False):
    tasks = q["tasks"]
    group = _retirement(q, task["task"])
    for n in group:
        row = tasks[n]
        require(not row["held"] and not row["accepted"] and not row["retired"],
                "reconcile the affected work first")
        require(not row["decision"] or outside and row is task, "another decision is pending")
    consumers = {n for n, t in tasks.items() if n not in group and not t["retired"] and not t["replacedBy"]
                 and not group.isdisjoint(t["needs"])}
    require(not consumers or outside, "a dependency still requires the task")
    for n in group:
        tasks[n]["retired"] = reason
    # Only an explicit scope refusal can remove a prerequisite. Keep the
    # consumers, their checks and any outstanding attempt, now stale.
    for n in consumers:
        tasks[n]["needs"] = [d for d in tasks[n]["needs"] if d not in group]
    _invalidate(q, group | consumers)


def _depend(q, view, task, fields):
    needs = _list(fields["needs"], lambda n: _task(view, n))
    canonical = _list(fields["canonical"], full_sha)
    require(set(needs) - set(task["needs"]) or set(canonical) - set(task["canonical"]), "no new prerequisite")
    task["needs"] = sorted(set(task["needs"]) | set(needs))
    task["canonical"] = sorted(set(task["canonical"]) | set(canonical))
    _dependencies(q, task)
    _invalidate(q, {task["task"]})


def _blocked(q, task, issue, reason):
    require(issue in ("delay", "scope", "commitment", "check"), "unknown decision")
    require(not task["decision"] and reason not in q["decisions"], "decision already recorded")
    task["decision"] = reason
    q["decisions"][reason] = dict(task=task["task"], version=task["version"], issue=issue, reason=reason,
                                   owner="manager" if issue == "delay" else "Filip")


def _covers(parent, child):
    return child == parent or child.startswith(parent + "/")


def _overlaps(a, b):
    return any(_covers(x, y) or _covers(y, x) for x in a["shares"] for y in b["shares"])


def _stale(attempt, task, view):
    return (attempt["version"] != task["version"]
            or attempt["work"]["generation"] != view["generation"])


def _missing(view, work):
    # A direct CAM-01 settlement or a later reuse of the same item cannot
    # hide history or give a former attempt a fresh reservation.
    return (view["outstanding"].get(work["item"]) != work["team"]
            or "opened" in view and view["opened"].get(work["item"]) != work["membership"])


def _marker_missing(q, view):
    return q["marker"] and not q["finished"] and _missing(view, q["markerWork"])


def _reserve_queue(q, view, item):
    team = view["retained"][0]
    q.update(marker=item, markerWork=dict(membership=view["head"], team=team, item=item))
    return dict(action="open", team=team, item=item)


def _status(task, view, waits, holders):
    if task["replacedBy"] or task["retired"]:
        return "superseded", []
    if task["accepted"]:
        return "on-branch", []
    blockers = list(waits)
    a = task["held"]
    if task["decision"]:
        blockers.append(task["decision"])
    if a:
        if _missing(view, a["work"]):
            blockers.append("released-outside-queue")
        if _stale(a, task, view):
            blockers.append("stale-attempt")
        if a["status"] in ("unknown", "withdrawn"):
            blockers.append(a["status"])
    else:
        blockers.extend(other["task"] for other in holders if _overlaps(task, other))
    if blockers:
        return "blocked", blockers
    return (a["status"] if a else "selectable"), []


def inspect(q, view):
    """Calculate one parent row and retain its explanations. Never select or write."""
    tasks = q["tasks"]
    done, waits = _prepared(q)
    holders = [t for t in tasks.values() if t["held"]]
    occupied = {team for item, team in view["outstanding"].items() if item != q["marker"]}
    available = sorted(set(view["retained"]) - occupied - {t["held"]["work"]["team"] for t in holders})
    rows, ready, exceptions = {}, [], []
    missing = sorted(q["required"].keys() - tasks.keys())
    exceptions.extend(missing)
    assemblies = [n for n in sorted(waits) if waits[n] == ["assembly"]]
    exceptions.extend(assemblies)
    for n, t in sorted(tasks.items(), key=lambda p: (p[1]["priority"], p[0])):
        state, blockers = _status(t, view, waits[n], holders)
        if state == "selectable" and (not view["eligible"] or _marker_missing(q, view)):
            state, blockers = "blocked", ["campaign-ineligible"]
        rows[n] = dict(t, state=state, waitingFor=blockers)
        if state == "selectable":
            ready.append(n)
        if t["decision"] or t["held"] and state == "blocked":
            exceptions.append(n)
    states = [t["state"] for t in rows.values()]
    outstanding = [n for n, t in rows.items() if t["state"] not in ("superseded", "on-branch")]
    pending = [n for n in outstanding if rows[n]["waitingFor"]]
    active = {t["held"]["work"]["team"] for t in rows.values()
              if t["state"] in ("active", "in-review", "reviewed")}
    if not view["eligible"] and not q["finished"]:
        exceptions.append("campaign-ineligible")
    if not q["required"]:
        exceptions.append("uncommissioned")
    if _marker_missing(q, view):
        exceptions.append("released-queue-reservation")
    selectable = ready if view["eligible"] and available and not q["finished"] and not _marker_missing(q, view) else []
    known = {t["held"]["work"]["item"] for t in holders} | {q["marker"]}
    unknown = sorted(view["outstanding"].keys() - known)
    exceptions.extend(unknown)
    summary = dict(parent=view["parent"], campaign=view["campaign"], manager=view["manager"],
                   generation=view["generation"], state=view["state"], activePairs=len(active),
                   allocatedPairs=len(view["retained"]), reservedPairs=len(occupied), working=states.count("active"),
                   review=states.count("in-review") + states.count("reviewed"), onBranch=states.count("on-branch"),
                   open=len(outstanding) + len(missing), next=selectable[0] if selectable else None,
                   dependency=rows[pending[0]]["waitingFor"][0] if pending else next(iter(assemblies or missing), None),
                   exceptions=exceptions, decisions=q["decisions"])
    complete = (bool(q["required"]) and q["required"].keys() <= done and not outstanding and not exceptions)
    return dict(tasks=rows, summary=summary, available=available, selectable=selectable, missing=missing,
                assemblies=assemblies,
                readyToReturn=complete and view["eligible"] and not q["finished"], finished=q["finished"])


def describe(report):
    """A short parent answer. Full assignments and reason references stay in the inspection."""
    s = report["summary"]
    dependency = s["dependency"]
    if dependency in s["decisions"]:
        issue = s["decisions"][dependency]
        dependency = f'{issue["owner"]} on {issue["task"]} ({issue["issue"]})'
    elif dependency in report["missing"]:
        dependency = f"plan {dependency}"
    elif dependency in report["assemblies"]:
        dependency = f"check combined {dependency}"
    return (f'{s["parent"]} {s["campaign"]} · {s["state"]} · manager {s["manager"][:12]} generation {s["generation"]}\n'
            f'Pairs {s["activePairs"]}/{s["allocatedPairs"]} active · {s["reservedPairs"]} reserved for tasks\n'
            f'Tasks {s["working"]} working · {s["review"]} in review · {s["onBranch"]} on branch · {s["open"]} open\n'
            f'Next {s["next"] or "—"} · waiting for {dependency or "—"} · '
            f'exceptions {len(s["exceptions"])} · pending decisions {len(s["decisions"])}')


def _prerequisites(tasks, task):
    """Pin the actual accepted leaves behind a local name, including split work."""
    pending, visited, receipts = list(task["needs"]), set(), {}
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        dependency = tasks[name]
        if dependency["replacedBy"]:
            pending.extend(_parts(tasks, dependency))
        else:
            require(dependency["accepted"], "missing local prerequisite")
            receipts[name] = dependency["accepted"]
    return receipts


def _assign(q, view, fields, reason):
    for k in ("round", "phase", "team"):
        require(type(fields[k]) is str, "expected a name")
        pairing.word(fields[k])
    status = inspect(q, view)
    require(fields["team"] in status["available"], "pair unavailable")
    pair_round = [fields["team"], fields["round"]]
    require(pair_round not in q["rounds"], "round already used for this pair")
    require(status["selectable"], "no selectable task")
    t = q["tasks"][status["selectable"][0]]
    if repair := view.get("correction"):
        old = t["attempts"][-1]["work"]
        require(t["task"] == repair["task"] and fields["team"] == repair["team"]
                and fields["phase"] == old["phase"] and not q.get("repairAssigned"),
                "expected one fresh correction for the original pair and phase")
        q["repairAssigned"] = True
    work = dict({k: view[k] for k in SCOPE}, membership=view["head"], task=t["task"],
                attempt=len(t["attempts"]) + 1, base=q["branch"], **fields)
    work["item"] = key(work)
    q["rounds"].append(pair_round)
    t["held"] = dict(work=work, version=t["version"], content=t["content"], reason=reason,
                     prerequisites=_prerequisites(q["tasks"], t), line=q["line"] if t["canonical"] else None,
                     status="assigned", expected=None, witnessed=None)
    if view.get("correction"):
        t["held"]["line"] = view["correction"]["mainline"]
    t["attempts"].append(t["held"])
    return dict(action="open", team=work["team"], item=work["item"])


def _attempt(t, view, fields, action):
    a = t["held"]
    require(a and a["work"]["item"] == digest(fields["item"]), "wrong attempt")
    require(action in ("reconcile", "withdrawn") or
            (not t["decision"] and a["version"] == t["version"]
             and (action == "adopt") == (a["work"]["generation"] != view["generation"])),
            "unresolved decision or changed input")
    return a


def _advance(t, attempt, action, fields):
    current = attempt["status"]
    if action == "delivery":
        target = fields["status"]
        allowed = {"assigned": ("unknown", "sent"), "unknown": ("sent", "received"), "sent": ("received", "unknown")}
    elif action == "activity":
        target = fields["status"]
        allowed = {"received": ("active",), "active": ("in-review",)}
    elif action == "review":
        require(current == "in-review" and fields["criteria"] == key(t["criteria"]), "wrong review or checks")
        work = {k: v for k, v in attempt["work"].items() if k != "item"}
        target, allowed = "reviewed", {"in-review": ("reviewed",)}
        attempt["expected"] = dict(work, kind="local-acceptance", revision=full_sha(fields["revision"]),
                                   review=digest(fields["review"]), checks=digest(fields["checks"]))
    else:
        raise Problem("unknown queue transition")
    require(target in allowed.get(current, ()), "invalid progress")
    attempt["status"] = target


def _history(q, view, action, values):
    """History providers attest the current sets. Never infer one kind of inclusion from the other."""
    tip = full_sha(values["tip"])
    changed = set()
    if action == "line":
        landed = _list(values["landed"], full_sha)
        lost = set(q["landed"]) - set(landed)
        changed = {n for n, t in q["tasks"].items() if lost.intersection(t["canonical"])}
        q.update(line=tip, landed=landed)
    else:
        q.update(branch=tip, included=_list(values["included"], digest))
        for n, t in q["tasks"].items():
            if t["accepted"] and t["accepted"] not in q["included"]:
                changed.add(n)
            if t["held"] and t["held"]["status"] == "reviewed":
                # Only an observation after review can witness its result.
                t["held"]["witnessed"] = view["generation"] if key(t["held"]["expected"]) in q["included"] else None
    _invalidate(q, changed)


def step(previous, view, action, reason, fields):
    """One validated effect and optional CAM-01 reservation change. No implicit clock or retries."""
    return fold(deepcopy(previous), view, action, reason, fields)


def fold(q, view, action, reason, fields):
    """Advance a private replay accumulator. Discard it entirely on refusal."""
    digest(reason)
    expected = (MANAGER | FIXTURE | INTEGRATION).get(action)
    require(expected is not None and set(fields) == set(expected.split()), "wrong queue fields")
    if action == "reopen":
        require(q["finished"] and view["state"] == "consolidating", "expected a finished queue")
        task = q["tasks"].get(fields["task"])
        require(task and task["accepted"] in q["included"] and task["attempts"][-1]["work"]["team"] == fields["team"],
                "expected the accepted task and responsible pair")
        # Preserve other accepted work and require the combined suite over
        # it again. The failed trial is input, never the assignment base.
        q["included"].remove(task["accepted"])
        task["attempts"][-1]["status"] = "superseded"
        task.update(accepted=None, version=task["version"] + 1, content=reason)
        marker = key(["queue/reopen", view["head"], reason])
        q.update(finished=False, branch=full_sha(fields["tip"]), repairAssigned=False, marker=marker,
                 markerWork=dict(membership=view["head"], team=fields["team"], item=marker))
        return q, dict(action=action, item=marker, **{k: v for k, v in fields.items() if k != "tip"})
    require(not q["finished"] and view["eligible"], "campaign inactive or queue finished")
    if repair := view.get("correction"):
        require(repair["generation"] == view["generation"], "correction authority changed")
        require(action in ("assign", "delivery", "activity", "review", "correction", "branch", "accept",
                           "withdrawn", "reconcile", "finish")
                and fields.get("task", repair["task"]) == repair["task"], "only the named correction may proceed")
    if action == "restore":
        require(_marker_missing(q, view), "queue reservation is intact")
        item = key(["queue/restore", q["marker"], view["head"], reason])
        return q, _reserve_queue(q, view, item)
    require(not _marker_missing(q, view), "lost queue reservation")
    values = deepcopy(fields)
    tasks = q["tasks"]
    if action == "commission":
        required = values["required"]
        require(not q["required"] and type(required) is dict and required, "expected one nonempty commission")
        for n, check in required.items():
            _task(view, n)
            digest(check)
        require(commission(view, required) == view["frozen"], "wrong frozen commission")
        q["required"] = required
        return q, _reserve_queue(q, view, key(["queue/open", view["campaign"], view["frozen"]]))
    require(q["required"], "commission the queue first")
    if action == "plan":
        _add(q, view, values["specs"], [], reason)
        _order(tasks)
    elif action == "discover":
        source = values["source"]
        require(_task(view, source) in tasks and not tasks[source]["replacedBy"] and not tasks[source]["retired"],
                "unknown origin")
        require(values["scope"] in ("within", "uncertain") and type(values["specs"]) is list
                and len(values["specs"]) == 1, "unspecified scope")
        n, = _add(q, view, values["specs"], [source], reason)
        _order(tasks)
        if values["scope"] == "uncertain":
            _blocked(q, tasks[n], "scope", reason)
    elif action == "reshape":
        _reshape(q, view, values, reason)
    elif action in ("line", "branch"):
        _history(q, view, action, values)
    elif action == "assembly":
        n = _task(view, values["task"])
        require(n in inspect(q, view)["assemblies"] and values["tip"] == q["branch"], "assembly is not ready")
        parts = _prerequisites(tasks, dict(needs=_parts(tasks, tasks[n])))
        require(values["criteria"] == key(tasks[n]["criteria"])
                and sorted(_list(values["included"], digest)) == sorted(parts.values()), "wrong assembly evidence")
        digest(values["review"])
        digest(values["checks"])
        tasks[n]["assembly"] = dict(values, evidence=reason)
    elif action == "assign":
        return q, _assign(q, view, values, reason)
    elif action == "finish":
        require(inspect(q, view)["readyToReturn"], "incomplete campaign")
        q["finished"] = True
        return q, dict(action="settle", item=q["marker"])
    else:
        n = _task(view, values["task"])
        require(n in tasks and not tasks[n]["retired"] and (action == "retire" or not tasks[n]["replacedBy"]),
                "unknown or superseded task")
        t = tasks[n]
        lost = t["held"] and _missing(view, t["held"]["work"])
        require(not lost or action in ("withdrawn", "reconcile"), "lost task reservation")
        if action == "input":
            require(t["content"] != digest(values["content"]), "unchanged input")
            t["content"] = values["content"]
            _invalidate(q, {n})
        elif action == "priority":
            t["priority"] = _number(values["priority"])
        elif action == "depend":
            _depend(q, view, t, values)
        elif action == "retire":
            require(not t["decision"], "resolve the pending decision first")
            _retire(q, t, reason)
        elif action == "block":
            require(not t["accepted"], "reopen the task first")
            _blocked(q, t, values["issue"], reason)
        elif action in ("resume", "ruling"):
            ref = digest(values["decision"])
            require(ref == t["decision"] and ref in q["decisions"], "wrong decision")
            issue = q["decisions"][ref]["issue"]
            if action == "resume":
                require(issue == "delay", "needs a decision from Filip")
            elif issue == "scope" and values["answer"] == "outside":
                _retire(q, t, reason, outside=True)
            else:
                require(issue != "delay" and values["answer"] == ("within" if issue == "scope" else "retain"),
                        "changed commitments need a new commission")
            t["decision"] = None
            del q["decisions"][ref]
        else:
            a = _attempt(t, view, values, action)
            if action == "correction":
                require(a["status"] == "in-review", "expected a contribution in review")
                a.setdefault("corrections", []).append(reason)
            elif action == "withdrawn":
                a["status"] = "withdrawn"
            elif action in ("accept", "adopt", "reconcile"):
                if action != "reconcile":
                    require(a["status"] == "reviewed" and a["witnessed"] == view["generation"]
                            and key(a["expected"]) in q["included"],
                            "need the exact current local acceptance")
                    t["accepted"] = key(a["expected"])
                else:
                    require(a["status"] == "withdrawn", "reconcile delivery and work first")
                    if view.get("correction"):
                        q["repairAssigned"] = False
                a["status"] = "retired" if action == "reconcile" else "on-branch"
                a["outcome"] = reason
                t["held"] = None
                if lost:
                    return q, None  # Never settle an absent or reissued CAM-01 reservation.
                return q, dict(action="settle", item=a["work"]["item"])
            else:
                _advance(t, a, action, values)
    return q, None
