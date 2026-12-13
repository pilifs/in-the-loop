"""Record the watcher's typed observations with its existing occurrence keys."""

import json
import hashlib
from pathlib import Path
import re
import sys

from commit_writer import key


def observe(authority, before, actions, observations):
    repo = authority.baseline()["repository"]
    with authority.ledger() as ledger:
        record_job_actions(ledger, repo, before, actions)


def record_job_actions(ledger, repo, before, actions):
    prior = before.get("jobActions") or {}
    with ledger.transaction():
        for token, row in actions.items():
            if token not in prior:
                last = ledger.db.execute(
                    "SELECT id,kind FROM events WHERE json_extract(payload,'$.blocker')=? ORDER BY seq DESC LIMIT 1",
                    (token,),
                ).fetchone()
                if last and last["kind"] == "JobActionObserved":
                    continue
                allowed = {
                    k: row[k]
                    for k in ("job", "reason", "level", "source", "observedAt", "occurrence", "hook")
                    if k in row
                }
                ledger.fact(
                    repo,
                    "JobActionObserved",
                    "job/" + row["job"],
                    key([token, last[0] if last else None]),
                    {"blocker": token, "observation": allowed},
                )
        for token in prior.keys() - actions.keys():
            last = ledger.db.execute(
                "SELECT id,kind FROM events WHERE json_extract(payload,'$.blocker')=? ORDER BY seq DESC LIMIT 1",
                (token,),
            ).fetchone()
            if last and last["kind"] == "JobActionCleared":
                continue
            ledger.fact(
                repo,
                "JobActionCleared",
                "job/" + prior[token]["job"],
                key([token, last[0] if last else None]),
                {"blocker": token},
            )


def record_interventions(authority, report):
    repo = authority.baseline()["repository"]
    with authority.ledger() as ledger:
        return record_report(ledger, repo, report)


def record_report(ledger, repo, report):
    with ledger.transaction():
        for item in report["events"]:
            cause = key([item["run"], item["kind"], sorted(item["sources"], key=lambda x: (x["source"], x["id"]))])
            ledger.fact(
                repo, "InterventionObserved", "run/" + item["run"], cause, {"observation": item, "run": item["run"]}
            )
        fields = {
            k: report[k]
            for k in (
                "window",
                "completedCases",
                "completedCasesWithIdentifiedClientTelemetry",
                "clientCoverage",
                "counts",
                "unknownClientRuns",
                "observedClientRuns",
                "manualWatcherInterventions",
                "events",
            )
        }
        ledger.fact(repo, "InterventionWindow", "operations/" + key(report["window"]), key(fields), fields)
    return fields


def recalled(authority, since, until):
    with authority.ledger() as ledger:
        row = ledger.db.execute(
            "SELECT payload FROM views WHERE aggregate=?", ("operations/" + key([since, until]),)
        ).fetchone()
        if row:
            data = json.loads(row[0])
            return {k: v for k, v in data.items() if k not in ("id", "aggregate", "kind", "repository", "cause")} | {
                "schema": "run-interventions/v1"
            }
    return None


def landing(authority, event):
    sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
    import job_attention

    revision = event["after"]
    sources = {}
    for path in event.get("evidence", {}).get("changedPaths", []):
        if not re.fullmatch(r"verification/results/(?:\d{4}/\d{2}/\d{2}/)?[^/]+/result\.json", path):
            continue
        blob = authority.command("cat-file", "blob", revision + ":" + path)
        if blob.returncode and not authority.call("ls-tree", revision, "--", path):
            continue
        if blob.returncode:
            raise ValueError("cannot read the landed result at " + path)
        raw = json.loads(blob.stdout)
        job = Path(path).parent.name
        if raw.get("id") != job:
            raise ValueError("landed result and job key disagree")
        source = hashlib.sha256(blob.stdout).hexdigest()
        observations = job_attention.reasons({"id": job, "state": "collected", "result": raw}, {}, {})
        with authority.ledger() as ledger, ledger.transaction():
            ledger.fact(
                event["repository"],
                "JobReceiptObserved",
                "job/" + job,
                source,
                {"job": job, "receipt": source, "revision": revision, "observations": observations},
            )
        sources[job] = source
    return {"revision": revision, "jobReceipts": sources}
