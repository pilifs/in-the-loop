"""Compare repository groupings or fresh starts on one checked conversation, offline."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from itl import Continuation, History


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def alternatives(repositories):
    """Every nonempty split into two groups, up to exchanging their names."""
    repos = sorted(set(repositories))
    if not 2 <= len(repos) <= 10:
        raise ValueError("choose between two and ten repositories for exhaustive comparison")
    for rest in product("AB", repeat=len(repos) - 1):
        if "B" in rest:
            yield dict(zip(repos, ("A", *rest), strict=True))


def compare(h, session):
    """Recheck all claims. Only the original shared graph confers support."""
    if session["schema"] != "itl-session/v1" or session["history"] != h.pin:
        raise ValueError("session belongs to another inventory")
    turns = {}
    edits = {}
    for pos, row in enumerate(session["turns"], 1):
        key = row["id"]
        if (key in turns or row["position"] != pos
                or h.nodes[key].kind not in ("phase", "leg")
                or not row["case"].startswith("verification/projects/" + row["repository"] + "/")):
            raise ValueError("invalid session position or repository")
        turns[key] = row
        if h.nodes[key].kind == "phase":
            proposal = row["branch"]["proposal"]
            if (proposal["stage"], proposal["generation"], proposal["effort"]) != (
                    "domain", row["generation"], "medium"):
                raise ValueError("expected a domain effort proposal")
            edits[key] = [key]
        else:
            returned = "job/" + row["returned"]
            if returned not in h.nodes[key].needs:
                raise ValueError("continuation lacks its returned result")
    target = session["edit"]
    if target not in edits:
        raise ValueError("unknown effort edit")
    original = h.check(encode(session["comparison"]), expected=h.fork([target]).question)
    citations = session["citations"]
    protect = {k for k, c in h.claims.items() if original.status(k) == "reopened"
               and c.evidence and original.reusable(k) == c.evidence}
    if not protect or protect != set(citations):
        raise ValueError("incomplete citation inventory")
    jobs = {"job/" + stamp[k] for stamp in citations.values() for k in ("job", "previousJob")}
    if jobs != session["attempts"].keys():
        raise ValueError("incomplete citation attempts")
    for key, stamp in citations.items():
        claim = h.claims[key]
        context, = claim.context
        origin = session["attempts"]["job/" + stamp["previousJob"]]
        retry = session["attempts"]["job/" + stamp["job"]]
        resumed = turns[context]
        if (not (origin["position"] <= origin["receiptPosition"] <= retry["position"]
                 <= turns[target]["position"] < retry["receiptPosition"] <= resumed["position"])
                or resumed["run"] != stamp["run"] or turns[context]["returned"] != stamp["job"]
                or "job/" + stamp["job"] not in claim.evidence
                or "job/" + stamp["previousJob"] not in h.nodes):
            raise ValueError("inconsistent publication evidence")
    positions = {k: r["position"] for k, r in turns.items()}
    baseline = {}
    for k, changes in edits.items():
        proposal = h.fork(changes).verify()
        baseline[k] = {c for c in h.claims if proposal.status(c) == "reopened"}

    def proposed(groups):
        result = h.partition(turns, group_by=lambda n: groups[turns[n.id]["repository"]],
                             keep=session["keep"], edits=edits)
        if not protect.isdisjoint(result.incomplete):
            raise ValueError("protected citation already incomplete")
        affected = []
        for k in edits:
            if result.exposed(k, original=True) != baseline[k]:
                raise ValueError("effort exposure differs from ordinary replay")
            affected.append(len(result.exposed(k)))
        migration = result.migration
        return dict(groups=groups, pairs=sum(affected), affected=affected,
                    reopened=migration.summary()["reopened"],
                    jobs=sum(h.nodes[k].kind == "job" for k in migration.affected),
                    exposed=len(protect & result.exposed(target)),
                    boundaries=[[positions[k], positions[a], positions.get(b)]
                                for k, (a, b) in result.boundaries.items()],
                    comparison=json.loads(result.receipt()))

    policies = sorted((proposed(g) for g in alternatives(t["repository"] for t in turns.values())),
                      key=lambda p: (p["pairs"], p["reopened"], tuple(p["groups"].values())))
    return dict(schema="itl-session-study/v1", parent=digest(encode(session)),
                before=[len(baseline[k]) for k in edits], policies=policies)


def fresh(h, session, *, binary="itl"):
    """Use the already checked session ordering to mark context roles.
    Every alternative drops links only. A segment never resumes an older turn.
    """
    rows = session["turns"]
    pos = {row["id"]: row["position"] for row in rows}
    keep = set(session["keep"])
    links = [Continuation(b["id"], a["id"], b["id"] in keep) for a, b in zip(rows, rows[1:])]
    if h.pin != session["history"] or h.choices or not links or not set(session["keep"]) <= set(list(pos)[1:]):
        raise ValueError("expected the original publication inventory and session")
    goals = set(session["citations"])
    contexts = {key for claim in goals for key in h.claims[claim].context}
    owners = {row["repository"] for row in rows if row["id"] in contexts}
    if len(owners) != 1:
        raise ValueError("expected citations from one repository")
    owner, = owners
    launches = [row for row in rows if "branch" in row]
    if not launches:
        raise ValueError("expected at least one effort proposal")
    edits = {r["id"]: [r["id"]] for r in launches}
    outside = [r["id"] for r in launches if r["repository"] != owner]
    scenarios = [("outside", outside), ("all", list(edits))]
    scenarios.extend((str(r["position"]), [r["id"]]) for r in launches)
    refuted = [k for k, c in h.claims.items() if c.verdict == "refuted"]
    incomplete = h.fork().verify().incomplete_claims
    # A proposed launch rule. Its only parameter is the repository to
    # protect. No position, verdict, job ID or receipt content is an input.
    rule = [b["id"] for a, b in zip(rows, rows[1:]) if b["repository"] == owner
            and a["repository"] != owner
            and "/assessments/" in b["case"].removeprefix("verification/projects/" + owner + "/")]
    with History(h.nodes.values(), h.claims.values(), revision=h.pin, continuations=links,
                 omitted=h.omitted, opaque=h.opaque, binary=binary) as marked:
        results = []
        for name, changed in scenarios:
            if not changed:
                continue
            plan = marked.isolate(changed, preserve=goals)
            if not goals.isdisjoint(plan.incomplete):
                raise ValueError("protected citations lack evidence")
            # Translate every cut to a new segment on the old inventory.
            # Check its adoption and the union of all requested exposures.
            segments, number = {}, 0
            cut = set(plan.starts if plan.migration else dict(plan.costs))
            for key in pos:
                number += key in cut
                segments[key] = str(number)
            replay = h.partition(pos, group_by=lambda n: segments[n.id], edits=edits, keep=keep)
            reached = set().union(*(replay.exposed(k) for k in changed))
            if reached != plan.exposed or replay.incomplete != plan.incomplete or replay.incomplete != incomplete:
                raise ValueError("fresh starts disagree with separate segments")
            migration = plan.migration
            if migration and (migration.affected != replay.migration.affected
                              or migration.incomplete != replay.migration.incomplete):
                raise ValueError("different adoption impact")
            row = dict(goal=name, changes=[pos[k] for k in changed], starts=sorted(pos[k] for k in plan.starts),
                       cost=plan.cost, before=sum(plan.original.status(k) == "reopened" for k in h.claims),
                       after=len(reached), exposed=len(reached & goals), bypass=list(plan.bypass),
                       comparison=json.loads(plan.receipt()), segments=json.loads(replay.receipt()))
            if migration:
                row.update(reopened=migration.summary()["reopened"],
                           jobs=sum(h.nodes[k].kind == "job" for k in migration.affected),
                           pairs=replay.summary()["pairs_after"],
                           supported=sum(migration.status(k) == "supported" for k in refuted),
                           rule=bool(cut) and cut == set(rule))
            results.append(row)
    return dict(schema="itl-fresh-starts/v1", parent=digest(encode(session)), owner=owner,
                protect=len(goals), refuted=len(refuted), claims=len(h.claims), omitted=h.omitted,
                incomplete=len(incomplete), plans=results)


def select_fresh(study, goal):
    for row in study["plans"]:
        if row["goal"] == goal:
            return row
    raise ValueError("choose outside, all or a recorded launch position")


def print_fresh(study, row):
    print("Effort edits at", *row["changes"], "·", study["protect"], "protected citations")
    print(study["claims"], "linked claims ·", study["incomplete"], "incomplete ·", study["omitted"], "omitted")
    if row["cost"] is None:
        print("No set of fresh starts suffices ·", row["exposed"], "citations still exposed")
        print(" → ".join(row["bypass"]))
    else:
        print("Fewest fresh starts", row["cost"], "· positions", *row["starts"])
        print(row["before"], "→", row["after"], "claims reached by the selected edits")
        print(row["pairs"], "edit and claim pairs across all launches")
        print("Adoption reopens", row["reopened"], "claims and reaches", row["jobs"], "jobs ·",
              row["supported"], "of", study["refuted"], "linked refutations retain support")
        if row["rule"]:
            print("Matches starting fresh when entering a supplemental assessment for", study["owner"],
                  "from another repository.")
    print("Only conversation links may change. No new decisions or savings are predicted.")


def best(study, *, keep_citations=True, limit=None):
    """Minimum exposure among the checked two-group rules meeting both constraints."""
    return next((r for r in study["policies"] if (not keep_citations or not r["exposed"])
                 and (limit is None or r["reopened"] <= limit)), None)


def replay(folder, *, expected, binary="itl"):
    raw = (folder / "session.json").read_bytes()
    if digest(raw) != expected:
        raise ValueError("session differs from expected pin")
    session = json.loads(raw)
    if encode(session) != raw:
        raise ValueError("expected canonical session data")
    data = (folder / "publication.json").read_bytes()
    with History.restore(data, expected=session["history"], binary=binary) as h:
        study = compare(h, session)
        if encode(study) != (folder / "partitions.json").read_bytes():
            raise ValueError("session alternatives differ from replay")
    return session, study


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--expect", required=True, help="independent session.json SHA-256")
    cli.add_argument("--fresh", metavar="GOAL", help="find the fewest fresh starts for outside, all or one launch position")
    cli.add_argument("--limit", type=int, help="maximum conclusions reopened by migration")
    cli.add_argument("--allow-exposure", action="store_true", help="allow the protected citations to remain exposed")
    cli.add_argument("--check", type=Path, help="require the winning receipt for these constraints")
    cli.add_argument("--save", type=Path, help="write the selected comparison receipt to a new file")
    args = cli.parse_args()
    if args.fresh is not None and (args.limit is not None or args.allow_exposure):
        cli.error("--limit and --allow-exposure apply only to repository splits")
    session, study = replay(args.folder, expected=args.expect)
    if args.fresh is not None:
        data = (args.folder / "publication.json").read_bytes()
        with History.restore(data, expected=session["history"]) as h:
            starts = fresh(h, session)
        saved = args.folder / "starts.json"
        if saved.exists() and saved.read_bytes() != encode(starts):
            raise SystemExit("Fresh start comparisons differ from replay.")
        try:
            selected = select_fresh(starts, args.fresh)
        except ValueError as exc:
            cli.error(str(exc))
        print_fresh(starts, selected)
        receipt = encode(dict(schema="itl-start-choice/v1", parent=digest(encode(starts)), choice=selected))
    else:
        print(len(study["policies"]), "checked splits ·", len(study["before"]), "edits ·",
              sum(study["before"]), "original edit and claim pairs")
        selected = best(study, limit=args.limit, keep_citations=not args.allow_exposure)
        if not selected:
            raise SystemExit("No split satisfies these requirements.")
        for group in ("A", "B"):
            print(group, "·", ", ".join(k for k, g in selected["groups"].items() if g == group))
        print(selected["pairs"], "future pairs ·", selected["exposed"], "protected citations still exposed")
        print("Adoption reopens", selected["reopened"], "claims and reaches", selected["jobs"], "jobs")
        print("Projected dependencies only. No answers or savings predicted.")
        receipt = encode(selected["comparison"])
    if args.check and args.check.read_bytes() != receipt:
        raise SystemExit("Proposal differs from the selected comparison.")
    if args.save:
        with args.save.open("xb") as f:
            f.write(receipt)
