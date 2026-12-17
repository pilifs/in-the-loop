"""Compare repository groupings on one checked conversation, offline."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from itl import History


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
    cli.add_argument("--limit", type=int, help="maximum conclusions reopened by migration")
    cli.add_argument("--allow-exposure", action="store_true", help="allow the protected citations to remain exposed")
    cli.add_argument("--check", type=Path, help="require the winning receipt for these constraints")
    cli.add_argument("--save", type=Path, help="write the proposed partition receipt to a new file")
    args = cli.parse_args()
    session, study = replay(args.folder, expected=args.expect)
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
    if args.check and args.check.read_bytes() != encode(selected["comparison"]):
        raise SystemExit("Partition differs from the selected optimum.")
    if args.save:
        with args.save.open("xb") as f:
            f.write(encode(selected["comparison"]))
