"""Measure the registered public domains. The producer reads deployed classes and the admitted input, never the scorecard."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"examples/tools"))
from targets import change_evidence, change_inventory, entry_discovery, preservation_experiment as experiment, preservation_review
from targets import public_comparison, preservation_candidates
from targets.runtime_jar import internal, parse_target

HERE = Path(__file__).resolve().parent


def prepared(case, work):
    jdk = Path.home()/".sdkman/candidates/java/17.0.21.0+9-tem"
    folder = ROOT / case["folder"]
    if "runtime" in case:
        runtime = json.loads((folder/"runtime.json").read_bytes())
        deployment = runtime["deployments"][case["runtime"]]
        cache = (Path.home()/".cache/in-the-loop"/runtime["cache"]).resolve()
        jdk = Path.home()/".sdkman/candidates/java"/runtime["jdk"]
        if experiment.file_hash(jdk/"release") != runtime["jdkReleaseSha256"]:
            raise ValueError("original JDK release has changed")
        paths = {side: [Path(x) for x in public_comparison.classpath(cache,runtime,deployment,pin,work/side).split(os.pathsep)]
                 for side,pin in (("old","parent"),("new","fix"))}
        return jdk, paths
    paths = {}
    for side, inputs in case["sources"].items():
        classes = work/side
        classes.mkdir()
        files = [p for name in inputs for p in sorted((folder/name).rglob("*.java"))] if not case.get("patch") else []
        if case.get("patch"):
            src = work/(side+"-sources")
            path = src/case["source"]
            path.parent.mkdir(parents=True)
            shutil.copyfile(ROOT/case["source"], path)
            if side=="new":
                subprocess.run(["patch","--batch","-p1","-i",folder/case["patch"]], cwd=src, check=True, stdout=subprocess.PIPE)
            files=[path]
        subprocess.run([jdk/"bin/javac","-proc:none","-J-Xmx192m","-J-XX:-UsePerfData","-d",classes,*files],check=True,timeout=30)
        paths[side]=[classes]
    return jdk,paths


def run(case, output, work):
    jdk,paths = prepared(case, work)
    graph = {s:paths[s] for s in ("old","new")}
    jdks = {s:jdk for s in graph}
    cache = work/"warm"
    entry=case["entry"]
    record = experiment.capture(graph,jdks,entry,case["domain"],cache)
    warm = experiment.capture(graph,jdks,entry,case["domain"],cache)
    if warm["launches"] or warm["measurements"]!=record["measurements"]:
        raise ValueError("warm run did not reuse the same original observations")
    hashes=record["basis"]["providers"]
    owner=internal(parse_target(entry)[0])
    views={s:experiment.public_view(graph[s],hashes[s],jdk,{owner}) for s in graph}
    launches = {s:{"production":{"jdk":record["basis"]["jdks"][s],"classpath":[{"sha256":v} for v in hashes[s]],
                                 "clientIndex":0}} for s in graph}
    inv=entry_discovery.discover(views,declared=[entry])
    # Temporary build locations have no meaning after the process exits. Keep provider position and content identity.
    for raw in inv["changedDefinitions"]:
        for side in ("old","new"):
            for origin in raw[side]:
                origin.pop("provider",None)
    for candidate in inv["candidates"]:
        for side in candidate.get("sides",{}).values():
            for origin in side.get("candidateOrigins",[]):
                origin.pop("provider",None)
    inv["scopeLimit"]="only the registered public owner was localized"
    plan={"schema":"java-change-plan/v1","change":case["title"],"executionState":"complete","launches":launches,
          "inventory":inv,"claims":[]}
    nominated = preservation_candidates.projections(record["columns"],case["projections"][0],case.get("properties"))
    actual_fields = [r["fields"] for r in nominated]
    requested_fields = [r["fields"] for r in case["projections"]]
    if actual_fields != requested_fields or any(r.get("relation","equal") != e.get("relation","equal")
                                                for r,e in zip(nominated,case["projections"],strict=True)):
        raise ValueError("the generated sibling projections differ from the independent scoring registration")
    # User-visible names are the registration's. Field selection is complete before the scoring labels are applied.
    plan["generatedProjections"] = nominated
    scored_projections=[{**r,"name":label["name"]} for r,label in zip(nominated,case["projections"],strict=True)]
    scores = experiment.attach(plan,record,scored_projections,output)
    results = [{"status":r["status"],"name":r["name"],"inputs":r["inputs"],"differences":r["differences"],
                "classification":sorted({w["classification"] for w in r["witnesses"]}), "witness":next(iter(r["witnesses"]),None)}
               for r in scores]
    if "control" in paths:
        control=experiment.capture({"old":paths["old"],"new":paths["control"]},jdks,entry,case["domain"],control_registration=record["registration"])
        checks=experiment.assess(control["columns"],control["measurements"],case["projections"],control["identity"])
        change_evidence.write_json(output/"control.json",control)
        if any(c["status"]!="established" for c in checks):
            raise ValueError("clean implementation raised a false finding")
    if case.get("corroborate"):
        # Scoring references are opened only after the producer, both JVMs and the control have finished.
        primary=plan["claims"][0]
        primary["corroboration"]=[]
        for task in case["corroborate"]:
            original=sorted((ROOT/case["folder"]/"receipts"/task).glob("*/result.json"))[-1]
            receipt=output/"receipts"/(experiment.file_hash(original)+".json")
            shutil.copyfile(original,receipt)
            proof=json.loads(receipt.read_bytes())
            primary["corroboration"].append({"name":task,"sourceClaim":proof["claim"]["id"],
                 "receipt":{"path":str(receipt.relative_to(output)),"sha256":experiment.file_hash(receipt)}})
    plan["preservation"]=preservation_review.project(plan,output)
    change_evidence.write_json(output/"plan.json",plan)
    (output/"plan.preservation.md").write_text(preservation_review.render(plan["preservation"])+"\n")
    return {"case":case["id"],"status":"measured","measurements":results,"additionalLaunches":record["launches"],
            "controlLaunches":4 if "control" in paths else 0,"warmLaunches":warm["launches"],
            "generatedCaller":record["caller"],"producer":record["registration"]["policy"]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="+")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    registrations=json.loads((HERE/"domains.json").read_bytes())
    for name in args.cases:
        case=next(c for c in registrations if c["id"]==name)
        dest=args.output/name
        dest.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="public-domain-") as work:
            try:
                result=run(case,dest,Path(work))
            except (OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
                result={"case":name,"status":"open","firstBlocker":str(error)}
        change_evidence.write_json(dest/"result.json",result)
        print(json.dumps(result,sort_keys=True))
        if result["status"]=="open":
            return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
