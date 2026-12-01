"""Verify the ten original comparisons, claim histories and collector outputs for the November intake."""
import argparse
import ast
from collections import Counter
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import project_evidence as evidence
import project_pr

NAME = "java-pr-intake-2026-11-30"
BRIEF = ROOT / "llm-dlc/loops" / (NAME + "-brief.md")
INDEX = BRIEF.with_name(NAME + "-brief-results.md")
SETUP = ROOT / "verification/setups" / NAME


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def links(page):
    targets = re.findall(r"\[[^\]]+\]\(([^)]+)\)", page.read_text())
    local = [ref.split("#", 1)[0] for ref in targets if "://" not in ref and not ref.startswith("#")]
    for ref in local:
        require((page.parent / ref).is_file(), f"{page}: missing {ref}")
    return len(local)


def check_resources(directory, task, inputs, totals):
    mirror = Path.home() / ".cache/in-the-loop/git-mirrors/kafka.git"
    for output in task["outputs"]:
        inv = output["contents"]
        for path, sha in inv.get("gitResources", {}).items():
            git = subprocess.check_output(["git", "-C", mirror, "show", inv["revision"] + ":" + path])
            require(evidence.digest(git) == sha, path)
            found = []
            for entry in inputs["files"][inv["step"]]:
                with zipfile.ZipFile(Path(entry["source"]).expanduser()) as jar:
                    if path in jar.namelist():
                        found.append(jar.read(path))
            require(found == [git], f"{directory}: resource {path} is missing, different or shadowed")
            totals["originalGitResources"] += 1


def check_gradle_registration(directory, handoff, task, inputs, totals):
    path = directory / "runtime-binding.json"
    if not path.is_file():
        return
    first = evidence.load(path)
    original = next(t for t in handoff["tasks"] if t["task"] == "caller-runtime")
    require(first["consumer"]["receiptSha256"] == original["jobReceiptSha256"], str(path))
    require(task["task"] == "retained-runtime" and first["retainedRuntime"]["key"] == task["receiptKey"], str(path))
    tests = next(t for t in handoff["tasks"] if t["task"] == "landed-tests")
    original_receipt = evidence.load(ROOT / tests["receipt"])
    store = Path.home() / ".cache/in-the-loop/readiness/work"
    upstream = next(store.glob(tests["receiptKey"][:16] + "-*")) / ("out-" + str(original_receipt["offline"]["round"]))
    for side, facts in first["sides"].items():
        source = next(o for o in original["outputs"] if o["contents"]["step"] == side)
        kept = next(o for o in task["outputs"] if o["contents"]["step"] == side)
        require(source["sha256"] == facts["consumerManifestSha256"] and
                kept["sha256"] == facts["offlineManifestSha256"], "wrong archive inventory")
        require(all(r["offlineSha256"] != r["consumerSha256"] for r in facts["mismatches"]), "missing first mismatch")
        by_name = {Path(r["path"]).name: r["sha256"] for r in inputs["files"][side]}
        for r in facts["mismatches"]:
            require(by_name[r["jar"]] == r["offlineSha256"], "executed archive differs from the retained original")
        for record in facts["upstreamModuleComparison"]:
            filename = record["jar"]
            actual = next(Path(r["source"]).expanduser() for r in inputs["files"][side] if Path(r["path"]).name == filename)
            for archive, expected in ((upstream / "artifacts" / side / filename, record["upstreamOfflineSha256"]),
                                      (actual, record["exportOfflineSha256"])):
                require(evidence.digest(archive.read_bytes()) == expected, "original module archive differs")
                with zipfile.ZipFile(archive) as jar:
                    entries = sorted((i.filename, evidence.digest(jar.read(i))) for i in jar.infolist())
                require(len(entries) == record["matchingMembers"] and
                        evidence.digest(json.dumps(entries, separators=(",", ":")).encode()) == record["memberListSha256"],
                        "production class or resource differs across original module builds")
        totals["upstreamArchiveComparisons"] += len(facts["upstreamModuleComparison"])
        totals["matchingUpstreamJarMembers"] += sum(r["matchingMembers"] for r in facts["upstreamModuleComparison"])


def check_target_qualification(directory, plan, handoff, attempts, side, prior, totals):
    from project_review import Problem
    from project_caller_qualification import qualify

    target = prior["targetQualification"]
    attempt = next(a for a in attempts if a["job"] == target["job"])
    raw = evidence.load(directory / attempt["evidence"])
    row = next(r for r in raw["rows"] if r["side"] == side)
    before = {k: v for k,v in prior.items() if k != "targetQualification"}
    before["formalConclusion"] = "open"
    def read(plan=plan, handoff=handoff, row=row):
        return qualify(ROOT, directory, row, plan, handoff, raw, attempt, attempts, before)
    require(read() == prior, "a reopened target did not reproduce its side of the review")
    totals["qualifiedTargetSides"] += 1
    totals["independentTargetReadbacks"] += target["observations"]
    narrower = deepcopy(plan)
    narrower["route"]["formalAttempt"]["assume"] = "links == 0"
    other_control = deepcopy(plan)
    next(c for c in other_control["claims"] if c["id"] == row["claim"])["control"] = "q2"
    substituted = deepcopy(handoff)
    task = next(t for t in substituted["tasks"] if t["task"] == plan["route"]["setupTask"])
    for output in task["outputs"]:
        if output["contents"]["step"] == side:
            for jar in output["contents"]["jars"]:
                jar["sha256"] = "0" * 64
    for change, why in (({"plan": narrower}, "property or bounds"), ({"plan": other_control}, "registered scope"),
                        ({"handoff": substituted}, "original library bytes"),
                        ({"row": {**row, "callerSha256": "0" * 64}}, "caller or original library bytes")):
        try:
            read(**change)
        except Problem as error:
            require(why in str(error), "negative control stopped at another check: " + str(error))
        else:
            raise ValueError("qualified substituted evidence: " + why)
        totals["rejectedTargetSubstitutions"] += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector", action="store_true", help="check original output digests and the retained deployment archives")
    parser.add_argument("--reopen", action="store_true", help="retrieve each saved review through the public revision lookup")
    options = parser.parse_args()
    lock = evidence.load(SETUP / "input-lock.json")
    locked = {(e["source"], c["case"], c["as"], e["commit"]) for e in lock["entries"]
              if e["kind"] == "revision" for c in e["cases"]}
    batch = evidence.load(ROOT / "verification/batches" / (NAME + "-proofs.json"))["rows"]
    jobs = {j["id"]: j for j in evidence.job_setup.queue_view()["jobs"]} if options.collector else {}
    totals = Counter()
    index_rows = [] if not INDEX.is_file() else [line for line in INDEX.read_text().splitlines() if line.startswith("| [")]
    expected_index = []
    for section in BRIEF.read_text().split("\n## Setup record\n")[0].split("\n## ")[2:]:
        project, n = section.split(" · ", 1)[0].split("#")
        before, after = re.search(r"/compare/([0-9a-f]{40})\.\.\.([0-9a-f]{40})", section).groups()
        pair = project_pr.lookup(ROOT, f"https://github.com/{project}/pull/{n}", after)
        d = ROOT / project_pr.folder(pair)
        name = pair["setup"]["case"]
        doc, plan, hand = [evidence.load(d / f) for f in ("review.json", "plan.json", "handoff.json")]
        notes = doc["evidenceNotes"]
        require(notes["sha256"] == evidence.digest((d / notes["path"]).read_bytes()), name + ": supporting evidence changed")
        totals["supportingLinks"] += links(d / notes["path"])
        require(doc["state"] == "reported" and doc["revisions"] == plan["revisions"] == hand["revisions"] ==
                {"parent": before, "fix": after}, name + ": original revisions or publication state")
        require(all((project.split("/")[1], name, side, rev) in locked for side, rev in doc["revisions"].items()), name)
        expected = re.findall(r"^\| (\S+#\d+\.\d+) · ([^|]+?) \|", section, re.M)
        claims = doc["claims"]
        require([(r["briefId"], r["role"]) for r in claims if "briefId" in r] == expected, name + ": question was lost")
        require(all(r.get("domain") and r.get("control") and r.get("falsifier") and r.get("basis") for r in claims), name)
        require(all(s["kind"] == "open" for s in next(r for r in claims if r["id"] == "general")["sides"].values()), name)
        controls = []
        for r in claims:
            if r["id"] == "general":
                continue
            status = r.get("paired", {}).get("status", "open")
            totals[("original_" if r.get("briefId") else "additional_") + status] += 1
            if status == "established":
                require(all(s["conclusion"] == "matched" for s in r["sides"].values()), name + "/" + r["id"])
                require((d / r["paired"]["receipt"]).is_file(), name + ": qualification receipt")
                if r["role"] == "Control":
                    controls.append(r)
            totals["observedSides"] += sum("observation" in s for s in r["sides"].values())
        require(controls, name + ": no independent control qualified")
        require(any(c["expected"]["parent"] == c["expected"]["fix"] for c in controls), name + ": no unchanged control")
        history = [h["job"] for h in batch[name]["history"]]
        require(history == [a["job"] for a in doc["attempts"]], name + ": first attempt missing")
        totals["currentPassed"] += doc["attempts"][-1].get("status") == "passed"
        for a in doc["attempts"]:
            totals["attempt_" + a["status"]] += 1
            if options.collector:
                source = evidence.JobOutput(ROOT, a["job"], jobs[a["job"]].get("result"))
                require(evidence.digest(source.raw) == a["receiptSha256"], a["job"])
                run = d / "runs" / a["job"]
                revision = source.receipt["sourceCommit"]
                if not (run / "execution.json").is_file():
                    require(a["status"] == "failed" and not source.outputs, "missing collected execution")
                    anch = evidence.job_setup.shown(revision, (d.relative_to(ROOT) / "caller-target.json").as_posix())
                    require(anch and evidence.digest(anch) in source.receipt["steps"][0]["run"],
                            "pre-execution stop lacks a frozen target registration")
                    for file, key in (("plan.json","planSha256"), ("handoff.json","handoffSha256")):
                        require(evidence.digest(evidence.job_setup.shown(revision, (d.relative_to(ROOT) / file).as_posix()))
                                == json.loads(anch)[key], "pre-execution registration differs from its job source")
                    totals["registrationsAtJobRevision"] += 1
                    totals["preExecutionStops"] += 1
                    continue
                execution = evidence.load(run / "execution.json")
                for file, seal_name in (("plan.json", "planSha256"), ("handoff.json", "handoffSha256")):
                    frozen = evidence.job_setup.shown(revision, (d.relative_to(ROOT) / file).as_posix())
                    require(frozen is not None and evidence.digest(frozen) == execution[seal_name], "registration was not frozen at the job revision")
                if execution.get("observations"):
                    seen = evidence.load(run / execution["observations"])
                    for file, checksum in {"comparison.json": seen["comparisonSha256"], **seen["inputs"]}.items():
                        frozen = evidence.job_setup.shown(revision, (d.relative_to(ROOT) / "public" / file).as_posix())
                        require(frozen is not None and evidence.digest(frozen) == checksum, "original caller or question changed")
                totals["registrationsAtJobRevision"] += 1
                if name == "guava-8919" and a["job"] == history[0]:
                    partial = evidence.load(d / "first-jvm-readbacks.json")
                    step = source.receipt["steps"][0]
                    require(partial["jobReceiptSha256"] == a["receiptSha256"] and
                            partial["log"]["sha256"] == step["log"]["sha256"], "partial trace belongs to another job")
                    saved = []
                    for line in step["tail"]:
                        match = re.fullmatch(r"pins (parent|fix) (q[0-9]+) (\{.+\})", line)
                        if match:
                            saved.append({"side": match[1], "question": match[2], "outcome": ast.literal_eval(match[3])})
                    require(saved == partial["observations"] and len(saved) == 4, "first JVM readbacks differ")
                    totals["partialFirstReadbacks"] = len(saved)
                prefix = (d.relative_to(ROOT) / "runs" / a["job"]).as_posix() + "/"
                for path, seal in source.outputs.items():
                    if path.startswith(prefix):
                        data = (ROOT / path).read_bytes()
                        require(len(data) == seal["bytes"] and evidence.digest(data) == seal["sha256"], path)
                        totals["outputFiles"] += 1
                        totals["outputBytes"] += len(data)
        if options.collector:
            task = next(t for t in hand["tasks"] if t["task"] == plan["route"]["setupTask"])
            inputs = evidence.load(d / "public/inputs.json")
            supporting = set()
            for prepared in hand["tasks"]:
                receipt = evidence.load(ROOT / prepared["receipt"])
                require(not evidence.job_setup.shows_ready(receipt, prepared["receiptKey"], prepared["level"]), name)
                supporting.update((Path(r["path"]).name, r["sha256"]) for r in receipt["bundle"]["files"])
            for side, order in inputs["files"].items():
                inv = next(o["contents"] for o in task["outputs"] if o["contents"]["step"] == side)
                side_evidence = supporting | {(r["name"], r["sha256"]) for r in inv["jars"] + inv.get("dependencies", [])}
                for entry in order:
                    require((Path(entry["path"]).name, entry["sha256"]) in side_evidence,
                            "archive has no matching setup or dependency receipt: " + entry["path"])
                    with Path(entry["source"]).expanduser().open("rb") as stream:
                        require(hashlib.file_digest(stream, "sha256").hexdigest() == entry["sha256"], name + "/" + entry["path"])
                    totals["verifiedClasspathEntries"] += 1
            check_resources(d, task, inputs, totals)
            check_gradle_registration(d, hand, task, inputs, totals)
            if name == "guava-8921":
                exact = evidence.load(ROOT / hand["lock"])
                jdk = next(j for j in exact["entries"] if j["id"] == hand["jdk"]["id"])
                require(jdk["release"]["JAVA_RUNTIME_VERSION"] == "17.0.10+7" and
                        jdk["tree"]["sha256"] == hand["jdk"]["treeSha256"], "wrong observation runtime")
                require(hand["originalSetup"]["lockSha256"] == evidence.digest((SETUP / "input-lock.json").read_bytes()),
                        "lost the upstream build lock")
                formal = next(r for r in claims if r["id"] == "bounded-chains")
                for alias, side in formal["sides"].items():
                    physical = evidence.load(d / side["receipt"])
                    require([x["args"] for x in physical["jvmReadbacks"]] == plan["route"]["formalAttempt"]["replay"]["inputs"]
                            and all(x["value"] is True for x in physical["jvmReadbacks"]), "native replay control missing")
                    command = physical["argv"]
                    predicate = plan["route"]["formalAttempt"]
                    require(command[1:3] == ["prove", predicate["entry"]] and command[command.index("--assume") + 1] == predicate["assume"]
                            and command[command.index("--assert") + 1] == predicate["assert"]
                            and command[command.index("--gaps") + 1] == "strict", "native statement differs")
                    totals["nativeReplayInputs"] += len(physical["jvmReadbacks"])
                    totals["nativeReceipts"] += 1
                    if side.get("targetQualification"):
                        check_target_qualification(d, plan, hand, doc["attempts"], alias, side, totals)
        if options.reopen:
            fresh = subprocess.check_output([sys.executable, str(ROOT / "llm-dlc/tools/brief_queue.py"), "report",
                                             pair["url"], "--revision", after, "--json"], cwd=ROOT)
            require(fresh == (d / "review.json").read_bytes(), name + ": reopened report changed")
            totals["reopened"] += 1
        totals["comparisons"] += 1
        totals["reviewLinks"] += links(d / "review.md")
        cohorts = ([r for r in claims if r.get("briefId")], [r for r in claims if not r.get("briefId") and r["id"] != "general"])
        columns = []
        for cohort in cohorts:
            states = Counter(r.get("paired", {}).get("status", "open") for r in cohort)
            columns.append(" / ".join(str(states[key]) for key in ("established", "refuted", "open")))
        ref = os.path.relpath(d / "review.md", INDEX.parent)
        expected_index.append(f"| [{project}#{n}]({ref}) | {columns[0]} | {columns[1]} | {len(history)} |")
    require(totals["comparisons"] == len(batch) == 10 and sum(v for k, v in totals.items() if k.startswith("original_")) == 47,
            "campaign denominator changed")
    if INDEX.is_file():
        require(index_rows == expected_index, "campaign table differs from its per-comparison reviews")
        totals["indexLinks"] += links(INDEX)
    print(json.dumps(dict(totals), indent=2))


if __name__ == "__main__":
    main()
