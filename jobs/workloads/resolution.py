"""The workload of a resolution job: one that makes a readiness operation ready (jobs/readiness.py).

Its steps are ordinary commands (`python3 jobs/readiness.py resolve OPERATION`). What this adapter adds is the
two things only a resolution job has: the runner's authorisation to fetch, which the runner makes out and gives to
no other job's steps (jobs/pipeline.py, `Runner.fetch_access`), and the reading of its result: whether readiness
was established or withheld, at which stage and with which named outcome, from the receipt it left.
Everything else is the generic workload's.
"""
NAME = "resolution"
services = None
REQUESTS = "verification/readiness"    # where a request and its receipts are committed (jobs/readiness.py, FOLDER)


def __getattr__(name):
    # SIGNALS, SUSPICIOUS, COLLECT_HOOKS, tools, missing, reservation, prepare, scan, verdicts: the generic ones.
    return getattr(services.generic(), name)


def step_env(host, job, result, work, env) -> None:
    env.update(host.fetch_access())


def also_wrote(job, work) -> list:
    """The long lists of entries its receipt names (jobs/archives.py, `membersRecord`), which the resolver writes out
    beside the receipts when there are any: most resolutions keep no archive long enough to have one."""
    folder = f"{REQUESTS}/entries"
    held = work / folder
    outputs = [{"path": folder, "required": False, "consumer": "the lists of entries the receipt names by digest"}] \
        if held.is_dir() and any(held.iterdir()) else []
    for key in keys(job):
        path = f"verification/storage/references/ordinary/{key}.json"
        if (work / path).is_file():
            outputs.append({"path": path, "required": True, "consumer": "fresh-host archive lookup"})
    return outputs


def keys(job) -> list:
    return list((job.get("labels") or {}).get("readiness") or [])


def conclusion(job, result):
    """Ready or withheld, for each operation the job resolves, as its receipt in the runner's store says: a job
    that exited 0 established readiness, and one that exited 1 withheld it for a reason with a name."""
    said = []
    for key in keys(job):
        receipt = services.readiness_receipt(result.get("readinessStore"), key)
        if receipt is None:
            said.append({"key": key, "verdict": "none", "why": "the job left no receipt"})
            continue
        said.append({"key": key, "verdict": "ready" if receipt["state"] == "ready" else "withheld", "stage": receipt.get("stage"),
                     "outcome": receipt.get("outcome"), "why": receipt.get("why"), "level": receipt.get("level"),
                     "rounds": len(receipt.get("rounds") or []), "fetch": receipt.get("fetch"),
                     "reused": bool(receipt.get("reused")), "bundleDigest": (receipt.get("bundle") or {}).get("digest"),
                     "downloadWaitSeconds": (receipt.get("fetch") or {}).get("downloadWaitSeconds", 0),
                     "warnings": receipt.get("warnings") or []})
    verdicts = {row["verdict"] for row in said}
    return {"verdict": "ready" if verdicts == {"ready"} else "withheld" if "withheld" in verdicts else "none",
            "scope": "the operation as its file describes it, on this runner, with the base as the receipt records it",
            # What a resolution says without being stopped for it (it fetched more than expected): the result flags it.
            "warnings": [w for row in said for w in row.get("warnings") or []],
            "readiness": said}
