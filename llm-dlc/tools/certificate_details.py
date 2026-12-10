"""Publish the original checked method and separately collected, bounded JVM witnesses."""
import json
from pathlib import Path
import shlex

import project_first_evidence as original
from project_consumer import SIDES, require
from project_evidence import digest, load
from project_pr import folder
from qualifier_registry import Qualifier


VERSION = "checked-method-witnesses/v1"
IMPLEMENTATION = digest(Path(__file__).read_bytes())


def bounded_witness(root, witness, rule, archives, view):
    binding = witness["collector"]
    reader, measured = original.collector(root, binding, view)
    source = reader.receipt["sourceCommit"]
    registration = witness["registration"]
    task = json.loads(original.sealed(root, registration, source))
    caller = original.sealed(root, witness["caller"], source)
    argv = shlex.split(binding["commands"][0])
    require(argv[-2:] == [registration["path"], registration["sha256"]]
            and measured["schema"] == "transfer-execution/v1"
            and measured["registrationSha256"] == registration["sha256"]
            and task["statementSha256"] == measured["statementSha256"]
            and task["sourceSha256"] == measured["sourceSha256"] == digest(caller)
            and (task["parent"], task["merge"]) == tuple(rule["revisions"][s] for s in SIDES),
            "bounded caller or its registered question differs from the producing job")
    classes = measured["callerClasses"]
    require(classes == witness["callerClasses"] and task["class"] + ".class" in classes
            and measured["compile"]["exit"] == 0 and not measured["compile"]["killed"],
            "bounded caller class bytes or compilation differ")
    observed = {}
    for side in SIDES:
        run = measured["sides"][side]
        archive_ids = [a["sha256"] for a in run["orderedArchives"]]
        require(run["revision"] == rule["revisions"][side] and run["stage"] == "measured"
                and archive_ids == witness["archives"][side] and archive_ids[0] == archives[side]
                and len(run["calls"]) == 1, f"{side} bounded witness has a different deployment or call count")
        call = run["calls"][0]
        observed[side] = call["stdout"].strip()
        require(task["class"] in call["argv"] and call["exit"] == 0 and not call["killed"]
                and observed[side] and observed[side] == witness["expected"][side],
                f"{side} bounded caller did not produce its registered readback")
    return {"job": binding["job"], "source": source, "receiptSha256": digest(reader.raw),
            "output": binding["output"], "outputSha256": binding["outputSha256"],
            "registration": registration, "caller": witness["caller"], "callerClasses": classes,
            "statement": task["statement"], "observed": observed}


def attach(root, pair, review, view):
    original.attach(root, pair, review, view)
    rules = load(root / folder(pair) / "plan.json")["firstEvidence"]["rules"]
    for rule, result in zip(rules, review["firstEvidence"]["results"], strict=True):
        if "certificateDetails" not in rule:
            continue
        registration = rule["certificateDetails"]
        require(registration["version"] == VERSION and registration["implementationSha256"] == IMPLEMENTATION
                and rule["profile"] == "nested-search/v1", "unknown checked-method witness registration")
        pins = json.loads(original.sealed(root, rule["originals"], rule["collector"]["source"]))[rule["pinKey"]]
        archives = {side: pins[side]["jarSha256"] for side in SIDES}
        witnesses = [bounded_witness(root, w, rule, archives, view) for w in registration["witnesses"]]
        require(witnesses and len({w["job"] for w in witnesses}) == len(witnesses)
                and all(w["job"] != rule["collector"]["job"] for w in witnesses), "expected independent witness receipts")
        owner = rule["method"].split(".", 1)[0]
        methods = {}
        for side, grade in result.get("sides", {}).items():
            if grade["status"] == "checked":
                # The rule checked the entire declaration table and provider identities before issuing this grade.
                method, = (m for m in rule["methods"][side] if m["method"] == rule["method"])
                methods[side] = {**method, "classSha256": rule["classes"][side][owner]["sha256"]}
        result["certificateDetails"] = {"version": VERSION, "implementationSha256": IMPLEMENTATION,
                                        "methods": methods, "witnesses": witnesses}


def render(evidence):
    lines = original.render(evidence)
    for result in (evidence or {}).get("results", []):
        if "certificateDetails" not in result:
            continue
        details = result["certificateDetails"]
        lines.extend([f"### Checked inputs for `{result['claim']}`", "",
                      f"Method rule `{result['profile']}`. Witness reader `{details['version']}`.", ""])
        for side, method in details["methods"].items():
            grade = result["sides"][side]
            lines.extend([f"- {side.capitalize()} `{method['method']}` ({method['extent']}). "
                          f"Class SHA-256 `{method['classSha256']}`. JAR SHA-256 `{grade['archiveSha256']}`. "
                          + (f"Normalized method SHA-256 `{method['normalizedCodeSha256']}`. "
                             if "normalizedCodeSha256" in method else "") + grade["domain"],
                          "  Assumptions — " + " · ".join(grade["assumptions"])])
        for witness in details["witnesses"]:
            lines.extend(["", f"Bounded JVM witness `{witness['job']}`. {witness['statement']}",
                          "", "Caller classes — " + ", ".join(f"`{name}` (`{sha}`)"
                                                              for name, sha in witness["callerClasses"].items()),
                          "", f"Collector SHA-256 `{witness['receiptSha256']}`. "
                          f"Measurement SHA-256 `{witness['outputSha256']}`.", ""])
            for side, observed in witness["observed"].items():
                lines.extend([side.capitalize(), "", *("    " + line for line in observed.splitlines()), ""])
    return lines


QUALIFIER = Qualifier(original.QUALIFIER.key, attach, render)
