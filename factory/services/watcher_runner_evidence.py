"""Trusted, fixture-only adapters between the frozen writer request and both Q165 examinations."""
from __future__ import annotations

import json

from factory.base.refs import LINE, key
from factory.landing import held_line, writer_maintenance as locks, writer_workspace
from factory.older.sync_commands.writer import check_owners
from factory.rules import pair_verdicts as reviews, watcher_gate_holds, watcher_gates as gates
from factory.services import pair_evidence, watcher_gate_git as graph, watcher_runner_checks as tests
from factory.services.watcher_runner_checks import require


def selected(trial, request):
    """Keep the writer's ownership, held ancestry, workspace and generation checks."""
    writer = trial.writer
    before, candidate = request["before"], request["candidate"]
    require(not writer_workspace.check_selection(writer, request["selection"]), "writer.changed")
    check_owners(writer, before, candidate)
    held_line.refuse(writer, writer.mode(), candidate, before)
    trial.verified_repair(request["selection"]["incoming"])


def binding(evidence):
    """Compare actual custody with the exact cut, including qualification, not just equality of bytes."""
    fields = ("session", "sha256", "bytes", "cutId", "stream", "policy", "access", "disposition")
    return [key({k: row[k] for k in fields}) for row in evidence["bindings"]]


def verified(evidence):
    """Scanner cache hits change the work counters, not the checked objects or verdicts."""
    return dict(evidence, exposure={k: v for k,v in evidence["exposure"].items()
                                    if k not in {"scanned_blobs", "scanned_bytes", "kept_verdicts"}})


def _holds(trial, controls, members, installed):
    # Explicit stand-ins for the installed dispatcher and protected original-scope history.
    # The command text is a protocol field only. Nothing invokes the dispatcher.
    starts, current = [], []
    for rev in controls["holds"]:
        matches = [(h,t) for h,t in trial.targets.items() if t.revision == rev]
        require(len(matches) == 1, "history.unknown")
        h, t = matches[0]
        row = dict(window="B1", batch=key(["fixture", h]), team=t.team, round=t.round)
        current.append(row)
        starts.append(dict(row, scope=key("installation"), grant=key("fixture-hold"), assignment=t.assignment,
                           handoffs=[dict(handoff=h, revision=rev)], release=None))
    reply = dict(argv=watcher_gate_holds.COMMAND, installed=installed, exit=0, stdout=json.dumps(current), stderr="")
    return reply, dict(version=1, repository=trial.repository, head=members["head"], seq=members["seq"], starts=starts)


class Observation:
    """One immutable attempt. Each observation goes back to the owning sources under the trial control lock."""

    def __init__(self, trial, p, row):
        self.trial, self.p, self.row = trial, p, row
        self.probe = None
        self.fenced = False

    def now(self):
        return self.trial.clock

    def read(self, name, probe):
        if self.probe != probe:
            self.facts = self._observe()
            self.probe = probe
        return dict(version=1, probe=probe, observed=self.now(), complete=True, value=self.facts[name])

    def current(self, probe, evidence):
        w, p = self.trial, self.p
        cut = w.work.ask()
        return (self.fenced and self.control["reliable"] is True and self.probe == probe and evidence == key([probe, self.facts])
                and self.control == w.controls() and w.writer.mode()["ref"] == p["control"]
                and w.writer.ref(LINE) == p["expectedLine"]
                and (cut["head"], cut["seq"]) == (self.facts["members"]["head"], self.facts["members"]["seq"]))

    def _observe(self):
        w, p, row = self.trial, self.p, self.row
        git, h = w.writer, p["handoff"]
        self.control = c = w.controls()
        if c.get("mode") != "execute" or "grant" not in c:
            raise gates.Refusal("writer.revoked", impact="group")
        grant = c["grant"]
        target = w.targets[h]
        request = git.saved_attempt(p["attempt"])
        selected(w, request)
        mode = git.mode()
        line = git.ref(LINE)
        approved = (grant["members"].get(h) == w.subject(h) and grant["writer"] == locks.binding(git)
                    and grant["policy"] == w.policy and grant["repository"] == w.repository
                    and c["mode"] == "execute" and not c["stopped"] and key(grant) == p["grant"])
        writer = dict(repository=w.repository, writerRepository=git.baseline()["repository"], expectedLine=line,
                      control=mode["ref"], generation=mode["generation"], policy=w.policy, grant=key(grant),
                      scanner=w.evaluator.policy(p["candidate"]), installed=key("fixture-dispatch"),
                      runner=tests.RUNNER, pilotPaths=tests.ROOTS, approved=approved, subject=key(p),
                      active=mode["mode"] == "active", cancelled=c["stopped"], maxAge=15,
                      validFrom=grant["since"], validUntil=grant["until"])
        orders = dict(owner="operator", repository=w.repository, policy=w.policy, grant=key(grant),
                      complete=c["complete"], freeze=c["frozen"], localStop=c["stopped"], pushStop=c["pushStop"],
                      idleRequired=True, idleSince=c["idleSince"], idleFor=c["idleFor"],
                      **{k:c[k] for k in ("wait", "never", "replaced", "superseded", "heldResults")})
        cut = pair_evidence.journal(w.work, w.repository)
        roster = reviews.roster(target, cut)
        require(roster is not None, "membership.changed")
        members = dict(gates.identity(p), version=1, active=True, kind="ordinary", generation=int(roster[:15],16),
                       handoffDigest=target.handoffDigest, head=cut.head, seq=cut.seq, blockers=[], cancelled=False)
        verdict = w.verdict(h, line)
        series = json.loads((w.top/target.series).read_text())
        require(key(series) == target.series, "series.changed")
        holds, history = _holds(w, c, members, writer["installed"])
        objects = graph.inspect(git.call, p)
        added, touched = graph.coverage(p, objects)
        owners = {rev:w.owners[rev] for rev in added if rev in w.owners}
        if p["candidate"] != p["revision"]:
            owners[p["candidate"]] = dict(kind="join", assignment=target.assignment,
                                           scope=target.scope, predecessors=[])
        paths = dict(scope=target.scope, allowed=tests.ROOTS, helpers={}, classification=dict.fromkeys(touched,"ordinary"))
        integrity = row["integrity"]
        preview = dict(request=key(request), objects=row["objects"], state="planned",
                       heldLine=True, owners=True, resolutions=True, integrity=integrity["integrity"],
                       guardAdvice=row["guards"], bindings=row["bindings"], custody=binding(integrity))
        return dict(request=request, writer=writer, orders=orders, history=history, holds=holds,
                    members=members, verdict=verdict, series=series, objects=objects, owners=owners,
                    paths=paths, preview=preview)
