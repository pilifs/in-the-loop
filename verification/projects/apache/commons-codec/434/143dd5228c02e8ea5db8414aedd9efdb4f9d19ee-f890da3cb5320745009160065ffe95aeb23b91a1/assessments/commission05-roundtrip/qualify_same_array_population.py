"""Reopen the original selector receipt and challenge its population in private copies."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parent
REL = CASE.relative_to(ROOT)
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
from assessment_evidence import original_bytes
from project_evidence import digest, load, write
from project_selector_domain import attach
from review_preparation import reading

SIDES = ("parent", "fix")


def checked(condition, reason):
    if not condition:
        raise ValueError(reason)


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def parent_digit(n):
    return 1 - n if n < 2 else n


def authenticate(repo, binding, first):
    receipt = original_bytes(repo, binding["collectorCommit"], Path(binding["receipt"]))
    checked(digest(receipt) == binding["receiptSha256"], "The original collector receipt differs.")
    doc = json.loads(receipt)
    checked(doc["id"] == binding["job"] and doc["sourceCommit"] == binding["source"]
            and doc["status"] == "passed" and doc["fulfillment"]["state"] == "fulfilled",
            "The collector did not fulfill this registered measurement.")
    measured = {r["path"]: r for r in doc["outputs"]}
    observed_hashes = {}
    for name, expected in binding["outputs"].items():
        data = Path(name).read_bytes()
        checked(measured[name]["sha256"] == digest(data) == expected and len(data) == measured[name]["bytes"],
                f"The collector output differs at {name}.")
        observed_hashes[name] = expected
    input_hashes = {}
    for pin in first["inputs"] + [first["launcher"]]:
        path = Path(pin["path"])
        checked(digest(path.read_bytes()) == pin["sha256"]
                and digest(original_bytes(repo, binding["source"], path)) == pin["sha256"],
                f"The producing source or its checked input differs at {path}.")
        input_hashes[str(path)] = pin["sha256"]
    run = CASE / "runs" / binding["job"]
    obs = load(run / "observations.json")
    runtime = load(run / "runtime.json")
    deployment = obs["deployments"]["pins"]
    checked(obs["comparisonSha256"] == input_hashes[str(REL / "public/comparison.json")]
            and obs["runtimeSha256"] == input_hashes[str(REL / "public/runtime.json")]
            and obs["launcherSha256"] == first["launcher"]["sha256"],
            "The deployed registration or runtime differs from the source.")
    for name, sha in obs["inputs"].items():
        checked(input_hashes[str(REL / "public" / name)] == sha, f"The JVM caller source differs at {name}.")
    handoff = load(CASE / "handoff.json")
    setup = load(Path(handoff["tasks"][0]["receipt"]))
    offline = setup["offline"]
    archives = Path(offline["log"]).parent / f"out-{offline['round']}" / "artifacts"
    by_side = {}
    for side in SIDES:
        frozen = first["classDigests"][side]
        classes = deployment.get("callerClassesBySide", {}).get(side, deployment["callerClasses"])
        checked(classes == frozen["classes"] and load(run / f"native-{side}.json")["callerClassSha256"] == frozen["strict"],
                f"The {side} caller class identities differ.")
        by_side[side] = {"caller": classes, "loaded": frozen["prepared"], "boundHistories": 0}
        order = runtime["deployments"]["pins"]["classpath"][side]
        checked(len(order) == 1, f"Unexpected original classpath for {side}.")
        jar = archives / order[0]
        checked(digest(jar.read_bytes()) == runtime["sha256"][order[0]], f"The {side} original JAR differs.")
        with zipfile.ZipFile(jar) as original:
            for name in runtime["deployments"]["pins"]["providers"]:
                entry = name.replace(".", "/") + ".class"
                checked(digest(original.read(entry)) == frozen["prepared"][name], f"The original {side} {entry} differs.")
        for row in deployment["observations"]:
            if row["side"] != side:
                continue
            entries = row.get("classBindings", {})
            checked(not row.get("bindingBlocker") and {c: b["sha256"] for c, b in entries.items()} == frozen["prepared"],
                    f"The {side} class bindings differ at {row['id']}.")
            for cls, index in runtime["deployments"]["pins"]["providers"].items():
                checked(entries[cls]["classpathEntry"] == runtime["deployments"]["pins"]["classpath"][side][index],
                        f"The original defining JAR differs for {side} {row['id']} {cls}.")
            by_side[side]["boundHistories"] += 1
    return receipt, {"source": binding["source"], "collectorCommit": binding["collectorCommit"],
                     "receiptSha256": digest(receipt), "outputs": observed_hashes, "inputs": input_hashes,
                     "classes": by_side, "jarSha256": runtime["sha256"]}


def tuples_and_selectors(out, observations, plan):
    wire = "1023456789ABCDEF"
    domain = plan["finiteDomains"][0]
    registered = {h["selector"]: h["question"] for h in domain["histories"]}
    claims = {q["id"]: q for q in plan["claims"]}
    summary = {}
    for side in SIDES:
        rows = {r["id"]: r["outcome"] for r in observations["deployments"]["pins"]["observations"] if r["side"] == side}
        actual = rows["RT.keys"]["return"]
        path = out / f"{side}-same-array.tsv"
        path.write_bytes(actual.encode("ascii"))
        measured = actual.splitlines()
        checked(actual.endswith("\n") and len(measured) == len(registered) == 256, f"Incomplete {side} tuples.")
        kept, changed, rejected, wrong_wire, wrong_tuple, disagreement = [], [], [], [], [], []
        for u, line in enumerate(measured):
            key, text, value = line.split("\t")
            checked(key == str(u), f"Missing, reordered or duplicate {side} tuple at {u}.")
            high, low = divmod(u, 16)
            spelling = wire[high] + wire[low]
            expected = str(16 * parent_digit(high) + parent_digit(low) if side == "parent" else u)
            if text != spelling:
                wrong_wire.append(u)
            if value == str(u):
                kept.append(u)
            elif value.isdecimal():
                changed.append(u)
            else:
                rejected.append(u)
            if text != spelling or value != expected:
                wrong_tuple.append({"input": u, "expected": [spelling, expected], "observed": [text, value]})
            predicate = {"return": str(text == spelling and value == str(u)).lower()}
            if rows[registered[u]] != predicate:
                disagreement.append(u)
        summary[side] = {"rows": len(measured), "transcript": path.name, "sha256": digest(path.read_bytes()),
                         "matchRegisteredText": rows["RT.keys"] == claims["RT.keys"]["expected"][side],
                         "correctWire": 256 - len(wrong_wire), "recovered": len(kept),
                         "changed": len(changed), "rejected": len(rejected), "changedKeys": changed,
                         "rejectedKeys": rejected, "wireMismatches": wrong_wire, "tupleMismatches": wrong_tuple,
                         "selectorDisagreements": disagreement}
    write(out / "same-array-readbacks.json", summary)
    return summary


def variant(rows, names, mode):
    if mode == "empty":
        return [r for r in rows if r["id"] not in names]
    if mode == "without-landing":
        return [r for r in rows if r["side"] != "fix"]
    if mode == "duplicate-254":
        replacement = next(r for r in rows if r["id"] == "RT.u254" and r["side"] == "fix")
        return [copy.deepcopy(replacement) if (r["side"], r["id"]) == ("fix", "RT.u255") else r for r in rows]
    return rows


def grade(stage, repo, pair, baseline, job):
    report = copy.deepcopy(baseline)
    with reading(stage, ROOT, repository=repo):
        attach(stage, pair, report, {"jobs": [{"id": job, "result": {"where": "collected"}}]})
    result = report["finiteDomains"][0]
    q = next(q for q in report["qualifiedQuestions"] if q["id"] == result["claim"])
    return {"aggregate": q["verdict"], "firstOperation": result["firstOperation"],
            "sides": {s: {k: v for k, v in result["sides"][s].items() if k in
                           ("status", "count", "property", "firstOperation")} for s in SIDES}}


def main():
    binding = load(CASE / "same-array-collector.json")
    first = load(CASE / "first-attempt.json")
    repo = Path(os.environ["VERIFY_RUNNER_ROOT"])
    job = binding["job"]
    receipt, before = authenticate(repo, binding, first)
    pair = load(CASE / "comparison.json")
    plan = load(CASE / "plan.json")
    baseline = load(CASE / "review.json")
    checked(baseline["state"] == "reported" and baseline["planSha256"] == binding["planSha256"],
            "The ordinary publication did not qualify this plan revision.")
    domain = plan["finiteDomains"][0]
    names = {row["question"] for row in domain["histories"]}
    observed = REL / "runs" / job / "observations.json"
    runtime = observed.with_name("runtime.json")
    raw = observed.read_bytes()
    out = CASE / "runs" / os.environ["VERIFY_JOB_ID"]
    out.mkdir(parents=True, exist_ok=False)
    counts = tuples_and_selectors(out, json.loads(raw), plan)
    cases = {}
    for mode in ("intact", "empty", "without-landing", "duplicate-254"):
        with tempfile.TemporaryDirectory(prefix=mode + "-", dir=out) as private:
            stage = Path(private)
            put(stage / REL / "plan.json", (CASE / "plan.json").read_bytes())
            put(stage / binding["receipt"], receipt)
            put(stage / runtime, runtime.read_bytes())
            data = json.loads(raw)
            deploy = data["deployments"][domain["deployment"]]
            rows = variant(deploy["observations"], names, mode)
            deploy["observations"] = rows
            candidate = raw if mode == "intact" else (json.dumps(data, indent=2) + "\n").encode()
            put(stage / observed, candidate)
            integrity = grade(stage, repo, pair, baseline, job)
            local_receipt = stage / binding["receipt"]
            if mode != "intact":
                # Exercise coverage with the same ordinary reader after the separate outer integrity refusal.
                # Only this private receipt describes the modified byte count and digest.
                copy_receipt = json.loads(receipt)
                output = next(r for r in copy_receipt["outputs"] if r["path"] == str(observed))
                output.update(bytes=len(candidate), sha256=digest(candidate))
                write(local_receipt, copy_receipt)
            population = grade(stage, repo, pair, baseline, job)
            cases[mode] = {"outputSha256": digest(candidate), "privateReceiptSha256": digest(local_receipt.read_bytes()),
                           "selectors": {s: sum(r["side"] == s and r["id"] in names for r in rows) for s in SIDES},
                           "controls": {s: sum(r["side"] == s and r["id"] == domain["control"] for r in rows) for s in SIDES},
                           "originalReceiptGrade": integrity, "populationGrade": population}
    _, after = authenticate(repo, binding, first)
    write(out / "selector-coverage.json", {"claim": domain["claim"], "guard": domain["guard"], "control": domain["control"],
          "qualifier": "project_selector_domain.attach -> population -> census",
          "qualifierSha256": digest((ROOT / "llm-dlc/tools/project_selector_domain.py").read_bytes()),
          "sourceJob": job, "authenticatedBefore": before, "authenticatedAfter": after,
          "originalsMatchAfterControls": before == after, "cases": cases})
    checked(before == after and cases["intact"]["populationGrade"]["aggregate"] == "established",
            "The original receipt changed or did not qualify.")
    for name, statuses in (("empty", ("incomplete", "incomplete")), ("without-landing", ("complete", "incomplete")),
                           ("duplicate-254", ("complete", "incomplete"))):
        row = cases[name]["populationGrade"]
        checked(cases[name]["originalReceiptGrade"]["aggregate"] == row["aggregate"] == "open"
                and tuple(row["sides"][s]["status"] for s in SIDES) == statuses,
                f"The private {name} population received an unexpected grade.")
    checked(all(v["matchRegisteredText"] and not v["tupleMismatches"] and not v["selectorDisagreements"]
                for v in counts.values()), "The keyed tuples or selector results differ from the registration.")


if __name__ == "__main__":
    main()
