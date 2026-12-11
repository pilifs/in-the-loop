"""A review job takes an earlier attempt's JVM observations in place of measuring again, when nothing they rest on
has changed.

A review job measures (the project worker runs every registered history on both original deployments) and then
qualifies (the case's adapter, the publisher). A repair of the adapter alone used to run every measurement again:
jsoup #2615's third review job, 2026-12-04, repeated all 24 JVM readbacks of its second and wrote the same
`observations.json` and `runtime.json`, byte for byte; only the adapter had changed.

The worker now computes a **measurement key** before it measures, from the records it is about to measure on and
never from anyone's word:

  plan                `plan.json`, by digest
  handoff             `handoff.json`, by digest (the setup's tasks, receipts and artifact inventories)
  jdk                 the handoff's JDK (id, tree digest) and the digest of the `release` file of the JDK that runs
  orderedClasspaths   every deployment's class path on each side, in order, each file by the digest of the bytes laid
                      out for this attempt (after the rebuild)
  caller              the caller's sources (`caller/**/*.java`, `*.kt`), each by digest
  inputs              the comparison as it is measured (the questions, their arguments and predictions), the
                      fixtures, and the revision-specific Java adapters, each by digest
  runtime             the launch manifest as executed: order, providers, options, digests
  classOrigins        for each deployment and side, the archive (file and digest) each provider class must load from
  measurement         the code that measures: the worker, this file, the public comparison and its launcher

An earlier attempt of the same comparison is taken when it recorded the same key, its collected receipt vouches for
its execution record, its observations and its runtime by digest (`project_evidence.JobOutput`: the collector's own
digest decides), and those records bear the key out: the comparison, runtime, caller, inputs and launcher digests
the observations name, the class paths the execution names, and one observation for every history asked. The
records are then copied, byte for byte, into the new attempt, and the attempt says what it took and from where
(`measurement.reused` in `execution.json`). Anything missing or different means new measurements, and the attempt
says which field differed (`measurement.measuredAnew`).

Never reused: a deployment with a service (its image is named, not pinned by digest), a route with discovery (it
reads the source mirror), an attempt made before this rule (it records no key), and two earlier attempts with one
key whose observations differ. `ITL_FRESH_OBSERVATIONS=1` in a job's step asks for new measurements outright.
The strict checker's attempt (`formalAttempt`) is run again in every job: the checker is built from each job's
source commit and is not among the things the key holds.

Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

SCHEMA = "project-measurement/v1"
FIELDS = ("plan", "handoff", "jdk", "orderedClasspaths", "caller", "inputs", "runtime", "classOrigins", "measurement")
FRESH = "ITL_FRESH_OBSERVATIONS"
RECORDS = ("observations.json", "runtime.json")
# The code whose change may change what is measured. A change to any of it is a change of the key.
MEASURING = ("llm-dlc/tools/project_worker.py", "llm-dlc/tools/project_reuse.py",
             "examples/tools/targets/public_comparison.py", "examples/tools/targets/upgrade_replay.py",
             "examples/tools/targets/runtime_jdk.py",
             # `public_comparison.replay` disassembles the caller and writes its invocation sites into
             # observations.json for a deployment with a `callOwner`: the code that does it, and what that imports.
             "examples/tools/targets/upgrade_claims.py", "examples/tools/targets/runtime_jar.py",
             "examples/tools/targets/java/UpgradeObservation.java")  # the launcher, last: observations name its digest
SIDES = ("parent", "fix")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value) -> str:
    """The digest of a value's canonical JSON: the same value gives the same digest, whatever order its maps were
    written in. A list keeps its order: a class path's order is part of what was measured."""
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())


def measured_files(case: Path) -> tuple[dict, dict]:
    """What the measurement reads of the case folder beside its two manifests, as it names them itself in its
    record (`inputs` of public_comparison.replay): the caller's sources, and the fixtures and the Java adapters of
    each side. A Python file a case keeps beside them (its qualification adapter) is not read by the measurement."""
    def files(paths):
        return {p.relative_to(case).as_posix(): digest(p.read_bytes()) for p in sorted(paths) if p.is_file()}
    caller = files(p for p in (case / "caller").rglob("*") if p.suffix in (".java", ".kt"))
    inputs = files(list((case / "fixtures").rglob("*")) + [p for side in SIDES for p in (case / "adapters" / side).rglob("*.java")])
    return caller, inputs


def class_origins(runtime: dict, bound: dict) -> dict:
    """The archive each provider class must load from, on each side of each deployment: what the launcher checks
    for every history it runs. A source slice's class is compiled from a blob the runtime pins by digest."""
    origins = {}
    for name, deployment in runtime["deployments"].items():
        origins[name] = {cls: {side: bound[name][side][index] for side in sorted(bound[name])}
                         for cls, index in sorted(deployment["providers"].items())}
        if "sourceSlice" in deployment:
            origins[name][deployment["sourceSlice"]["class"]] = {"sourceSlice": deployment["sourceSlice"].get("sha256")}
    return origins


def fields(root: Path, result: dict, handoff: dict, release: str, bound: dict, case: Path) -> dict:
    """Everything the measurement about to be made rests on, each from the record or the bytes themselves. CASE is
    the folder the measurement reads: `comparison.json` and `runtime.json` as they will be measured, the caller,
    the fixtures and the adapters. BOUND is every deployment's ordered class path with the digests of the files
    laid out for this attempt."""
    runtime_bytes = (case / "runtime.json").read_bytes()
    caller, inputs = measured_files(case)
    return {
        "plan": result["planSha256"],
        "handoff": result["handoffSha256"],
        "jdk": {"id": handoff["jdk"].get("id"), "treeSha256": handoff["jdk"].get("treeSha256"), "releaseSha256": release},
        "orderedClasspaths": bound,
        "caller": caller,
        "inputs": {"comparison.json": digest((case / "comparison.json").read_bytes()), **inputs},
        "runtime": digest(runtime_bytes),
        "classOrigins": class_origins(json.loads(runtime_bytes), bound),
        "measurement": {name: digest((root / name).read_bytes()) for name in MEASURING},
    }


def key_of(values: dict) -> tuple[str, dict]:
    """The key, and the digest of each field under its name: what an attempt records, and what two attempts are
    compared by. The fields' own content is in the attempt's other records (its class paths in `execution.json`,
    its inputs in `observations.json`)."""
    if set(values) != set(FIELDS):
        raise ValueError("a measurement key takes exactly its fields: " + ", ".join(FIELDS))
    digests = {name: canonical(values[name]) for name in FIELDS}
    return canonical(digests), digests


def unbound(runtime: dict, plan: dict, environ=None) -> str | None:
    """Why this measurement is made anew whatever was measured before, or None."""
    environ = os.environ if environ is None else environ
    if environ.get(FRESH, "") not in ("", "0"):
        return f"new measurements were asked for ({FRESH})"
    if plan.get("route", {}).get("discovery"):
        return "the route discovers its histories from the source mirror, which no digest of this key holds"
    services = sorted(name for name, d in runtime["deployments"].items() if d.get("service"))
    if services:
        return ("the deployment " + ", ".join(services) + " runs against a service whose image is named, not pinned by digest")
    if runtime.get("fixtureTools"):
        return ("the runtime's fixtures run tools of this machine (" + ", ".join(sorted(str(t) for t in runtime["fixtureTools"]))
                + "), which are named, not pinned by digest")
    return None


def asked(case: Path) -> set:
    """Every history the measurement is asked for: (deployment, question, side), as public_comparison.replay runs
    them."""
    comparison = json.loads((case / "comparison.json").read_bytes())
    runtime = json.loads((case / "runtime.json").read_bytes())
    return {(name, q["id"], side) for name in runtime["deployments"] for q in comparison["questions"]
            if q.get("deployment", name) == name for side in SIDES if side not in q.get("omit", {})}


def collected(root: Path):
    """Read an output of an earlier job as its collected receipt records it: the bytes, verified against the
    collector's digest and byte count, and the digest of the receipt itself. Raises when the job's receipt is not
    in this checkout or does not vouch for the output."""
    from project_evidence import JobOutput
    receipts = {}

    def read(job: str, name: str) -> tuple[bytes, str]:
        if job not in receipts:
            receipts[job] = JobOutput(root, job)
        return receipts[job].output(name), digest(receipts[job].raw)
    return read


def borne_out(execution: dict, observations: bytes, runtime: bytes, values: dict, histories: set) -> str | None:
    """Whether an earlier attempt's own records say what its key says: None, or the first thing that does not. A
    key is a digest somebody wrote down; the records are what was measured."""
    if not histories:
        return "no registered JVM histories to reuse"
    measured = json.loads(observations)
    if execution.get("planSha256") != values["plan"] or execution.get("handoffSha256") != values["handoff"]:
        return "its execution names another plan or handoff"
    if execution.get("classpath") != values["orderedClasspaths"]:
        return "its execution names other ordered class paths"
    if measured.get("runtimeSha256") != values["runtime"] or digest(runtime) != values["runtime"]:
        return "its observations or its runtime record are of another runtime"
    if json.loads(runtime).get("jdkReleaseSha256") != values["jdk"]["releaseSha256"]:
        return "its runtime names another JDK"
    if measured.get("comparisonSha256") != values["inputs"]["comparison.json"]:
        return "its observations are of another comparison"
    if measured.get("inputs") != {**values["caller"], **{k: v for k, v in values["inputs"].items() if k != "comparison.json"}}:
        return "its observations name another caller, fixture or adapter"
    launcher = next((v for k, v in values["measurement"].items() if k.endswith("UpgradeObservation.java")), None)
    if measured.get("launcherSha256") != launcher:
        return "its observations were made by another launcher"
    ran = [(name, row["id"], row["side"]) for name, d in (measured.get("deployments") or {}).items() for row in d["observations"]]
    if len(ran) != len(set(ran)) or set(ran) != histories:
        return "its observations are not one for each history asked"
    return None


def earlier(directory: Path, job: str, key: str, digests: dict, values: dict, histories: set, read) -> tuple[dict | None, list]:
    """The earlier attempt whose observations this one may take, and why each other was not taken. DIRECTORY is the
    comparison's folder; its `runs/` holds the attempts this checkout knows. READ(job, record) gives that attempt's
    record of that name with the digest of its receipt, verified, or raises."""
    hits, notes = [], []
    runs = directory / "runs"
    for name in sorted(p.name for p in runs.iterdir() if p.is_dir() and p.name != job) if runs.is_dir() else []:
        note = {"job": name}
        try:
            raw, receipt = read(name, "execution.json")
            execution = json.loads(raw)
        except Exception as exc:  # no receipt here, or one that does not vouch for the record
            notes.append({**note, "why": f"no collected receipt vouches for its execution record: {str(exc)[:200]}"})
            continue
        record = execution.get("measurement")
        if execution.get("blocker") or not execution.get("observations"):
            notes.append({**note, "why": "it stopped before its observations were recorded"})
            continue
        if not isinstance(record, dict) or record.get("schema") != SCHEMA or not isinstance(record.get("fields"), dict):
            notes.append({**note, "why": "it records no measurement key"})
            continue
        differs = [f for f in FIELDS if record["fields"].get(f) != digests[f]]
        if differs or record.get("key") != key:
            notes.append({**note, "why": "it measured on something else", "differs": differs or ["key"]})
            continue
        try:
            found = {r: read(name, r)[0] for r in RECORDS}
        except Exception as exc:
            notes.append({**note, "why": f"no collected receipt vouches for its records: {str(exc)[:200]}"})
            continue
        if any(digest(found[r]) != (record.get("records") or {}).get(r) for r in RECORDS):
            notes.append({**note, "why": "its records are not the ones its execution recorded"})
            continue
        try:
            why = borne_out(execution, found["observations.json"], found["runtime.json"], values, histories)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            why = f"its records cannot be read: {exc}"
        if why:
            notes.append({**note, "why": why})
            continue
        hits.append({"from": name, "measuredBy": (record.get("reused") or {}).get("measuredBy") or name,
                     "receiptSha256": receipt, "records": {r: digest(found[r]) for r in RECORDS}, "bytes": found})
    if len({h["records"]["observations.json"] for h in hits}) > 1:
        notes.append({"why": "earlier attempts with this key recorded different observations",
                      "jobs": [h["from"] for h in hits]})
        return None, notes
    return (hits[0] if hits else None), notes


def observed(root: Path, directory: Path, job: str, case: Path, out: Path, values: dict, measure, *,
             why_fresh: str | None = None, read=None) -> tuple[dict, dict]:
    """The observations of this attempt and the record of where they came from. `out/runtime.json` is written
    already. With an earlier attempt that qualifies, its `observations.json` is copied into OUT byte for byte and
    MEASURE is never called; otherwise MEASURE runs every history and its result is written. READ gives an earlier
    job's output by name under its runs folder, verified (collected, by default)."""
    key, digests = key_of(values)
    record = {"schema": SCHEMA, "key": key, "fields": digests}
    runs = (directory / "runs").relative_to(root)
    source = read or collected(root)
    hit, notes = (None, [{"why": why_fresh}]) if why_fresh else earlier(
        directory, job, key, digests, values, asked(case),
        lambda name, record_name: source(name, (runs / name / record_name).as_posix()))
    if hit and digest((out / "runtime.json").read_bytes()) != hit["records"]["runtime.json"]:
        notes.append({"job": hit["from"], "why": "this attempt's runtime record differs from the one it recorded"})
        hit = None
    target = out / "observations.json"
    if hit:
        target.write_bytes(hit["bytes"]["observations.json"])
        measured = json.loads(hit["bytes"]["observations.json"])
        record["reused"] = {k: hit[k] for k in ("from", "measuredBy", "receiptSha256", "records")}
        print(f"observations taken from {hit['from']} (measurement key {key[:12]}): no JVM readback was run", flush=True)
    else:
        measured = measure()
        target.write_text(json.dumps(measured, indent=2, ensure_ascii=False) + "\n")
        if notes:
            record["measuredAnew"] = notes
    record["records"] = {r: digest((out / r).read_bytes()) for r in RECORDS}
    return measured, record


def checked_reuse(root: Path, directory: Path, job: str, execution: dict, results: dict | None = None) -> dict | None:
    """For the publisher: what a collected attempt says it took from an earlier one, checked against that attempt's
    own collected records, or None when the attempt measured itself. RESULTS maps a job to the queue view's record
    of where its result is. Raises ValueError when the attempt's observations are not the earlier attempt's."""
    record = execution.get("measurement") or {}
    reused = record.get("reused")
    if not reused:
        return None
    from project_evidence import JobOutput
    runs = (directory / "runs").relative_to(root)
    source = JobOutput(root, reused["from"], (results or {}).get(reused["from"]))
    raw = source.output((runs / reused["from"] / "execution.json").as_posix())
    theirs = (json.loads(raw).get("measurement") or {})
    if theirs.get("key") != record.get("key") or digest(source.raw) != reused.get("receiptSha256"):
        raise ValueError(f"{job} says it took the observations of {reused['from']}, which recorded another measurement key or receipt")
    for name in RECORDS:
        kept = digest(source.output((runs / reused["from"] / name).as_posix()))
        if not (kept == reused["records"].get(name) == record["records"].get(name) == digest((directory / "runs" / job / name).read_bytes())):
            raise ValueError(f"{job}: {name} is not the record of {reused['from']} it says it took")
    return {"from": reused["from"], "measuredBy": reused["measuredBy"], "key": record["key"],
            "records": dict(reused["records"])}


def derived(execution: dict, observations: dict, runtime_bytes: bytes) -> dict:
    """What an attempt's own records say of the fields, for an attempt that recorded no key (one made before this
    rule): read-only, for comparing two recorded attempts. `measurement` has only the launcher: the rest of the
    measuring code is identified by the attempt's source commit, not by its records. `jdk` has the release file's
    digest alone: the JDK's tree is part of the handoff."""
    runtime = json.loads(runtime_bytes)
    files = observations.get("inputs") or {}
    return {
        "plan": execution.get("planSha256"), "handoff": execution.get("handoffSha256"),
        "jdk": {"releaseSha256": runtime.get("jdkReleaseSha256")},
        "orderedClasspaths": execution.get("classpath"),
        "caller": {k: v for k, v in files.items() if k.startswith("caller/")},
        "inputs": {"comparison.json": observations.get("comparisonSha256"),
                   **{k: v for k, v in files.items() if not k.startswith("caller/")}},
        "runtime": digest(runtime_bytes) if observations.get("runtimeSha256") == digest(runtime_bytes) else None,
        "classOrigins": class_origins(runtime, execution["classpath"]) if execution.get("classpath") else None,
        "measurement": {"examples/tools/targets/java/UpgradeObservation.java": observations.get("launcherSha256")},
    }
