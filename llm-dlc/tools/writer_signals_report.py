"""Read-only reproduction of the maintenance signal baselines. Print aggregates, never private records."""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import time

from commit_writer import Authority, LINE
from promotion_records import layout
import queue_state
import writer_backlog
from writer_ledger import snapshot
from writer_metrics_report import distribution
from writer_projections import script_paths
from writer_workspace import scratch


SINCE = "fa5528cf16943e717df2871400cfe25d9b9e6d20"
PIN = "5ddd1601dd06b437d4b44860cba6082f28454cdb"


def watcher(authority):
    series = authority.call("log", "--first-parent", "--diff-merges=first-parent", "--name-only", "-z",
                            "--grep=by the watcher", "--format=%x1e%s%x00%b%x00", SINCE + ".." + PIN)
    counts, admitted = [], []
    for record in series.split(b"\x1e")[1:]:
        subject, body, paths = record.split(b"\0", 2)
        if b"Collected by the watcher" in body:
            counts.append(len(layout.recorded(paths.decode().lstrip("\n\0").split("\0"))))
        if b"Admitted by the watcher" in body:
            admitted.append(int(re.match(rb"Queue the resolution of (\d+) readiness request", subject)[1]))
    return {"collections": len(counts), "receipts": sum(counts), "singleReceipt": counts.count(1),
            "admissions": len(admitted), "requests": sum(admitted)}


def sample(ledger):
    rows = ledger.db.execute("""SELECT payload FROM events
        WHERE kind='CommitLanded' AND seq BETWEEN 3839 AND 4223 ORDER BY seq""")
    for row in rows:
        event = json.loads(row[0])
        if event["submission"].startswith("projection/"):
            continue
        names = [p for p in event["evidence"]["changedPaths"]
                 if p.startswith("verification/") and not p.startswith(("verification/jobs/", "verification/results/"))
                 and not p.endswith((".py", ".sh"))]
        if names:
            yield (event["before"], event["after"]), names


def controls():
    """Create two Git trees in a disposable object store. No worktree, commit, or live refs."""
    with scratch("writer-signal-controls-") as root:
        subprocess.run(["git", "init", "--bare", "--quiet", str(root)], check=True)
        host = Authority(root)
        blob = host.call("hash-object", "-w", "--stdin", data=b"sample").strip()
        old = {"old name": 755, "mode": 644, "removed": 755, "plain": 644, "down": 755}
        new = {"new name": 755, "mode": 755, "added": 755, "plain": 644, "down": 644}

        def tree(files):
            data = b"".join(b"100%d blob %s\t%s\n" % (mode, blob, name.encode()) for name, mode in files.items())
            child = host.call("mktree", data=data).strip()
            return host.call("mktree", data=b"040000 tree " + child + b"\tverification\n").decode().strip()

        paths = ["verification/" + name for name in sorted(old.keys() | new.keys())]
        report = compare(host, [((tree(old), tree(new)), paths)])
        if report["matches"] != 6:
            raise ValueError("positive controls failed")
        return report


def compare(authority, samples):
    class Count:
        calls = 0

        def call(self, *args):
            self.calls += 1
            return authority.call(*args)

    result = {"landings": len(samples), "paths": sum(len(p) for _, p in samples)}
    expected = []
    for name, limit in [("individual", 1), ("batched", 150)]:
        host, costs, matches = Count(), [], []
        for revisions, paths in samples:
            start = time.perf_counter()
            matches.append(script_paths(host, revisions, paths, limit=limit))
            costs.append(time.perf_counter() - start)
        if name == "individual":
            expected = matches
        elif matches != expected:
            raise ValueError("batched script detection disagrees with literal path reads")
        result[name] = {"gitCalls": host.calls, "seconds": sum(costs), "first": costs[0] if costs else None,
                        "perLandingSeconds": distribution(costs)}
    return {**result, "matches": sum(map(len, expected))}


def observe(authority, ledger):
    inspection = writer_backlog.Inspection(authority, ledger)
    plan = inspection.non_case_plan()
    eligible = {row["event"] for row in plan["deliveries"]}
    grouped, historical, states, empty = Counter(), Counter(), Counter(), 0
    for row in ledger.db.execute("""SELECT e.seq,e.id,e.kind,e.payload,d.consumer,d.state,d.tries,d.detail
              FROM deliveries d JOIN events e ON e.id=d.event ORDER BY e.seq"""):
        event, detail = json.loads(row["payload"]), json.loads(row["detail"] or "{}")
        state, name = row["state"], row["consumer"]
        reason = "-"
        if name == "review-intake" and event["kind"] == "ReviewEvidenceAvailable":
            if row["id"] in eligible:
                reason = Path(event["case"]).name
                if row["seq"] <= 4235:
                    historical[reason] += 1
            elif state != "done":
                reason = "collector" if event.get("job") else "registration"
        if (name == "private-transfer" and event["kind"] == "CommitLanded" and state == "done"
                and event["evidence"].get("bindings") == [] and detail.get("verified") == 0 and row["tries"] == 1):
            empty += 1
        grouped[f"{name}/{state}/{reason}"] += 1
        states[state] += 1
    preview = inspection.plan()
    return {"observedAt": datetime.now(timezone.utc).isoformat(), "tip": inspection.tip,
            "eventSequence": ledger.last_event()["seq"], "groups": grouped, "states": states,
            "emptySingleClaim": empty, "historicalNonCases": historical,
            "nonCases": len(eligible), "preservedReviews": Counter(r["reason"] for r in plan["preserved"]),
            "operatorPreview": {"commands": len(preview["commands"]),
                                "deliveries": Counter(i["consumer"] for i in preview["deliveries"]),
                                "externalActions": preview["externalActions"]}}


def main():
    authority = Authority(queue_state.watcher_root(Path.cwd()))
    with snapshot(authority) as ledger:
        ledger.db.execute("BEGIN")
        samples = list(sample(ledger))
        report = observe(authority, ledger)
    print(json.dumps({"writer": report, "watcher": watcher(authority),
                      "scripts": compare(authority, samples), "controls": controls()}, indent=2))


if __name__ == "__main__":
    main()
