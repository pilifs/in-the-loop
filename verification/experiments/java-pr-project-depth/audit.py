"""Check the campaign against its original brief, registrations, collector receipts and local review links."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import project_evidence as evidence
import project_pr

BRIEF = ROOT / "llm-dlc/loops/java-pr-project-depth-brief.md"
INDEX = BRIEF.with_name("java-pr-project-depth-brief-results.md")
SETUP = ROOT / "verification/setups/java-pr-project-depth"
BATCH = ROOT / "verification/batches/java-pr-project-depth-proofs.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def local_links(page):
    links = re.findall(r"\]\(([^)]+)\)", page.read_text())
    paths = [unquote(target.split("#", 1)[0]) for target in links if not target.startswith(("https:", "http:", "#"))]
    for path in paths:
        require((page.parent / path).is_file(), f"{page}: missing {path}")
    return len(paths)


def verify_sources(directory, pair, totals, jobs):
    handoff = evidence.load(directory / "handoff.json")
    original = handoff["originalSetup"]
    require(original["request"] == pair["setup"]["request"] and original["case"] == pair["setup"]["case"]
            and evidence.digest((ROOT / original["lock"]).read_bytes()) == original["lockSha256"],
            "the source handoff lost its original input lock")
    task = next(t for t in handoff["tasks"] if t["task"] == "source-runtime")
    consumer = evidence.JobOutput(ROOT, task["job"], jobs[task["job"]].get("result"))
    require(evidence.digest(consumer.raw) == task["jobReceiptSha256"], "supplemental consumer receipt differs")
    commit = consumer.receipt["sourceCommit"]
    prefix = "verification/experiments/java-pr-project-depth/"
    script = evidence.job_setup.shown(commit, prefix + "source_runtime.py")
    registry = evidence.job_setup.shown(commit, prefix + "source-cases.json")
    key = task["receiptKey"]
    receipt = evidence.load(ROOT / task["receipt"])
    manifest = receipt["operation"]["describes"]
    config = json.loads(registry)[pair["setup"]["case"]]
    require(not evidence.job_setup.shows_ready(receipt, key, "builds") and config == manifest["configuration"],
            "source preparation belongs to another operation")
    recipe_config = (json.dumps(config, sort_keys=True, separators=(",", ":")).encode()
                     if manifest.get("recipeDigestScope") else registry)
    require(evidence.digest(script + recipe_config) == manifest["recipeSha256"], "source recipe differs at its job revision")
    request = evidence.load(ROOT / handoff["setup"]["request"])
    case = next(c for c in request["cases"] if c["case"] == pair["setup"]["case"])
    mirror = Path(next(s["mirror"] for s in request["sources"] if s["name"] == case["source"])).expanduser()
    runtime = evidence.load(directory / "public/runtime.json")
    for output in task["outputs"]:
        build = output["contents"]
        side = build["step"]
        require(build["revision"] == case["revisions"][side], "source build belongs to another revision")
        source = build["build"]
        paths = source["sourceSha256"]
        require(set(source["selected"]) <= paths.keys(), "missing selected production source")
        for path, checksum in paths.items():
            contents = subprocess.check_output(["git", "--git-dir", str(mirror), "show", build["revision"] + ":" + path])
            require(evidence.digest(contents) == checksum, "source differs from its pinned Git blob: " + path)
        if source.get("wholeModule"):
            tracked = subprocess.check_output(["git", "--git-dir", str(mirror), "ls-tree", "-r", "--name-only",
                                               build["revision"], *source["sourceRoots"]], text=True).splitlines()
            expected = {p for p in tracked if p.endswith(".java") and not p.endswith("/module-info.java")}
            require(set(source["selected"]) == expected, "the full classpath build omitted Java sources")
            module = case["case"].rsplit("-", 1)[0]
            require(not any(jar["name"].startswith(module + "-") for jar in build["dependencies"]),
                    "a released subject JAR could provide a project class")
            for template, record in source["generated"].items():
                body = subprocess.check_output(["git", "--git-dir", str(mirror), "show", build["revision"] + ":" + template])
                for token, value in record["substitutions"].items():
                    body = body.replace(token.encode(), value.encode())
                require(evidence.digest(body) == record["javaSha256"], "generated version differs from the pinned template")
            require(all(build["jars"][0]["members"].get(name) == checksum for name, checksum in source["resources"].items()),
                    "a packaged original runtime resource differs")
        if source["sourceClosure"]:
            require(not build["dependencies"] and not source["supportCoordinates"], "the JDK-only closure acquired a dependency")
        else:
            require(bool(build["dependencies"]) and bool(source["supportCoordinates"]), "projected dependencies missing")
        order = runtime["deployments"]["pins"]["classpath"][side]
        require([runtime["sha256"][item] for item in order] == [j["sha256"] for j in build["jars"] + build["dependencies"]],
                "deployment does not follow the source-build receipt")
        totals["verifiedSourceFiles"] += len(paths)
        totals["verifiedSourceDeployments"] += 1


def audit(collector):
    cases = []
    totals = Counter()
    lock = evidence.load(SETUP / "input-lock.json")
    locked = {(e["source"], c["case"], c["as"], e["commit"])
              for e in lock["entries"] if e["kind"] == "revision" for c in e["cases"]}
    rows = evidence.load(BATCH)["rows"]
    job_view = {r["id"]: r for r in evidence.job_setup.queue_view()["jobs"]} if collector else {}
    for section in BRIEF.read_text().partition("\n## Setup record\n")[0].split("\n## ")[2:]:
        label = section.split(" · ", 1)[0]
        project, number = label.split("#")
        url = project_pr.canonical(f"https://github.com/{project}/pull/{number}")
        before, after = re.search(r"/compare/([a-f0-9]{40})\.\.\.([a-f0-9]{40})", section).groups()
        pair = project_pr.lookup(ROOT, url, after)
        name = pair["setup"]["case"]
        directory = ROOT / project_pr.folder(pair)
        plan = evidence.registered_plan(directory, pair)
        doc = evidence.load(directory / "review.json")
        require(doc["revisions"] == plan["revisions"] == {"parent": before, "fix": after}, name)
        require(all((project.split("/")[1], name, side, rev) in locked for side, rev in plan["revisions"].items()), name)
        require(doc["state"] == "reported", f"{name}: {doc['state']}")
        frozen = []
        for line in section.splitlines():
            if re.match(r"^\| \S+?#\d+\.\d+ ·", line):
                identity, domain, prediction, basis, falsifier = line[2:-2].split(" | ")
                ident, role = identity.split(" · ")
                frozen.append((ident, role, domain, prediction, basis, falsifier))
        kept = [(c["briefId"], c["role"], c["domain"], c["statement"], c["basis"], c["falsifier"])
                for c in doc["claims"] if c.get("briefId")]
        require(kept == frozen, name + ": frozen question changed or lost")
        require([r["id"] for r in plan["claims"]] == [r["id"] for r in doc["claims"]], name + ": claim lost")
        require(all(r.get("control") and r.get("falsifier") for r in doc["claims"]), name + ": missing claim scaffold")
        general, = [r for r in doc["claims"] if r["role"] == "Formal obligation"]
        require(all(s["kind"] == "open" for s in general["sides"].values()), name + ": general scope overstated")
        counts = Counter()
        for r in doc["claims"]:
            if r is general:
                continue
            cohort = "brief" if r.get("briefId") else "additional"
            status = (r.get("paired") or {}).get("status", "open")
            require(status in ("established", "refuted", "open"), f"{name}/{r['id']}: {status}")
            if status == "established":
                require(all(side["conclusion"] == "matched" for side in r["sides"].values()),
                        f"{name}/{r['id']}: an independent JVM did not confirm the qualified result")
            if status == "refuted":
                require(any(side["conclusion"] == "unexpected difference" for side in r["sides"].values()),
                        f"{name}/{r['id']}: missing independent falsifier")
            counts[cohort + "_" + status] += 1
            if "paired" in r:
                paths = [r["paired"][key] for key in ("receipt", "changePlan") if r["paired"].get(key)]
                require(bool(paths) and all((directory / p).is_file() for p in paths), name + ": missing qualification")
            totals[cohort + "SideObservations"] += sum(side["kind"] == "finite original JVM" for side in r["sides"].values())
            if r["role"] == "Control" and status == "established":
                counts["qualifiedControls"] += 1
        history = [h["job"] for h in rows.get(name, {}).get("history", [])]
        require(history == [a["job"] for a in doc["attempts"]], name + ": first or successor attempt lost")
        if not history:
            require(doc.get("setupLimitation", {}).get("receipts"), name + ": missing setup stop")
        if any(counts[k] for k in ("brief_established", "brief_refuted", "additional_established", "additional_refuted")):
            require(counts["qualifiedControls"] > 0, name + ": no independent control qualified on this deployment")
        if collector and history and plan["route"].get("setupTask") == "source-runtime":
            verify_sources(directory, pair, totals, job_view)
        for a in doc["attempts"]:
            require(a.get("status") and a.get("receiptSha256"), name + ": job receipt missing")
            totals["job_" + a["status"]] += 1
            if collector:
                original = evidence.JobOutput(ROOT, a["job"], job_view[a["job"]].get("result"))
                require(evidence.digest(original.raw) == a["receiptSha256"], name + ": result receipt changed")
                prefix = (directory.relative_to(ROOT) / "runs" / a["job"]).as_posix() + "/"
                for file, meta in original.outputs.items():
                    if not file.startswith(prefix):
                        continue
                    data = (ROOT / file).read_bytes()
                    require(len(data) == meta["bytes"] and evidence.digest(data) == meta["sha256"], file)
                    totals["filesVerified"] += 1
                    totals["bytesVerified"] += len(data)
        totals["reviewLinks"] += local_links(directory / "review.md")
        totals["cases"] += 1
        totals["casesWithQualifiedControl"] += bool(counts["qualifiedControls"])
        totals.update(counts)
        cases.append((label, directory, counts, doc))
    require(totals["cases"] == 50 and sum(v for k,v in totals.items() if k.startswith("brief_")) == 217,
            "original denominator changed")
    return totals, cases


def check_index(cases):
    published = [line for line in INDEX.read_text().splitlines() if line.startswith("| [")]
    expected = []
    for label, directory, counts, review in cases:
        link = os.path.relpath(directory / "review.md", INDEX.parent)
        values = ["/".join(str(counts[scope + "_" + status]) for status in ("established", "refuted", "open"))
                  for scope in ("brief", "additional")]
        expected.append(f"| [{label}]({link}) | {values[0]} | {values[1]} | {len(review['attempts'])} |")
    require(published == expected, "the campaign index differs from the case reviews")
    return local_links(INDEX)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector", action="store_true")
    parser.add_argument("--reopen", action="store_true", help="read each report by URL and landed revision through the public CLI")
    args = parser.parse_args()
    totals, cases = audit(args.collector)
    if args.reopen:
        def reopen(case):
            _, directory, _, review = case
            response = subprocess.check_output([sys.executable, str(ROOT / "llm-dlc/tools/brief_queue.py"),
                                                "report", review["url"], "--revision", review["revisions"]["fix"], "--json"],
                                               cwd=ROOT)
            require(response == (directory / "review.json").read_bytes(), "public report lookup changed " + review["url"])
            return 1
        with ThreadPoolExecutor(max_workers=4) as pool:
            totals["reopened"] = sum(pool.map(reopen, cases))
    if INDEX.is_file():
        totals["indexLinks"] = check_index(cases)
    print(json.dumps(dict(totals), indent=2))


if __name__ == "__main__":
    main()
