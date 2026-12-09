"""Record the watcher's typed observations with its existing occurrence keys."""

import json

from commit_writer import key


def observe(authority, before, actions, observations):
    repo = authority.baseline()["repository"]
    prior = before.get("jobActions") or {}
    with authority.ledger() as ledger, ledger.transaction():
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
    with authority.ledger() as ledger, ledger.transaction():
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
    return {
        "revision": event["after"],
        "availableToWatcher": True,
        "events": len(event.get("evidence", {}).get("changedPaths", [])),
    }
