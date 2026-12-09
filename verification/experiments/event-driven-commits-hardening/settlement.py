"""Read the two staging releases from their remote, or redeliver their receipts after settlement."""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

import staging
from writer_ledger import Ledger

SCOPE = Path.home() / ".cache/in-the-loop/rehearsals/writer03-two-pr-02"


def digest(data):
    return hashlib.sha256(data).hexdigest()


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


def releases(scope):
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
            if role != "junit" or finalize["state"] != "retry" or reader["main"] != receipt["before"]:
                raise ValueError("a missing tag has no matching held gate and prior staging main")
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


def replay_sealed(scope):
    """Reconstruct the recorded first interval even after this private line has continued."""
    checkout = staging.check_remote(scope)
    recorded = json.loads(Path(__file__).with_name("case-receipts.json").read_bytes())["replay"]
    count = sum(recorded["eventsByKind"].values())
    path = checkout / ".git/itl-writer-v1/events.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        events = [json.loads(row[0]) for row in db.execute("SELECT payload FROM events ORDER BY seq LIMIT ?", (count,))]
    identity = digest(json.dumps([e["id"] for e in events]).encode())
    if identity != recorded["eventIdsSha256"] or len(events) != count:
        raise ValueError("the retained journal prefix differs from the sealed first interval")
    views = rebuild_views(scope, events)
    fingerprint = digest(json.dumps(views).encode())
    if fingerprint != recorded["viewSha256"] or len(views) != recorded["views"]:
        raise ValueError("the reader rebuilt from the sealed events differs from its recorded state")
    return {"events": count, "eventIdsSha256": identity, "views": len(views), "viewSha256": fingerprint,
            "externalActions": 0}


def replay(scope):
    checkout = staging.check_remote(scope)
    env = staging.environment(scope)
    send = lambda *args: json.loads(staging.tool(checkout, env, "writer", *args))
    ref_before = staging.refs(scope)
    accepted = cases(scope)
    targets = [r["after"] for _, r in accepted]
    released = [target for target in targets if ref_before.get("refs/tags/promotion-alpha/" + target + "^{}") == target]
    if not released or released[0] != targets[0] or ref_before["refs/heads/main"] != released[-1] or ref_before["refs/heads/develop"] != targets[1]:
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
        return {r["id"]: {"case": r["case"], "state": r["state"], "attempts": r["attempts"]}
                for r in view["jobs"] if r.get("case") in entries}

    queue = checkout / "llm-dlc/loop-summaries/queue.json"
    queue_sha = digest(queue.read_bytes())
    jobs_before = proof_jobs()
    prior = snapshot()
    baseline = json.loads((scope / "initial.json").read_bytes())["active"]["journal"]
    replayed = send("reconcile", "--from", baseline)
    if replayed["externalActions"] or replayed["replayed"] != 2:
        raise ValueError("the descriptor replay did not cover the two original case landings")
    for request, receipt in accepted:
        replayed_receipt = send("submit", "--submission", request["submission"], "--expected", receipt["before"],
                                "--rev", receipt["candidate"])
        if receipt != replayed_receipt:
            raise ValueError("redelivered submission returned a different landing receipt")
    physical = {}
    for name in ("private-transfer", "public-transfer", "promotion-finalize"):
        deliveries = [r for r in prior[2] if r[1] == name]
        if len(deliveries) != 2 or any(r[2] != "done" and r[0] not in held for r in deliveries):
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
    if counts.get("CommitLanded") != 2 or counts.get("MainAdvanced") != len(released) or counts.get("TracePublished") != 2:
        raise ValueError("the closed ledger has unexpected case or publication counts")
    polling = send("polling", "status", "--queue", "brief-queue")
    wakes = [e["id"] for e in events if e["kind"] in ("AgentLegStarted", "LaunchAgentLeg", "OrdinaryPollDue")]
    if polling["authority"] != "watcher-only" or wakes:
        raise ValueError("a wake or paid start needs a separate run-generation reconciliation")
    return {"at": staging.rehearsal.promotion.utc(), "reconciled": replayed, "refInventory": ref_before,
            "receiptIds": [r["descriptor"] for _, r in accepted], "eventsByKind": counts,
            "eventIdsSha256": digest(json.dumps([e["id"] for e in events]).encode()),
            "views": len(views), "viewSha256": digest(json.dumps(views).encode()), "freshRebuildDeliveries": 0,
            "physicalAttemptsByEvent": physical, "newPhysicalAttempts": 0, "newPublications": 0,
            "newLandings": 0, "newRefMoves": 0, "newProofJobs": 0, "newPaidStarts": 0,
            "polling": polling, "wakes": wakes, "queueSha256": queue_sha, "caseJobs": jobs_before,
            "releasedTargets": released, "preservedPendingFinalization": held}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    operations = {"readback": releases, "replay": replay, "replay-sealed": replay_sealed}
    parser.add_argument("operation", choices=operations)
    args = parser.parse_args()
    print(json.dumps(operations[args.operation](SCOPE), indent=2, sort_keys=True))
