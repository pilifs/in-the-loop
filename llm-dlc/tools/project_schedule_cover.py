"""Execute and qualify a case's registered exploration of schedules on the JVM.

A case registers the question before it runs: `route.scheduleCover` in its plan names a file of its own folder and
that file's SHA-256, and the file (`schedule-cover-question/v1`) says for each claim which scenario class is run with
how many actors, which terminal observations the property allows, and what each revision is predicted to give
(`established`: every schedule ends in an allowed observation; `refuted`: some schedule ends outside them).

When `route.scheduleCover.execution` is `"project-worker/v1"`, the ordinary project worker executes `explore_case`
directly on the verified ordered deployment and pinned JDK of the public comparison without a per-PR Python script,
retaining the receipt, classpath, compressed run records and stage record per side. Legacy assessments without
`execution` preserve their existing questions, records and custom job commands unchanged.

Nothing of the explorer's own account is taken on trust here. The publisher reopens the collected outputs, reads the
run records again with `lib/python/schedule_cover.py`, holds the result to the registered observations and search
policy, and requires that the ordered deployment, roles, archive digests, scenario sources and explorer sources match
the registered job.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import re
import shutil
import sys
import time
from pathlib import Path

from project_evidence import (
    ROOT,
    digest,
    job_setup,
    load,
    original_jars,
    pinned_runtime,
    project_inputs,
    route_task,
    scoped_runtime,
    verify_public_runtime,
    within,
    write,
)
from project_pr import Problem

sys.path.insert(0, str(ROOT / "lib/python"))
import schedule_cover  # noqa: E402

SCHEMA = "schedule-cover-question/v1"
WORKER_EXECUTION = "project-worker/v1"
STAGE_SCHEMA = "schedule-cover-stage/v1"
PREDICTIONS = ("established", "refuted")
OBJECTIVES = ("exhaustive", "first-outside-witness")
STAGES = ("before-receipt", "controller-refusal", "limit-reached", "early-stop-witness", "checker-rejection", "completed-search")
DEFAULT_RUN_LIMIT = 20000
DEFAULT_ESTIMATED_DURATION = "35m"
DEFAULT_CPUS = 6
DEFAULT_MEMORY = "6G"
SHARED_FILES = (
    "examples/tools/targets/schedule_explorer.py",
    "examples/tools/targets/java/schedules/ScheduleController.java",
    "examples/tools/targets/java/schedules/ScheduleMain.java",
    "lib/python/schedule_cover.py",
    "llm-dlc/tools/project_schedule_cover.py",
)
_HEX64 = re.compile(r"[0-9a-f]{64}")
_DURATION = re.compile(r"[1-9][0-9]*[smh]")
_SIZE = re.compile(r"[1-9][0-9]*[MG]")


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_worker_execution(plan: dict) -> bool:
    """Whether `plan` opts into shared schedule execution inside `project_worker.py`."""
    route = plan.get("route") or {}
    pin = route.get("scheduleCover")
    if not isinstance(pin, dict) or "execution" not in pin:
        return False
    if route.get("kind") != "public-comparison":
        raise Problem("shared schedule-cover execution requires a public-comparison route")
    if pin["execution"] != WORKER_EXECUTION:
        raise Problem(f"unsupported scheduleCover.execution {pin['execution']!r}: expected {WORKER_EXECUTION!r}")
    return True


def worker_route_options(plan: dict) -> dict:
    """Validated manifest resource and step-timeout options for `project-worker/v1`."""
    if not is_worker_execution(plan):
        raise Problem("route.scheduleCover does not request project-worker/v1 execution")
    pin = plan["route"]["scheduleCover"]
    allowed_keys = {"path", "sha256", "execution", "estimatedDuration", "timeoutSeconds", "resources"}
    extra = sorted(set(pin) - allowed_keys)
    if extra:
        raise Problem(f"unsupported route.scheduleCover field(s): {', '.join(extra)}")
    if not isinstance(pin.get("path"), str) or not pin["path"] or not _HEX64.fullmatch(str(pin.get("sha256", ""))):
        raise Problem("route.scheduleCover requires a valid relative path and 64-hex sha256")
    estimated = pin.get("estimatedDuration", DEFAULT_ESTIMATED_DURATION)
    if not isinstance(estimated, str) or not _DURATION.fullmatch(estimated):
        raise Problem(f"invalid route.scheduleCover.estimatedDuration: {estimated!r}")
    timeout_seconds = pin.get("timeoutSeconds", project_inputs.DEFAULT_SCHEDULE_TIMEOUT_SECONDS)
    if not _is_int(timeout_seconds) or timeout_seconds < 1:
        raise Problem(f"invalid route.scheduleCover.timeoutSeconds: {timeout_seconds!r}")
    raw_res = pin.get("resources", {})
    if not isinstance(raw_res, dict):
        raise Problem("route.scheduleCover.resources must be an object")
    unknown_res = sorted(set(raw_res) - {"cpus", "memory", "memoryLimit", "disk"})
    if unknown_res:
        raise Problem(f"unsupported route.scheduleCover.resources field(s): {', '.join(unknown_res)}")
    cpus = raw_res.get("cpus", DEFAULT_CPUS)
    if not _is_int(cpus) or cpus < 1:
        raise Problem(f"invalid route.scheduleCover.resources.cpus: {cpus!r}")
    memory = raw_res.get("memory", DEFAULT_MEMORY)
    if not isinstance(memory, str) or not _SIZE.fullmatch(memory):
        raise Problem(f"invalid route.scheduleCover.resources.memory: {memory!r}")
    resources = {"cpus": cpus, "memory": memory, "duration": estimated}
    for opt_key in ("memoryLimit", "disk"):
        if opt_key in raw_res:
            val = raw_res[opt_key]
            if not isinstance(val, str) or not _SIZE.fullmatch(val):
                raise Problem(f"invalid route.scheduleCover.resources.{opt_key}: {val!r}")
            resources[opt_key] = val
    return {"estimatedDuration": estimated, "timeoutSeconds": timeout_seconds, "resources": resources}


def registration(directory: Path, plan: dict) -> dict[str, dict]:
    """The case's registered question, as the plan pins it. Problem when the plan names none or another file."""
    pin = (plan.get("route") or {}).get("scheduleCover")
    if not isinstance(pin, dict) or not pin.get("path") or not pin.get("sha256"):
        raise Problem("a schedule cover needs `route.scheduleCover` in the registered plan, with the question's path and SHA-256")
    path = within(directory, pin["path"])
    if not path.is_file() or digest(path.read_bytes()) != pin["sha256"]:
        raise Problem("the schedule-cover question is not the file the plan registers")
    question = load(path)
    claims = question.get("claims")
    if question.get("schema") != SCHEMA or not isinstance(claims, list) or not claims:
        raise Problem(f"the schedule-cover question is no {SCHEMA}")
    known = {claim["id"] for claim in plan["claims"]}
    worker = is_worker_execution(plan)
    if worker and set(question) != {"schema", "claims"}:
        raise Problem("unsupported top-level fields in schedule-cover question")
    allowed_entry_keys = {
        "claim",
        "actors",
        "scenario",
        "with",
        "allowed",
        "expected",
        "sides",
        "deployment",
        "timedWaits",
        "runLimits",
        "maxTransitions",
        "objective",
        "additionalParentCheck",
        "additionalChecks",
    }
    for entry in claims:
        if not isinstance(entry, dict):
            raise Problem("each schedule-cover claim registration must be an object")
        claim_id = entry.get("claim")
        if worker:
            if (not isinstance(claim_id, str) or not job_setup.inside(claim_id)
                    or "/" in claim_id or "\\" in claim_id or "\0" in claim_id):
                raise Problem("a schedule claim ID must be a single directory name")
            extra_keys = sorted(set(entry) - allowed_entry_keys)
            if extra_keys:
                raise Problem(f"{claim_id}: unsupported schedule-cover field(s): {', '.join(extra_keys)}")
        scenario = entry.get("scenario") or {}
        expected = entry.get("expected") or {}
        if (
            claim_id not in known
            or not _is_int(entry.get("actors"))
            or entry["actors"] < 1
            or not isinstance(entry.get("allowed"), list)
            or not entry["allowed"]
            or not all(isinstance(o, str) for o in entry["allowed"])
            or not isinstance(scenario, dict)
            or not isinstance(scenario.get("class"), str)
            or not scenario["class"]
            or not isinstance(scenario.get("source"), str)
            or not scenario["source"]
            or not _HEX64.fullmatch(str(scenario.get("sha256", "")))
            or not isinstance(expected, dict)
            or not expected
            or not set(expected) <= {"parent", "fix"}
            or not set(expected.values()) <= set(PREDICTIONS)
        ):
            raise Problem(
                f"{claim_id}: register the scenario with its source digest, the actors, the allowed observations and each side's prediction"
            )
        if worker:
            if set(scenario) != {"class", "source", "sha256"}:
                raise Problem(f"{claim_id}: scenario must specify exactly class, source and sha256")
            if "sides" in entry:
                sides = entry["sides"]
                if (
                    not isinstance(sides, list)
                    or not sides
                    or len(set(sides)) != len(sides)
                    or set(sides) != set(expected)
                ):
                    raise Problem(f"{claim_id}: requested sides must match expected prediction sides")
            deployment = entry.get("deployment", "pins")
            if not isinstance(deployment, str) or not deployment:
                raise Problem(f"{claim_id}: deployment must be a non-empty string")
            if entry.get("timedWaits") not in (None, "never-expire"):
                raise Problem(f"{claim_id}: unsupported timedWaits {entry.get('timedWaits')!r}")
            limits = entry.get("runLimits", {})
            if (
                not isinstance(limits, dict)
                or not set(limits) <= set(expected)
                or any(not _is_int(v) or v < 1 or v > 1_000_000 for v in limits.values())
            ):
                raise Problem(f"{claim_id}: runLimits must assign positive integers to requested sides")
            if "maxTransitions" in entry and (not _is_int(entry["maxTransitions"]) or entry["maxTransitions"] < 1):
                raise Problem(f"{claim_id}: maxTransitions must be a positive integer")
            objective = entry.get("objective", "exhaustive")
            if objective not in OBJECTIVES:
                raise Problem(f"{claim_id}: unsupported search objective {objective!r}")
            has_secondary = "additionalParentCheck" in entry or "additionalChecks" in entry
            if objective == "first-outside-witness" and has_secondary:
                raise Problem(f"{claim_id}: early witness stop applies only to a single-property search without secondary checks")
            if "with" in entry:
                helpers = entry["with"]
                if not isinstance(helpers, list) or any(
                    not isinstance(h, dict)
                    or set(h) != {"source", "sha256"}
                    or not isinstance(h.get("source"), str)
                    or not h["source"]
                    or not _HEX64.fullmatch(str(h.get("sha256", "")))
                    for h in helpers
                ):
                    raise Problem(f"{claim_id}: `with` helpers must list objects with source and sha256")
            if "additionalParentCheck" in entry:
                extra = entry["additionalParentCheck"]
                if (
                    "parent" not in expected
                    or not isinstance(extra, dict)
                    or set(extra) != {"allowed", "expected"}
                    or not isinstance(extra.get("allowed"), list)
                    or not extra["allowed"]
                    or not all(isinstance(x, str) for x in extra["allowed"])
                    or extra.get("expected") not in PREDICTIONS
                ):
                    raise Problem(f"{claim_id}: invalid additionalParentCheck registration")
            if "additionalChecks" in entry:
                checks = entry["additionalChecks"]
                if not isinstance(checks, dict) or not set(checks) <= set(expected):
                    raise Problem(f"{claim_id}: additionalChecks must map requested sides to check lists")
                for side_checks in checks.values():
                    if not isinstance(side_checks, list) or not side_checks:
                        raise Problem(f"{claim_id}: additionalChecks entries must be non-empty lists")
                    for chk in side_checks:
                        if (
                            not isinstance(chk, dict)
                            or not set(chk) <= {"name", "allowed", "expected"}
                            or not isinstance(chk.get("allowed"), list)
                            or not chk["allowed"]
                            or not all(isinstance(x, str) for x in chk["allowed"])
                            or chk.get("expected") not in PREDICTIONS
                        ):
                            raise Problem(f"{claim_id}: invalid check in additionalChecks")
    if len({entry["claim"] for entry in claims}) != len(claims):
        raise Problem("one schedule-cover question a claim")
    return {entry["claim"]: entry for entry in claims}


def scenario_sources(directory: Path, entry: dict) -> list[tuple[Path, str, str]]:
    """Ordered `(full_path, rel_path, expected_sha256)` for a claim's scenario and helper sources."""
    items = [(entry["scenario"]["source"], entry["scenario"]["sha256"])]
    for helper in entry.get("with") or ():
        items.append((helper["source"], helper["sha256"]))
    resolved = []
    for rel_str, expected_sha in items:
        full = within(directory, rel_str)
        if not full.is_file():
            raise Problem(f"{entry['claim']}: missing registered scenario source {rel_str}")
        if digest(full.read_bytes()) != expected_sha:
            raise Problem("the scenario's source is not the registered one")
        resolved.append((full, rel_str, expected_sha))
    return resolved


def validate_worker_registration(root: Path, directory: Path, plan: dict) -> tuple[dict[str, dict], dict[tuple[str, str], str]]:
    """Validate the full plan + schedule registration and assign each `(claim, side)` to at most one producer.

    Must run on the full unfiltered `plan` BEFORE `project_environment.admission` filters eligible claims.
    """
    worker_route_options(plan)
    if plan.get("firstEvidence") or plan.get("retainedAttempt") or plan["route"].get("discovery"):
        raise Problem("shared schedule-cover execution cannot combine with firstEvidence, retainedAttempt or discovery routes")
    entries = registration(directory, plan)
    for entry in entries.values():
        scenario_sources(directory, entry)

    known_claims = {c["id"] for c in plan.get("claims") or []}
    if len(known_claims) != len(plan.get("claims") or []):
        raise Problem("duplicate claim ID in plan.json")

    asset = within(root, plan["route"]["asset"])
    comp_path = asset / "comparison.json"
    if not comp_path.is_file():
        raise Problem("public-comparison route needs comparison.json in its asset directory")
    public = load(comp_path)
    questions = public.get("questions")
    if not isinstance(questions, list) or not questions:
        raise Problem("public comparison.json must list at least one finite question")

    runtime = pinned_runtime(root, plan)
    if runtime is None and (asset / "runtime.json").is_file():
        runtime = load(asset / "runtime.json")
    deployments = set((runtime or {}).get("deployments") or {"pins"})

    producers: dict[tuple[str, str], str] = {}
    seen_finite_ids: set[str] = set()
    for q in questions:
        qid = q.get("id")
        if qid not in known_claims:
            raise Problem(f"public comparison question {qid!r} is not registered in plan.claims")
        if qid in seen_finite_ids:
            raise Problem(f"duplicate public comparison question {qid!r}")
        seen_finite_ids.add(qid)
        q_dep = q.get("deployment")
        if q_dep is None and len(deployments) > 1:
            raise Problem(f"{qid}: select one finite deployment to avoid duplicate observations")
        if q_dep is not None and q_dep not in deployments:
            raise Problem(f"{qid}: unknown deployment {q_dep!r}")
        omit = q.get("omit") or {}
        for side in ("parent", "fix"):
            if side not in omit:
                producers[(qid, side)] = "finite"

    formal = plan["route"].get("formalAttempt")
    if formal is not None:
        f_claim = formal.get("claim")
        if f_claim not in known_claims:
            raise Problem(f"formalAttempt references unknown claim {f_claim!r}")
        for side in ("parent", "fix"):
            if (f_claim, side) in producers:
                raise Problem(
                    f"({f_claim}, {side}) is assigned to multiple producers ({producers[(f_claim, side)]} and formalAttempt)"
                )
            producers[(f_claim, side)] = "formalAttempt"
    caller_target = directory / "caller-target.json"
    if caller_target.is_file():
        ct_doc = load(caller_target)
        if ct_doc.get("schema") == "project-caller-target/v2":
            raise Problem("a v2 caller target replaces the public comparison and cannot run shared schedules")
        ct_claim = ct_doc.get("claim")
        if not formal or ct_claim != formal.get("claim"):
            raise Problem("caller-target.json must match route.formalAttempt.claim")

    for claim_id, entry in entries.items():
        dep = entry.get("deployment", "pins")
        if dep not in deployments:
            raise Problem(f"{claim_id}: schedule deployment {dep!r} is not in runtime.json")
        deployment = (runtime or {}).get("deployments", {}).get(dep, {})
        if any(deployment.get(field) for field in ("overlayPackages", "sourceSlice", "upstreamTestInputs", "openModules", "service", "fileEncoding", "environment")):
            raise Problem(f"{claim_id}: schedule exploration cannot reproduce this deployment's extra launch inputs")
        for side in entry["expected"]:
            key = (claim_id, side)
            if key in producers:
                raise Problem(
                    f"({claim_id}, {side}) is assigned to multiple producers ({producers[key]} and schedule-cover)"
                )
            producers[key] = "schedule-cover"

    return entries, producers


def all_finite_withheld(producers, gate):
    """Only an independently admitted schedule can proceed without a finite JVM replay."""
    finite = {claim for (claim, _), kind in producers.items() if kind == "finite"}
    return bool(finite) and finite.issubset(gate.get("blocked", {})) and any(
        kind == "schedule-cover" and claim in gate.get("eligible", ()) for (claim, _), kind in producers.items()
    )


def check_execution_completeness(
    rows: list[dict],
    producers: dict[tuple[str, str], str],
    blocked_claims: dict[str, str],
    revisions: dict[str, str],
    *,
    before_search: bool = False,
) -> None:
    """Check producer assignments before the first search and again before writing or qualifying results."""
    seen: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = (row["claim"], row["side"])
        if key[1] not in revisions:
            raise Problem(f"execution row has unknown revision side {key[1]!r}")
        if key in seen:
            raise Problem(f"execution produced duplicate rows for {key}: {seen[key].get('kind')} and {row.get('kind')}")
        producer = producers.get(key)
        if key[0] in blocked_claims:
            if before_search:
                raise Problem(f"withheld claim {key[0]} emitted a row before schedule execution")
        elif before_search and producer == "schedule-cover":
            raise Problem(f"{key} already has a row before schedule execution, refusing duplicate producer")
        else:
            kinds = ("open", "qualified-formal") if producer == "formalAttempt" else (producer,)
            if producer is None or row.get("kind") not in kinds:
                raise Problem(f"unregistered producer for {key}: {row.get('kind')}")
        seen[key] = row

    for key, producer in producers.items():
        if key[0] in blocked_claims or (before_search and producer == "schedule-cover"):
            continue
        if key not in seen:
            raise Problem(f"incomplete execution: missing {producer} result for {key}")
    if before_search:
        return
    for claim_id, reason in blocked_claims.items():
        for side in revisions:
            key = (claim_id, side)
            row = seen.get(key)
            if row is None or row.get("kind") != "open" or row.get("blocker") != reason or row.get("receipt"):
                raise Problem(f"withheld side {key} must have exactly one open row with its admission reason")


def derive_deployment_entries(
    deployment_name: str,
    side: str,
    bound: dict,
    jars: dict,
    dependencies: dict,
    *,
    cache: Path | None = None,
    changes: list[dict] | None = None,
) -> list[dict]:
    """Derive the ordered deployment entries and `original` vs `dependency` roles from prepared setup artifacts."""
    dep_map = (bound or {}).get(deployment_name) or {}
    order = dep_map.get(side)
    if not isinstance(order, list) or not order:
        raise Problem(f"missing verified deployment {deployment_name!r} for {side}")
    rebuilt_by_jar = {c["jar"]: c for c in (changes or ()) if c.get("side") == side}
    products = {}
    for row in jars.get(side) or ():
        change = rebuilt_by_jar.get(row["name"])
        products[row["name"]] = change["executedSha256"] if change else row["sha256"]
    entries = []
    for item in order:
        logical = item["file"]
        name = Path(logical).name
        is_dep = (deployment_name, side, logical) in dependencies
        is_original = not is_dep and name in products and item["sha256"] == products[name]
        role = "original" if is_original else "dependency"
        change = rebuilt_by_jar.get(name) if is_original else None
        entries.append(
            {
                "file": str(cache / logical) if cache is not None else logical,
                "logicalFile": logical,
                "sha256": item["sha256"],
                "role": role,
                **(
                    {"setupSha256": change["setupSha256"], "binding": change.get("level", "bytes")}
                    if change
                    else {}
                ),
            }
        )
    if not any(e["role"] == "original" for e in entries):
        raise Problem(f"deployment {deployment_name!r} ({side}) contains no setup-bound original archive")
    return entries


def _stage_of(receipt: dict, summary: dict) -> str:
    if summary.get("complete"):
        return "completed-search"
    if receipt.get("refusal") is not None:
        return "controller-refusal"
    if receipt.get("earlyStop") is not None:
        return "early-stop-witness"
    return "limit-reached"


def run_worker_schedules(
    root: Path,
    directory: Path,
    full_plan: dict,
    eligible_claims: set[str],
    blocked_claims: dict[str, str],
    handoff: dict,
    context: dict,
    out: Path,
    result: dict,
) -> None:
    """Run `explore_case` inside `project_worker` for every eligible registered schedule claim and side."""
    from targets import schedule_explorer as explorer

    entries_by_claim, producers = validate_worker_registration(root, directory, full_plan)
    options = worker_route_options(full_plan)
    ordered_pairs = [
        (claim_id, side)
        for claim_id, entry in entries_by_claim.items()
        if claim_id in eligible_claims
        for side in ("parent", "fix")
        if side in entry["expected"]
    ]
    check_execution_completeness(result["rows"], producers, blocked_claims, full_plan["revisions"], before_search=True)
    if not ordered_pairs:
        return

    jdk: Path = context["jdk"]
    cache: Path = context["cache"]
    bound: dict = context["bound"]
    jars: dict = context["jars"]
    dependencies: dict = context["dependencies"]
    changes: list[dict] = context["changes"]
    job = result["job"]

    def execute_one(pair: tuple[str, str]) -> tuple[dict, dict]:
        claim_id, side = pair
        entry = entries_by_claim[claim_id]
        deployment_name = entry.get("deployment", "pins")
        relative = f"runs/{job}/schedule-cover/{claim_id}/{side}"
        folder = out / "schedule-cover" / claim_id / side
        folder.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        stage_path = folder / "stage.json"
        receipt_path = folder / "receipt.json"
        classpath_path = folder / "classpath.json"

        try:
            srcs = scenario_sources(directory, entry)
            source_paths = [item[0] for item in srcs]
            derived = derive_deployment_entries(
                deployment_name, side, bound, jars, dependencies, cache=cache, changes=changes
            )
            for item in derived:
                archive_file = Path(item["file"])
                if not archive_file.is_file() or digest(archive_file.read_bytes()) != item["sha256"]:
                    raise Problem(f"verified classpath archive changed before schedule run: {item['logicalFile']}")
            explorer_entries = [{"file": item["file"], "role": item["role"]} for item in derived]
            limit = (entry.get("runLimits") or {}).get(side, DEFAULT_RUN_LIMIT)
            objective = entry.get("objective", "exhaustive")
            # Policy is NEVER selected from `expected`: only an explicit `objective` enables early witness stop.
            stop_on_outside = entry["allowed"] if objective == "first-outside-witness" else None

            def progress(runs, transitions):
                print(
                    f"  {claim_id} {side}: {runs} runs, {transitions} transitions, {round(time.monotonic() - started)} s",
                    flush=True,
                )

            explore_kwargs = {
                "max_runs": limit,
                "timed_waits": entry.get("timedWaits"),
                "progress": progress,
            }
            if stop_on_outside is not None:
                explore_kwargs["stop_on_outside"] = stop_on_outside
            if "maxTransitions" in entry:
                explore_kwargs["max_transitions"] = entry["maxTransitions"]

            explorer.explore_case(
                jdk,
                source_paths,
                entry["scenario"]["class"],
                entry["actors"],
                explorer_entries,
                folder,
                **explore_kwargs,
            )
        except Exception as exc:
            shutil.rmtree(folder / "build", ignore_errors=True)
            if receipt_path.is_file():
                # Receipt was written before failure: test with independent checker rather than claiming missing receipt.
                receipt = load(receipt_path)
                records_file = folder / receipt.get("records", {}).get("file", "runs.jsonl.gz")
                checker_err = f"{type(exc).__name__}: {exc}"
                if records_file.is_file() and digest(records_file.read_bytes()) == receipt.get("records", {}).get("sha256"):
                    try:
                        with gzip.open(records_file, "rt") as handle:
                            recs = [json.loads(line) for line in handle]
                        schedule_cover.verify(receipt, recs, allowed=entry["allowed"])
                    except ValueError as verr:
                        checker_err = str(verr)
                stage_doc = {
                    "schema": STAGE_SCHEMA,
                    "claim": claim_id,
                    "side": side,
                    "stage": "checker-rejection",
                    "receiptPresent": True,
                    "receiptSha256": digest(receipt_path.read_bytes()),
                    "classpathPresent": classpath_path.is_file(),
                    "recordsPresent": records_file.is_file(),
                    "checkerError": checker_err[-1500:],
                    "wallSeconds": round(time.monotonic() - started, 3),
                }
                write(stage_path, stage_doc)
                row = {
                    "claim": claim_id,
                    "side": side,
                    "kind": "schedule-cover",
                    "stage": "checker-rejection",
                    "receipt": f"{relative}/receipt.json",
                    "stageReceipt": f"{relative}/stage.json",
                }
                return row, stage_doc

            stage_doc = {
                "schema": STAGE_SCHEMA,
                "claim": claim_id,
                "side": side,
                "stage": "before-receipt",
                "receiptPresent": False,
                "classpathPresent": classpath_path.is_file(),
                "recordsPresent": (folder / "runs.jsonl.gz").is_file(),
                "error": f"{type(exc).__name__}: {str(exc)[-1500:]}",
                "wallSeconds": round(time.monotonic() - started, 3),
            }
            write(stage_path, stage_doc)
            row = {
                "claim": claim_id,
                "side": side,
                "kind": "schedule-cover",
                "stage": "before-receipt",
                "receipt": f"{relative}/stage.json",
                "stageReceipt": f"{relative}/stage.json",
            }
            return row, stage_doc
        finally:
            shutil.rmtree(folder / "build", ignore_errors=True)

        # `explore_case` returned normally and wrote `receipt.json`, `classpath.json` and `runs.jsonl.gz`.
        if not receipt_path.is_file() or not classpath_path.is_file():
            stage_doc = {
                "schema": STAGE_SCHEMA,
                "claim": claim_id,
                "side": side,
                "stage": "before-receipt",
                "receiptPresent": receipt_path.is_file(),
                "classpathPresent": classpath_path.is_file(),
                "recordsPresent": (folder / "runs.jsonl.gz").is_file(),
                "error": "explore_case returned without writing receipt.json and classpath.json",
                "wallSeconds": round(time.monotonic() - started, 3),
            }
            write(stage_path, stage_doc)
            row = {
                "claim": claim_id,
                "side": side,
                "kind": "schedule-cover",
                "stage": "before-receipt",
                "receipt": f"{relative}/stage.json",
                "stageReceipt": f"{relative}/stage.json",
            }
            return row, stage_doc

        receipt_bytes = receipt_path.read_bytes()
        classpath_bytes = classpath_path.read_bytes()
        receipt = json.loads(receipt_bytes)
        records_path = folder / receipt["records"]["file"]
        records_bytes = records_path.read_bytes()
        if digest(records_bytes) != receipt["records"]["sha256"]:
            raise Problem(f"{claim_id} ({side}): written run records disagree with receipt digest")
        with gzip.open(records_path, "rt") as handle:
            records = [json.loads(line) for line in handle]

        try:
            summary = schedule_cover.verify(receipt, records, allowed=entry["allowed"])
        except ValueError as refusal:
            stage_doc = {
                "schema": STAGE_SCHEMA,
                "claim": claim_id,
                "side": side,
                "stage": "checker-rejection",
                "receiptPresent": True,
                "receiptSha256": digest(receipt_bytes),
                "classpathSha256": digest(classpath_bytes),
                "recordsSha256": digest(records_bytes),
                "checkerError": str(refusal),
                "wallSeconds": round(time.monotonic() - started, 3),
            }
            write(stage_path, stage_doc)
            row = {
                "claim": claim_id,
                "side": side,
                "kind": "schedule-cover",
                "stage": "checker-rejection",
                "receipt": f"{relative}/receipt.json",
                "stageReceipt": f"{relative}/stage.json",
            }
            return row, stage_doc

        stage = _stage_of(receipt, summary)
        replay_count = sum(1 for rec in records if "replayOf" in rec)
        stage_doc = {
            "schema": STAGE_SCHEMA,
            "claim": claim_id,
            "side": side,
            "stage": stage,
            "objective": entry.get("objective", "exhaustive"),
            "runLimit": (entry.get("runLimits") or {}).get(side, DEFAULT_RUN_LIMIT),
            **({"maxTransitions": entry["maxTransitions"]} if "maxTransitions" in entry else {}),
            "receiptPresent": True,
            "receiptSha256": digest(receipt_bytes),
            "classpathSha256": digest(classpath_bytes),
            "recordsSha256": digest(records_bytes),
            "verdict": summary["verdict"],
            "complete": summary["complete"],
            "runs": summary["runs"],
            "replayRuns": replay_count,
            "transitions": summary["transitions"],
            "wallSeconds": round(time.monotonic() - started, 3),
        }
        write(stage_path, stage_doc)
        row = {
            "claim": claim_id,
            "side": side,
            "kind": "schedule-cover",
            "stage": stage,
            "receipt": f"{relative}/receipt.json",
            "stageReceipt": f"{relative}/stage.json",
        }
        return row, stage_doc

    cpus = options["resources"].get("cpus", 2)
    max_workers = max(1, min(len(ordered_pairs), cpus // 2))
    started_all = time.monotonic()
    if max_workers == 1:
        done = {pair: execute_one(pair) for pair in ordered_pairs}
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            done = dict(zip(ordered_pairs, pool.map(execute_one, ordered_pairs)))

    for pair in ordered_pairs:
        result["rows"].append(done[pair][0])
    write(
        out / "schedule-cover-summary.json",
        {
            "schema": "project-schedule-cover-summary/v1",
            "execution": WORKER_EXECUTION,
            "order": [f"{c}/{s}" for c, s in ordered_pairs],
            "maxWorkers": max_workers,
            "wallSeconds": round(time.monotonic() - started_all, 3),
            "explorations": {f"{c}/{s}": done[(c, s)][1] for c, s in ordered_pairs},
        },
    )
    result["scheduleCoverSummary"] = "schedule-cover-summary.json"


def executed(raw: dict, side: str) -> set[str]:
    """The digests of the archives the public comparison of this job ran for a side."""
    return {
        entry["sha256"]
        for deployment in (raw.get("classpath") or {}).values()
        if isinstance(deployment, dict)
        for entry in deployment.get(side, [])
        if isinstance(entry, dict)
    }


def first_stop(summary: dict) -> str:
    stop = summary.get("open")
    if isinstance(stop, dict):
        return (
            f"First stop, `{stop.get('class')}`: {stop.get('why')} "
            f"At `{stop.get('at')}`, in run {stop.get('run')} of the exploration."
        )
    return f"The exploration stopped short: {stop}."


def _committed_or_tree_sha(root: Path, rel_path: str, source_commit: str | None) -> str:
    if source_commit is None:
        return digest(within(root, rel_path).read_bytes())
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise Problem("invalid schedule job sourceCommit")
    shown = job_setup.shown(source_commit, rel_path)
    if shown is None:
        raise Problem(f"missing registered schedule input at job sourceCommit: {rel_path}")
    return digest(shown)


def _check_stage(document, **expected):
    for field, value in expected.items():
        if not isinstance(document, dict) or type(document.get(field)) is not type(value) or document[field] != value:
            raise Problem(f"schedule-cover stage record disagrees with registration or evidence: {field}")


def _read_case_output(root: Path, directory: Path, out: Path, rel_from_case: str, evidence=None, collector_case=None) -> bytes:
    target = within(directory, rel_from_case)
    if out not in target.parents:
        raise Problem("the schedule-cover output is outside this project execution")
    if evidence is not None:
        # A retained attempt has a local copy under its successor, but the
        # collector vouched for the original assessment's paths.
        case_rel = (collector_case or directory.relative_to(root)).as_posix()
        repo_rel = f"{case_rel}/{Path(rel_from_case).as_posix()}"
        try:
            collected = evidence.output(repo_rel)
        except (KeyError, ValueError) as exc:
            raise Problem(f"collector receipt does not vouch for {rel_from_case}: {exc}") from None
        if target.is_file() and target.read_bytes() != collected:
            raise Problem(f"workspace copy differs from collected output at {rel_from_case}")
        return collected
    if not target.is_file():
        raise Problem(f"missing schedule-cover output: {rel_from_case}")
    return target.read_bytes()


def _verify_worker_classpath_and_sources(
    root: Path,
    directory: Path,
    plan: dict,
    handoff: dict | None,
    raw: dict,
    out: Path,
    entry: dict,
    side: str,
    receipt: dict,
    loaded: list[dict],
    evidence=None,
    collector_case: Path | None = None,
    source_commit: str | None = None,
) -> list[dict]:
    """Independently verify source digests, explorer/controller digests, effective load order, roles and no-shadowing."""
    srcs = scenario_sources(directory, entry)
    if source_commit is not None:
        case_rel = (collector_case or directory.relative_to(root)).as_posix()
        pin_rel = f"{case_rel}/{plan['route']['scheduleCover']['path']}"
        if _committed_or_tree_sha(root, pin_rel, source_commit) != plan["route"]["scheduleCover"]["sha256"]:
            raise Problem("committed schedule-cover question at job sourceCommit differs from registered plan")
        for _, rel_src, expected_sha in srcs:
            if _committed_or_tree_sha(root, f"{case_rel}/{rel_src}", source_commit) != expected_sha:
                raise Problem("committed scenario source at job sourceCommit differs from registration")

    expected_explorer = _committed_or_tree_sha(root, "examples/tools/targets/schedule_explorer.py", source_commit)
    expected_controller = _committed_or_tree_sha(
        root, "examples/tools/targets/java/schedules/ScheduleController.java", source_commit
    )
    expected_main = _committed_or_tree_sha(
        root, "examples/tools/targets/java/schedules/ScheduleMain.java", source_commit
    )
    rec_sources = receipt.get("sources") or {}
    if (
        receipt.get("explorer") != expected_explorer
        or rec_sources.get("ScheduleController.java") != expected_controller
        or rec_sources.get("ScheduleMain.java") != expected_main
    ):
        raise Problem("the schedule receipt's explorer, controller or launcher digest differs from the registered code")

    expected_objective = "first-outside-witness" if entry.get("objective") == "first-outside-witness" else None
    if receipt.get("searchObjective") != expected_objective:
        raise Problem("the schedule exploration ran under a different search objective than registered")
    if expected_objective is None and receipt.get("earlyStop") is not None:
        raise Problem("an exhaustive schedule registration cannot accept an early-stopped receipt")

    if not isinstance(loaded, list) or len(loaded) < 2 or loaded[-1].get("role") != "scenario":
        raise Problem("invalid schedule-cover classpath.json structure")
    scen_entry = loaded[-1]
    expected_src_list = [{"file": Path(rel_src).name, "sha256": exp_sha} for _, rel_src, exp_sha in srcs]
    if (
        scen_entry.get("class") != entry["scenario"]["class"]
        or scen_entry.get("sourceSha256") != entry["scenario"]["sha256"]
        or scen_entry.get("sources") != expected_src_list
    ):
        raise Problem("the compiled scenario entry in classpath.json does not match the registered scenario sources")

    compiled_classes = scen_entry.get("classes")
    launcher_classes = {"ScheduleMain.class", "ScheduleMain$Call.class", "ScheduleMain$Observer.class"}
    if (not isinstance(compiled_classes, list) or not all(isinstance(name, str) for name in compiled_classes)
            or not launcher_classes.isdisjoint(compiled_classes)
            or entry["scenario"]["class"].replace(".", "/") + ".class" not in compiled_classes
            or scen_entry.get("file") != "build/scenario" or not _HEX64.fullmatch(str(scen_entry.get("sha256")))):
        raise Problem("the compiled scenario classes are missing or shadow ScheduleMain")

    if handoff is None and (directory / "handoff.json").is_file():
        handoff = load(directory / "handoff.json")
    if handoff is None:
        raise Problem("worker schedule qualification requires handoff.json to verify original and dependency roles")
    task = route_task(plan, handoff)
    if task is None:
        raise Problem("handoff.json has no task for route.setupTask")
    originals_map = original_jars(handoff, task)
    changes = []
    if raw.get("freshBuilds"):
        fresh_raw = _read_case_output(
            root, directory, out, f"runs/{raw['job']}/fresh-builds.json", evidence, collector_case
        )
        changes = json.loads(fresh_raw)
    dependencies: dict = {}
    registered_rt = pinned_runtime(root, plan)
    deployment_name = entry.get("deployment", "pins")
    if registered_rt is not None:
        registered_rt = scoped_runtime(root, registered_rt, task, originals_map, dependencies=dependencies)
        runtime = json.loads(
            _read_case_output(root, directory, out, f"runs/{raw['job']}/runtime.json", evidence, collector_case)
        )
        verify_public_runtime(registered_rt, runtime, changes)
        order = runtime["deployments"][deployment_name]["classpath"][side]
        expected_order = [{"file": path, "sha256": runtime["sha256"][path]} for path in order]
        if raw["classpath"][deployment_name][side] != expected_order:
            raise Problem("the schedule deployment differs from the registered public runtime")

    expected_entries = derive_deployment_entries(
        deployment_name, side, raw.get("classpath") or {}, originals_map, dependencies, changes=changes
    )
    archive_rows = loaded[:-1]
    if len(archive_rows) != len(expected_entries):
        raise Problem("the schedule exploration's classpath length differs from the verified deployment")
    for actual, expected in zip(archive_rows, expected_entries):
        actual_path = Path(actual.get("file", "")).as_posix()
        logical = Path(expected["logicalFile"]).as_posix()
        if (
            actual.get("sha256") != expected["sha256"]
            or actual.get("role") != expected["role"]
            or not (actual_path == logical or actual_path.endswith("/" + logical))
        ):
            raise Problem(
                "the schedule exploration's ordered classpath, roles or archive digests differ from the verified deployment"
            )

    # Setup stores member names in the members map. Its entries summary can
    # contain just a count and digest. Older inventories list entries directly.
    archive_classes: set[str] = set()
    originals = {Path(e["logicalFile"]).name for e in expected_entries if e["role"] == "original"}
    archives = [jar for jar in originals_map[side] if jar["name"] in originals]
    for output in task.get("outputs") or ():
        if (output.get("contents") or {}).get("step") in (None, side):
            archives.extend(output.get("archives") or ())
    for jar in archives:
        for member in jar.get("members") or jar.get("entries") or ():
            name = member.get("name") if isinstance(member, dict) else member
            if isinstance(name, str) and name.endswith(".class"):
                archive_classes.add(name)
    if archive_classes and (set(compiled_classes) & archive_classes):
        shadowed = sorted(set(compiled_classes) & archive_classes)[0]
        raise Problem(f"scenario helper shadows project class {shadowed}")

    return [e for e in expected_entries if e["role"] == "original"]


def qualify(
    root: Path,
    directory: Path,
    row: dict,
    plan: dict,
    raw: dict,
    out: Path,
    *,
    evidence=None,
    collector_case: Path | None = None,
    source_commit: str | None = None,
    handoff: dict | None = None,
) -> dict:
    """One side of one claim, from its collected exploration. Returns the review's row."""
    worker_mode = is_worker_execution(plan)
    entries = registration(directory, plan)
    entry = entries.get(row["claim"])
    side = row["side"]
    if entry is None or side not in entry["expected"]:
        raise Problem(f"{row['claim']} has no registered schedule-cover question for the {side} side")

    recorded_stage = row.get("stage")
    if (worker_mode or recorded_stage is not None) and recorded_stage not in STAGES:
        raise Problem(f"unknown schedule-cover stage {recorded_stage!r}")

    stage_rel = row.get("stageReceipt")
    if worker_mode:
        base = f"runs/{raw['job']}/schedule-cover/{row['claim']}/{side}"
        expected_file = "stage.json" if recorded_stage == "before-receipt" else "receipt.json"
        if stage_rel != f"{base}/stage.json" or row.get("receipt") != f"{base}/{expected_file}":
            raise Problem("the schedule evidence path differs from the registered claim or side")

    if recorded_stage == "before-receipt":
        stage_rel = row.get("stageReceipt") or row.get("receipt")
        if not isinstance(stage_rel, str) or Path(stage_rel).name != "stage.json":
            raise Problem("before-receipt schedule row must point to stage.json")
        stage_bytes = _read_case_output(root, directory, out, stage_rel, evidence, collector_case)
        stage_doc = json.loads(stage_bytes)
        if (
            stage_doc.get("schema") != STAGE_SCHEMA
            or stage_doc.get("stage") != "before-receipt"
            or stage_doc.get("claim") != row["claim"]
            or stage_doc.get("side") != side
            or stage_doc.get("receiptPresent") is not False
        ):
            raise Problem("invalid before-receipt stage record")
        sibling_receipt_rel = str(Path(stage_rel).with_name("receipt.json"))
        if evidence is not None:
            repo_rec = ((collector_case or directory.relative_to(root)) / sibling_receipt_rel).as_posix()
            if repo_rec in evidence.outputs:
                raise Problem("stage claims before-receipt, but collector holds receipt.json")
        elif within(directory, sibling_receipt_rel).is_file():
            raise Problem("stage claims before-receipt, but receipt.json is present")
        return {
            "claim": row["claim"],
            "side": side,
            "kind": "open",
            "conclusion": "open",
            "stage": "before-receipt",
            "receipt": stage_rel,
            "blocker": f"Failure before a schedule-cover receipt (`before-receipt`): {stage_doc.get('error', 'no receipt written')}",
        }

    receipt_rel = row.get("receipt")
    if not isinstance(receipt_rel, str):
        raise Problem("missing schedule-cover receipt path")
    receipt_path = within(directory, receipt_rel)
    folder = receipt_path.parent
    if out not in folder.parents or receipt_path.name != "receipt.json":
        raise Problem("the schedule-cover receipt is outside this project execution")

    receipt_bytes = _read_case_output(root, directory, out, receipt_rel, evidence, collector_case)
    receipt = json.loads(receipt_bytes)
    rec_file = (receipt.get("records") or {}).get("file")
    if not isinstance(rec_file, str) or "/" in rec_file or "\\" in rec_file:
        raise Problem("invalid records filename in schedule-cover receipt")
    records_rel = f"{Path(receipt_rel).parent.as_posix()}/{rec_file}"
    records_bytes = _read_case_output(root, directory, out, records_rel, evidence, collector_case)
    if digest(records_bytes) != receipt["records"]["sha256"]:
        raise Problem("the run records are not the ones the schedule-cover receipt names")
    with gzip.open(within(directory, records_rel) if evidence is None else _bytes_gzip(records_bytes), "rt") as lines:
        records = [json.loads(line) for line in lines]

    if (
        receipt.get("scenario") != entry["scenario"]["class"]
        or receipt.get("actors") != entry["actors"]
        or receipt.get("timedWaits") != entry.get("timedWaits")
        or receipt.get("blind")
    ):
        raise Problem("the exploration ran another scenario, actor count or wait rule than the one registered")

    classpath_rel = f"{Path(receipt_rel).parent.as_posix()}/classpath.json"
    classpath_bytes = _read_case_output(root, directory, out, classpath_rel, evidence, collector_case)
    loaded = json.loads(classpath_bytes)

    if worker_mode:
        if (receipt.get("memoryModel") != "sequential consistency" or receipt.get("vmOptions") != ["-Xint"]
                or not raw.get("jdk") or (receipt.get("jdk") or {}).get("JAVA_VERSION") != raw["jdk"]
                or not receipt.get("jvm") or any(rec.get("jvm") != receipt["jvm"] for rec in records)):
            raise Problem("schedule records differ from the public JDK or registered JVM execution mode")
        verified_originals = _verify_worker_classpath_and_sources(
            root,
            directory,
            plan,
            handoff,
            raw,
            out,
            entry,
            side,
            receipt,
            loaded,
            evidence=evidence,
            collector_case=collector_case,
            source_commit=source_commit,
        )
        originals = [{"file": Path(item["logicalFile"]).name, "sha256": item["sha256"]} for item in verified_originals]
        archive_bindings = [
            {
                "file": Path(item["logicalFile"]).name,
                "sha256": item["sha256"],
                "binding": item.get("binding", "bytes"),
                **({"setupSha256": item["setupSha256"]} if "setupSha256" in item else {}),
            }
            for item in verified_originals
        ]
    else:
        source = within(directory, entry["scenario"]["source"])
        if not source.is_file() or digest(source.read_bytes()) != entry["scenario"]["sha256"]:
            raise Problem("the scenario's source is not the registered one")
        orig_items = [item for item in loaded if item.get("role") == "original"]
        if (
            not orig_items
            or not {item["sha256"] for item in orig_items} <= executed(raw, side)
            or not any(
                item.get("role") == "scenario" and item.get("sourceSha256") == entry["scenario"]["sha256"]
                for item in loaded
            )
        ):
            raise Problem(
                "the explored classes are not the original archives this job's public comparison ran, or not the registered scenario"
            )
        originals = [{"file": Path(item["file"]).name, "sha256": item["sha256"]} for item in orig_items]
        archive_bindings = None

    if recorded_stage == "checker-rejection":
        stage_rel = row.get("stageReceipt")
        if not isinstance(stage_rel, str) or Path(stage_rel).name != "stage.json":
            raise Problem("checker-rejection schedule row must include stageReceipt pointing to stage.json")
        stage_doc = json.loads(_read_case_output(root, directory, out, stage_rel, evidence, collector_case))
        _check_stage(stage_doc, schema=STAGE_SCHEMA, stage=recorded_stage, claim=row["claim"], side=side,
                     receiptPresent=True, receiptSha256=digest(receipt_bytes))
        try:
            schedule_cover.verify(receipt, records, allowed=entry["allowed"])
        except ValueError as refusal:
            return {
                "claim": row["claim"],
                "side": side,
                "kind": "open",
                "conclusion": "open",
                "stage": "checker-rejection",
                "receipt": receipt_rel,
                "stageReceipt": stage_rel,
                "blocker": (
                    f"Schedule-cover receipt present (`{receipt_rel}`), rejected by independent checker "
                    f"(`checker-rejection`): {refusal}"
                ),
            }
        raise Problem("stage claims checker-rejection, but independent checker accepted the records")

    try:
        summary = schedule_cover.verify(receipt, records, allowed=entry["allowed"])
    except ValueError as refusal:
        raise Problem(f"the schedule-cover records of {row['claim']} ({side}) do not hold: {refusal}") from None

    actual_stage = _stage_of(receipt, summary)
    if recorded_stage is not None and recorded_stage != actual_stage:
        raise Problem(f"{row['claim']} ({side}): recorded stage {recorded_stage!r} differs from rederived stage {actual_stage!r}")

    explored = [r for r in records if "replayOf" not in r]
    replays = [r for r in records if "replayOf" in r]
    if worker_mode:
        objective = entry.get("objective", "exhaustive")
        limit = entry.get("runLimits", {}).get(side, DEFAULT_RUN_LIMIT)
        if len(explored) > limit or (actual_stage == "limit-reached" and len(explored) != limit):
            raise Problem("schedule run count disagrees with the registered run limit")
        if objective == "first-outside-witness" and summary["outside"] and "earlyStop" not in summary:
            raise Problem("missing first-outside-witness stop for a disallowed observation")
        stage_doc = json.loads(_read_case_output(root, directory, out, stage_rel, evidence, collector_case))
        _check_stage(stage_doc, schema=STAGE_SCHEMA, stage=actual_stage, claim=row["claim"], side=side,
                     receiptPresent=True, receiptSha256=digest(receipt_bytes), classpathSha256=digest(classpath_bytes),
                     recordsSha256=digest(records_bytes), objective=objective, runLimit=limit,
                     verdict=summary["verdict"], complete=summary["complete"], runs=len(explored),
                     replayRuns=len(replays), transitions=summary["transitions"])
        if "maxTransitions" in entry:
            _check_stage(stage_doc, maxTransitions=entry["maxTransitions"])
            if any(len(rec["events"]) > entry["maxTransitions"] for rec in records):
                raise Problem("schedule exceeds the registered transition limit")
        elif "maxTransitions" in stage_doc:
            raise Problem("unregistered schedule transition limit")
    cover = {
        "verdict": summary["verdict"],
        "predicted": entry["expected"][side],
        "scenario": entry["scenario"]["class"],
        "actors": entry["actors"],
        "memoryModel": "sequential consistency",
        "runs": summary["runs"],
        "transitions": summary["transitions"],
        "instructions": summary["instructions"],
        "allowed": entry["allowed"],
        "terminals": summary["terminals"],
        "outside": summary.get("outside", []),
        "restsOn": summary["rests_on"],
        "jdk": receipt.get("jdk"),
        "originals": originals,
        "ranWhole": sorted(receipt.get("ranWhole") or {}),
        "seconds": receipt.get("seconds"),
    }
    if worker_mode:
        cover["stage"] = actual_stage
        cover["objective"] = entry.get("objective", "exhaustive")
        cover["replayRuns"] = len(replays)
        if archive_bindings is not None:
            cover["archiveBindings"] = archive_bindings
        if "earlyStop" in summary:
            cover["earlyStop"] = summary["earlyStop"]

    if worker_mode and side == "parent" and "additionalParentCheck" in entry:
        extra = entry["additionalParentCheck"]
        second = schedule_cover.verify(receipt, records, allowed=extra["allowed"])
        cover["additionalParentCheck"] = {
            "allowed": extra["allowed"],
            "predicted": extra["expected"],
            "verdict": second["verdict"],
            "complete": second["complete"],
            "outside": second.get("outside", []),
            "conclusion": (
                "open"
                if second["verdict"] == "open"
                else ("matched" if second["verdict"] == extra["expected"] else "unexpected difference")
            ),
        }
    if worker_mode and "additionalChecks" in entry and side in entry["additionalChecks"]:
        extra_rows = []
        for chk in entry["additionalChecks"][side]:
            second = schedule_cover.verify(receipt, records, allowed=chk["allowed"])
            extra_rows.append(
                {
                    **({"name": chk["name"]} if "name" in chk else {}),
                    "allowed": chk["allowed"],
                    "predicted": chk["expected"],
                    "verdict": second["verdict"],
                    "complete": second["complete"],
                    "outside": second.get("outside", []),
                    "conclusion": (
                        "open"
                        if second["verdict"] == "open"
                        else ("matched" if second["verdict"] == chk["expected"] else "unexpected difference")
                    ),
                }
            )
        cover["additionalChecks"] = extra_rows

    answer = {"claim": row["claim"], "side": side, "receipt": receipt_rel, "scheduleCover": cover}
    if worker_mode:
        answer["stage"] = actual_stage
    if summary["verdict"] == "open":
        return {**answer, "kind": "open", "conclusion": "open", "blocker": first_stop(summary)}
    if summary["verdict"] == "refuted":
        witness_term = next(t for t in summary["terminals"] if t["terminal"] == summary["outside"][0])
        first_run = witness_term["first"]
        end = explored[first_run]["terminal"]
        cover["witness"] = {
            "observation": end["observation"],
            "ends": end["ends"],
            "kind": witness_term["kind"],
            "transitions": len(explored[first_run]["choices"]),
            "run": first_run,
            "replayed": True,
        }
    kind = "schedule cover" if summary["verdict"] == "established" else "schedule counterexample"
    conclusion = "matched" if summary["verdict"] == entry["expected"][side] else "unexpected difference"
    return {**answer, "kind": kind, "conclusion": conclusion}


def _bytes_gzip(data: bytes):
    import io

    return io.BytesIO(data)


def sentence(row: dict) -> str:
    """What a qualified row says in the review, in one sentence."""
    cover = row["scheduleCover"]
    replay_note = f" plus {cover['replayRuns']} replay(s)" if "replayRuns" in cover else ""
    scope = (
        f"{cover['actors']} actor(s) of `{cover['scenario']}` under sequential consistency: "
        f"{cover['runs']} run(s){replay_note}, {cover['transitions']} transitions, "
        f"{cover['instructions']} instructions of the original classes"
    )
    extra_note = ""
    if extra := cover.get("additionalParentCheck"):
        allowed_str = ", ".join(f"`{a}`" for a in extra["allowed"])
        extra_note = f" Separate check against {allowed_str}: {extra['verdict']} (predicted {extra['predicted']})."
    if cover["verdict"] == "established":
        seen = ", ".join(f"`{t['terminal'].rpartition(' | ')[0]}`" for t in cover["terminals"])
        return f"Every schedule of {scope} ends in an allowed observation ({seen}).{extra_note}"
    if cover["verdict"] == "refuted":
        witness = cover["witness"]
        early = " (early witness stop enabled)" if cover.get("earlyStop") else ""
        return (
            f"A schedule of {scope} ends in `{witness['observation']}` ({witness['kind']}), outside the allowed observations{early}. "
            f"The explorer found it and ran it a second time on the original classes ({witness['transitions']} transitions, run {witness['run']}).{extra_note}"
        )
    return row.get("blocker", "")
