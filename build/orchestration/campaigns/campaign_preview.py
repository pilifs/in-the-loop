"""Read-only campaign preview in a supplied disposable dispatcher. No command or discovery."""
from __future__ import annotations

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_dispatch as rules, campaign_queue, campaigns
from factory.rules.campaign_preview import DECIDE, NOW, UNKNOWN, WAIT, Report
from factory.rules.pair_dispatch import canonical, identity, require
from factory.services import campaign_roster, dispatch_campaign as sender
from factory.services.dispatch_permission import utc
from factory.services.pair_dispatch import intake

UNREADABLE = (itl.WorkError, OSError, AttributeError, LookupError, ValueError, TypeError, OverflowError)


def _unknown(why):
    return Report(details=[why])


def _roster(report, work, view, manager, names):
    """Display aliases are matched to the proposed owners. They have no part in eligibility."""
    history = campaign_roster.History(work)
    aliases = {campaigns.owner(actor): pairing.word(name) for name, actor in names.items()}

    def person(owner, client):
        label = aliases.get(owner, client)
        return f"{label} ({owner[:12]})"

    manager_id = campaigns.owner(manager)
    report.details.append(f"Manager {person(manager_id, manager['client'])} · generation {view['generation']}")
    for team in view["retained"]:
        for m in rules.recipients(view, team):
            prior = history.known.get(m["assignment"])
            status = "unconfirmed prior assignment"
            if prior:
                data = prior["data"]
                pair = history.pair(data["team"], data["round"])
                settled = pair and all(e["id"] in history.closed for e in pair.values())
                status = f"{data['team']}/{data['round']} " + ("both closed" if settled else "close missing")
            client = prior["actor"]["client"] if prior else "unknown client"
            report.details.append(f"{team} · {m['role']} {m['seat']} · {person(m['owner'], client)} · {status} · "
                                  f"workspace {m['workspace']} ({m['folder'][:12]})")
    if manager_id != view["manager"]:
        report.details.append(f"Proposed manager differs from the selected session {view['manager'][:12]}")
        return DECIDE
    if view["changed"]:
        for change in view["changed"]:
            # Journal refusal text can contain keys and private details.
            why = change["why"]
            issue = ("unsettled ordinary message" if "ordinary offer" in why else
                     "missing prior close" if "confirmed close" in why else "owner, workspace or assignment unconfirmed")
            report.details.append(f"{change['team'] or 'Campaign'} · {issue}")
        return UNKNOWN
    report.details.append("Prior ordinary obligations settled · assigned workspace names and folders match")
    if view["holds"] or not view["eligible"]:
        report.details.append(f"Campaign {view['state']} · holds {len(view['holds'])} · "
                              f"protections {'current' if view['protected'] else 'missing or stopped'}")
        if view["control"]["stopped"] or view["control"]["paused"]:
            report.details.append("Dispatch stopped or journal paused")
        elif view["state"] == "admitted":
            report.details.append("Await campaign activation before reviewing execution terms")
        elif view["state"] in campaigns.TERMINAL:
            return DECIDE
        return WAIT
    return NOW


def _parent(report, d, ref, view, terms):
    """Intake verifies the page. Only its enrolled gate can also bind the campaign and charter."""
    if not ref:
        report.details.append("Selected parent reference missing · page to task map unverified")
        return
    page = identity(ref["sha256"])
    report.details.append(f"Selected page {page} · receipt {identity(ref['receipt'])} · binding {identity(ref['binding'])}")
    gate = intake(d)
    if gate is None:
        report.details.append("No enrolled intake reader · page to task map unverified")
        return
    try:
        row = gate.verifier.verify(ref, "allocate")
        require(row["snapshot"] == view["snapshot"] and row["id"] == "campaign/" + view["campaign"],
                "different intake snapshot")
        report.details.append(f"Verified parent {row['id']} · {','.join(row['queues'])} · edition {row['edition']} · "
                              f"{row['scope']} · generation {row['generation']} · manager {row['assignment']}")
        gate.parent(view, terms=terms)
        report.details.append("Selected page, campaign and proposed goals match intake")
        report.parent = NOW
    except Problem:
        report.details.append("Parent allocation, page to task map or goals unverified · check the selection and charter")


def _terms(desk, view, proposed, grant, report):
    """Compare exact unsigned bytes, or ask for a verified current grant. Never turn a proposal into one."""
    rules.allowance(view["campaign"], proposed["objective"], proposed["work"], proposed["limits"])
    report.details.append(f"Objective · {proposed['objective']}")
    report.details.append(f"Grant version {proposed['sequence']} · {utc(proposed['start'])} to {utc(proposed['until'])} exclusive")
    for name, entry in sorted(proposed["work"].items()):
        report.details.append(f"Scope {name} · {entry['phase']} · {entry['goal']} · discovery {', '.join(entry['areas']) or 'none'}")
    if proposed["commission"] != rules.identity(view):
        current = {m["seat"]: m for m in view["members"]}
        for m in proposed["commission"].get("members", []):
            if m != current.get(m.get("seat")):
                report.details.append(f"Check proposed owner and workspace for {pairing.word(m['seat'])}")
        report.details.append("Proposed edition, manager, roster or control differs from current membership")
        report.permission = DECIDE
        return None
    if report.campaign != NOW:
        return None
    try:
        if grant is None:
            require(desk.prepare_at(view, proposed) == canonical(proposed), "proposal changed")
            desk.check_time(proposed)
            report.permission = DECIDE
            report.details.append("Exact unsigned proposal · signature required before any send")
            return []
        identity(grant)
        current, observed, _ = desk.current(view["campaign"], grant)
        require(observed["snapshot"] == view["snapshot"], "different grant snapshot")
        require(canonical(current) == canonical(proposed), "proposal changed")
        usage = list(desk._usage(grant).values())
        report.permission = NOW
        report.details.append(f"Current grant verified in fixture {grant[:12]}")
        return usage
    except Problem as error:
        # Show only known refusals. Never forward a verifier's error message.
        reason = {
            "campaign permission expired": "outside grant window",
            "campaign permission revoked or replaced": "grant revoked or replaced",
            "revoke the active campaign grant first": "current grant still active",
            "proposal changed": "proposal, work or grant version changed",
            "different campaign commitment needs a parent amendment": "parent amendment required",
        }.get(str(error))
        report.permission = DECIDE if reason else UNKNOWN
        report.details.append(reason or "Grant or proposal could not be verified")
        return None


def _coverage(queue, task, proposed):
    name = task["task"]
    if name in proposed["work"]:
        return "start"
    # A split has an origin too. Only a recorded discovery takes the follow-up path.
    if any(row["action"] == "discover" and row["specs"][0]["task"] == name for row in queue["history"]):
        return "follow-up"
    return None


class _Projection:
    """Within this read, keep the single-use names and budget of the same sequence of successful starts."""
    def __init__(self, earlier):
        self.usage = list(earlier)
        self.claimed = set()

    def include(self, desk, proposed, doc, item):
        keys = [*sender.exclusive(doc), sender.PREFIX + "start/" + item]

        def used(name):
            # Issue expects generation zero for each of these keys.
            return name in self.claimed or desk.work.value(name) != (None, 0)

        if any(used(k) for k in keys):
            return WAIT, "already issued · reconcile the existing receipt"
        if doc["operation"] == "follow-up":
            finding = sender.PREFIX + "finding/" + doc["evidence"][1]
            if used(finding):
                return DECIDE, "finding already used · review the second task separately"
            keys.append(finding)
        for m in doc["recipients"]:
            desk._available(m["owner"], doc)
        rules.budget(proposed, self.usage, doc)
        self.claimed.update(keys)
        self.usage.append(doc)


def _attempt(desk, view, manager, grant, proposed, held, kind, after, projection):
    """Consult the sender on the exact held item. A dry draft alone misses issue limits and open receipts."""
    work = held["work"]
    item, team = work["item"], work["team"]
    args = dict(item=item)
    if after is not None:
        args["after"] = after
    if grant is None:
        # No signature or invented grant. Only the assignment and terms can be compared here.
        desk.assignment(view, item, kind)
        if kind == "follow-up" or after is not None:
            return UNKNOWN, "need a verified grant to check the recorded source or private dependency"
        if work["phase"] != proposed["work"][work["task"]]["phase"]:
            return DECIDE, "phase outside proposed work"
        doc = dict(operation=kind, assignment=work, recipients=rules.recipients(view, team))
    else:
        doc, _, cut = desk._build(manager, grant, kind, args)
        require(view["snapshot"] == cut, "different dispatch snapshot")
        if after is not None:
            desk._dependency(view, grant, after, delivering=True)
    if refusal := projection.include(desk, proposed, doc, item):
        return refusal
    return (NOW, kind) if grant is not None else (DECIDE, "fits proposal · signature required")


def _task(desk, manager, view, queue, task, proposed, grant, after, projection):
    name, held = task["task"], task["held"]
    kind = _coverage(queue, task, proposed)
    if task["decision"]:
        return DECIDE, "pending queue ruling " + task["decision"][:12]
    if not kind:
        return DECIDE, "outside exact task scope · no recorded discovery"
    if task["waitingFor"]:
        return WAIT, "needs " + ", ".join(task["waitingFor"])
    if not held:
        return WAIT, "queue assignment" + (" after " + queue["summary"]["next"]
                                          if queue["summary"]["next"] not in (None, name) else "")
    if held["status"] != "assigned":
        return WAIT, "existing attempt · " + held["status"]
    if projection is None:
        return UNKNOWN, "campaign, ownership or grant unavailable"
    try:
        return _attempt(desk, view, manager, grant, proposed, held, kind, after, projection)
    except Problem as error:
        reason = str(error)
        if reason in ("check the earlier campaign receipt", "close the previous campaign round first",
                      "both members must read the start", "round is closing", "waiting for private integration",
                      "queue task blocked", "first deliver the assignment"):
            return WAIT, reason
        if reason in ("phase outside signed work", "start outside signed work", "pair start limit reached",
                      "campaign message limit reached", "discovery limit reached", "different discovery origin",
                      "discovery outside this campaign start", "doubtful discovery scope · leave for personal review"):
            return DECIDE, reason
        return UNKNOWN, "assignment, discovery or receipt not verified"


def _queue(report, desk, manager, view, proposed, grant, after, earlier, checks):
    queue = desk._queue(view)
    if not queue or not queue["required"]:
        report.parent = UNKNOWN
        report.details.append("Missing commissioned queue · required checks and page relationship unknown")
        return
    required = queue["required"]
    digest = campaign_queue.commission(view, required)
    report.details.append(f"Required task map {digest}")
    for name, check in sorted(required.items()):
        report.details.append(f"Required {name} · check {check}")
    if (digest != view["frozen"] or queue["membership"] != view["head"] or
            rules.scope(queue) != rules.scope(view) or queue["base"] != view["base"]):
        report.parent = UNKNOWN
        report.details.append("Queue and membership differ · refresh required")
        return
    if checks is not None and required != checks:
        report.parent = DECIDE
        report.details.append("Proposed checks differ from the commissioned task map · review the commission")
        return
    if any(not queue["tasks"][name]["held"] for name in after):
        report.details.append("Private dependency supplied without an assignment · refresh the proposed tasks")
        report.parent = UNKNOWN
        return
    free = ", ".join(queue["available"]) or "none"
    report.details.append(f"Free pairs {free} · next queue choice {queue['summary']['next'] or 'none'}")
    report.details.append("Starts share the remaining limits in queue priority order. No slots are reserved.")
    for name in queue["missing"]:
        report.task(name, WAIT, "required plan missing")
    for name in queue["assemblies"]:
        report.task(name, WAIT, "assembly receipt")
    for name in sorted(set(proposed["work"]) - queue["tasks"].keys() - required.keys()):
        report.task(name, UNKNOWN, "outside commissioned plan")
    projection = None if earlier is None else _Projection(earlier)
    for name, task in queue["tasks"].items():
        if task["state"] in ("superseded", "on-branch"):
            report.details.append(f"{name} · {task['state']}")
            continue
        held = task["held"]
        pair = ""
        if held:
            work = held["work"]
            pair = f" · {work['team']}/{work['round']} · {work['phase']}"
        if view.get("correction", {}).get("task") == name:
            pair += " · correction"
        if name in after:
            pair += f" · after private review {identity(after[name]['local'])[:12]}"
        status, reason = _task(desk, manager, view, queue, task, proposed, grant, after.get(name), projection)
        if status == UNKNOWN and projection is None and report.permission == DECIDE:
            status, reason = DECIDE, "review the permission"
        report.task(name + pair, status, reason)
    if grant is None and projection is not None:
        report.conditional = len(projection.usage)


def preview(dispatch, manager, proposed, *, snapshot, parent=None, checks=None, grant=None, names=None, after=None, private=False):
    """Inspect an exact permission document and supplied cut. Only the caller's isolated readers are consulted."""
    try:
        desk = sender.CampaignDispatch(dispatch)
    except (Problem, *UNREADABLE):
        return _unknown("Disposable campaign reader required").render(private=private)
    work = desk.work
    earlier = None
    try:
        campaign = proposed["commission"]["campaign"]
        view = desk.campaigns.inspect(campaign, changed=True)
        if not snapshot or snapshot != view["snapshot"]:
            return _unknown("Stale journal snapshot").render(private=private)
        report = Report()
        report.details.append(f"{campaign} · {view['parent']} · edition {view['edition']} · campaign · "
                              f"journal {key(snapshot)[:12]} · {utc(dispatch.clock())}")
        report.campaign = _roster(report, work, view, manager, names or {})
        _parent(report, dispatch, parent, view, proposed)
        earlier = _terms(desk, view, proposed, grant, report)
        if earlier is not None:
            report.capacity(proposed["limits"], earlier, view["retained"])
        if view["changed"]:
            report.parent = UNKNOWN
            report.details.append("Refresh the commissioned queue after reconciling the roster")
        else:
            _queue(report, desk, manager, view, proposed, grant, after or {}, earlier, checks)
    except (Problem, *UNREADABLE):
        report = _unknown("Missing or inconsistent campaign evidence · refresh the supplied snapshot")
    try:
        if work.ask({"status": {}})["head"] != snapshot:
            report = _unknown("Journal changed during preview")
        elif earlier is not None:
            try:
                desk.check_time(proposed)
            except Problem:
                report = _unknown("Grant window changed during preview · check expiry again")
    except (Problem, *UNREADABLE):
        report = _unknown("Journal unavailable · refresh the supplied snapshot")
    return report.render(private=private)
