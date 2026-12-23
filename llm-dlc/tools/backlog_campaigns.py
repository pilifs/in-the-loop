"""Join historical campaign records to today's numbered targets, without running a checker."""
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import sys

from factory.landing import changes

if changes.TOOLS not in sys.path:
    sys.path.insert(0, changes.TOOLS)
from targets import finite_check, native_selectors, workflow  # noqa: E402
from targets.interfaces import Unsupported  # noqa: E402

STARTUP = "verification/next-proof-campaign-results.json"
DOMAIN = "verification/java-domain-proof/scorecard.json"
SEMANTICS = "verification/java-semantics-gap/scorecard.json"
SPRING = ("verification/spring-java-data/spring.json", "verification/spring-java-data/data.json")
SHARED = ("target", "adapter", "statement", "property", "assume", "assert",
          "observations", "throws", "nullable", "mayAlias", "allowedChange")
INVALID = (ValueError, TypeError, KeyError, OSError, IndexError, AttributeError, StopIteration)


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _read(path):
    return json.loads(path.read_bytes())


def _receipt(path, plan, status, inputs_key=None):
    """A native decision needs the current inputs, completeness and any original JVM replay."""
    record = _read(path)
    target = record["claim"]["target"]
    attempt, conclusion = record["attempt"], record["conclusion"]
    key = workflow.inputs_key(plan) if inputs_key is None else inputs_key
    _check(target["task"] == plan.task and target["claimKey"] == plan.claim["key"]
           and _read(path.parent / "plan.json")["key"] == key,
           "different receipt binding")
    _check(status in ("established", "refuted", "unresolved") and conclusion["status"] == status
           and attempt["engine"] == "native" and attempt["execution"]["status"] == "completed"
           and conclusion["vacuous"] is False, "incomplete or inconsistent native result")
    if status == "refuted":
        replay = record["evidence"]["replay"]
        _check(replay["by"] == "jvm" and replay["reproduced"] is True, "missing JVM refutation")


def _conditional(root, folder, row, plan, sibling, inputs_key=None):
    observed = row["observedStartupNative"]
    original, companion = plan.claim, sibling.claim
    _check(row["claimKey"] == original["key"] and row["revisions"] == list(plan.revisions)
           and sibling.revisions == plan.revisions
           and getattr(sibling, "artifacts", None) == getattr(plan, "artifacts", None)
           and not original.get("observedInitializers") and companion.get("observedInitializers")
           and all(original.get(k) == companion.get(k) for k in SHARED),
           "different startup question")
    path = workflow.inside(root, observed["file"])
    _check(path.is_relative_to(folder) and workflow.file_sha256(path) == observed["sha256"],
           "different startup receipt")
    _receipt(path, sibling, observed["status"], inputs_key)
    return dict(method="native with observed startup", scope="conditional", status=observed["status"],
                receipt=observed["file"], companionTask=sibling.task, companionKey=companion["key"],
                bounds=companion["bounds"], observedInitializers=companion["observedInitializers"],
                restsOn=observed["restsOn"])


def _ordinary(root, folder, row, plan, cache=None, inputs_key=None):
    # A Spring opening may already have a decision. Its checker.json points inside
    # an execution, so use the ingested workflow result, not that raw candidate.
    if "ordinary" in row:
        result = row["ordinary"]
        key = row["opening"]["claimKey"]
        receipt = result["receipt"]
        if receipt.endswith("/checker.json"):
            receipt = row["opening"]["workflow"]
    else:
        result = row["final"]
        key = result["claimKey"]
        receipt = result.get("decisionReceipt") or result["receipt"]
    _check(key == plan.claim["key"], "different scorecard claim")
    path = workflow.inside(root, receipt)
    _check(path.is_relative_to(folder), "different example")
    status = result["status"]
    method = "native"
    if _read(path).get("schema") == "native-selector-proof/v1":
        plan_key = workflow.inputs_key(plan) if inputs_key is None else inputs_key
        ns_key = (str(path.resolve()), plan.task, plan.claim["key"], plan_key)
        ns_cache = cache.setdefault("native_selectors", {}) if cache is not None else None
        if ns_cache is not None and ns_key in ns_cache:
            checked = ns_cache[ns_key]
        else:
            checked = native_selectors.validate_result(folder, plan, path)
            if ns_cache is not None:
                ns_cache[ns_key] = checked
        _check(checked["status"] == ("open" if status == "unresolved" else status),
               "selector result differs")
        # The local selector reader and this scorecard refer to the same receipt.
        status = checked["status"]
        method = "native selectors"
    else:
        _receipt(path, plan, status, inputs_key)
    return dict(method=method, scope="original", status=status, receipt=receipt,
                firstBlocker=result.get("firstBlocker"))


def _witness(root, row, plan):
    # The fluent hierarchy counterexamples use a JVM line separator outside
    # the default startup profile. Both original methods return 0 at selector 1.
    w = row["startupWitness"]
    measurement = _read(workflow.inside(root, w["record"]))
    # The ordinary selector just validated above supplies the original deployment.
    ordinary = _read(workflow.inside(root, row["ordinary"]["receipt"]))
    _check(ordinary["classpath"] and [c["sha256"] for c in measurement["classpath"]]
           == [c["sha256"] for c in ordinary["classpath"]]
           and ordinary["JDK"] and all(measurement["jdk"].get(k) == v for k, v in ordinary["JDK"].items()),
           "different startup witness deployment")
    replay = workflow.inside(root, w["freshJVMReplay"])
    name = {"fluent-names-landed": "names", "fluent-decision-landed": "decision"}[plan.task]
    _check(w["claimKey"] == plan.claim["key"] and w["originalEntry"] == plan.claim["adapter"]["entry"]
           and w["selector"] == measurement["selector"] == 1 and w["originalResult"] == 0
           and w["startupUnits"] == measurement["startupUnits"] == [124]
           and w["vmOptions"] == ["-Dline.separator=|"] and w["status"] == "refuted"
           and replay.read_text().split() == ["0", "124"]
           and workflow.file_sha256(replay) == measurement["independentReplays"]["pipe-" + name],
           "different startup counterexample")
    return dict(method="original JVM startup witness", scope="original", status="refuted",
                receipt=w["freshJVMReplay"], selector=1, vmOptions=w["vmOptions"])


def _semantics(root, folder, table, final, plan):
    """The semantics study identifies its frozen statement by file digest, graph and method."""
    path = workflow.inside(root, final["evidence"])
    measurement = _read(path)
    job = table["verification"][measurement["job"]]
    collector = _read(workflow.inside(root, job["receipt"]))
    _check(collector["status"] == "passed" and collector["sourceCommit"] == measurement["source"] == final["source"]
           and collector["id"] == measurement["job"]
           and any(o["path"] == final["evidence"] and o["sha256"] == workflow.file_sha256(path)
                   for o in collector["outputs"]), "measurement not bound to collector")
    method = final["method"]
    scope = measurement["scope"]
    claim = plan.claim
    artifact, = plan.artifacts
    fixture = (folder / artifact["fixture"]).resolve()
    _check(fixture.is_relative_to(folder.resolve()), "different Java semantics fixture")
    adapter, = fixture.rglob("*.java")
    runtime = artifact.get("runtimeLibraries", [])
    _check(artifact.get("compileLibraries", []) == runtime and measurement["classpath"][:1] == ["adapter"]
           and [lib["sha256"] for lib in measurement["classpath"][1:]]
           == [artifact["libraries"][name]["sha256"] for name in runtime],
           "different Java semantics classpath")
    _check(scope["example"] == final["family"] and measurement["subject"] == final["graph"]
           and claim["target"] == scope["owner"] + "#" + method
           and claim["sha256"] == measurement["claimsSha256"][method]
           and claim["statement"] == final["statement"] and (claim["assume"] or "") == final["guard"]
           and claim["bounds"] == {"unwind": scope["unwind"], "maxArrayLength": scope["bound"]}
           and measurement["classes"] == final["classes"] and measurement["jvmSha256"] == final["jvm"]
           and workflow.file_sha256(adapter) == measurement["adapterSha256"],
           "different Java semantics inputs")
    run, = [r for r in measurement["runs"] if r["engine"] == "native" and r["method"] == method]
    status = {"verified": "established", "violation": "refuted", "unverifiable": "open"}[run["verdict"]]
    stated = run.get("stated") or {}
    _check(final["native"]["status"] == ("proved" if status == "established" else status)
           and (status == "open" or run["disposition"] == "correct")
           and (status != "established" or (
               (stated.get("bounds") or {}).get("complete") is True
               and (stated.get("vacuity") or {}).get("status") == "non-vacuous"))
           and (status != "refuted" or run["jvmReplay"]["outcome"] == "refuted"),
           "unqualified Java semantics decision")
    return dict(method="native Java semantics", scope="original", status=status, receipt=final["evidence"],
                job=measurement["job"], firstBlocker=run.get("firstUnproved"))


def _rows(source, table):
    if source == STARTUP:
        for example in table["originalStartup"]:
            for claim in example["claims"]:
                yield str(example["example"]), claim["task"], claim
    elif source == SEMANTICS:
        for key, subject in table["subjects"].items():
            yield str(subject["final"]["family"]), key, subject["final"]
    else:
        for number, example in table["cases" if source == DOMAIN else "examples"].items():
            for task, claim in example["obligations" if source == DOMAIN else "claims"].items():
                yield number, task, claim


def _foundations(root, number, target, evidence, get_plan, table=None, get_key=None):
    source = "verification/domain-foundations/results.json"
    table = _read(workflow.inside(root, source)) if table is None else table
    companions = ({k + "-startup": v["conditional"] for k, v in table["decimalAdoption"]["tasks"].items()}
                  if number == "361" else table["startup"][number]["finalCompanions"])
    for name, row in companions.items():
        task, = [t["id"] for t in target["tasks"] if name.startswith(t["id"] + "-")]
        companion = get_plan(number, name)
        plan = get_plan(number, task)
        _check(row["claimKey"] == companion.claim["key"] and companion.revisions == plan.revisions
               and getattr(companion, "artifacts", None) == getattr(plan, "artifacts", None)
               and not plan.claim.get("observedInitializers")
               and row["startup"] and row["startup"] == companion.claim.get("observedInitializers")
               and all(companion.claim.get(k) == plan.claim.get(k) for k in SHARED),
               "different foundation startup claim")
        _receipt(workflow.inside(root, row["receipt"]), companion, row["status"],
                 get_key(number, name, companion) if get_key else None)
        evidence[number, task].append(dict(
            source=source, method="native with observed startup", status=row["status"], scope="conditional",
            receipt=row["receipt"], companionTask=name, companionKey=row["claimKey"],
            observedInitializers=row["startup"], bounds=companion.claim["bounds"], claimKey=plan.claim["key"]))


def _related(root, number, target, plan, receiver_table=None):
    """Keep research results visible without treating their scope as the numbered obligation."""
    revision, = plan.revisions
    version = target["history"]["revisions"][revision]
    result = dict(method="related campaign", scope="related", status="open", claimKey=plan.claim["key"])
    if number == "362":
        source = f"verification/domain-foundations/encoder-paths-final/{revision}/evidence.json"
        path = workflow.inside(root, source)
        record = _read(path)
        _check(version["commit"] == record["build"]["revision"], "different encoder revision")
        for part in ("buffered", "channel"):
            x = record["claims"][part + "-" + plan.claim["property"]]
            _check(x["target"] == plan.claim["adapter"]["entry"].split("(")[0]
                   and workflow.file_sha256(workflow.inside(path.parent, x["raw"])) == x["sha256"],
                   "different encoder partition")
            result[part] = {"guard": x["guard"], "verdict": x["verdict"]}
            if x["firstOutstanding"]:
                result["firstBlocker"] = x["firstOutstanding"]
    elif number in ("652", "653"):
        project, assessment = (("apache/commons-codec", "stripe-boundary-codec") if number == "652"
                               else ("lz4/lz4-java", "stripe-boundary-lz4-warm"))
        path, = (root / "verification/projects" / project).glob(f"releases/*/assessments/{assessment}/review.json")
        source = path.relative_to(root).as_posix()
        review = _read(path)
        side, = [s for s, rev in review["revisions"].items() if rev == version["commit"]]
        application = review["sides"][side]
        file = workflow.inside(path.parent, application["path"])
        _check(workflow.file_sha256(file) == application["sha256"], "different stripe application digest")
        binding = _read(file)
        data = binding["evidence"]
        _check(binding["revision"] == version["commit"] and binding["side"] == side
               and data["entry"] == plan.claim["adapter"]["entry"], "different stripe application")
        result.update(method="Lean model with Java correspondence", receipt=str(file.relative_to(root)),
                      applicationStatus=binding["status"], premise=data["premise"], results=data["results"],
                      firstRefutation=data["firstRefutation"], firstBlocker=binding["firstBlocker"])
    else:
        source = "verification/receiver-discovery/results.json"
        table = _read(workflow.inside(root, source)) if receiver_table is None else receiver_table
        if number == "399":
            related = table["jgrapht"]["strictIdentity"]
        else:
            study = {"400": "hex", "401": "float", "402": "schedule"}[number]
            related = table["deeper"][study]["current"][plan.claim["target"].split("#")[-1]]
        result.update(campaignVerdict=related["verdict"], firstBlocker=related["firstUnproved"])
    return {**result, "source": source}


def campaigns(root: Path, issues: list[str], cache=None) -> dict[tuple[str, str], list[dict]]:
    """Return evidence keyed by example and task. Preserve unverified rows as diagnostics."""
    root = root.resolve()
    evidence = defaultdict(list)
    plans = cache.setdefault("plans", {}) if cache is not None else {}
    keys = cache.setdefault("inputs_keys", {}) if cache is not None else {}

    @lru_cache(None)
    def target(number):
        _check(len(number) == 3 and number.isascii() and number.isdigit(), "invalid example number")
        folder, = (root / "examples").glob(number + "-*")
        return folder, _read(folder / "example.json"), _read(folder / "target.json")

    def get_plan(number, task):
        folder, example, sidecar = target(number)
        slot = (str(folder.resolve()), task)
        if slot not in plans:
            plans[slot] = workflow.plan_task(folder, example, sidecar, task)
        plan = plans[slot]
        if isinstance(plan, Unsupported):
            raise ValueError(plan.describe())
        return plan

    def get_key(number, task, plan):
        folder = target(number)[0]
        slot = (str(folder.resolve()), task)
        if slot not in keys:
            keys[slot] = workflow.inputs_key(plan)
        return keys[slot]

    for source in (STARTUP, *SPRING, DOMAIN, SEMANTICS):
        if not (root / source).exists():
            continue
        try:
            table = _read(workflow.inside(root, source))
            rows = list(_rows(source, table))
        except INVALID as exc:
            issues.append(f"{source}: {exc}")
            continue
        for number, task, row in rows:
            try:
                folder, _, sidecar = target(number)
                if source == SEMANTICS:
                    task, = [t["id"] for t in sidecar["tasks"] if t.get("revision") == row["graph"]
                             and t.get("claim") and (folder / t["claim"]).relative_to(root).as_posix() == row["claim"]]
                plan = get_plan(number, task)
                if source == STARTUP:
                    companion_task = row["observedStartupNative"]["companionTask"]
                    sibling = get_plan(number, companion_task)
                    result = _conditional(root, folder, row, plan, sibling, get_key(number, companion_task, sibling))
                elif source == SEMANTICS:
                    result = _semantics(root, folder, table, row, plan)
                else:
                    result = _ordinary(root, folder, row, plan, cache, get_key(number, task, plan))
                binding = dict(source=source, claimKey=plan.claim["key"])
                hits = evidence[number, task]
                hits.append({**binding, **result})
                if "startupWitness" in row:
                    hits.append({**binding, **_witness(root, row, plan)})
                if source == DOMAIN:
                    finite = row["final"]["finite"]
                    fin_path = workflow.inside(root, finite["receipt"])
                    record = _read(fin_path)
                    finite_check.validate_record(plan, record)
                    _check(finite["status"] == record["status"], "different finite result")
                    if cache is not None:
                        cache.setdefault("finite_validated", {})[
                            (str(fin_path.resolve()), plan.task, plan.claim["key"], get_key(number, task, plan))
                        ] = record
                    hits.append({**binding, **finite, "method": "exhaustive JVM", "scope": "finite"})
            except INVALID as exc:
                issues.append(f"{source} {number}/{task}: {exc}")
    foundations_table = None
    receiver_table = None
    for number in ("355", "360", "361", "362", "399", "400", "401", "402", "652", "653"):
        if not any((root / "examples").glob(number + "-*/target.json")):
            continue
        try:
            _, _, sidecar = target(number)
            if number in ("355", "360", "361"):
                if foundations_table is None:
                    foundations_table = _read(workflow.inside(root, "verification/domain-foundations/results.json"))
                _foundations(root, number, sidecar, evidence, get_plan, foundations_table, get_key)
                continue
            if number in ("399", "400", "401", "402") and receiver_table is None:
                receiver_table = _read(workflow.inside(root, "verification/receiver-discovery/results.json"))
            for task in sidecar["tasks"]:
                if task["kind"] != "replay":
                    plan = get_plan(number, task["id"])
                    evidence[number, plan.task].append(_related(root, number, sidecar, plan, receiver_table))
        except INVALID as exc:
            issues.append(f"related campaign {number}: {exc}")
    return dict(evidence)
