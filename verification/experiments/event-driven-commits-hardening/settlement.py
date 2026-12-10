"""Read the two staging releases from their remote, or redeliver their receipts after settlement."""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

import staging
from commit_writer import key
from writer_ledger import Ledger

SCOPE = Path.home() / ".cache/in-the-loop/rehearsals/writer03-two-pr-02"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def reassessment(scope):
    """Follow the sealed queue report to the original job, staged Git tree and actual covering gate."""
    import rounds

    table = json.loads(Path(__file__).with_name("case-receipts.json").read_bytes())
    declaration_path = staging.ROOT / table["reassessment"]["declaration"]
    declaration = rounds.normalized(json.loads(declaration_path.read_bytes()))
    receipt_path, = (declaration_path.parent / "results").glob("*.json")
    receipt = json.loads(receipt_path.read_bytes())
    member, = receipt["members"]
    outcome = member["outcome"]
    seal = rounds.seal_of(declaration, {member["slot"]: outcome})
    if (seal != receipt_path.stem or seal != receipt["sealSha256"]
            or declaration["planSha256"] != receipt["planSha256"] or outcome["state"] != "reported"
            or member["attempt"] != "reassessment" or member["requested"]["session"] != "fresh"):
        raise ValueError("the independent reassessment has no matching sealed report")
    evidence = outcome["evidence"]
    case = Path(member["case"])

    def blob(revision, path, repository=staging.ROOT):
        return subprocess.check_output(["git", "cat-file", "blob", f"{revision}:{path}"], cwd=repository)

    def landed(path):
        return blob(evidence["commit"], path)

    review_raw = landed(evidence["review"])
    review = json.loads(review_raw)
    delivery = json.loads(landed(case / "first-receipt-delivery.json"))
    repair = json.loads(landed(case / "staging-inventory-repair.json"))
    retained = delivery["retainedAttempt"]
    first = case.parent / retained["assessment"]
    view = declaration["views"][member["requested"]["view"]]
    original_grades = first / "review-under-revision-1.json"
    sealed_grades = blob(view["snapshot"], original_grades)
    if sealed_grades != landed(original_grades):
        raise ValueError("the original revision-1 review changed during reassessment")
    old = json.loads(sealed_grades)
    raw = landed(delivery["collectorReceipt"])
    collector = json.loads(raw)
    attempt, = review["attempts"]
    assets = {item["path"]: item["sha256"] for item in view["assets"]}
    if (digest(review_raw) != evidence["reviewSha256"] or review["state"] != "reported"
            or digest(raw) != retained["receiptSha256"] or digest(raw) != attempt["receiptSha256"]
            or (collector["id"], collector["status"]) != (attempt["job"], "passed")
            or (retained["job"], retained["revision"]) != (attempt["job"], 1)
            or digest(raw) != assets[delivery["collectorReceipt"]]
            or digest(landed(retained["plan"])) != retained["planSha256"] or retained["planSha256"] != assets[retained["plan"]]
            or any(old[key] != review[key] for key in ("claims", "revisions", "routing", "questions", "preservation"))
            or delivery["deliveries"] != 2 or delivery["newProofJobs"] != 0):
        raise ValueError("the independent report changed its historical attempt, registration or grades")
    files = delivery["byteComparison"]
    expected = {str(Path(row["path"]).relative_to(first)): (row["bytes"], row["sha256"]) for row in collector["outputs"]}
    if (not files["samePathsAndBytes"] or len(expected) != 39 or
            {r["path"]: (r["bytes"], r["sha256"]) for r in files["collectorOutputs"]} != expected):
        raise ValueError("the delivered manifest differs from the original collector")
    for row in [*files["collectorOutputs"], *files["pagesAndDeployment"]]:
        data = landed(case / row["path"])
        if (len(data), digest(data)) != (row["bytes"], row["sha256"]):
            raise ValueError("sealed report member differs at " + row["path"])

    checkout = staging.check_remote(scope)
    remote = scope / "remote.git"
    git = lambda *args: staging.output(["git", "--git-dir", str(remote), *args], checkout)
    base, target = repair["base"], repair["repair"]
    tree = git("rev-parse", target + "^{tree}")
    paths = git("diff", "--name-only", base, target).splitlines()
    if (repair["stagingLine"] != scope.name or git("show", "-s", "--format=%P", target) != base
            or tree != repair["repairTree"] or paths != ["verification/scripts.json", "verification/scripts.md"]
            or any(digest(blob(target, p, remote)) != repair["inventoryReceipt"]["result"]["files"][p] for p in paths)):
        raise ValueError("the staged repair differs from the inventory-only revision returned by the watcher")
    case_tree = repair["recoveredReview"]["case"]
    if {git("rev-parse", rev + ":" + case_tree) for rev in (target, base)} != {repair["recoveredReview"]["sameCaseTree"]}:
        raise ValueError("the inventory projection changed the original staged assessment")
    observed = {}
    for name in ("checkpoint", "defaultSuite", "gate"):
        entry = repair[name]
        raw = (scope / entry["scopeRelativeReceipt"]).read_bytes()
        if digest(raw) != entry["sha256"]:
            raise ValueError("the staging receipt differs from the landed reassessment: " + name)
        observed[name] = json.loads(raw)
    check, run, gate = (observed[k] for k in ("checkpoint", "defaultSuite", "gate"))
    if ((check["before"], check["after"]) != (base, target)
            or gate["commit"] != target or gate["tree"] != tree or not gate["passed"] or gate["skipped"]
            or gate["covering_run"]["run"] != run["id"] or not run["treeVerified"]
            or (run["tree"], run["endTree"], run["scope"], run["result"]) != (tree, tree, "full-default", "clean-pass")):
        raise ValueError("the checkpoint and full covering gate do not select the repair tree")
    grades = Counter(s["conclusion"] for c in review["claims"] for s in c["sides"].values())
    open_claims = {c["id"] for c in review["claims"] if any(s["conclusion"] == "open" for s in c["sides"].values())}
    if grades != {"matched": 26, "open": 4} or open_claims != {"T6.8", "T6.15"}:
        raise ValueError("the finite histories or open schedule claims differ from the first registration")
    return {"seal": seal, "slot": member["slot"], "session": outcome["effective"]["runs"]["domain"]["session"],
            "reportCommit": evidence["commit"], "reviewSha256": digest(review_raw), "job": collector["id"],
            "receiptSha256": retained["receiptSha256"], "outputs": len(expected), "bytes": sum(n for n, _ in expected.values()),
            "grades": dict(grades), "newProofJobs": delivery["newProofJobs"], "deliveries": delivery["deliveries"],
            "stagingRecord": str(case / "staging-inventory-repair.json"), "base": base, "repair": target, "tree": tree,
            "caseTree": git("rev-parse", target + ":" + case_tree), "changedPaths": paths, "run": run["id"],
            "suites": len(run["suites"]), "executed": sum(s["executed"] for s in run["suites"]),
            "skipped": sum(s["skipped"] for s in run["suites"]), "gateSha256": repair["gate"]["sha256"]}


def original_custody(inventory):
    return [{k: row[k] for k in ("occurrence", "of", "session", "access", "custody", "bytes")}
            for row in inventory["members"]["originals"]]


def read_inventory(scope, git, ref, expected_base, target, cut):
    """Follow the annotated tag to its archived inventory through an empty ordinary reader cache."""
    checkout = staging.check_remote(scope)
    tag = "refs/tags/promotion-alpha/" + target
    if ref.get(tag + "^{}") != target or git("cat-file", "-t", tag) != "tag":
        raise ValueError("the staging remote lacks its annotated tag for " + target)
    receipt = staging.rehearsal.promotion.read_receipt(git("cat-file", "tag", tag))
    tree = git("rev-parse", target + "^{tree}")
    if not receipt or (receipt["base"], receipt["commit"], receipt["tree"]) != (expected_base, target, tree):
        raise ValueError("the release tag names a different range")
    evidence = receipt["inventory"]
    with tempfile.TemporaryDirectory(dir=scope / "tmp", prefix="inventory-reader-") as name:
        directory = Path(name)
        env = {**staging.environment(scope), "ITL_ORIGINALS_CACHE": str(directory / "empty-cache")}
        target_file = directory / "inventory.json"
        staging.output([sys.executable, "llm-dlc/tools/artifacts.py", "fetch", evidence["occurrence"],
                        "--flat", "--to", str(target_file)], checkout, env)
        raw = target_file.read_bytes()
    inventory = json.loads(raw)
    canonical = staging.rehearsal.promotion.digested(dict(inventory))["digest"]
    # The tag binds the canonical digest. The ordinary archive fetch verifies the stored representation.
    if evidence["digest"] != canonical or inventory["digest"] != canonical:
        raise ValueError("the archived inventory differs from the tagged digest")
    commits = set(git("rev-list", expected_base + ".." + target).splitlines())
    rows = inventory["members"]
    if ({row["commit"] for row in rows["commits"]} != commits or not inventory["closed"] or inventory["open"]
            or (inventory["base"], inventory["frozen"], inventory["tree"]) != (expected_base, target, tree)):
        raise ValueError("the inventory does not account for the exact remote Git range")
    if [(row["session"], row["digest"], row["disposition"], row["bytes"]) for row in rows["traces"]] != [
        (cut["session"], "sha256:" + cut["sha256"], "public", "verified")
    ]:
        raise ValueError("the release inventory differs from its single authorized producer cut")
    originals = original_custody(inventory)
    if (not any(row["of"] == "session-transcript" and row["session"] == cut["session"]
                and row["access"] == "restricted" for row in originals)
            or any(row["custody"] != "remote_verified" or row["bytes"] != "verified" for row in originals)):
        raise ValueError("the release lacks verified custody of its required originals")
    test = receipt["test"]
    if (not test["passed"] or test["skipped"] or test["covering_run"]["tree"] != tree
            or inventory["test"]["covering_run"]["run"] != test["covering_run"]["run"]):
        raise ValueError("the release lacks the covering test for its selected tree")
    return {"base": expected_base, "target": target, "tree": tree, "tag": ref[tag], "commits": sorted(commits),
            "inventory": {"occurrence": evidence["occurrence"], "digest": canonical, "sha256": digest(raw)},
            "test": test["covering_run"], "policy": receipt["policy"], "originals": originals,
            "cuts": [t["digest"] for t in rows["traces"]]}


def cases(scope):
    checkout = staging.check_remote(scope)
    env = staging.environment(scope)
    cases = []
    for role in ("pulsar", "junit"):
        request = json.loads((scope / (role + "-request.json")).read_bytes())
        receipt = json.loads(staging.tool(checkout, env, "writer", "receipt", request["submission"]))
        if receipt["state"] != "accepted" or receipt["phase"] != request["scope"] or receipt["repository"] != scope.name:
            raise ValueError("missing scoped landing for " + role)
        cases.append((request, receipt))
    return cases


def order(scope, target):
    checkout = staging.check_remote(scope)
    env = staging.environment(scope)
    by_target = json.loads(staging.tool(checkout, env, "writer", "status", "--commit", target))
    command, = (e["command"] for e in by_target["observations"] if e["kind"] == "RequestPromotion")
    status = json.loads(staging.tool(checkout, env, "writer", "status", "--command", command))
    return status["command"], status["deliveries"]


def releases(scope, repaired_main=None):
    env = staging.environment(scope)
    ref = staging.refs(scope)
    result = {}
    for role, (request, receipt) in zip(("pulsar", "junit"), cases(scope)):
        cut, = receipt["evidence"]["bindings"]
        target = receipt["after"]
        reader = staging.readback(scope, argparse.Namespace(commit=target, binding=request["candidate"],
                                  older=result["pulsar"]["release"]["target"] if role == "junit" else None,
                                  visibility="served", session=cut["session"]))
        git = lambda *args: staging.output(["git", "--git-dir", str(scope / "remote.git"), *args], scope, env)
        command, deliveries = order(scope, target)
        selected = command["payload"]
        if ((selected["base"], selected["target"]) != (receipt["before"], target) or selected["cuts"] !=
                [{"session": cut["session"], "digest": cut["sha256"], "kind": "trace-snapshot"}]):
            raise ValueError("the order does not independently select the case's original cut")
        if ref.get("refs/tags/promotion-alpha/" + target):
            release = read_inventory(scope, git, ref, receipt["before"], target, cut)
            release["state"] = "released"
        else:
            finalize, = (d for d in deliveries if d["consumer"] == "promotion-finalize")
            if role != "junit" or finalize["state"] != "retry" or reader["main"] != (repaired_main or receipt["before"]):
                raise ValueError("a missing tag has no matching held gate and expected staging main")
            current = json.loads(staging.tool(staging.check_remote(scope), env, "release", "inventory", "--rev",
                                              target, "--base", receipt["before"], "--json"))["inventory"]
            release = {"state": "blocked", "target": target, "base": receipt["before"], "tag": None,
                       "reason": finalize["detail"]["reason"], "tree": selected["tree"],
                       "observedInventory": {"digest": current["digest"], "open": current["open"],
                                             "originals": original_custody(current), "test": current["test"]}}
        release.update(request=command["id"], deliveries=deliveries)
        if reader["main"] != ref["refs/heads/main"] or reader["develop"] != ref["refs/heads/develop"]:
            raise ValueError("staging branches moved during independent readback")
        result[role] = {"release": release, "reader": reader}
    return result


def readback_repair(scope):
    verified = reassessment(scope)
    target = verified["repair"]
    table = json.loads(Path(__file__).with_name("case-receipts.json").read_bytes())
    selection = table["reassessment"]["stagingRequest"]
    result = releases(scope, repaired_main=target)
    a, b = (result[name]["release"] for name in ("pulsar", "junit"))
    first_a, first_b = (c["releaseResult"] for c in table["cases"])
    if (any(a[k] != first_a[k] for k in ("request", "tag", "inventory"))
            or any(b[k] != first_b[k] for k in ("request", "tag", "deliveries", "reason"))):
        raise ValueError("the repair changed the first staged release or the held B order")
    reader_b = result["junit"]["reader"]
    cut, = reader_b["cuts"]
    main = a["target"]
    reader = staging.readback(scope, argparse.Namespace(commit=target, binding=reader_b["binding"], older=main,
                              visibility="served", session=cut["session"]))
    refs = staging.refs(scope)
    if (reader["main"] != target or reader["develop"] != target or reader["tags"][main] != first_a["tag"]
            or reader["cuts"] != [cut] or "refs/tags/promotion-alpha/" + b["target"] in refs):
        raise ValueError("the fresh checkout does not bind the repair to the original A tag and JUnit cut")
    git = lambda *args: staging.output(["git", "--git-dir", str(scope / "remote.git"), *args], scope)
    release = read_inventory(scope, git, refs, main, target, cut)
    command, deliveries = order(scope, target)
    final, = deliveries
    req = command["payload"]
    if ((req["base"], req["target"], req["tree"]) != (main, target, verified["tree"])
            or req["inventory"] != key([[cut["session"], release["cuts"][0], "trace-snapshot"]])
            or req["cuts"] or req["transfers"] or req["skip"] or command["id"] != selection["order"]
            or command["state"] != "completed" or (final["event"], final["consumer"], final["state"]) !=
            (selection["finalizer"], "promotion-finalize", "done") or release["test"]["run"] != verified["run"]):
        raise ValueError("the settled repair order differs from its frozen scope, gate or finalization")
    original_ids = {r["occurrence"] for r in first_b["observedInventory"]["originals"]}
    if {r["occurrence"] for r in release["originals"]} != original_ids | {selection["pendingOriginalAtRequest"]}:
        raise ValueError("the tagged repair inventory did not settle all four required originals")
    review_reader = Path(table["cases"][1]["case"]) / "recovery/readback.py"
    review = json.loads(staging.output([sys.executable, str(review_reader), "--repository", str(scope / "remote.git"),
                                       "--commit", target], staging.ROOT))
    if (review["receiptSha256"] != verified["receiptSha256"] or review["receiptOutputs"] != verified["outputs"]
            or (review["finiteMatched"], review["openSides"]) != (verified["grades"]["matched"], verified["grades"]["open"])):
        raise ValueError("the fresh JUnit reader differs from the independent reassessment")
    release.update(state="released", request=command["id"], authorized=req, deliveries=deliveries)
    result["repair"] = {"release": release, "reader": reader, "review": review}
    return result


def rebuild_views(scope, events):
    with tempfile.TemporaryDirectory(prefix="fresh-writer-views-", dir=scope / "tmp") as temp:
        with Ledger(Path(temp) / "views.sqlite") as fresh:
            for event in events:
                fresh.insert_event(event, ())
            fresh.rebuild()
            views = [tuple(r) for r in fresh.db.execute("SELECT aggregate,payload FROM views ORDER BY aggregate")]
            if fresh.db.execute("SELECT count(*) FROM deliveries").fetchone()[0]:
                raise ValueError("read-only replay scheduled a delivery")
    return views


def replay_sealed(scope, repaired=False):
    """Reconstruct a recorded interval without delivering any external effect."""
    checkout = staging.check_remote(scope)
    table = json.loads(Path(__file__).with_name("case-receipts.json").read_bytes())
    recorded = (table["settlement"] if repaired else table)["replay"]
    count = sum(recorded["eventsByKind"].values())
    path = checkout / ".git/itl-writer-v1/events.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        events = [json.loads(row[0]) for row in db.execute("SELECT payload FROM events ORDER BY seq LIMIT ?", (count,))]
    identity = digest(json.dumps([e["id"] for e in events]).encode())
    if identity != recorded["eventIdsSha256"] or len(events) != count:
        raise ValueError("the retained journal prefix differs from the selected interval")
    views = rebuild_views(scope, events)
    fingerprint = digest(json.dumps(views).encode())
    if fingerprint != recorded["viewSha256"] or len(views) != recorded["views"]:
        raise ValueError("the reader rebuilt from the sealed events differs from its recorded state")
    return {"events": count, "eventIdsSha256": identity, "views": len(views), "viewSha256": fingerprint,
            "externalActions": 0}


def replay(scope, repair=None):
    checkout = staging.check_remote(scope)
    env = staging.environment(scope)
    send = lambda *args: json.loads(staging.tool(checkout, env, "writer", *args))
    ref_before = staging.refs(scope)
    accepted = cases(scope)
    targets = [r["after"] for _, r in accepted]
    candidates = [*targets, repair] if repair else targets
    released = [t for t in candidates if ref_before.get("refs/tags/promotion-alpha/" + t + "^{}") == t]
    if (not released or released[0] != targets[0] or ref_before["refs/heads/main"] != released[-1]
            or ref_before["refs/heads/develop"] != candidates[-1] or (repair and released != [targets[0], repair])):
        raise ValueError("the two-case remote does not match its release selections")
    held = {}
    if targets[1] not in released:
        command, deliveries = order(scope, targets[1])
        final, = (d for d in deliveries if d["consumer"] == "promotion-finalize")
        if final["state"] != "retry" or not final["detail"]["reason"]:
            raise ValueError("replay before B settles requires its recorded gate failure")
        held[final["event"]] = {"command": command["id"], "reason": final["detail"]["reason"]}
    path = checkout / ".git/itl-writer-v1/events.sqlite"

    def snapshot():
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            events = [json.loads(row[0]) for row in db.execute("SELECT payload FROM events ORDER BY seq")]
            views = list(db.execute("SELECT aggregate,payload FROM views ORDER BY aggregate"))
            deliveries = list(db.execute("SELECT event,consumer,state,tries FROM deliveries ORDER BY event,consumer"))
        return events, views, deliveries

    def proof_jobs():
        view = json.loads(staging.output([sys.executable, "verification/pipeline.py", "view"], staging.ROOT))
        entries = {json.loads((scope / (role + "-member.json")).read_bytes())["entry"].removesuffix("-brief")
                   for role in ("pulsar", "junit")}
        original = None
        if repair:
            table = json.loads(Path(__file__).with_name("case-receipts.json").read_bytes())
            entries.add(table["reassessment"]["entry"])
            original = table["reassessment"]["reader"]["job"]
        jobs = {r["id"]: {"case": r.get("case"), "state": r["state"], "attempts": r["attempts"]}
                for r in view["jobs"] if r.get("case") in entries or r["id"] == original}
        if repair and (set(jobs) != {original, table["cases"][0]["proofJob"]}
                       or any(j["state"] != "collected" for j in jobs.values())):
            raise ValueError("the live queue has a missing receipt or a replacement proof job")
        return jobs

    queue = checkout / "llm-dlc/loop-summaries/queue.json"
    queue_sha = digest(queue.read_bytes())
    jobs_before = proof_jobs()
    prior = snapshot()
    baseline = json.loads((scope / "initial.json").read_bytes())["active"]["journal"]
    replayed = send("reconcile", "--from", baseline)
    if replayed["externalActions"] or replayed["replayed"] != len(candidates):
        raise ValueError("the descriptor replay did not cover the selected landing interval")
    for request, receipt in accepted:
        replayed_receipt = send("submit", "--submission", request["submission"], "--expected", receipt["before"],
                                "--rev", receipt["candidate"])
        if receipt != replayed_receipt:
            raise ValueError("redelivered submission returned a different landing receipt")
    physical = {}
    for name in ("private-transfer", "public-transfer", "promotion-finalize"):
        deliveries = [r for r in prior[2] if r[1] == name]
        expected = 2 if name == "public-transfer" else len(candidates)
        if len(deliveries) != expected or any(r[2] != "done" and r[0] not in held for r in deliveries):
            raise ValueError("a case still has unsettled work for " + name)
        for event, consumer, _, _ in deliveries:
            if event not in held and send("retry", event, consumer)["retried"]:
                raise ValueError("a terminal delivery was reopened")
        if not any(r[0] in held for r in deliveries) and send("work", name, "--limit", "2")["receipts"]:
            raise ValueError("a restarted consumer ran new work")
        physical[name] = {r[0]: r[3] for r in deliveries}
    after = snapshot()
    if after != prior or staging.refs(scope) != ref_before:
        raise ValueError("replay changed a recorded event, view, physical attempt or remote ref")
    events, views, _ = after
    if rebuild_views(scope, events) != views:
        raise ValueError("the fresh reader differs from the recorded state")
    if queue_sha != digest(queue.read_bytes()) or jobs_before != proof_jobs():
        raise ValueError("case launches, queue state or job evidence changed during replay")
    counts = dict(sorted(Counter(e["kind"] for e in events).items()))
    landed = [e for e in events if e["kind"] == "CommitLanded"]
    originals = {r["submission"]: r["after"] for _, r in accepted}
    case_landings = [e for e in landed if originals.get(e["submission"]) == e["after"]]
    supporting = [e for e in landed if e["submission"].startswith("projection/")]
    if (len(landed) != len(candidates) or len(case_landings) != len(originals)
            or {e["submission"] for e in case_landings} != originals.keys()
            or {e["after"] for e in supporting} != ({repair} if repair else set())
            or counts.get("MainAdvanced") != len(released) or counts.get("TracePublished") != 2):
        raise ValueError("the closed ledger has unexpected case or publication counts")
    polling = send("polling", "status", "--queue", "brief-queue")
    wakes = [e["id"] for e in events if e["kind"] in ("AgentLegStarted", "LaunchAgentLeg", "OrdinaryPollDue")]
    if polling["authority"] != "watcher-only" or wakes:
        raise ValueError("a wake or paid start needs a separate run-generation reconciliation")
    return {"at": staging.rehearsal.promotion.utc(), "reconciled": replayed, "refInventory": ref_before,
            "receiptIds": [r["descriptor"] for _, r in accepted], "eventsByKind": counts,
            "caseLandings": [e["id"] for e in case_landings],
            "supportingLandings": [{"event": e["id"], "submission": e["submission"], "commit": e["after"]} for e in supporting],
            "eventIdsSha256": digest(json.dumps([e["id"] for e in events]).encode()),
            "views": len(views), "viewSha256": digest(json.dumps(views).encode()), "freshRebuildDeliveries": 0,
            "physicalAttemptsByEvent": physical, "newPhysicalAttempts": 0, "newPublications": 0,
            "newLandings": 0, "newRefMoves": 0, "newProofJobs": 0, "newPaidStarts": 0,
            "polling": polling, "wakes": wakes, "queueSha256": queue_sha, "caseJobs": jobs_before,
            "releasedTargets": released, "preservedPendingFinalization": held}


def replay_repair(scope):
    def observation(rows):
        result = {}
        for name, row in rows.items():
            reader = {k: v for k, v in row["reader"].items() if k != "at"}
            release = {k: v for k, v in row["release"].items() if k != "observedInventory"}
            result[name] = {"reader": reader, "release": release}
        result["junitReview"] = {k: v for k, v in rows["repair"]["review"].items() if k != "at"}
        return digest(json.dumps(result, sort_keys=True).encode())

    before = readback_repair(scope)
    report = replay(scope, before["repair"]["release"]["target"])
    first = observation(before)
    last = observation(readback_repair(scope))
    if first != last:
        raise ValueError("redelivery changed the review, tags, serving bytes, inventories or orders")
    return {**report, "readerBeforeSha256": first, "readerAfterSha256": last}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    operations = {"readback": releases, "replay": replay, "replay-sealed": replay_sealed, "reassessment": reassessment,
                  "readback-repair": readback_repair, "replay-repair": replay_repair,
                  "replay-repair-sealed": lambda scope: replay_sealed(scope, repaired=True)}
    parser.add_argument("operation", choices=operations)
    args = parser.parse_args()
    if args.operation in ("readback", "replay"):
        table = json.loads(Path(__file__).with_name("case-receipts.json").read_bytes())
        selected = table.get("reassessment", {}).get("stagingRequest", {}).get("selected")
        if selected and staging.refs(SCOPE)["refs/heads/main"] == selected:
            operations.update(readback=readback_repair, replay=replay_repair)
    print(json.dumps(operations[args.operation](SCOPE), indent=2, sort_keys=True))
