"""Reopen the commissioning setup, the original JARs and their named JUnit reports."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "jobs")]
import classpath
from project_evidence import JobOutput
import project_first_evidence


def digest(data):
    return sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reports(folder):
    rows, names, skips, counts = [], set(), Counter(), Counter()
    for path in sorted(folder.rglob("TEST-*.xml")):
        raw = path.read_bytes()
        suite = ElementTree.fromstring(raw)
        nodes = list(suite.iter("testcase"))
        require(nodes, f"empty JUnit report {path.name}")
        totals = Counter()
        for case in nodes:
            name = case.attrib["classname"] + "#" + case.attrib["name"]
            names.add(name)
            skipped = case.find("skipped")
            if skipped is not None:
                reason = (skipped.get("message") or skipped.text or "no reason in XML").strip()
                skips[(name, reason.splitlines()[0] if reason else "no reason in XML")] += 1
                totals["skipped"] += 1
            else:
                totals["executed"] += 1
            totals["failures"] += int(case.find("failure") is not None)
            totals["errors"] += int(case.find("error") is not None)
        counts.update(totals)
        rows.append({"path": path.relative_to(folder).as_posix(), "sha256": digest(raw),
                     "suite": suite.attrib["name"], "counts": dict(totals)})
    require(rows, f"no named JUnit reports under {folder}")
    return {"files": rows, **{k: counts[k] for k in ("executed", "skipped", "failures", "errors")},
            "skips": [{"test": n, "reason": r, "occurrences": count} for (n, r), count in sorted(skips.items())]}, names


def output(reader, name):
    path, = [p for p in reader.outputs if Path(p).name == name]
    return json.loads(reader.output(path)), {"path": path, "sha256": reader.outputs[path]["sha256"]}


def job_record(job):
    reader = JobOutput(ROOT, job)
    result = reader.receipt
    require(result["status"] == "passed", f"setup job {job}: {result['status']}")
    timing = result["timing"]
    return {"job": job, "collector": (reader.directory / "result.json").as_posix(),
            "sha256": digest(reader.raw), "source": result["sourceCommit"], "attempt": result["attempt"]["id"],
            "elapsedSeconds": timing["elapsed"]["seconds"], "stepSeconds": timing["requestedSteps"]["seconds"],
            "cpuSeconds": timing["cpuSeconds"], "queueWaitSeconds": timing["queueWait"]["seconds"]}


def side_inputs(row, side, receipt, reader, prepared, cp):
    tests, test_ref = output(reader, f"tests-{side}.json")
    inventory, inventory_ref = output(reader, f"artifacts-{side}.json")
    require(tests["revision"] == inventory["revision"] == row["pins"][side], f"{row['case']} {side}: revision")
    actual, names = reports(prepared / "reports" / side)
    summary = {k: tests[k] for k in ("tests", "skipped", "failures", "errors", "reports")}
    resolution = {item["path"]: item["sha256"] for item in receipt["offline"]["outputs"]}
    require(resolution[f"tests-{side}.json"] == digest((prepared / f"tests-{side}.json").read_bytes()),
            f"{row['case']} {side}: resolution's test-summary digest")
    order = cp["sides"][side]
    own = order[0]
    jar = prepared / "artifacts" / own["file"]
    archive, = [a for a in inventory["jars"] if a["name"] == jar.name]
    require(digest(jar.read_bytes()) == own["sha256"] == archive["sha256"], f"wrong archive {jar.name}")
    classes = {}
    with ZipFile(jar) as original:
        for name in row["preparedClasses"]:
            member = name.replace(".", "/") + ".class"
            value = digest(original.read(member))
            require(value == archive["members"][member], f"{side}: {name} differs from its setup inventory")
            classes[name] = value
    for entry in order[1:]:
        data = Path(receipt["bundle"]["path"]) / entry["bundle"] if "bundle" in entry else prepared / "artifacts" / entry["file"]
        require(digest(data.read_bytes()) == entry["sha256"], f"{side}: wrong classpath entry {entry['file']}")
    return {"jdk": tests["decisions"]["buildOn"], "jdks": tests["decisions"]["jdks"],
            "classpath": [{"file": e["file"], "sha256": e["sha256"]} for e in order],
            "preparedProviderClasses": classes, "inventory": inventory_ref, "testSummary": test_ref,
            "templateCounts": summary, "namedXml": actual, "parentDisposition": tests["decisions"].get("parentSide")}, names


def case_inputs(row):
    receipt = classpath.receipt_at(row["readiness"])
    offline = receipt["offline"]
    require(receipt["state"] == "ready" and offline["network"]["enforced"], f"{row['case']}: unverified setup")
    prepared = Path(offline["log"]).parent / f"out-{offline['round']}"
    reader = JobOutput(ROOT, row["taskJob"])
    cp = classpath.written(receipt, row["module"])
    require(not cp["exceptions"], f"{row['case']}: undeclared classpath override")
    sides, names = {}, {}
    for side in ("parent", "fix"):
        sides[side], names[side] = side_inputs(row, side, receipt, reader, prepared, cp)
    expected = offline["evidence"]
    for fact, key in (("executed", "executed"), ("skipped", "skipped"), ("failures", "failed"), ("errors", "errors")):
        require(sum(s["namedXml"][fact] for s in sides.values()) == expected[key], f"{row['case']}: XML {fact}")
    transplant, transplant_ref = output(reader, "tests-transplant.json")
    return {"case": row["case"], "revisions": row["pins"], "readiness": receipt["key"],
            "receiptSha256": digest((ROOT / "verification/readiness/receipts" / (receipt["key"] + ".json")).read_bytes()),
            "bundle": receipt["bundle"]["digest"], "resolutionJob": receipt["resolvedBy"]["job"], "taskJob": row["taskJob"],
            "sandbox": offline["network"]["how"], "recipe": [s["run"] for s in offline["steps"]],
            "sides": sides, "namedOnlyOnFix": sorted(names["fix"] - names["parent"]),
            "namedOnlyOnParent": sorted(names["parent"] - names["fix"]),
            "fixedTestsOnParent": {**transplant_ref, **{k: transplant[k] for k in
                ("tests", "skipped", "errors", "failures", "failing", "buildExit", "verdict")}}}


def guava_archive(row):
    review = ROOT / row["priorReview"]
    plan = json.loads(review.with_name("plan.json").read_bytes())
    rule, = plan["firstEvidence"]["rules"]
    binding = rule["collector"]
    view = {"jobs": [{"id": binding["job"], "result": {"where": "collected"}}]}
    reader, measurement = project_first_evidence.collector(ROOT, binding, view)
    sides = project_first_evidence.bytecode(ROOT, rule, measurement, reader.receipt)
    published, = json.loads(review.read_bytes())["firstEvidence"]["results"]
    require(sides == published["sides"] and all(s["status"] == "checked" for s in sides.values()),
            "the original rule does not reproduce its retained per-side grades")
    return {"job": binding["job"], "receiptSha256": digest(reader.raw), "output": binding["output"],
            "outputSha256": binding["outputSha256"], "source": binding["source"], "checker": rule["checker"],
            "method": rule["method"], "guard": rule["guard"], "callerSha256": rule["callerSha256"],
            "assumptions": rule["assumptions"], "originalSides": sides,
            "scalarControl": measurement["originals"]["fix"]["result"]["falseCertificates"]["scalarSearch"]}


def audit():
    intake = json.loads((HERE / "intake.json").read_bytes())
    for pin in intake["files"]:
        require(digest((ROOT / pin["path"]).read_bytes()) == pin["sha256"], f"changed input {pin['path']}")
    require(project_first_evidence.IMPLEMENTATION == intake["product"]["qualifierSha256"], "changed qualifier")
    data = []
    for row in intake["cases"]:
        parent, fix = row["pins"]["parent"], row["pins"]["fix"]
        header = subprocess.check_output(["git", "--git-dir", Path(row["mirror"]).expanduser(), "cat-file", "-p", fix])
        first = next(line.split()[1].decode() for line in header.split(b"\n\n", 1)[0].splitlines() if line.startswith(b"parent "))
        require(first == parent == row["resolver"]["before"] and fix == row["resolver"]["after"], f"{row['case']}: wrong pair")
        data.append(case_inputs(row))
    jobs = [job_record(job) for job in intake["familyJobs"]]
    archived, = [row for row in intake["cases"] if row["role"] == "archive-only"]
    return {"schema": "first-attempt-hardening-setup-audit/v1", "familyJobs": jobs,
            "cases": data, "guavaArchive": guava_archive(archived)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="save the first audit before opening the round")
    args = parser.parse_args()
    result = audit()
    target = HERE / "setup-audit.json"
    if args.write:
        with target.open("x") as stream:
            stream.write(json.dumps(result, indent=2) + "\n")
    else:
        require(json.loads(target.read_bytes()) == result, "saved audit differs from the retained inputs")
    print(f"{len(result['cases'])} original pairs, {len(result['familyJobs'])} family jobs, original JARs and named XML verified")
