"""Qualify observations made by a registered consumer of a published Java artifact."""
from assessment_evidence import primary_outcome
import base64
from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import shlex
import xml.etree.ElementTree as ET

from project_evidence import JobOutput, digest, job_setup, load, within
from project_pr import Problem, folder

SIDES = ("parent", "fix")


def require(condition, reason):
    if not condition:
        raise Problem(reason)


def service(read, archive, declared, rule):
    name = archive["file"]
    require(read.get("bundle") == name and read.get("callerClassSha256"), "bind the caller and its single original bundle")
    require(read.get("loader") == rule["loader"], "the registered isolated service loader was not observed")
    descriptor = read["descriptor"]
    require(digest(descriptor.encode()) == read["descriptorSha256"] == declared["descriptorSha256"],
            "the service descriptor differs from the registered bundle member")
    names = {part for line in descriptor.splitlines() if (part := line.split("#", 1)[0].strip())}
    rows = read["rows"]
    require([r for r in rows if r[0] == "interface"] == [["interface", name]], "wrong service interface origin")
    require({r[1] for r in rows if r[0] == "declared"} == names, "the loader read a different service descriptor")
    def selected(binary, expected_name):
        advertised = binary in names
        enumerated = [r for r in rows if r[:2] == ["enumerated", binary]]
        actual = [r for r in rows if r[:2] == ["selected", binary]]
        if advertised:
            require(enumerated == [["enumerated", binary, name]], f"missing enumeration or wrong defining archive for {binary}")
            require(actual == [["selected", binary, expected_name, name]], f"missing instance or wrong class origin for {binary}")
        else:
            require(not enumerated and actual == [["selected", binary, "absent"]]
                    and not any(r[0] == "enumeration-stop" for r in rows), f"incomplete absence observation for {binary}")
        return advertised
    require(rule["provider"] != rule["controlProvider"], "an independent service provider is required")
    baseline = selected(rule["controlProvider"], rule["controlName"])
    require(baseline, "the independent provider did not load from the original bundle")
    present = selected(rule["provider"], rule["name"])
    return {"advertised": present, "instantiated": present, "control": baseline}, (
        f"{rule['name']} {'declared, enumerated and instantiated' if present else 'absent from the descriptor and ServiceLoader enumeration'}"
        f". {rule['controlName']} instantiated from {name}"), {"bundle": archive, "descriptorSha256": read["descriptorSha256"],
        "callerClassSha256": read["callerClassSha256"]}


def pom(read, rule):
    raw = base64.b64decode(read["emittedPom"], validate=True)
    require(digest(raw) == read["pomSha256"], "the producer POM digest differs from its observed bytes")
    model = ET.fromstring(raw)
    def dependencies(element):
        return [n.text for n in element.findall("{*}dependencies/{*}dependency/{*}artifactId")]
    profiles = [{"id": p.findtext("{*}id"), "packaging": p.findtext("{*}activation/{*}packaging"),
                 "jdk": p.findtext("{*}activation/{*}jdk"), "dependencies": dependencies(p)}
                for p in model.findall("{*}profiles/{*}profile")]
    parsed = {"modelVersion": model.findtext("{*}modelVersion"), "dependencies": dependencies(model), "profiles": profiles}
    require(parsed == read["serialized"] and read["producer"]["exit"] == 0, "producer profile readback differs from the emitted POM")
    baseline, consumer = read.get("control"), read.get("consumer")
    require(isinstance(baseline, dict) and isinstance(consumer, dict), "missing independent consumer control or resolved sentinel readback")
    require(read["older"] == rule["consumerVersion"] and baseline["exit"] == 0
            and baseline["sentinels"] == [rule["controlSentinel"]], "missing independent consumer sentinel on the registered Maven version")
    require(consumer["exit"] == 0 and rule["controlSentinel"] in consumer["sentinels"], "the downstream consumer did not resolve its baseline")
    ids = [p["id"] for p in profiles]
    require(len(ids) == len(set(ids)), "duplicate consumer profile identifiers")
    gated = any(p["id"] == rule["gatedProfile"] and p["jdk"] == rule["jdkGate"] and
                rule["gatedSentinel"] in p["dependencies"] for p in profiles)
    facts = {"profileRetained": rule["nonmatchingProfile"] in ids,
             "plainResolvedWithGate": gated and {rule["plainSentinel"], rule["gatedSentinel"]} <= set(consumer["sentinels"]),
             "control": True}
    text = "Profiles " + ", ".join(p["id"] + (f" (packaging {p['packaging']})" if p["packaging"] else "")
                                   + (f" (JDK {p['jdk']})" if p["jdk"] else "") for p in profiles)
    text += f". Maven {read['older']} resolved " + ", ".join(consumer["sentinels"]) + ". Independent control resolved " + rule["controlSentinel"]
    return facts, text, {"pomSha256": read["pomSha256"], "profiles": profiles, "dependencies": dependencies(model),
                         "sentinels": consumer["sentinels"], "controlSentinels": baseline["sentinels"]}


def dependency(read, archives, rule):
    def origin(prefix, field):
        selected = [a for a in archives if a["file"].startswith(prefix)]
        require(len(selected) == 1 and selected[0]["sha256"] == read[field], f"{field} differs from the registered defining archive")
        return selected[0]
    provider = origin(rule["dependencyPrefix"], "dependencyOrigin")
    control = origin(rule["controlPrefix"], "controlOrigin")
    outputs = rule.get("controlOutputs")
    require(provider != control and outputs and all(k in read and read[k] == v for k, v in outputs.items()),
            "missing or mismatched independent public control on the registered deployment")
    observations = ", ".join(f"{k}={read[k]}" for k in outputs)
    return {"version": read["version"], "control": True}, (
        f"Loaded {provider['file']} (version {read['version']}). The independent caller on {control['file']} reported {observations}"
    ), {"provider": provider, "controlArchive": control, "controlOutputs": {k: read[k] for k in outputs}}


def published(root, directory, pair, plan, config, states):
    """Only job outputs and registrations at the measuring commit can contribute observations."""
    job = config["job"]
    evidence = JobOutput(root, job, states.get(job))
    result = evidence.receipt
    require(result["status"] == "passed" and (result.get("fulfillment") or {}).get("state") == "fulfilled",
            "the observer job did not fulfill its declared outputs")
    require(result["job"]["spec"].get("case") == pair["entry"], "the collector receipt belongs to a different assessment")
    revision = result["sourceCommit"]
    def frozen(path):
        data = job_setup.shown(revision, path.relative_to(root).as_posix())
        require(data is not None and data == path.read_bytes(), f"restore {path.name} from the observer job's source revision")
        return data
    require(json.loads(frozen(directory / "plan.json")) == plan, "the frozen plan differs")
    registration = frozen(directory / "observer-inputs.json")
    spec = json.loads(registration)
    require(spec["url"] == pair["url"] and spec.get("assessment") == pair.get("assessment")
            and spec["revisions"] == plan["revisions"] and spec["questions"] == plan["claims"], "the registered question, assessment or revision pair differs")
    require(digest(frozen(within(root, config["runner"]))) == spec["runnerSha256"], "different observer runner")
    steps = result["steps"]
    command = shlex.split(steps[0]["run"]) if len(steps) == 1 and steps[0]["status"] == "passed" else []
    prefix = [config["runner"]]
    if spec["schema"] == "guided-artifact-observer/v1":
        prefix.append(directory.relative_to(root).as_posix())
    require(command and Path(command[0]).name in ("python", "python3") and command[1:] == [*prefix, digest(registration)],
            "the collected step did not execute the frozen observer and registration")
    require(bool(spec["observerSources"]), "no frozen observer source")
    for name, checksum in spec["observerSources"].items():
        require(digest(frozen(within(directory / "observer", name))) == checksum, f"different observer source {name}")
    require(digest(frozen(within(root, spec["inputLock"]))) == spec["inputLockSha256"], "the input lock differs")
    setup = JobOutput(root, spec["setupJob"], states.get(spec["setupJob"]))
    require(setup.receipt["status"] == "passed" and digest(setup.raw) == spec["setupResultSha256"], "the original setup receipt differs")
    key = spec["readinessKey"]
    require({"readiness": key} in setup.receipt["job"]["spec"].get("needs", [])
            and setup.receipt["job"]["spec"].get("case") == pair["setup"]["case"], "setup did not run on this case's original preparation")
    ready_path = within(root, f"verification/readiness/receipts/{key}.json")
    ready = load(ready_path)
    original = JobOutput(root, ready["resolvedBy"]["job"], states.get(ready["resolvedBy"]["job"]))
    ready_name = ready_path.relative_to(root).as_posix()
    require(ready_name in original.outputs and original.receipt["status"] == "passed", "missing original readiness collector")
    job_setup.as_written(original.receipt["id"], ready_name, ready_path.read_bytes(), original.raw)
    require(ready["key"] == key and ready["state"] == "ready" and
            ready["operation"]["describes"]["revisions"] == plan["revisions"], "the prepared deployment belongs to a different revision pair")
    rel = (directory / "measurements" / job / "result.json").relative_to(root)
    payload = evidence.output(rel.as_posix())
    measurement = json.loads(payload)
    require(measurement["job"] == job and measurement["registrationSha256"] == digest(registration)
            and measurement["revisions"] == plan["revisions"] and set(measurement["sides"]) == set(SIDES),
            "the observation receipt belongs to a different registration or revision pair")
    require(config["claims"] and set(config["claims"]) <= {c["id"] for c in plan["claims"]},
            "missing or unknown claim in the observation binding")
    effective = spec.get("producerConfiguration", {})
    require(effective == config.get("producerConfiguration", {}), "the producer mode differs from its registration")
    output = {"kind": config["kind"], "job": job, "source": revision, "assessment": pair.get("assessment"),
              "mode": effective, "finishedAt": result["finishedAt"], "wallSeconds": result.get("wallSeconds"),
              "runnerCode": result["runner"].get("code"), "receiptSha256": digest(evidence.raw), "registrationSha256": digest(registration),
              "planSha256": digest((directory / "plan.json").read_bytes()), "revisions": plan["revisions"],
              "links": {"plan": directory / "plan.json", "registration": directory / "observer-inputs.json",
                        "deployment": ready_path, "setup": root / setup.directory / "result.json", "receipt": root / evidence.directory / "result.json",
                        "observer": directory / "observer" / config["observer"], "measurement": root / rel}, "sides": {}, "claims": {}}
    require(config["observer"] in spec["observerSources"], "the linked observer has no registered digest")
    for side in SIDES:
        row = measurement["sides"][side]
        require(row["revision"] == plan["revisions"][side] and row.get("stage") == "observed", f"{side} observation missing or assigned to the wrong revision")
        inventory = spec["inventory"][side]
        require(all(setup.outputs.get(inventory["path"], {}).get(k) == inventory[k] for k in ("sha256", "bytes")),
                f"{side} setup inventory differs from its collector")
        base = Path(inventory["path"]).name
        offline = next((item for item in ready["offline"]["outputs"] if item["path"] == base), None)
        require(offline and side in base.split(".")[0].split("-"), f"{side} inventory is missing or swapped")
        if config["kind"] != "dependency-origin":
            require(offline["sha256"] == inventory["sha256"], f"{side} setup and resolution archive inventories differ")
        order = [{"file": Path(e["file"]).name, "sha256": e["sha256"]} for e in spec["sides"][side]]
        require(order and row["orderedArchives"] == order, f"{side} ordered archive digests differ")
        read = row["readback"]
        if config["kind"] == "service-loader":
            require(len(order) == 1 and any(a["sha256"] == order[0]["sha256"] and a["name"] == order[0]["file"]
                    for a in offline["archives"]), f"{side} single service bundle has no original inventory entry")
            facts, summary, detail = service(read, order[0], spec["sides"][side][0], config)
        elif config["kind"] == "consumer-pom":
            entries = offline["runtime"][spec["module"]]["entries"]
            require(order == [{"file": e.get("jar") or e["file"], "sha256": e["sha256"]} for e in entries],
                    f"{side} Maven runtime differs from the original deployment")
            facts, summary, detail = pom(read, config)
            materialized = directory / "measurements" / job / f"consumer-{side}.pom"
            if materialized.is_file():
                require(digest(materialized.read_bytes()) == read["pomSha256"], f"{side} retained consumer POM differs from the original readback")
                output["links"][side + " POM"] = materialized
        elif config["kind"] == "dependency-origin":
            graph = json.loads(setup.output(inventory["path"]))
            require(order == [{"file": e["file"], "sha256": e["sha256"]} for e in graph["entries"]] and not graph["flags"],
                    f"{side} unoverridden consumer deployment differs")
            facts, summary, detail = dependency(read, order, config)
            detail["callerClassSha256"] = row.get("callerClassSha256")
        else:
            raise Problem("unsupported consumer observation kind")
        output["sides"][side] = {"facts": facts, "summary": summary, "detail": detail}
    if config["kind"] in ("service-loader", "dependency-origin"):
        callers = [output["sides"][s]["detail"].get("callerClassSha256") for s in SIDES]
        require(callers[0] and callers[0] == callers[1], "the two deployments did not execute the same consumer bytecode")
    for ident, binding in config["claims"].items():
        require(set(binding).intersection(SIDES) and set(binding) <= {"field", *SIDES}, f"{ident} lacks a registered side prediction")
        claim = next(c for c in plan["claims"] if c["id"] == ident)
        control = next((c for c in plan["claims"] if c["id"] == claim.get("control") and c["role"].lower() in ("control", "preservation")), None)
        require(control and config["claims"].get(control["id"], {}).get("field") == "control"
                and all(output["sides"][s]["facts"]["control"] is True for s in SIDES), f"{ident} needs its registered independent control on both revisions")
        verdicts = {}
        for side in SIDES:
            fact = output["sides"][side]["facts"][binding["field"]]
            verdicts[side] = ("observed only" if side not in binding else
                              "matched" if fact == binding[side] else "unexpected difference")
        output["claims"][ident] = {"control": control["id"], "field": binding["field"], "predictions": binding, "sides": verdicts}
    dest = root / rel
    if dest.exists():
        require(dest.read_bytes() == payload, "the retained consumer observation differs from its collector")
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        from immutable import publish
        publish(dest, payload)
    # A side workspace can publish before the collector head lands. Keep the exact small result record beside
    # the observation so a reader can follow the receipt immediately and again after integration.
    local_receipt = dest.with_name("collector.json")
    if local_receipt.exists() or not output["links"]["receipt"].is_file():
        from immutable import publish
        publish(local_receipt, evidence.raw)
        output["collectorPath"] = (evidence.directory / "result.json").as_posix()
        output["links"]["receipt"] = local_receipt
    return output


def bounded(root, directory, pair, plan, config, review, states):
    claims = {c["id"]: c for c in review["claims"]}
    claim = claims[config["property"]]
    control = claims[claim["control"]]
    require(control["id"] != claim["id"] and control["role"].lower() == "control",
            "missing independent JVM control for the bounded property")
    question = next(q for q in review["qualifiedQuestions"] if q["id"] == control["id"])
    require(all(question["sides"][s]["outcome"] == "matched" for s in SIDES), "the independent JVM control did not match on both sides")
    targets = {s: claim["sides"][s].get("targetQualification") or {} for s in SIDES}
    for side, target in targets.items():
        require(target.get("upstreamCommit") == plan["revisions"][side] and target.get("control") == control["id"]
                and target.get("observations") and target.get("upstreamJars") and target.get("callerSha256"),
                f"{side} lacks its revision-bound checked target or independent JVM controls")
    parent, fix = (targets[s] for s in SIDES)
    require(all(k in parent and parent[k] == fix.get(k) for k in ("bounds", "assume", "assert", "checkedEntry", "callerSha256", "jdk")),
            "target entry, assumptions, bounds, caller or JDK differ between revisions")
    require(parent.get("status") == "refuted" and parent.get("counterexamples") and parent.get("witnessReplay")
            and fix.get("status") == "established", "the expected replayed parent counterexample and landed bounded proof are incomplete")
    require(parent["job"] == fix["job"], "the bounded sides come from different qualified attempts")
    job = parent["job"]
    collector = JobOutput(root, job, states.get(job))
    require(collector.receipt["job"]["spec"].get("case") == pair["entry"], "bounded receipt belongs to another assessment")
    paths = {"plan": directory / "plan.json", "registration": directory / "caller-target.json",
             "deployment": directory / "original-deployment.json", "observer": within(root, plan["route"]["asset"]) / "target.json",
             "receipt": root / collector.directory / "result.json"}
    sides = {}
    for side, target in targets.items():
        path = within(directory, target["receipt"])
        require(collector.output(path.relative_to(root).as_posix()) == path.read_bytes(), f"{side} bounded receipt differs from its collector")
        paths[side + " target"] = path
        paths[side + " control"] = within(directory, question["sides"][side]["receipt"])
        sides[side] = {"summary": f"{target['status']} under {target['assume']}. Independent JVM control {control['id']} matched.",
                       "detail": {k: target[k] for k in ("status", "bounds", "assume", "observations", "counterexamples", "witnessReplay") if k in target}}
        if witness := target.get("counterexamples"):
            values = ", ".join(f"{arg['name']}={arg['value']}" for arg in witness[0])
            sides[side]["summary"] += f" The original JVM reproduced the witness at {values}."
    return {"kind": "bounded-change", "job": job, "source": collector.receipt["sourceCommit"], "receiptSha256": digest(collector.raw),
            "revisions": plan["revisions"], "assessment": pair.get("assessment"), "links": paths, "sides": sides,
            "domain": claim["domain"], "status": "covered", "control": control["id"],
            "summary": "The original JVM reproduced the parent counterexample. The landed bytecode satisfies the same bounded property."}


def qualify(root, directory, display, states, review):
    config = load(directory / "consumer-evidence.json")
    pair = load(directory / "comparison.json")
    from project_evidence import registered_plan
    plan = registered_plan(directory, pair)
    prefix = {"kind": config.get("kind"), "assessment": pair.get("assessment"), "revisions": plan["revisions"]}
    try:
        require(config["planSha256"] == digest((directory / "plan.json").read_bytes()), "the evidence binding names a different frozen plan")
        if config["kind"] == "bounded-change":
            record = bounded(root, directory, pair, plan, config, review, states)
        else:
            record = published(root, directory, pair, plan, config, states)
            record["status"] = "measured"
        record["links"] = {k: os.path.relpath(v, display) for k, v in record["links"].items()}
        return record
    except (Problem, job_setup.Problem, KeyError, OSError, ValueError, TypeError, ET.ParseError) as exc:
        return {**prefix, "status": "open", "firstOperation": str(exc), "job": config.get("job"),
                "links": {"plan": os.path.relpath(directory / "plan.json", display),
                          "binding": os.path.relpath(directory / "consumer-evidence.json", display)}}


def keep_attempts(root, directory, pair, review, main, states):
    """Retain an earlier collector independently of whether its observation currently qualifies."""
    path = directory / "review.json"
    if not path.is_file():
        return
    prior = load(path)
    if prior.get("assessment") != pair.get("assessment") or prior.get("planSha256") != digest((directory / "plan.json").read_bytes()):
        return
    known = {a["job"] for a in review["attempts"]}
    if main["status"] != "open":
        known.add(main["job"])
    published_jobs = {r.get("job") for r in prior.get("consumerEvidence", []) if r.get("assessment") == pair.get("assessment")}
    for old in prior.get("attempts", []):
        job = old["job"]
        if job in known or not old.get("receiptSha256") or not (old.get("consumerObservation") or job in published_jobs):
            continue
        receipt = JobOutput(root, job, states.get(job))
        require(receipt.receipt["job"]["spec"].get("case") == pair["entry"] and digest(receipt.raw) == old["receiptSha256"],
                "the collector view predates the published consumer receipt")
        row = {"job": job, "state": "collected", "status": receipt.receipt["status"], "sourceCommit": receipt.receipt["sourceCommit"],
               "finishedAt": receipt.receipt["finishedAt"], "wallSeconds": receipt.receipt.get("wallSeconds"),
               "receiptSha256": digest(receipt.raw), "consumerObservation": True}
        if main["status"] == "open" and main.get("job") == job:
            row["blocker"] = main["firstOperation"]
        review["attempts"].append(row)


def attach(root, pair, review, view):
    directory = root / folder(pair)
    if not (directory / "consumer-evidence.json").is_file():
        return
    states = {j["id"]: j.get("result") for j in view["jobs"]}
    config = load(directory / "consumer-evidence.json")
    main = qualify(root, directory, directory, states, review)
    records = [main]
    for key in config.get("relatedAssessments", []):
        other = within(directory / "assessments", key)
        if (other / "consumer-evidence.json").is_file():
            related = load(other / "comparison.json")
            require(related.get("assessment") == key and related["url"] == pair["url"] and
                    all(related[r] == pair[r] for r in ("before", "after")), "the related assessment belongs to another comparison")
            records.append(qualify(root, other, directory, states, review))
        else:
            records.append({"assessment": key, "status": "open", "firstOperation": "recover the related assessment's evidence binding", "links": {}})
    review["consumerEvidence"] = records
    keep_attempts(root, directory, pair, review, main, states)
    if main["status"] == "open":
        review["changeOutcome"] = "open"
        review["limitation"] = main["firstOperation"]
        if review["attempts"] and review["state"] in ("awaiting setup", "awaiting verification job"):
            review["state"] = "reported"
        return
    if main["kind"] == "bounded-change":
        review["changeOutcome"] = main["status"]
        return
    claims = {c["id"]: c for c in review["claims"]}
    for question in review["qualifiedQuestions"]:
        if outcome := main["claims"].get(question["id"]):
            expected = {s: {"return": outcome["predictions"][s]} for s in SIDES if s in outcome["predictions"]}
            question["expected"] = expected
            if question["role"].lower() != "control":
                question["expectedRelation"] = ("single-side prediction" if len(expected) == 1 else
                                                "predicted preservation" if expected["parent"] == expected["fix"] else "predicted difference")
            for side, verdict in outcome["sides"].items():
                question["sides"][side] = {"outcome": verdict, "receipt": main["links"]["measurement"],
                                           "observed": main["sides"][side]["facts"][outcome["field"]]}
                previous = claims[question["id"]]["sides"][side]
                if previous.get("kind") == "open":
                    claims[question["id"]]["sides"][side] = {"kind": "original consumer observation", "conclusion": verdict,
                        "receipt": main["links"]["measurement"], "observation": question["sides"][side]["observed"],
                        "earlierBlocker": previous.get("blocker")}
            question["evidenceClass"] = "original consumer observation"
            question["firstOperation"] = None
            question["verdict"] = "refuted" if "unexpected difference" in outcome["sides"].values() else "established"
    review["primaryOutcome"] = primary_outcome(review["qualifiedQuestions"], covered="covered")
    review["changeOutcome"] = "consumer observations measured"
    review["evidenceClasses"] = dict(Counter(q["evidenceClass"] for q in review["qualifiedQuestions"]))
    if not any(a["job"] == main["job"] for a in review["attempts"]):
        review["attempts"].append({"job": main["job"], "state": "collected", "status": "passed",
                                   "sourceCommit": main["source"], "receiptSha256": main["receiptSha256"],
                                   "finishedAt": main["finishedAt"], "wallSeconds": main["wallSeconds"],
                                   "consumerObservation": True, "evidence": main["links"]["measurement"], "collector": main["links"]["receipt"]})
    review["metrics"]["sideConclusions"] = dict(Counter(s["kind"] for c in claims.values() for s in c["sides"].values()))
    review["preservation"]["unexpectedDifferences"] = [c["id"] for c in claims.values()
        if any(s["conclusion"] == "unexpected difference" for s in c["sides"].values())]
    if review["metrics"].get("timeToFirstUsefulSeconds") is None and pair.get("submittedAt"):
        elapsed = (datetime.fromisoformat(main["finishedAt"]) - datetime.fromisoformat(pair["submittedAt"])).total_seconds()
        if elapsed >= 0:
            review["metrics"]["timeToFirstUsefulSeconds"] = elapsed
    if set(main["claims"]) == set(claims):
        if review["state"] in ("awaiting setup", "awaiting verification job"):
            review["state"] = "reported"
        if limitation := review.pop("setupLimitation", None):
            review["initialSetupLimitation"] = limitation


def render(records):
    if not records:
        return []
    lines = ["## Consumer observations", ""]
    for item in records:
        label = item.get("assessment") or "Original assessment"
        if item.get("kind") == "consumer-pom":
            label += " · " + ("opt-in flattening" if item.get("mode") else "default producer settings")
        lines += [f"### {label}", ""]
        if item["status"] == "open":
            lines += ["**Open.** " + item["firstOperation"], ""]
        else:
            if item.get("summary"):
                lines += [item["summary"] + " The registered domain is " + item["domain"], ""]
            for side, row in item["sides"].items():
                lines += [f"- {side.capitalize()} `{item['revisions'][side][:12]}` — {row['summary']}"]
            if item.get("claims"):
                lines += ["", "| Frozen question and observed field | Parent prediction and result | Landed prediction and result | Independent control |",
                          "|---|---|---|---|"]
                for name, row in item["claims"].items():
                    cells = []
                    for side in SIDES:
                        seen = json.dumps(item["sides"][side]["facts"][row["field"]], ensure_ascii=False)
                        prediction = row["predictions"]
                        cells.append(f"predicted `{json.dumps(prediction[side])}`, observed `{seen}` ({row['sides'][side]})"
                                     if side in prediction else f"observed `{seen}` (observation only)")
                    lines.append(f"| {name} · {row['field']} | {cells[0]} | {cells[1]} | {row['control']} |")
            lines.append("")
        lines += [" · ".join(f"[{name.capitalize()}]({path})" for name, path in item["links"].items()), ""]
    return lines


from qualifier_registry import Qualifier

QUALIFIER = Qualifier("consumer", attach, render)
