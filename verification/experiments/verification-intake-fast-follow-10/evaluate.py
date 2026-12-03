"""Publish the selected project reviews and reproduce the ordered ten-comparison index."""
import argparse
import base64
from collections import Counter
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
sys.path.insert(0, str(ROOT / "examples/tools"))
import project_pr
import project_review
import project_routing
from project_evidence import JobOutput, digest, job_setup, load, original_jars, write
from targets import class_binding

NAME = "verification-intake-fast-follow-10"
BRIEF = ROOT / "llm-dlc/loops" / (NAME + "-brief-results.md")
SUBMISSION = ROOT / "verification/project-submissions/399727e3a7f2882333bb411e61d9298e181027a312d9ea6020a15a65aa9f5e06/9f23a706d98b779aa24d48dc1f6400c7873ee0cb61d514537ad6bc73482e5603.json"
FIRST_PUBLICATION = "5d944da7668a99df2b05640c23c771cf7edac7b4"
SELECTION = {"455": "strict-hex-1", "6307": "documentation-1", "14581": "processor-path-1", "2010": "original-core-1"}


def repo(path):
    return str(path.relative_to(ROOT))


def value(claims, question, side):
    return claims.get(question, {}).get("sides", {}).get(side, {}).get("observation", {}).get("return")


def matched(claims, question, side):
    row = claims.get(question, {}).get("sides", {}).get(side, {})
    return row.get("kind") == "finite original JVM" and row.get("conclusion") == "matched" and row.get("receipt")


def upstream_timer(directory):
    """Reopen the historical worker output independently of this run's ordinary caller."""
    saved = load(directory / "upstream-regression.json")
    output = JobOutput(ROOT, saved["job"])
    if digest(output.raw) != saved["jobReceiptSha256"]:
        raise ValueError("the Netty upstream job receipt changed")
    for side, evidence in saved["outputs"].items():
        raw = output.output(evidence["collectorPath"])
        doc = json.loads(raw)
        if (digest(raw) != evidence["sha256"] or doc["revision"] != evidence["revision"] or
                any(doc[k] != evidence[k] for k in ("tests", "errors", "failures", "skipped")) or
                doc["failing"] != evidence["failedMethods"]):
            raise ValueError(f"the Netty {side} regression evidence changed")
    failure = (ROOT / saved["failureLog"]).read_bytes()
    if digest(failure) != saved["failureLogSha256"] or saved["firstFailedAssertion"].encode() not in failure:
        raise ValueError("the original parent assertion is missing")
    return {"method": "reused landed regression and parent transplant",
            "parent": "refuted at the expected rejection", "fix": "passed the upstream overlap assertions",
            "receipt": repo(directory / "upstream-regression.json"), "scope": saved["scope"]}


def codec_result(claims, specification):
    answers = {}
    for side in ("parent", "fix"):
        observed = value(claims, specification["claim"], side)
        witness = value(claims, specification["witness"], side)
        if (not matched(claims, specification["control"], side) or observed != specification["expected"][side]
                or witness != specification["witnessValues"][side]):
            answers[side] = "open"
        else:
            answers[side] = "refuted by the empty input" if side == "parent" else "established by exhaustive finite execution"
    return {"method": "original JVM with independent byte oracle", "inputsPerSide": specification["domain"],
            "sides": answers, "claim": specification["claim"], "witness": specification["witness"]}


def variant_result(directory, claims, specification):
    handoff = load(directory / "handoff.json")
    archives = original_jars(handoff, next(t for t in handoff["tasks"] if t["task"] == "landed-tests"))
    sides = {}
    for side, jars in archives.items():
        api = next(j for j in jars if j["name"].startswith("log4j-api-"))
        held = [{"entry": specification[key], "release": feature, "sha256": api["members"][specification[key]]}
                for key, feature in (("base", None), ("versioned", 9))]
        status = {}
        for key, feature in (("positive", 21), ("negative", 8)):
            ident = specification[key]
            if not matched(claims, ident, side) or not matched(claims, specification["control"], side):
                status[key] = {"verdict": "open", "reason": "The original selected-member observation or layout control is missing."}
                continue
            outcome = value(claims, ident, side)
            sha = outcome.rsplit("=", 1)[-1]
            provider = api["name"]
            binding = class_binding.observed(specification["className"], provider, held, {feature: (provider, sha)})
            binding.update(provider=provider, selected_by=f"the original JVM on JDK {feature}")
            why = class_binding.disagreement(specification["className"], binding, provider, held[1]["sha256"])
            status[key] = {"verdict": "withheld" if why else "qualified", "reason": why, "jdkFeature": feature,
                           "observedEntry": binding["entry"], "observedSha256": sha,
                           "receipt": claims[ident]["sides"][side]["receipt"]}
            if (key == "negative") != bool(why):
                raise ValueError("a Log4j selected-member control gave an unexpected verdict")
        sides[side] = status
    return sides


def generated_files(directory, claims):
    """Preserve the exact compiler output and independently parse its names and types."""
    def distinct_fields(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("a generated JSON object repeats a field name")
        return fields

    measurements = {}
    for question in ("metadata", "schema"):
        sides = {}
        for side in ("parent", "fix"):
            actual = value(claims, question, side)
            if not actual or "|bytes1=" not in actual or "|bytes2=" not in actual:
                sides[side] = {"verdict": "open"}
                continue
            head, payload = actual.split("|bytes1=", 1)
            encoded = payload.split("|bytes2=")
            if len(encoded) != 2:
                raise ValueError("two independently emitted byte streams are required")
            raw = [base64.b64decode(data, validate=True) for data in encoded]
            equal = raw[0] == raw[1]
            if head.split("|", 1)[0] != "equal=" + str(equal).lower():
                raise ValueError("published file bytes disagree with the JVM comparison")
            job = claims[question]["sides"][side]["receipt"].split("/")[1]
            files = []
            for order, data in enumerate(raw, 1):
                content = json.loads(data, object_pairs_hook=distinct_fields)
                if question == "metadata":
                    properties = {p["name"]: p["type"] for p in content["properties"]}
                    if len(properties) != len(content["properties"]):
                        raise ValueError("a generated metadata name occurs more than once")
                else:
                    properties = {k: v["type"] for k, v in content["$defs"]["Entry"]["properties"].items()}
                path = directory / "generated" / job / f"{question}-{side}-{order}.json"
                if path.exists() and path.read_bytes() != data:
                    raise ValueError("previously retained processor bytes differ")
                files.append({"path": repo(path), "bytes": len(data), "sha256": digest(data), "properties": properties})
            fields = ["{" + ", ".join(f"{k}={v}" for k, v in sorted(f["properties"].items())) + "}" for f in files]
            if head != f"equal={str(equal).lower()}|left={fields[0]}|right={fields[1]}":
                raise ValueError(f"the {side} JVM readback and the independently parsed {question} properties differ")
            for entry, data in zip(files, raw, strict=True):
                path = ROOT / entry["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    path.write_bytes(data)
            sides[side] = {"equal": equal, "files": files, "control": bool(matched(claims, "control", side))}
        measurements[question] = sides
    return measurements


def upstream_processor(directory):
    task = next(t for t in load(directory / "handoff.json")["tasks"] if t["task"] == "landed-tests")
    job = JobOutput(ROOT, task["job"])
    if digest(job.raw) != task["jobReceiptSha256"]:
        raise ValueError("the Micronaut upstream receipt differs from setup")
    revisions = load(directory / "plan.json")["revisions"]
    methods = {"ConfigurationMetadataSpec": "test configuration metadata does not depend on the order the classes are visited",
               "ConfigurationJsonSchemaSpec": "test schema properties are written in a reproducible order"}
    receipts = {}
    for stage, side, marker in (("fix", "fix", "PASSED"), ("transplant", "parent", "FAILED")):
        path = next(name for name in job.outputs if name.endswith(f"/tests-{stage}.json"))
        raw = job.output(path)
        result = json.loads(raw)
        log_path = next((ROOT / job.directory / "logs").glob(f"*-{stage}.log"))
        log = log_path.read_bytes()
        if result["revision"] != revisions[side] or result["skipped"] or digest(raw) != job.outputs[path]["sha256"]:
            raise ValueError("the upstream test run does not cover the selected revision")
        for suite, method in methods.items():
            expected = f"io.micronaut.inject.configuration.{suite} {method} {marker}"
            if expected.encode() not in log.splitlines():
                raise ValueError(f"missing upstream outcome for {suite} on {side}")
        receipts[side] = {"job": task["job"], "stage": stage, "outcome": marker.lower(), "sourceRevision": revisions[side],
                          "log": repo(log_path), "logSha256": digest(log), "tests": result["tests"],
                          "failures": result["failures"], "outputPath": path, "outputSha256": digest(raw)}
    return {"methods": methods, "sides": receipts, "jobReceiptSha256": digest(job.raw)}


def evidence(directory, require_settled, view):
    pair = load(directory / "comparison.json")
    plan = load(directory / "plan.json")
    if plan["route"]["kind"] != "pinned-source":
        batch = plan["verificationBatch"]
        history = load(ROOT / "verification/batches" / (batch["name"] + ".json"))["rows"][batch["row"]]
        latest = next((j for j in view["jobs"] if j["id"] == history["current"]), {})
        if require_settled and (not latest.get("result") or latest["result"].get("where") in ("staged", "staged-elsewhere")):
            raise ValueError(f"{pair['url']}: awaiting the collector for {history['current']}")
    return project_review.publish(ROOT, pair, view)


def make_row(member, pin, first, replay, rules, view, require_settled):
    directory = ROOT / member["case"]
    pair = load(directory / "comparison.json")
    initial = load(directory / "routing.json")
    url = pair["url"]
    revisions = {"parent": pin["before"], "fix": pin["after"]}
    if (url != pin["url"] or member["url"] != url or first["url"] != url or replay["url"] != url or
            first["position"] != member["position"] or replay["position"] != member["position"] or
            first["revisions"] != revisions or replay["revisions"] != revisions or pair["before"] != pin["before"] or
            pair["after"] != pin["after"] or initial != first["routing"] or
            project_routing.digest(initial) != pair["routingSha256"]):
        raise ValueError(f"the frozen source decision, watcher position or original revisions changed for {url}")
    number = url.rsplit("/", 1)[1]
    selected = directory / "assessments" / SELECTION[number] if number in SELECTION else directory
    review = evidence(selected, require_settled, view)
    if review["revisions"] != revisions or review["url"] != url:
        raise ValueError("a published review identifies a different pair")
    plan = load(selected / "plan.json")
    claims = {q["id"]: q for q in review["claims"]}
    attempts = review.get("attempts", [])
    for attempt in attempts:
        if attempt.get("sourceCommit"):
            frozen = job_setup.shown(attempt["sourceCommit"], repo(HERE / "qualification.json"))
            if frozen != (HERE / "qualification.json").read_bytes():
                raise ValueError("the evaluator predictions differ from the registration at the job revision")
    ready = review.get("setup") or {}
    row = {"position": member["position"], "url": url, "revisions": revisions, "review": repo(selected / "review.md"),
           "plan": repo(selected / "plan.json"), "initialRouting": repo(directory / "routing.json"),
           "firstSetupRequest": pair.get("setup"), "originalSubjects": [s["subject"] for s in initial["rows"]],
           "replayedSubjects": [s["subject"] for s in replay["routing"]["rows"]],
           "originalDecision": first["routing"]["decision"], "replayedDecision": replay["routing"]["decision"],
           "firstClassificationStop": initial["firstBlocker"], "selectedDecision": review["routing"]["decision"],
           "artifacts": [{"subject": s["subject"], "consumer": s["consumer"], "method": s["method"],
                          "minimumInput": s["minimumInput"], "decision": s["decision"]} for s in review["routing"]["rows"]],
           "objective": plan["summary"],
           "setup": [t for t in ready.get("tasks", []) if t["task"] == plan["route"].get("setupTask")],
           "jdk": ready.get("jdk"),
           "freshBuildAttestations": [repo(selected / p) for p in review.get("freshBuilds", [])],
           "firstHandoffAttempt": repo(directory / "first-handoff-attempt.json") if (directory / "first-handoff-attempt.json").is_file() else None,
           "sourceAssessment": review.get("sourceEvidence") is not None, "workflowOutcome": review.get("primaryOutcome"),
           "attempts": [{k: a.get(k) for k in ("job", "status", "sourceCommit", "wallSeconds", "blocker", "evidence",
                                              "receiptSha256","firstStopReceipt")} for a in attempts],
           "claims": [{"id": q["id"], "role": q["role"], "domain": q["domain"], "control": q["control"],
                       "verdict": q["verdict"], "method": q["evidenceClass"], "firstOperation": q.get("firstOperation"),
                       **({"formal": q["formal"]} if q["formal"] else {}),
                       "sides": {s: {k: x[k] for k in ("outcome", "receipt", "finiteVerdict") if k in x}
                                 for s, x in q["sides"].items()}}
                      for q in review.get("qualifiedQuestions", [])],
           "remaining": rules["boundaries"][number]}
    row["initialClaims"] = list(claims)
    first_page = job_setup.shown(FIRST_PUBLICATION, repo(directory / "review.md"))
    if not first_page:
        raise ValueError(f"{url}: the first review page is missing from its recorded revision")
    first_json = job_setup.shown(FIRST_PUBLICATION, repo(directory / "review.json"))
    first_review = json.loads(first_json) if first_json else {}
    row["firstPublication"] = {"sourceCommit": FIRST_PUBLICATION, "pageSha256": digest(first_page),
                               "outcome": first_review.get("primaryOutcome", initial["decision"]),
                               "attempts": [a["job"] for a in first_review.get("attempts", [])]}
    if (selected != directory and (directory / "plan.json").is_file()
            and load(directory / "plan.json").get("route", {}).get("kind") != "pinned-source"):
        previous = evidence(directory, require_settled, view)
        row["previousReview"] = repo(directory / "review.md")
        row["previousOutcome"] = previous.get("primaryOutcome")
        row["initialClaims"] = [q["id"] for q in previous["claims"]]
        contract = ("role", "domain", "statement", "basis", "falsifier", "control", "expected")
        for earlier in previous["claims"]:
            if any(claims[earlier["id"]].get(k) != earlier.get(k) for k in contract):
                raise ValueError(f"{url}: the reassessment changes the registered {earlier['id']} obligation")
        earlier_plan = load(directory / "plan.json")
        if plan["route"].get("formalAttempt") != earlier_plan["route"].get("formalAttempt"):
            raise ValueError(f"{url}: the new checker attempt changed its entry, assertion, inputs or bounds")
        def caller_files(case):
            asset = case / "public"
            return {str(f.relative_to(asset)): digest(f.read_bytes()) for part in ("caller", "fixtures", "adapters")
                    for f in (asset / part).rglob("*") if f.is_file()}
        row["reusedCallerFiles"] = caller_files(directory)
        if row["reusedCallerFiles"] != caller_files(selected):
            raise ValueError(f"{url}: the reassessment changed caller or fixture bytes")
        row["previousAttempts"] = [{k: a.get(k) for k in ("job","status","receiptSha256","sourceCommit","blocker","wallSeconds")}
                                   for a in previous["attempts"]]
    if number == "455":
        row["uniformProperty"] = codec_result(claims, rules["codec"])
        strict = claims["formal"]["sides"]
        row["strictTarget"] = {}
        for s, side in strict.items():
            answer = {k: side[k] for k in ("formalConclusion", "receipt", "witnesses", "targetQualification") if k in side}
            if blocker := side.get("checkerBlocker"):
                answer["previousCheckerBlocker" if side.get("targetQualification") else "checkerBlocker"] = blocker
            row["strictTarget"][s] = answer
        if all(side.get("targetQualification", {}).get("status") in ("refuted", "established") for side in strict.values()):
            row["remaining"] = "Inputs of three or more bytes and caller-supplied printable sets are outside the proved domain."
        elif operation := next((s["targetQualification"]["firstOperation"] for s in strict.values()
                                 if s.get("targetQualification", {}).get("firstOperation")), None):
            row["remaining"] = operation
        elif "assertion setting" in str(strict["fix"].get("checkerBlocker", "")):
            row["remaining"] = "The strict candidate depends on the JVM assertion setting. Bind that setting to an independent replay of the candidate."
    if number == "17610":
        row["upstream"] = upstream_timer(directory)
    if number == "4260":
        row["variantEvidence"] = variant_result(selected, claims, rules["variant"])
    if number == "14581":
        row["generatedFiles"] = generated_files(selected, claims)
        row["upstreamOrderTests"] = upstream_processor(directory)
        control = claims["missing-annotation"]["sides"]
        row["processorPathControl"] = {s: {k: v.get(k) for k in ("deployment", "exceptionContext", "receipt", "conclusion")}
                                       for s, v in control.items()}
        if any(v.get("exceptionContext", {}).get("missingClass") != "org.jspecify.annotations.Nullable"
               for v in control.values() if v["conclusion"] == "matched"):
            raise ValueError("the missing-annotation control did not identify the registered class")
    if number == "2010":
        row["boundaryCounts"] = {key: {s: value(claims, key, s) for s in ("parent", "fix")}
                                 for key in ("management", "statistics", "positive")}
    row["readbacks"] = {}
    for ident, claim in claims.items():
        values = {side: value(claims, ident, side) for side in ("parent", "fix")}
        if any(v is not None for v in values.values()):
            row["readbacks"][ident] = {side: v if not isinstance(v, str) or len(v) <= 450 else v.split("|bytes1=", 1)[0]
                                       for side, v in values.items()}
    return row


def link(label, path):
    return f"[{label}]({os.path.relpath(ROOT / path, BRIEF.parent)})"


def setup_costs(view):
    setup = load(ROOT / "verification/setups" / NAME / "setup-record.json")
    extra = next(task for task in setup["ready"] if task["case"] == "caffeine-2010" and task["task"] == "with-core")
    receipt = load(ROOT / extra["receipt"])
    jobs = {}
    consumer = next(j for j in view["jobs"] if j["id"] == extra["job"]["id"])
    for role, ident in (("resolution", receipt["resolvedBy"]["job"]), ("consumer", extra["job"]["id"])):
        state = next((j for j in view["jobs"] if j["id"] == ident and j.get("result")), consumer)
        result = JobOutput(ROOT, ident, state["result"])
        jobs[role] = {"job": ident, "status": result.receipt["status"], "receiptSha256": digest(result.raw),
                      "wallSeconds": result.receipt["usage"]["wallSeconds"]}
    return {"reusedOriginalTasks": len([task for task in setup["ready"] if task["task"] == "landed-tests"]),
            "newReadinessReceipt": extra["receipt"], "upstreamTestsExecuted": extra["testsExecuted"], "extraJobs": jobs}


def finding(row):
    number = row["url"].rsplit("/", 1)[1]
    values = row["readbacks"]
    if number == "455":
        sides = row["uniformProperty"]["sides"]
        outcomes = f"Parent {sides['parent']}. Landed {sides['fix']} over 65,793 inputs."
        target = row["strictTarget"]
        for side, label in (("parent", "Parent"), ("fix", "Landed")):
            check = target[side].get("targetQualification")
            if check:
                where = Path(row["review"]).parent / check["receipt"]
                outcomes += f" {label} strict target {link(check['status'], where)} at unwind {check['bounds']['unwind']}."
        return outcomes
    if number == "6307":
        return "Eight documentation and example files. Zero engine builds and zero behavioral claims."
    if number == "17610":
        return "One upstream overlap. The parent returned normally. Landed rejected and passed both cleanup assertions."
    if number == "14581" and "generatedFiles" in row:
        outcomes = []
        for key, sides in row["generatedFiles"].items():
            if all(sides[s].get("control") for s in ("parent", "fix")):
                labels = ["identical" if sides[s]["equal"] else "different" for s in ("parent", "fix")]
                outcomes.append(f"{key} bytes {labels[0]} on parent, {labels[1]} on landed")
        forecast = next(q for q in row["claims"] if q["id"] == "metadata")["sides"]["parent"].get("finiteVerdict")
        if forecast == "refuted":
            outcomes.append("The parent metadata difference predicted for these two configurations was refuted")
        return (". ".join(outcomes) + ". The upstream three-configuration order test failed on parent and passed on landed."
                if outcomes else row["workflowOutcome"])
    if row["workflowOutcome"] != "covered":
        return row["workflowOutcome"]
    if number == "3473":
        return "Content-only Python detection moved from " + " to ".join(
            f"`{values['python'][s].split('|', 1)[0]}`" for s in ("parent", "fix")) + ". Shell and offset controls matched."
    if number == "52368":
        return "The Boolean MongoDB switch and deprecated alias moved into mongodb, with one owner on the combined path. Hazelcast and R2DBC gained their own entries."
    if number == "6322":
        return f"The custom descriptor moved from the template method to `{values['custom']['fix']}`. The default descriptor and both successful executions matched."
    if number == "2010":
        return "Disabling management or statistics again changed one JMX query to zero. The positive control registered and removed a real bean."
    if number == "3157":
        return "Nested views stayed live. Clearing the registered ranges changed 6, 30 and 126 individual removals to one range operation each."
    if number == "4260":
        return "Java 21 and Java 8 selected distinct, verified API members and returned the same expected caller frame. The base readbacks failed versioned-member admission."
    return row["workflowOutcome"]


def render(index):
    rows = index["positions"]
    lines = ["# Ten Java PR reviews", "",
             f"The watcher pinned {len(rows)} comparisons from nine projects. One documentation review closed from its Git trees. "
             "Nine comparisons registered original JVM callers. The classifier received only pinned source and packaging. "
             "The caller author saw the evaluator notes before registration.", "",
             "| PR and review | First route → selected route | Primary outcome | First uncovered obligation |",
             "|---|---|---|---|"]
    for row in rows:
        owner, repo_name, _, number = row["url"].split("/")[-4:]
        outcome = finding(row)
        lines.append(f"| {link(repo_name+' #'+number,row['review'])} | {row['originalDecision']} → {row['selectedDecision']} "
                     f"| {outcome} | {row['remaining']} |")
    counts = index["totals"]
    setup = index["setupCosts"]
    lines += ["", "## Jobs and claims", "", f"The original plans register {counts['initialClaims']} questions including "
              f"{counts['controls']} independent controls. The selected plans retain those questions and add "
              f"{counts['additionalControls']} processor-path admission control. Source dispositions contribute zero behavioral claims. "
              f"Their verification history contains {counts['attempts']} distinct attempts with "
              f"{counts['executionSeconds']:,.1f} seconds of measured job steps, including any upstream rebuilds. "
              "The setup tests and the historical upstream transplants have separate receipts.", "",
              f"All {setup['reusedOriginalTasks']} original build tasks were already prepared. The additional Caffeine "
              f"setup took {setup['extraJobs']['resolution']['wallSeconds']:.1f} seconds to resolve and "
              f"{setup['extraJobs']['consumer']['wallSeconds']:.1f} seconds in its two-sided consumer job. "
              + link("Caffeine readiness receipt", setup["newReadinessReceipt"]), "",
              "The Spring Boot revisions are pinned by Git object ID. Both are unsigned in the input lock. "
              "The JUnit and Netty per-PR records retain the class and resource comparisons for rebuilt JARs "
              "whose packaging metadata differed. " + link("Setup record", index["setupRecord"]) + " · "
              + link("Input lock", index["inputLock"]), ""]
    for row in rows:
        name = row["url"].split("/")[-3] + " #" + row["url"].split("/")[-1]
        history = [*row.get("previousAttempts", []), *row["attempts"]]
        if history:
            attempts = ", ".join(f"`{a['job']}` {a['status'] or 'pending'}" for a in history)
            why = next((a["blocker"] for a in history if a["blocker"]), None)
            references = [link("Registered domain and controls", row["plan"])]
            if row.get("previousReview"):
                references.append(link("First review", row["previousReview"]))
            if row["firstHandoffAttempt"]:
                references.append(link("First handoff stop", row["firstHandoffAttempt"]))
            lines.append(f"- **{name}.** The first publication recorded **{row['firstPublication']['outcome']}**. {attempts}. "
                         + ((why + " ") if why else "") + " · ".join(references))
        else:
            lines.append(f"- **{name}.** Source disposition with zero build and proof jobs. " + link("Pinned evidence",row["review"]))
    lines += ["", "## Intake and qualification changes", "",
              "- The original source classifier matched all ten watcher decisions. Resolving Antora pages and partials against their pinned component descriptor changed two JUnit decisions. The executable #6322 route stayed admitted. The #6307 reassessment finished from source. Its parent is the same commit as the landed #6322 engine. " + link("Routing regression", "llm-dlc/tools/test_project_routing.py"),
              "- The project reader recovered Tika’s two original artifact inventories from the collector’s compressed patch and verified each digest. The Caffeine observation role selected JDK 25 from its own task receipt while its build used JDK 26. A second setup task retained the original core and JCache together. " + link("Collector regression", "llm-dlc/tools/test_project_pr.py"),
              "- Micronaut’s recovery routes the same compiled caller to the corrected processor path and to the original incomplete path. The evaluator can read a missing binary class through a wrapped JVM exception. A collector rejects a result assigned to a different registered deployment. " + link("Caller regression", "examples/tools/targets/test_upgrade_review.py"),
              "- Codec's first strict retry entered the original JDK uppercase conversion. A caller target can now retry the same predicate with a larger loop unwind limit and retain the original bound and receipt. Its independent JVM controls check the five registered inputs, actual caller and library bytes, lenient output and three-byte output. " + link("Target registration", Path(rows[0]["plan"]).parent / "caller-target.json") + " · " + link("Bound qualification", "llm-dlc/tools/project_caller_qualification.py"),
              "- A concrete return value can refute the prediction frozen for its revision, including registered text fragments. The independent control must pass on both revisions. This distinguishes Micronaut's parent forecast from the landed reproducibility result. " + link("Qualification regression", "llm-dlc/tools/test_project_routing.py"),
              "", "The machine-readable index retains the original decisions, both revision IDs, actual toolchains, setup receipts, "
              "each claim’s method and sides, failed attempts and the first operation still open. " + link("Batch index", repo(HERE / "results.json")),
              "", "## Reproduce", "", f"Run `python3 {repo(HERE/'evaluate.py')} --require-settled` from the repository root. "
              "The evaluator reopens the watcher’s submission, the exact per-project plans and the collector outputs.", "",
              "## Stopping point", ""]
    states = counts["workflowOutcomes"]
    lines += [f"The index accounts for {len(rows)} pinned PRs. The primary outcomes are "
              + ", ".join(f"{n} {state}" for state, n in sorted(states.items())) + ". "
              + f"All {counts['attempts']} recorded review jobs have collected receipts."
              if all(a["status"] == "passed" for row in rows for a in row.get("previousAttempts", []) + row["attempts"])
              else "The review still has an outstanding or unsuccessful execution.", "",
              "Each per-PR review names the observed domain. Netty's parent cleanup reads after the failed assertion "
              "and the invariant over all schedules remain open. The separate documentation-example audit, "
              "general Gson complexity and broader Log4j core runtime behavior also remain open.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-settled", action="store_true")
    args = parser.parse_args()
    pins = load(HERE / "pins.json")
    members = load(SUBMISSION)["members"]
    first, replay = (load(HERE / name)["positions"] for name in ("first-routing.json", "routing.json"))
    if len(pins) != 10 or len({p["url"] for p in pins}) != 10 or [m["position"] for m in members] != list(range(1,11)):
        raise ValueError("the campaign requires its original ten distinct positions")
    view = job_setup.queue_view()
    rules = load(HERE / "qualification.json")
    rows = [make_row(m,p,a,b,rules,view,args.require_settled) for m,p,a,b in zip(members,pins,first,replay,strict=True)]
    if pins[4]["after"] != pins[5]["before"]:
        raise ValueError("the two JUnit comparisons lost their shared original commit")
    counts = Counter(q["role"].lower() for r in rows for q in r["claims"])
    initial = sum(len(r["initialClaims"]) for r in rows)
    jobs = {a["job"]: a for r in rows for a in r.get("previousAttempts", []) + r["attempts"]}
    index = {"schema":"verification-intake-fast-follow-10/v1","submission":repo(SUBMISSION),"positions":rows,
             "inputLock": f"verification/setups/{NAME}/input-lock.json",
             "setupRecord": f"verification/setups/{NAME}/setup-record.json",
             "coldClassification": repo(HERE / "first-routing.json"), "replayedClassification": repo(HERE / "routing.json"),
             "callerAuthor": "Assisted by the evaluator notes. The independent classifier saw pinned source and packaging only.",
             "verificationBatches": [NAME + "-evidence-1", NAME + "-refinements"], "setupCosts": setup_costs(view),
             "sharedJunitRevision": pins[4]["after"],
             "totals":{"comparisons":len(rows),"initialClaims":initial,"claims":sum(counts.values()),"controls":counts["control"],
                       "additionalControls": counts["admission control"],
                       "roles": dict(counts), "attempts": len(jobs),
                       "executionSeconds": round(sum(a.get("wallSeconds") or 0 for a in jobs.values()), 1),
                       "workflowOutcomes":dict(Counter(r["workflowOutcome"] for r in rows))}}
    write(HERE / "results.json", index)
    project_pr.atomic_text(BRIEF, render(index))
    print(json.dumps(index["totals"], indent=2))


if __name__ == "__main__":
    main()
