"""The workload of a resolution job: one that makes a readiness operation ready (jobs/readiness.py).

Its steps are ordinary commands (`python3 jobs/readiness.py resolve OPERATION`). What this adapter adds is the
two things only a resolution job has: the runner's authorisation to fetch, handed to its steps and to no other
job's (the store's place, and the sources the runner's settings allow), and the reading of its result: whether
readiness was established or withheld, at which stage and with which named outcome, from the receipt it left.
Everything else is the generic workload's.
"""
import json
import os

from factory.base import decided

NAME = "resolution"
core = None


def _generic():
    return core.workload("generic")


def __getattr__(name):
    # SIGNALS, SUSPICIOUS, COLLECTORS_OWN, tools, missing, reservation, prepare, scan, verdicts: the generic ones.
    return getattr(_generic(), name)


def step_env(runner, job, result, work, env) -> None:
    env["ITL_READINESS_STORE"] = str(runner.runner["readiness_dir"])
    if runner.runner.get("data_root"):
        env["ITL_RESOLUTION_WORK"] = str(work.parent / "resolution")
        env["ITL_STORAGE_ACCESS"] = core.storage.ORDINARY
    claim_path = runner.state / "claims" / job["id"]
    if claim_path.is_file():
        claim = json.loads(claim_path.read_bytes())
        if claim.get("generation") and "resources" in claim:
            env.update(ITL_DOWNLOAD_STATE=str(runner.state), ITL_DOWNLOAD_CLAIM=claim["generation"])
    early = (getattr(runner, "running", {}).get(job["id"]) or {}).get("earlySetup", False)
    env["ITL_FETCH_ALLOW"] = json.dumps(runner.runner["fetch_allow"])
    # How it asks: per-host concurrency, per-host gaps, miss-cache TTL, and warning thresholds (readiness.FETCH_RULE).
    default_rule = core.readiness.FETCH_RULE
    env["ITL_FETCH_RULE"] = json.dumps({
        "gap": runner.runner["fetch_gap"],
        "perHost": runner.runner.get("fetch_per_host", default_rule["perHost"]),
        "cdnPerHost": runner.runner.get("fetch_cdn_per_host", default_rule["cdnPerHost"]),
        "cdnGap": runner.runner.get("fetch_cdn_gap", default_rule["cdnGap"]),
        "cdnHosts": runner.runner.get("fetch_cdn_hosts", default_rule["cdnHosts"]),
        "hostLimits": runner.runner.get("fetch_host_limits", default_rule["hostLimits"]),
        "hostGaps": runner.runner.get("fetch_host_gaps", default_rule["hostGaps"]),
        "absentTtl": runner.runner.get("fetch_absent_ttl", default_rule["absentTtl"]),
        "warnFiles": runner.runner["fetch_warn_files"],
        "warnBytes": runner.runner["fetch_warn_bytes"],
        "local": runner.runner["fetch_local"],
        "slots": runner.runner["fetch_slots"] - int(early),
        "unlisted": runner.runner["fetch_unlisted"],
    })
    # The stand-ins a person approved for repositories that are gone (`pipeline.py sources replace`), by the address
    # an operation names: the resolver and the door ask them in the repository's place (readiness.replacements).
    if runner.runner.get("fetch_replace"):
        env["ITL_FETCH_REPLACE"] = json.dumps(runner.runner["fetch_replace"])
    folder = core.decision_folder(runner.state)
    with decided.recording(folder, "sources/lists", job["id"]):
        lists, digest = core.readiness.lists_in_force(runner.runner["fetch_allow"], json.loads(env["ITL_FETCH_RULE"]),
                                                     runner.runner.get("fetch_replace") or {})
        decided.save(folder, "sources/lists", digest, lists, {"job": job["id"]})
    if os.environ.get("ITL_FETCH_QUEUE"):      # another queue than the machine's own (a test's)
        env["ITL_FETCH_QUEUE"] = os.environ["ITL_FETCH_QUEUE"]


def also_wrote(job, work) -> list:
    """The long lists of entries its receipt names (jobs/archives.py, `membersRecord`), which the resolver writes out
    beside the receipts when there are any: most resolutions keep no archive long enough to have one."""
    folder = f"{core.readiness.FOLDER}/entries"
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
    store = core.readiness.Store(result.get("readinessStore") or core.DEFAULTS["runner"]["readiness_dir"])
    said = []
    for key in keys(job):
        receipt = store.receipt(key)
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
