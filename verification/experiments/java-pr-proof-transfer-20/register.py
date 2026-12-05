"""Render stable pipeline manifests from the sealed author registrations and neutral input locks."""
import hashlib
import json
from pathlib import Path
import sys

import deployment as dep

HERE, ROOT = dep.HERE, dep.ROOT
REL = HERE.relative_to(ROOT)
MODULES = {1:["spring-web"],2:[],3:["."],4:["."],5:["."],6:[],7:["."],8:["."],
           9:["resilience4j-bulkhead"],10:["resilience4j-micrometer"],11:["."],12:[],
           13:["."],14:["."],15:["."],16:["agrona"],17:["api/maven-api-xml","impl/maven-xml"],
           18:["reactor-core"],19:["."],20:["guava"]}
SUPPLEMENT = {17:("8db15451ef84f01d053232c2ee0f9a9c18a101b2b24c6f1cb811896ce3bdd832","p17-maven-12237-xml-provider-closure"),
              19:("fc7d856978f311781245f15a74e5e9abb64f1c9bb93706dd56c8b5c29a0dab99","p19-h2-4572-mvstore-build")}
FIRST = {"conventional":"first/conventional/first.json","stock":"first/stock/first.json","guided":"guided/claims.json"}
CREATED = "2026-12-05T02:00:00Z"


def read(path):
    return json.loads((HERE/path).read_bytes())


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def stamp(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def author_rows(group):
    if group == "matched":
        return read("matched/matched.json")
    if group == "reproduction":
        return read("reproduction/reproduction.json")["premeasurement"]["positions"]
    return read(FIRST[group])


def registration(group, row):
    n = row["position"]
    pin = dep.INPUTS[n-1]
    name = ("M" if group == "matched" else "R" if group == "reproduction" else "P") + f"{n:02}"
    source = (f"first/{group}/callers/{name}.java" if group in ("stock","conventional") else f"{group}/{name}.java")
    if not (HERE/source).is_file():
        return None
    spec = {"schema":"java-transfer-task/v1","arm":group,"position":n,"parent":pin["parent"],"merge":pin["merge"],
            "statementSha256":stamp(row),"statement":row.get("question",row.get("requirement",row.get("statement",""))),
            "class":name,"source":source,"sourceSha256":dep.sha(HERE/source),"receipt":pin["receipt"],
            "modules":MODULES[n],"options":["-ea","-Dfile.encoding=UTF-8"],"needs":pin["job"]}
    if n in SUPPLEMENT:
        spec["receipt"], task = SUPPLEMENT[n]
        spec["needs"] = json.loads((ROOT/"verification/batches/java-pr-proof-transfer-20.json").read_bytes())["rows"][task]["current"]
    if group == "stock":
        meta = read("first/stock/manifest.json")[n-1]
        spec.update(options=meta["jvm_options"],release=meta["javac_release"])
        if meta["jbmc_property"]:
            spec["checker"] = {"property":meta["jbmc_property"],"falseControl":meta["jbmc_false_control"]}
            spec["replayArgs"] = meta["jvm_replay_args"]
        if n in (2,6):
            spec["upstreamSource"] = True
    if n == 1 and group != "stock":
        spec["options"] += ["--add-modules", "jdk.httpserver"]
    if n == 16:
        spec["options"] += ["--add-opens=java.base/jdk.internal.misc=ALL-UNNAMED","-Dagrona.disable.bounds.checks=false"]
        spec["release"] = 25
    if group == "guided" and n == 13:
        spec.update(nativeMethod="property",assume="offset <= 0",checker={"property":"P13.check:(I)V","falseControl":"P13.falseControl:(I)V"})
    if group == "matched":
        spec.update({"class":row["class"], "nativeMethod":"property","assume":row["guard"],
                     "statement":row["independent_oracle"],
                     "checker":{"property":row["class"]+".check","falseControl":row["class"]+".falseControl"}})
    if group == "reproduction":
        spec.update(options=["-ea","-Xmx256m"],statement=row["workload"])
    return spec


def manifest(group):
    jobs = []
    for row in author_rows(group):
        spec = registration(group,row)
        if not spec: continue
        n = spec["position"]
        p = HERE/"tasks"/group/f"{n:02}.json"
        write(p,spec)
        native = bool(spec.get("nativeMethod"))
        label = f"{group}-{n:02}"
        jobs.append({"row":label,"override":{
            "title": f"Java proof transfer {label} on the pinned original pair",
            "description": f"Measure the {group} caller and its registered controls at position {n}. Bind each side to its original inventory. Retain the first failed operation and both side results.",
            "case": "java-pr-proof-transfer-20", "purpose": "test", "workload":"verification" if native else "generic",
            "labels":{"capability":["original-jvm","source:provenance"]+(["jvmcontract:prove"] if native else [])},
            "requires":["java","javac","python3"]+(["jbmc"] if spec.get("checker") else [])+(["jvmcontract"] if native else []),
            "environment":{"network":"none"},"needs":[{"job":spec["needs"]}],
            "resources":{"cpus":2,"memory":"4G","duration":"12m" if spec.get("checker") else "4m"},
            "steps":[{"name":"Recover original artifacts and measure both sides","phase":"other",
                      "run":f"python3 {REL}/execute.py {p.relative_to(ROOT)} {dep.sha(p)}"}],
            "outputs":[f"{REL}/measurements/{group}/{n:02}"]}})
    doc={"schema":"itl-job-batch/v1","batch":f"java-pr-proof-transfer-20-{group}",
         "created":CREATED,"title":f"Proof transfer study {group} measurements","template":{},"rows":jobs}
    write(HERE/f"{group}.manifest.json",doc)
    print(group,len(jobs))


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        manifest(arg)
