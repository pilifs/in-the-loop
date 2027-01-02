"""Invented observations for Q165 and its consumers. No paths, clients, writer or real approval."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field

from factory.base.refs import key
from factory.rules.watcher_gates import identity, scope


def oid(name):
    return key(["invented object", name])[:40]


@dataclass
class Example:
    proposal: dict
    request: dict
    facts: dict
    time: int = 1000
    stable: bool = True
    reads: list = field(default_factory=list)
    objects: object = None

    def now(self):
        return self.time

    def read(self, name, probe):
        self.reads.append((name, probe))
        return dict(version=1, probe=probe, observed=self.time, complete=True,
                    value=deepcopy(self.objects() if name == 'objects' and self.objects else self.facts[name]))

    def current(self, probe, evidence):
        return self.stable is True and evidence == key([probe, self.facts])


def example():
    """One working pair with a second reviewer and one new documentation commit."""
    p = dict(version=1, repository=key("repo")[:32], writerRepository=key("writer")[:32],
             team="ash", round="ash-7", phase="labels",
             base=oid("line"), expectedLine=oid("line"), revision=oid("revision"), edition=key("edition"),
             assignment=key("worker"), reviewers=sorted([key("reviewer"), key("other reviewer")]),
             handoff=key("handoff")[:32], generation=8, control=oid("barrier"), policy=key("pilot"),
             grant=key("trial only"), candidate=oid("revision"), tree=oid("result tree"),
             submission="commit/"+key("submission"), attempt=key("attempt"))
    p["scope"] = scope(p)
    members = dict(identity(p), version=1, active=True, kind="ordinary", generation=7,
                   handoffDigest=key("worker report"), head=key("pairs head"), seq=34, blockers=[], cancelled=False)
    series = dict(version=1, repository=p["repository"], base=p["base"], revision=p["revision"],
                  scope=p["scope"], run=key("run")[:32], complete=True, status="passed")
    responses = [dict(reviewerAssignment=r, review=key(["review", r])[:32], decision=key(["decision", r])[:32],
                      reportDigest=key(["report", r]), disposition="clear", limitations=1, blockers=0, reasons=[])
                 for r in p["reviewers"]]
    verdict = dict(identity(p), version=1, handoffDigest=members["handoffDigest"], series=key(series),
                   head=members["head"], seq=members["seq"], responses=responses, disposition="clear",
                   reasons=[], nextCheck=True, authorized=False)
    writer = dict(repository=p["repository"], expectedLine=p["expectedLine"], generation=p["generation"],
                  control=p["control"], policy=p["policy"], grant=p["grant"], active=True, cancelled=False,
                  validFrom=900, validUntil=1100, scanner=key("scanner"), installed=key("installation"),
                  runner=["tools/ordinary-runner.py"], pilotPaths=["docs"])
    orders = dict(owner="operator", repository=p["repository"], grant=p["grant"], policy=p["policy"],
                  complete=True, freeze=False, localStop=False, pushStop=False, idleRequired=True,
                  idleSince=800, idleFor=120, wait=[], never=[], replaced=[], superseded=[], heldResults=[])
    request = dict(schema="itl-commit-writer/v1", kind="SubmissionRecorded", repository=p["writerRepository"],
                   line="develop", submission=p["submission"], attempt=p["attempt"], before=p["expectedLine"],
                   candidate=p["candidate"], tree=p["tree"], parents=[p["base"]], paths=["docs/trees.md"],
                   producer="invented", policy=writer["scanner"], phase=None,
                   selection=dict(incoming=p["revision"], mode=dict(mode="active", version=1,
                                  generation=p["generation"], ref=p["control"])))
    holds = dict(argv=["/usr/local/lib/itl-pairs/dispatch", "holds", "--json"], installed=writer["installed"],
                 exit=0, stdout="[]", stderr="")
    history = dict(version=1, repository=p["repository"], head=members["head"], seq=members["seq"], starts=[])
    x = Example(deepcopy(p), request, dict(members=members, verdict=verdict, series=series,
                                           writer=writer, orders=orders, holds=holds, history=history))
    paths = {"docs/trees.md":["000000", "100644"]}
    pin(x, dict(graph={p["revision"]:[p["base"]], p["base"]:[]}, edges={p["revision"]:{p["base"]:paths}},
                tree=p["tree"], combined=deepcopy(paths), shared=[]))
    return x


def pin(x, objects):
    """Invent matching facts for one immutable test graph, before changing one condition."""
    from factory.services.watcher_gate_git import coverage
    p, facts = x.proposal, x.facts
    added, touched = coverage(p, objects)
    for name in ("members", "verdict"):
        facts[name].update(deepcopy(identity(p)))
    facts["series"].update({k:p[k] for k in ("scope", "base", "revision")})
    facts["verdict"]["series"] = key(facts["series"])
    facts["writer"].update(expectedLine=p["expectedLine"], approved=True, subject=key(p), maxAge=15)
    facts["writer"]["writerRepository"] = x.request["repository"] = p["writerRepository"]
    facts["objects"] = objects
    x.request.update(before=p["expectedLine"], candidate=p["candidate"], tree=p["tree"],
                     parents=list(objects["graph"][p["candidate"]]), paths=sorted(objects["combined"]))
    x.request["selection"]["incoming"] = p["revision"]
    p["submission"] = x.request["submission"] = "land-candidate/" + p["revision"]
    p["attempt"] = x.request["attempt"] = key({k:v for k,v in x.request.items() if k != "attempt"})
    facts["writer"]["subject"] = key(p)
    facts["request"] = deepcopy(x.request)
    facts["preview"] = dict(request=key(x.request), objects=key(objects), state="planned", heldLine=True, owners=True, resolutions=True,
                            integrity=dict(status="passed", errors=0, commits=len(added), bindings=1),
                            guardAdvice=dict(state="clean", history="checked", issues=[], errors=0, tree=p["tree"]),
                            bindings=[key("session binding")], custody=[key("session binding")])
    facts["owners"] = {oid:dict(kind="join" if oid == p["candidate"] != p["revision"] else "ordinary",
                               assignment=p["assignment"], scope=p["scope"], predecessors=[]) for oid in added}
    facts["paths"] = dict(scope=p["scope"], allowed=["docs"], classification=dict.fromkeys(touched,"ordinary"),
                          helpers={})


def hold(x, *, team="birch", round_name="birch-3", original=None, current=None):
    """Simulate what the trusted operator and history adapters saw for an old start."""
    import json
    audit = x.facts["holds"]
    rows = json.loads(audit["stdout"])
    batch = key(["batch", team, round_name])
    row = dict(window="B7", batch=batch, team=team, round=round_name)
    start = dict(row, grant=key("blanket"), scope=key("earlier installation"), assignment=key([team, round_name]),
                 handoffs=[], release=None)
    if original:
        start["handoffs"].append(dict(handoff=key(["old", original]), revision=original))
    if current:
        row.update(current="birch-9", revision=current)
    x.facts["history"]["starts"].append(start)
    audit["stdout"] = json.dumps([*rows, row])
    return start
