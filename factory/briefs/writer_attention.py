"""Record the watcher's typed observations with its existing occurrence keys."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys
from typing import Iterator, TypedDict

from factory.landing.commit_writer import key
from factory.landing.writer_ledger import fact_document

JOBS = str(Path(__file__).resolve().parents[2] / "jobs")
if JOBS not in sys.path:
    sys.path.append(JOBS)
import job_attention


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


class Collection(TypedDict, total=False):
    conflicts: bool | None


class Attention(TypedDict, total=False):
    """The collected branch of job_attention.reasons reads only these fields."""

    status: str | None
    finishedAt: str | None
    problem: bool | None
    collected: Collection | None
    attention: list[str] | None


@dataclass(frozen=True)
class Receipt:
    path: str
    job: str
    digest: str
    fields: Attention


def project_receipt(path: str, job: str, blob: bytes) -> Receipt:
    raw = json.loads(blob)
    if raw.get("id") != job:
        raise ValueError("landed result and job key disagree")

    # Preserve absence, nulls and note order. Only truth is used for problems
    # and conflicts. Keep malformed shapes for v1's own short-circuiting.
    fields = {k: raw[k] for k in ("status", "finishedAt", "attention", "problem", "collected") if k in raw}
    if fields.get("problem") is not None:
        fields["problem"] = bool(fields["problem"])
    collected = fields.get("collected")
    if isinstance(collected, dict):
        fields["collected"] = {}
        if "conflicts" in collected:
            value = collected["conflicts"]
            fields["collected"]["conflicts"] = None if value is None else bool(value)
    return Receipt(path, job, hashlib.sha256(blob).hexdigest(), fields)


def landed_receipts(authority, revision: str, paths: list[str]) -> Iterator[Receipt]:
    """Read one at a time. A failure on the next path must leave the previous fact durable."""
    from promotion_records import layout

    for path in paths:
        if not (found := layout.result_id_of(path)) or found[1] != "result.json":
            continue
        blob = authority.command("cat-file", "blob", revision + ":" + path)
        if blob.returncode:
            if not authority.call("ls-tree", revision, "--", path):
                continue
            raise ValueError("cannot read the landed result at " + path)
        yield project_receipt(path, found[0], blob.stdout)


def receipt_fact(repository: str, revision: str, receipt: Receipt) -> dict:
    """Pure v1 decision. The ledger still checks the identity against prior bytes."""
    job, source = receipt.job, receipt.digest
    observations = job_attention.reasons({"id": job, "state": "collected", "result": receipt.fields}, {}, {})
    return fact_document(
        repository, "JobReceiptObserved", "job/" + job, source,
        {"job": job, "receipt": source, "revision": revision, "observations": observations},
    )


def landing(authority, event):
    revision = event["after"]
    sources = {}
    for receipt in landed_receipts(authority, revision, event.get("evidence", {}).get("changedPaths", [])):
        fact = receipt_fact(event["repository"], revision, receipt)
        with authority.ledger() as ledger, ledger.transaction():
            ledger.insert_event(fact, ())
        sources[receipt.job] = receipt.digest
    return {"revision": revision, "jobReceipts": sources}
