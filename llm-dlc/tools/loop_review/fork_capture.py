"""Import proof launches, their job receipts and the paths through published JVM reviews."""
import json

from . import ROOT, capture, claim_capture, claims, digest, encode, engine, files, phase_costs, phases
import agent_client
import assembly_records
from viewer_snapshot.snapshot_inventory import Audit


def choices(request, stage):
    # Keep the planner's finite answers. No client adapter is needed offline.
    return {level: phases.invoke(request, stage, level) for level in agent_client.EFFORTS
            if level not in agent_client.CODEX_ONLY_EFFORTS or request.get("client") == "codex"}


def _launches(git):
    groups, blobs, plans, handoffs, receipts = phases.read(git, all_handoffs=True)
    costs = phase_costs.read(git, groups)
    rows = []
    for (case, gen), group in sorted(groups.items()):
        for stage in phases.STAGES:
            if (stage, "start") not in group:
                continue
            cost = costs.get(gen, {}).get(stage)
            row = phases.baseline(case, gen, group, stage, blobs, plans, handoffs, receipts, cost=cost)
            path, start = group[stage, "start"]
            # A missing invocation does not erase a known dependency on an earlier setup.
            if stage == "domain" and not row.get("tasks"):
                pair = json.loads(blobs[case + "/comparison.json"])
                linked = phases.setup_tasks(gen, start, pair, handoffs, receipts, path)
                if "gap" not in linked:
                    row.update(linked)
            if cost and "contextSha256" in row:
                # Bind the initial prompt file and base, never a later charge, to the input.
                row["contextSha256"] = digest(encode(["study-phase/v1", row["contextSha256"],
                                                      cost["baseCommit"], cost["promptSha256"], cost.get("planSha256")]))
            if "invocation" in row:
                row["choices"] = choices(row["requested"], stage)
            rows.append(row)
    return rows


def _attempts(tree, audit, scopes):
    """Check the assembly manifest's producer as well as the job reader's spec and attempt checks."""
    paths = {s["locator"]: s for s in audit.inputs.values()
             if s["format"] == "assembly-manifest" and s["disposition"] == "imported" and s["key"] in scopes}
    records = {}
    for path, raw in tree.read_many(sorted(paths)).items():
        manifest = json.loads(raw)
        key = paths[path]["key"]
        if (key in records or digest(raw) != paths[path]["sha256"] or manifest["job"] != key
                or any(manifest[k] != v for k, v in scopes[key].items())):
            raise ValueError(f"ambiguous attempt or wrong phase owner for {key}")
        records[key] = manifest["attempt"], digest(raw)
    return records


def _jobs(tree, history, audit, scopes, needed, uncollected):
    manifests = _attempts(tree, audit, scopes)
    for fact in history["jobs"]:
        key = fact["id"]
        if key not in scopes and key not in needed:
            continue
        item = {k: fact.get(k) for k in ("id", "purpose", "attempt", "wall", "status", "sourceCommit", "specSha256")}
        item.update(scope=scopes.get(key), gap=None, receiptSha256=None, manifestSha256=None)
        sources = fact["sources"]
        if fact.get("gap") == "missing receipt":
            item["specSha256"] = uncollected[key]
            item["gap"] = audit.details["jobs"]["unknown"][key]
        else:
            results = {s["sha256"] for s in sources if s["path"].endswith("/result.json")}
            if len(results) != 1 or not any(s["path"].endswith("/index.json") for s in sources):
                raise ValueError(f"missing indexed collector receipt for {key}")
            item["receiptSha256"], = results
            if key in manifests:
                attempt, item["manifestSha256"] = manifests[key]
                if attempt != item["attempt"]:
                    raise ValueError(f"unrelated assembly attempt for {key}")
        yield item


def at(revision, *, rounds=False):
    tree = capture.LocalTree(ROOT, revision)
    history, proof = collect(tree)
    if rounds:
        from . import round_capture
        round_capture.extend(tree, history, proof)
    return proof


def collect(tree, observe=None):
    """Collect phase inputs and optional worker dependencies from exactly the same reconciliation."""
    revision = tree.sha
    launches = _launches(tree)
    audit, scopes, uncollected = Audit(), {}, {}

    def remember(job, result):
        if observe:
            observe(job, result)
        if scope := assembly_records.identity(job):
            scopes[job["id"]] = scope
            if not result:
                uncollected[job["id"]] = digest(json.dumps(job, sort_keys=True).encode())

    history, collectors = claim_capture.inputs(tree, follow=True, extra=remember, audit=audit)
    sha = digest(encode(history))
    report = files.review(history, sha, engine.DEFAULT)
    if report["summary"]["violations"]:
        raise ValueError("worker baseline has violations")
    evidence = dict(schema=claims.REUSE, revision=revision, historySha256=sha,
                    **claim_capture.collect(tree, collectors, follow=True))
    checked = claims.consequences(report, evidence)
    needed = {t["job"] for row in launches for t in row.get("tasks", ())}
    for path, q in zip(checked["paths"], (q for q in evidence["rows"] if not q["gap"]), strict=True):
        path.pop("state")
        pins = {link["job"]: link["receiptSha256"] for link in claims._links(q)}
        for worker in path["workers"]:
            worker["receiptSha256"] = pins[worker["job"]]
        needed.update(pins)
    projection = dict(
        schema="factory-proof-inputs/v1", revision=revision, historySha256=sha,
        questionEvidenceSha256=checked["evidenceSha256"], costsSha256=phase_costs.SHA256,
        rosterSha256=phase_costs.ROSTER_SHA256, jobsTotal=len(history["jobs"]),
        questionsTotal=len(evidence["rows"]), launches=launches,
        jobs=list(_jobs(tree, history, audit, scopes, needed, uncollected)), questions=checked["paths"])
    return history, projection
