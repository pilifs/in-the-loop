"""Compare a fresh Log4j inventory with the saved ranking and count the same class files with javap."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "examples/tools"))
from targets import change_evidence, change_plan, upgrade_claims

PREPARED = ROOT / "lib/benchmark/organic-composition/log4j"
RANKING = ROOT / "verification/classpath-entry-discovery/log4j-first-ranking.json"
JDK = Path.home() / ".sdkman/candidates/java/21.0.13.0+9-tem"


def javap_counts(file, owner):
    listing = subprocess.check_output([JDK/"bin/javap", "-J-Xmx128m", "-p", "-s", "-c", file], text=True, timeout=20)
    counts = {}
    name = entry = None
    for line in listing.splitlines():
        if re.match(r"^  \S", line):
            header = upgrade_claims.MEMBER.fullmatch(line)
            name = header[1].split()[-1] if header else "<clinit>" if line == "  static {};" else None
            if name == owner:
                name = "<init>"
            entry = None
        elif name and line.startswith("    descriptor: "):
            entry = owner + "#" + name + line.split(": ", 1)[1]
            counts[entry] = 0
        elif entry and re.match(r"^\s*\d+:\s+[a-z]", line):
            counts[entry] += 1
    return counts


def run(work):
    path = work / "plan.json"
    change_plan.main(["application", "--before", str(PREPARED/"old/prepared.json"),
                      "--after", str(PREPARED/"new/prepared.json"), "--jdk", str(JDK),
                      "--probe-limit", "0", "--output", str(path)])
    plan = json.loads(path.read_bytes())
    saved = json.loads(RANKING.read_bytes())["inventory"]
    inventory = plan["inventory"]
    review = plan["preservation"]["bytecode"]
    historical = {m["entry"]:m for d in saved["changedDefinitions"] for m in d["selectors"]}
    saved_classes = {d["owner"]:d for d in saved["changedDefinitions"]}
    if any(inventory[k] != saved[k] for k in ("changedClasses", "classLevelCandidates", "changedResources")):
        raise ValueError("the fresh inventory differs from the archived class and resource changes")
    if (len(historical) != 6 or {m["entry"] for m in review["methods"]} != historical.keys()
            or review["unexamined"] != len(historical)):
        raise ValueError("the new localization disagrees with the archived six unchecked methods")
    counts = {"old":{}, "new":{}}
    bindings = {}
    for side in counts:
        launch = plan["launches"][side]["production"]
        bindings[side] = {"commit":launch["commit"], "jdk":launch["jdk"],
                          "classpath":[r["sha256"] for r in launch["classpath"]]}
        for definition in inventory["changedDefinitions"]:
            if not definition["selectors"]:
                continue
            origin, = [r for r in definition[side] if r["selected"]]
            original, = [r for r in saved_classes[definition["owner"]][side] if r["selected"]]
            if any(origin[k] != original[k] for k in ("classSha256", "artifactSha256", "index", "entry")):
                raise ValueError("the archived ranking selected a different class or provider")
            provider = launch["classpath"][origin["index"]]
            with zipfile.ZipFile(provider["file"]) as archive:
                data = archive.read(origin["entry"])
            if hashlib.sha256(data).hexdigest() != origin["classSha256"]:
                raise ValueError("the effective class changed before independent disassembly")
            file = work / (side + ".class")
            file.write_bytes(data)
            counts[side].update(javap_counts(file, definition["owner"].replace("/", ".")))
    methods = []
    for m in review["methods"]:
        measured = {}
        for side in counts:
            declaration = m["sides"].get(side, {})
            fingerprint = historical[m["entry"]]["sides"].get(side, {}).get("bodyDigest")
            measured[side] = counts[side].get(m["entry"])
            if fingerprint != declaration.get("bodyDigest") or measured[side] != declaration.get("instructions"):
                raise ValueError(f"{side} disassembly or archived fingerprint differs for {m['entry']}")
        methods.append({"entry":m["entry"], "change":m["change"], "role":m["role"], "instructions":measured})
    totals = {s:sum(m["instructions"][s] or 0 for m in methods) for s in counts}
    if totals != review["unexaminedBodyInstructions"]:
        raise ValueError("the public report disagrees with the independently disassembled bodies")
    old_entries = {c["entry"] for c in saved["candidates"]}
    fresh_entries = {c["entry"] for c in inventory["candidates"]}
    return {"archivedRanking":str(RANKING.relative_to(ROOT)), "archivedSha256":hashlib.sha256(RANKING.read_bytes()).hexdigest(),
            "deployments":bindings, "unit":"decoded JVM instructions in localized methods without a tied check",
            "status":review["status"], "unexaminedBodyInstructions":totals, "methods":methods,
            "effectiveChangedClasses":review["changedClasses"], "classLevelUncertainty":review["uncertainClasses"],
            "changedResources":review["changedResources"], "archivedRankedEntries":saved["candidateCount"],
            "freshRankedEntries":inventory["candidateCount"], "addedCandidates":sorted(fresh_entries-old_entries),
            "removedCandidates":sorted(old_entries-fresh_entries)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="log4j-method-sizes-") as tmp:
        change_evidence.write_json(args.output, run(Path(tmp)))
