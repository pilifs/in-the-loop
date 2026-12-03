"""Reopen this calibration's revision-bound reports, collector outputs and original registrations."""
import argparse
import base64
from collections import Counter
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import project_evidence as evidence
import project_pr
import project_review
import project_routing

NAME = "guided-java-pr-calibration-10"
SETUP = ROOT / "verification/setups" / NAME
SUBMISSION = ROOT / "verification/project-submissions/4cd76e22eda8e2bd837b5ea1c6b1feb856b39587b9e664db32af4a40855c6f73/bf0e74bf90b964a16a30234757da0fbfefe0e7b885abe7f66704462422f98d2b.json"
PAGE = ROOT / "llm-dlc/loops" / (NAME + "-brief-results.md")
read = evidence.load


def check(condition, message):
    if not condition:
        raise ValueError(message)


def path_in_repo(path):
    return Path(path).relative_to(ROOT).as_posix()


def link(page, dest):
    return os.path.relpath(dest, page.parent)


def keep(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        check(path.read_bytes() == data, f"retained evidence differs at {path}")
    else:
        path.write_bytes(data)


def source_bytes(revision, path):
    data = evidence.job_setup.shown(revision, path_in_repo(path))
    check(data is not None, f"missing registered source {path} at {revision}")
    return data


def task_history(case, batch, row, states):
    location = ROOT / "verification/batches" / (batch + ".json")
    if not location.is_file():
        return []
    history = []
    for item in read(location)["rows"].get(row, {}).get("history", []):
        ident = item["job"]
        state = states.get(ident, {})
        result = state.get("result") or {}
        output = {"job":ident, "state":state.get("state","unknown"),"why":state.get("why","")}
        if result and result.get("where") not in ("staged","staged-elsewhere"):
            job = evidence.JobOutput(ROOT, ident, result)
            receipt = job.receipt
            output.update(status=receipt["status"], fulfillment=(receipt.get("fulfillment") or {}).get("state"),
                          seconds=(receipt.get("usage") or {}).get("wallSeconds"),sha256=evidence.digest(job.raw),
                          source=receipt["sourceCommit"],receipt=path_in_repo(ROOT/job.directory/"result.json"),
                          collectorCommit=job.commit,attention=receipt.get("attention",[]))
        history.append(output)
    return history


def project_job(attempt, states):
    return evidence.JobOutput(ROOT, attempt["job"], states[attempt["job"]]["result"])


def judged(row, verdict, readback, remaining, *, finite=0, strict=(), pair=False):
    row.update(outcome=verdict, readback=readback,remaining=remaining,finiteQuestions=finite,
               strictSides=list(strict),strictPair=pair)


def upstream(row, directory, setup, states, name):
    task=next(t for t in setup["ready"] if t["case"]==row["id"] and t["task"]=="landed-tests")
    jobid=task["job"]["id"]
    job=evidence.JobOutput(ROOT,jobid,(states.get(jobid) or {}).get("result"))
    check(job.receipt["status"]=="passed","the upstream setup did not pass")
    scope={}
    for step in ("parent","fix","transplant"):
        side="parent" if step=="transplant" else step
        path=next(n for n in job.outputs if n.endswith("/tests-"+step+".json"))
        data=job.output(path)
        findings=json.loads(data)
        check(findings["revision"]==row["revisions"][side] and findings["landedClasses"]==[name]
              and findings["step"]==step and findings["reports"]==1 and findings["skipped"]==0,
              "upstream run does not match the selected pin and suite")
        item=next(s for s in job.receipt["steps"] if s["name"]==step)
        loc=job.directory/item["log"]["path"]
        log=job.read(loc)
        check(log is not None and evidence.digest(log)==item["log"]["sha256"],"upstream log digest mismatch")
        scope[step]={"tests":findings["tests"],"failures":findings["failures"],"errors":findings["errors"],
                     "failedMethods":findings["failing"],"revision":findings["revision"],
                     "output":path,"sha256":evidence.digest(data),"log":str(loc),"logSha256":evidence.digest(log)}
        if step=="transplant":
            if row["id"]=="arrow-java-1459":
                values=re.findall(r"AvaticaParameterBinderTest\.(\w+):\d+ expected: <0> but was: <(\d+)>",log.decode())
                scope[step]["outstandingBytes"]={m:int(n) for m,n in values}
            else:
                scope[step]["originalException"]="java.lang.NullPointerException" if b"java.lang.NullPointerException" in log else None
    row["reusedUpstream"]={"job":jobid,"receipt":str(job.directory/"result.json"),"sha256":evidence.digest(job.raw),"runs":scope}
    return scope


def collector_file(attempt,states,suffix):
    job=project_job(attempt, states)
    names=[p for p in job.outputs if p.endswith(suffix)]
    if not names:
        return None
    check(len(names)==1, "ambiguous collector output "+suffix)
    name=names[0]
    return name,job.output(name)


def case_measurement(row, folder, states):
    records=[]
    for attempt in row["jobs"]:
        if not attempt.get("source"):
            continue
        name=path_in_repo(folder)+"/measurements/"+attempt["job"]+"/result.json"
        job=project_job(attempt,states)
        if name not in job.outputs:
            continue
        data=job.output(name)
        m=json.loads(data)
        spec=source_bytes(attempt["source"],folder/"observer-inputs.json")
        locked=json.loads(spec)
        check(m["registrationSha256"]==evidence.digest(spec) and m["job"]==attempt["job"] and
              m["revisions"]==row["revisions"]==locked["revisions"], "wrong observer registration")
        check(locked["runnerSha256"]==evidence.digest(source_bytes(attempt["source"],HERE/"measure.py")),
              "different observer runner")
        for f,digest in locked["observerSources"].items():
            check(evidence.digest(source_bytes(attempt["source"],folder/"observer"/f))==digest,"different observer source")
        for side,side_result in m["sides"].items():
            check(side_result["revision"]==row["revisions"][side],"measured a different revision")
            order=side_result.get("orderedArchives")
            expected=[{"file":Path(e["file"]).name,"sha256":e["sha256"]} for e in locked["sides"][side]]
            if order is not None:check(order==expected,"measured different original archives")
        keep(ROOT/name,data); row["evidence"].append(name)
        records.append((attempt,m))
    return records[-1][1] if records else {}


def fixture_outputs(row,folder,states,suffixes):
    attempts=row["jobs"]
    for attempt in reversed(attempts):
        if attempt.get("status")!="passed" or attempt.get("fulfillment")!="fulfilled":continue
        returned={}
        for suffix in suffixes:
            found=collector_file(attempt,states,"/"+suffix)
            if not found:break
            name,data=found
            dest=folder/"measurements"/attempt["job"]/suffix
            keep(dest,data);row["evidence"].append(path_in_repo(dest))
            returned[suffix]=json.loads(data)
        if len(returned)==len(suffixes):return returned
    return {}


def finite_claims(review):
    return {c["id"]:{s:v["observation"] for s,v in c["sides"].items() if v["kind"]=="finite original JVM" and "observation" in v}
            for c in review["claims"]}


def positive(values, ident):
    return set(values.get(ident,{}))=={"parent","fix"}


def sqlite_readback(text):
    prefix,wire=text.rsplit("|db=",1)
    data=base64.b64decode(wire,validate=True)
    db=sqlite3.connect(":memory:")
    try:
        db.deserialize(data)
        db.execute("pragma query_only=on")
        found=db.execute("select id,v is null,typeof(v),length(v),hex(v) from sample order by id").fetchall()
    finally:
        db.close()
    fields=dict(s.split("=",1) for s in prefix.split("|"))
    actual=",".join(":".join("NULL" if v is None else str(v) for v in record) for record in found)
    check(fields["rows"]==actual,"independent reopened SQLite database differs from JVM readback")
    return {**fields,"databaseSha256":evidence.digest(data),"rows":found}


def public_result(row,folder,review):
    vals=finite_claims(review)
    row["finiteQuestions"]=sum(positive(vals,k) for k in vals)
    for claim in review["claims"]:
        for side in claim["sides"].values():
            if side.get("receipt"):row["evidence"].append(path_in_repo(folder/side["receipt"]))
    n=row["position"]
    if n==2 and all(positive(vals,k) for k in ("negative","mirror","integer")):
        expected={str(k):int(Fraction(1-2**k,2**k)) for k in range(55,63)}
        number=lambda s:{k:int(v) for k,v in (pair.split("=") for pair in s.split(","))}
        actual={s:number(vals["negative"][s]["return"]) for s in ("parent","fix")}
        good=all(number(vals["mirror"][s]["return"])==expected and vals["integer"][s]["return"]=="-1" for s in actual)
        check(all(set(x)==set(expected) for x in actual.values()),"exponent coverage differs")
        row["fractions"]={"oracle":expected,"observed":actual,"controls":good}
        formal=next(q for q in review["claims"] if q["id"]=="formal")
        row["formal"]={s:{"status":v.get("formalConclusion","open"),
                           "stop":(v.get("targetQualification") or {}).get("firstOperation") or
                                   (v.get("checkerBlocker") if not v.get("targetQualification") else None),
                           "receipt":(v.get("targetQualification") or {}).get("receipt",v.get("receipt"))} for s,v in formal["sides"].items()}
        strict=tuple(s for s,v in formal["sides"].items() if v.get("targetQualification",{}).get("status")=="established")
        parent_misses=[k for k,v in actual["parent"].items() if v!=expected[k]]
        landed_ok=actual["fix"]==expected
        if good:
            judged(row,"covered" if landed_ok and parent_misses else "partial",
                   f"Exhaustive original JVM over eight fractions. Parent mismatches {len(parent_misses)}/8; landed matches {sum(actual['fix'][k]==v for k,v in expected.items())}/8. Both controls passed.",
                   "The full DD domain and saturation are open. "+(row["formal"]["fix"]["stop"] or "The strict conclusion has its own receipt."),
                   finite=3,strict=strict,pair=len(strict)==2)
    elif n==3 and positive(vals,"legacy") and positive(vals,"factory"):
        raw=read(folder/next(q["sides"]["fix"]["receipt"] for q in review["claims"] if q["id"]=="legacy"))
        deployment=raw["deployments"]["pins"]
        cls=deployment["callerClasses"]["calibration/client/LegacyField.class"]
        check("callerClassesBySide" not in deployment and read(folder/"public/runtime.json")["deployments"]["pins"].get("compileAgainst")=="fix","client was not compiled once against landed")
        row["externalClientSha256"]=cls
        if all(vals["factory"][s]=={"return":"factory|2"} for s in ("parent","fix")) and vals["legacy"]["parent"].get("throws")=="java.lang.IllegalAccessError" and vals["legacy"]["fix"].get("return")=="legacy|2":
            judged(row,"covered","The same external client raised IllegalAccessError on parent and read legacy|2 on landed. The original public factory returned factory|2 on both.","One external binary client and one metadata type. Fresh source compatibility is separate.",finite=2)
    elif n==4 and all(positive(vals,k) for k in ("nulls","nonnull")):
        tables={s:{k:sqlite_readback(vals[k][s]["return"]) for k in ("nulls","nonnull")} for s in ("parent","fix")}
        row["durableRows"]=tables
        ctl=[(3,0,"blob",0,""),(4,0,"blob",2,"1234")]
        good=all(tables[s]["nonnull"]["rows"]==ctl for s in tables)
        ok=(tables["parent"]["nulls"]["rows"]==[(1,0,"blob",0,""),*ctl] and
            tables["fix"]["nulls"]["rows"]==[(1,1,"null",None,""),(2,1,"null",None,""),*ctl] and
            "2:bind-java.lang.NullPointerException" in tables["parent"]["nulls"]["bind"] and
            all("5:bind-java.sql.SQLException" in tables[s]["nulls"]["bind"] for s in tables))
        if good and ok:
            judged(row,"covered","Closed and independently reopened both databases. At lengths zero and one the parent stored an empty BLOB and rejected the second bind; landed committed two SQL NULLs. Both retained the empty and nonempty BLOB controls and rejected negative length.","Only the binary InputStream setter on the recorded platform and native versions.",finite=2)

def supplemental(row, folder, states, setup):
    n=row["position"]
    if n==5:
        files=fixture_outputs(row,folder,states,["producer.json"])
        if files:
            producer=files["producer.json"]
            decoded={k:base64.b64decode(v,validate=True) for k,v in producer["bytes"].items()}
            check(decoded["concatenated.avro"]==decoded["record-7.avro"]+decoded["record-42.avro"] and
                  decoded["unframed.avro"]==bytes([195,1]) and producer["decoded"]==[7,42],"Avro wire controls differ")
            schema=json.loads(decoded["writer.avsc"])
            check(schema["fields"][0]["name"]=="count" and json.loads(decoded["reader.avsc"])["fields"][0]["aliases"]==["count"],"different Avro schema")
            for value in (7,42):
                data=decoded[f"record-{value}.avro"]
                check(data[:2]==bytes([195,1]) and data[2:10]==int(producer["writerFingerprint"],16).to_bytes(8,"little")
                      and data[10:]==bytes([2*value]),"independent Avro header or primitive encoding differs")
            output_dir = (ROOT / row["evidence"][-1]).parent
            for name, raw in decoded.items():
                keep(output_dir/name, raw)
                row["evidence"].append(path_in_repo(output_dir/name))
            row["producer"]={k:v for k,v in producer.items() if k!="bytes"}
            row["readback"]="Apache Avro independently produced and decoded two records, verified the writer fingerprint under the reader alias, and distinguished unframed −98. Both original Jackson runtime matrices remain unmeasured."
        row["remaining"]="The 3.4.0-SNAPSHOT build parent is absent, exact-source javac lacks Jackson core, and neither 3.4 release matched. Parent opt-in is unavailable in source. Default and landed opt-in behavior require original decoder artifacts."
    elif n==6:
        runs=upstream(row,folder,setup,states,"org.apache.arrow.driver.jdbc.utils.AvaticaParameterBinderTest")
        amounts=runs["transplant"]["outstandingBytes"]
        check(runs["fix"]["tests"]==5 and not runs["fix"]["failures"] and not runs["fix"]["errors"]
              and amounts.get("testFailedSetRowCountReleasesBoundValues")==512 and amounts.get("testFailedSetParametersReleasesBoundValues")==49156,
              "upstream Arrow evidence changed")
        measured=case_measurement(row,folder,states)
        detail=""
        if measured:
            control={}
            for side,v in measured["sides"].items():
                readback=v.get("readback",{})
                values=dict(readback.get("rows",[]))
                control[side]=values
            row["successfulHandoff"]=control
            if len(control)==2 and all(v.get("value")=="observed" and v.get("rows")=="1" and v.get("before")==v.get("afterClose")=="0" and int(v.get("liveBytes","0"))>0 for v in control.values()):
                detail=" The independent successful handoff retained the value on both pins and returned both allocators to baseline after close."
                row["finiteQuestions"]=1
        judged(row,"partial","The retained failed-handoff tests passed on landed. On parent the two assertions observed 512 and 49,156 bytes outstanding."+detail,
               "The upstream rejecting-statement case reads the root allocator after its statement scope. Its pre-teardown child-allocator observation remains open.",finite=row["finiteQuestions"])
    elif n==7:
        runs=upstream(row,folder,setup,states,"io.grpc.internal.RetriableStreamTest")
        check(runs["fix"]["tests"]==60 and runs["fix"]["failures"]==runs["fix"]["errors"]==0 and
              runs["parent"]["tests"]==57 and runs["transplant"]["failures"]==3 and runs["transplant"]["originalException"]=="java.lang.NullPointerException","upstream gRPC evidence changed")
        judged(row,"partial","All 60 landed recorder tests passed. Three named transplanted histories stopped on the parent at a NullPointerException. Landed assertions establish empty fixture membership, no new substream and one terminal close in those histories.",
               "The parent stopped before its final readbacks. The fixture checks final membership and callback counts. The full ordered event transcript, production channel termination and unrestricted scheduling remain open.")
    elif n==8:
        data=case_measurement(row,folder,states)
        if not data:return
        results={}
        delta="org.apache.spark.sql.delta.sources.DeltaDataSource"
        for side,r in data["sides"].items():
            if r["stage"]!="observed":continue
            readback=r["readback"]
            declared=[v.split("#",1)[0].strip() for v in readback["descriptor"].splitlines()]
            declared=list(dict.fromkeys(v for v in declared if v))
            check(declared==[v[1] for v in readback["rows"] if v[0]=="declared"],"Java and packaged service descriptor differ")
            check(len(r["orderedArchives"])==1 and r["orderedArchives"][0]["file"]==readback["bundle"],"loose provider in baseline")
            check(readback["descriptorSha256"]==hashlib.sha256(readback["descriptor"].encode()).hexdigest(),"different descriptor bytes")
            descriptor = folder/"measurements"/data["job"]/("providers-"+side+".txt")
            keep(descriptor, readback["descriptor"].encode())
            row["evidence"].append(path_in_repo(descriptor))
            selected={v[1]:v[2:] for v in readback["rows"] if v[0]=="selected"}
            enumerated={v[1]:v[2] for v in readback["rows"] if v[0]=="enumerated"}
            stops=[v for v in readback["rows"] if v[0].endswith("stop")]
            results[side]={"declared":declared,"selected":selected,"enumerated":enumerated,"stops":stops,"bundle":readback["bundle"]}
        row["services"]=results
        if set(results)=={"parent","fix"}:
            a,b=results["parent"],results["fix"]
            packaged=delta not in a["declared"] and delta in b["declared"]
            common={t for t in set(a["selected"]) & set(b["selected"]) if t!=delta and len(a["selected"][t])==len(b["selected"][t])==2 and
                    a["selected"][t][0]==b["selected"][t][0] and all(t in x["enumerated"] and x["selected"][t][1]==x["bundle"] for x in (a,b))}
            runtime=b["selected"].get(delta)==["delta",b["bundle"]] and b["enumerated"].get(delta)==b["bundle"]
            full=packaged and runtime and bool(common)
            judged(row,"covered" if full else "partial",f"The original bundled descriptors declare Delta on parent={delta in a['declared']} and landed={delta in b['declared']}. Landed selection with bundle origin={runtime}. Common selected controls={', '.join(sorted(common)) or 'none'}.",
                   "The loader held only the original bundle and the JDK. Cloud conversion and unrelated filesystem providers remain open." if full else "The physical descriptor and the loader are separate. The first unavailable provider or missing unchanged control is recorded in the per-side receipt.",finite=1 if full else 0)
    elif n==9:
        m=case_measurement(row,folder,states)
        if not m:return
        observed={}
        for side,r in m["sides"].items():
            if r["stage"]!="observed":continue
            data=r["readback"]
            if "emittedPom" in data:
                raw=base64.b64decode(data["emittedPom"],validate=True)
                check(evidence.digest(raw)==data["pomSha256"],"incorrect emitted POM digest")
                xml=ET.fromstring(raw)
                ids=[n.text for n in xml.findall("{*}profiles/{*}profile/{*}id")]
                check(ids==[p["id"] for p in data["serialized"]["profiles"]],"profile identities differ from emitted bytes")
                emitted = folder/"measurements"/m["job"]/("consumer-"+side+".pom")
                keep(emitted, raw)
                row["evidence"].append(path_in_repo(emitted))
            observed[side]={k:v for k,v in data.items() if k!="emittedPom"}
        row["maven"]=observed
        serialized={s:v["serialized"] for s,v in observed.items() if v.get("serialized")}
        if serialized:
            both=set(serialized)=={"parent","fix"}
            older={s:v.get("consumer",{}).get("sentinels") for s,v in observed.items()}
            control=all(v.get("control",{}).get("sentinels")==["unconditional"] for v in observed.values())
            default_equal = both and observed["parent"]["pomSha256"] == observed["fix"]["pomSha256"]
            detail = ("With default settings both revisions emitted the same POM, retaining the plain, nonmatching and JDK-gated profiles. Maven 3 resolved only the gated and unconditional sentinels on both."
                      if default_equal and all(x == ["gated", "unconditional"] for x in older.values()) else
                      "The default-mode serialization and resolved sentinels are recorded separately for each pin.")
            judged(row,"partial",detail,"The changed non-POM transformation requires explicit flattening. Maintainer intent for the nonmatching profile remains unresolved.",finite=int(both and control))
        else:
            row["readback"]="Both Maven interpretations were registered. "+ "; ".join(s+" "+v.get("firstFailedOperation","lacks independently emitted XML") for s,v in observed.items())+"."
            row["remaining"]="An emitted consumer POM and independently resolved sentinels are required. Inspect the first failed Maven operation and its diagnostic in the receipt."
    elif n==10:
        data=fixture_outputs(row,folder,states,["fixture-parent.json","fixture-fix.json"])
        if not data:return
        trials={}
        for side in ("parent","fix"):
            recording=data["fixture-"+side+".json"]
            check(recording["revision"]==row["revisions"][side] and recording["task"]==":inspectInput","incorrect fixture scope")
            fs={e["trial"]:e for e in recording["trials"]}
            check(fs["warm"]["members"]["Demo.class"]==fs["timestamp"]["members"]["Demo.class"] and
                  fs["warm"]["members"]["org/gradle/build-receipt.properties"]!=fs["timestamp"]["members"]["org/gradle/build-receipt.properties"]
                  and fs["timestamp"]["members"]==fs["relocation"]["members"] and fs["relocation"]["members"]["Demo.class"]!=fs["class-member"]["members"]["Demo.class"],
                  "fixture variants differ in the wrong members")
            for e in fs.values():
                if e["outcome"]=="FROM-CACHE":
                    parent=fs[e["producer"]]
                    check(e["cleanOutputs"] and parent["key"]==e["key"] and parent["outputSha256"]==e["outputSha256"] and parent["stored"],"unbound cache hit")
            check(fs["class-member"]["outcome"]=="EXECUTED" and fs["class-member"]["key"]!=fs["relocation"]["key"],"class-member must-miss control failed")
            trials[side]={k:v["outcome"] for k,v in fs.items()}
        row["cacheTrials"]=trials
        judged(row,"partial","Fixture timestamp trial: parent "+trials["parent"]["timestamp"]+", landed "+trials["fix"]["timestamp"]+". Both inspected class changes executed. Cache hits and present-output skips have distinct receipts.","The pinned nightly required by both original architecture tasks remains unavailable through the Maven-layout door.")

INTERVENTIONS = [
    ("The source classifier completed the review from the Git trees.","Keep the Javadoc link-only regression and its nearby unchanged contract."),
    ("Wrote one caller and an exact rational oracle. Reused the original core build.","Retain explicit exact fractions as a control for future numeric narrowing reviews."),
    ("Compiled the external client once against landed and initialized the real string-plugin factory.","A binary-compatibility regression should check identical caller class bytes and distinguish access errors from a failed factory."),
    ("Added a separate read-only database process and retained the database image in the observation.","Require an independent post-close query whenever immediate null or empty values are ambiguous."),
    ("Reopened both withheld original build routes and release matches. Requested only the independent Apache Avro writer.","Register producer and consumer separately when one side of a wire comparison cannot be prepared."),
    ("Reused the original upstream tests and registered an ordinary successful statement handoff.","Record allocator identity, exact observation time and a positive value read before teardown."),
    ("Reopened the collected upstream test outcomes. Preserved the original assertion boundary.","Keep an upstream test’s actual assertions and first failing operation separate from any production lifecycle invariant."),
    ("Recovered both archived inventories, selected the bundled classifier and excluded the loose Delta dependency.","For changes to shade transformers, identify the runtime service consumer and run a loose-provider masking control independently."),
    ("Recorded the competing description and implementation predictions. Added a local artifact-reading Maven plugin and sentinel dependencies.","For consumer-POM changes, inspect serialization and downstream resolution separately. Preserve conflicting intent."),
    ("Reopened the withheld Ivy baseline. Registered a smaller real Gradle cache experiment.","Require clean outputs, an earlier cache producer, a class-member miss and a separate relocation trial.")
]


def maven_flattened(row, folder, view, states, setup):
    assessment = folder / "assessments/flatten-1"
    if not (assessment / "plan.json").is_file():
        return
    second = {**row, "evidence":[], "finiteQuestions":0,
              "jobs":task_history(row["id"], NAME+"-observers", "maven-12744-flatten", states),
              "first":path_in_repo(assessment/"first-assessment.md"), "position":9}
    second.pop("maven", None)
    judged(second,"open","The explicitly flattened consumer POM awaits its original producer and independent reader.",
           "Check the three emitted profiles and the dependencies actually resolved by the older consumer.")
    supplemental(second, assessment, states, setup)
    row["jobs"].extend(second["jobs"])
    row["evidence"].extend(second["evidence"])
    if observed := second.get("maven"):
        public = {}
        for side, data in observed.items():
            if not (serialized := data.get("serialized")):
                continue
            profiles = {p["id"]:p for p in serialized["profiles"]}
            public[side] = {"descriptionRetention": "nonmatch" in profiles,
                            "implementationRemoval": "nonmatch" not in profiles,
                            "directDependencies": serialized["dependencies"], "profiles": profiles,
                            "mixedKeepsJdk": profiles.get("mixed", {}).get("jdk")=="[21,22)",
                            "resolved":data.get("consumer",{}).get("sentinels"),
                            "positiveControl":data.get("control",{}).get("sentinels")==["unconditional"]}
        row["flattenEnabled"] = public
        if set(public)=={"parent","fix"}:
            a,b=public["parent"],public["fix"]
            def disposition(key): return "retains" if key["descriptionRetention"] else "drops"
            detail=(f"With flattening enabled, parent {disposition(a)} the nonmatch and landed {disposition(b)} it. "
                    f"The landed mixed profile keeps its JDK condition={b['mixedKeepsJdk']}. Maven 3 resolved "
                    +", ".join(b["resolved"] or [])+" on landed.")
            passed=all(x["positiveControl"] and x["resolved"] is not None for x in (a,b))
            remaining="The maintainer must decide whether nonmatching profiles should survive publication. The downstream runtime was JDK 21."
            judged(second,"covered" if passed else "partial",detail,remaining,finite=int(passed))
            judged(row,"covered" if passed else "partial",row["readback"]+" "+detail,remaining,
                   finite=row["finiteQuestions"]+int(passed))
    second["officialReview"] = path_in_repo(assessment/"review.md")
    case_page(second,assessment)
    project_review.publish(ROOT,read(assessment/"comparison.json"),view)
    row["evidence"].append(path_in_repo(assessment/"evidence-notes.md"))


def form_row(i,pin,position,cold,design,view,states,setup):
    folder=ROOT/position["case"]
    pair=read(folder/"comparison.json")
    check(position["position"] == i == cold["position"] == design["position"]
          and pair["url"] == position["url"] == cold["url"] == pin["url"]
          and (pin["before"], pin["after"]) == (pair["before"], pair["after"])
          and read(folder/"routing.json") == cold["routing"]
          and project_routing.digest(cold["routing"]) == pair["routingSha256"] == cold["routingSha256"],
          "position, revision or source classification differs")
    review=project_review.publish(ROOT,pair,view)
    first=folder/("review.md" if i==1 else "first-assessment.md")
    check(first.is_file(),"first assessment missing")
    subjects=[{k:v[k] for k in ("subject","consumer","question","method","decision")} for v in cold["routing"]["rows"]]
    row={"position":i,"id":design["id"],"url":pin["url"],"revisions":review["revisions"],"first":path_in_repo(first),
         "officialReview":path_in_repo(folder/"review.md"),"plan":path_in_repo(folder/"plan.json"),
         "initialRoute":cold["routing"]["decision"],"firstSubjects":subjects,"guidedRegistration":design,
         "firstAssistance":INTERVENTIONS[i-1][0],"suggestedRefinement":INTERVENTIONS[i-1][1],
         "firstSetupRequest":pair.get("setup"),"evidence":[],"jobs":[],"strictSides":[],"strictPair":False}
    judged(row,"open","No qualified original readback has been collected.","The first required operation is recorded in the registration.")
    if i==1:
        check(review["state"]=="reported" and review["metrics"]["behavioralClaims"]==review["metrics"]["proofAdmissions"]==review["metrics"]["newSetupTasks"]==0,"source-only case incurred work")
        judged(row,"scope","The only changed blob is OptionBuilder.java. Its Javadoc hyperlink and displayed URL changed. The adjacent contract and Java declarations are unchanged.","The external website's availability is outside this source disposition.")
        row["evidence"]=[path_in_repo(folder/"routing.json"),path_in_repo(folder/"handoff.json")]
    elif 2<=i<=4:
        row["jobs"]=task_history(row["id"],NAME+"-callers",row["id"],states)
        public_result(row,folder,review)
    else:
        if i in (6,8,9):
            row["jobs"]=task_history(row["id"],NAME+"-observers",row["id"],states)
        elif i in (5,10):
            task="independent-avro-writer" if i==5 else "normalization-fixture"
            row["jobs"]=task_history(row["id"],NAME,row["id"]+"-"+task,states)
        supplemental(row,folder,states,setup)
        if i==9:
            maven_flattened(row,folder,view,states,setup)
    row["evidence"]=list(dict.fromkeys(row["evidence"]))
    if row.get("reusedUpstream"):row["evidence"].append(row["reusedUpstream"]["receipt"])
    if row["jobs"]:
        latest=row["jobs"][-1]
        if row["outcome"]=="open" and latest.get("status") not in ("passed",None):
            row["firstJobStop"]={"job":latest["job"],"status":latest["status"],"attention":latest.get("attention",[])}
        if not latest.get("status"):
            row["pending"]=latest["job"]
    return row,folder,pair


def case_page(row,folder):
    page=folder/"evidence-notes.md"
    lines=["# "+row["id"]+" calibration review","",f"**{row['outcome'].capitalize()}.** "+row["readback"],"",
           f"Parent `{row['revisions']['parent']}` and landed `{row['revisions']['fix']}`.","",
           "**Remaining obligation.** "+row["remaining"],"",
           "[First assessment]("+link(page,ROOT/row["first"])+") · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)","",
           "## Method and assistance","",row["guidedRegistration"]["observer"],"",row["firstAssistance"],"",
           "The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.",""]
    if up:=row.get("reusedUpstream"):
        lines+=["## Original upstream evidence","",
                "| Stage | Tests | Failures | Errors | Receipt |","|---|---:|---:|---:|---|"]
        for stage,v in up["runs"].items():
            lines.append(f"| {stage} | {v['tests']} | {v['failures']} | {v['errors']} | [Original log]({link(page,ROOT/v['log'])}) |")
        lines+=[""]
    if row.get("formal"):
        lines+=["## Strict checker",""]
        for side,state in row["formal"].items():
            where=" [Receipt]("+state["receipt"]+")" if state["receipt"] else ""
            lines+=[f"- {side} · {state['status']}. {state['stop'] or ''}"+where]
        lines.append("")
    if row.get("externalClientSha256"):lines+=["External client class SHA-256 `"+row["externalClientSha256"]+"`.",""]
    if row.get("durableRows"):
        lines+=["| Revision | Original driver | Native SQLite | Independent SQLite | Platform |","|---|---|---|---|---|"]
        for side,r in row["durableRows"].items():
            s=r["nulls"];lines.append(f"| {side} | {s['driver']} | {s['native']} | {s['reader']} | {s['platform']} |")
        lines.append("")
    if row.get("maven"):
        lines+=["## Competing intent","",
                "The PR description says a nonmatching profile survives unchanged. The landed implementation drops it. The maintainer's intent remains open. [PR description]("+row["url"]+")",""]
    if row["jobs"]:
        lines+=["## Registered attempts","","| Job | Queue or result | Measured step seconds |","|---|---|---:|"]
        for a in row["jobs"]:
            jobpath=ROOT/"verification/jobs"/a["job"][:4]/a["job"][4:6]/a["job"][6:8]/(a["job"]+".json")
            lines.append(f"| [{a['job']}]({link(page,jobpath)}) | {a.get('status') or a['state']} | {a.get('seconds') or '—'} |")
        lines.append("")
    if row["evidence"]:
        lines+=["## Readbacks",""]
        for path in row["evidence"]:
            lines.append(f"- [{Path(path).name}]({link(page,ROOT/path)})")
        lines.append("")
    lines+=["## Suggested refinement","",row["suggestedRefinement"],""]
    page.write_text("\n".join(lines))


def render(rows,overall,settled):
    lines=["# Guided Java PR calibration","",
           f"Ten original comparisons entered at workflow commit `62937c3f680f`. The isolated source classification reproduced all ten watcher decisions. The subsequent caller and evaluator work was guided. [Pinned submission]({link(PAGE,SUBMISSION)}) · [First decisions]({link(PAGE,HERE/'first-routing.json')}) · [Original setup]({link(PAGE,SETUP/'setup-record.md')})","",
           "| PR | First route and proposed consumer | First measurement | Final result on the original comparison | First assistance and cost |","|---|---|---|---|---|"]
    first_round=read(HERE/"first-results.json")["positions"]
    for row in rows:
        final=ROOT/row["final"]
        first=ROOT/row["first"]
        consumer=next((s["consumer"] for s in row["firstSubjects"] if s["subject"] in ("shipped-runtime","ci-build")),row["firstSubjects"][0]["consumer"])
        attempts=len(row["jobs"])
        original=first_round[row['position']-1]
        lines.append(f"| [{row['id']}]({link(PAGE,final)}) | [{row['initialRoute']}]({link(PAGE,first)}) · {consumer} | [{original['outcome']}]({link(PAGE,ROOT/original['report'])}) | **{row['outcome']}**. {row['readback'].replace('|','&#124;')} | {row['firstAssistance']} {attempts} new job attempt(s). |")
    counts=overall["primary"]
    lines+=["","## Evidence and cost","",
            f"Of 10 primary objectives, {counts.get('covered',0)} are covered, {counts.get('partial',0)} are partial, {counts.get('open',0)} are open and {counts.get('scope',0)} closed from source. The source disposition had zero runtime claims, upstream builds and proof admissions.",
            "",f"Strict product proofs established on parent {overall['strictParent']}/10, on landed {overall['strictFix']}/10, and for both sides {overall['strictPairs']}/10. {overall['originalFiniteQuestions']} separately registered observations or controls have readbacks on both original deployments. The Avro producer, Gradle fixture and historical upstream test results are reported separately.",
            "",f"The job histories contain {overall['attempts']} attempts for case observers and supplementary setup consumers. {overall['passed']} passed, {overall['failed']} ended unsuccessfully and {overall['pending']} await a collector result. Collected step times total {overall['seconds']:.1f} seconds. The initial seven ready upstream builds and the new tasks' resolver jobs have separate receipts.",
            "","The classifier had only pinned upstream changes for 10/10 positions. The author of the behavioral questions had the evaluator notes for 9/9 executable objectives. This cohort supplies no unaided caller success rate. The CLI disposition used the original classifier alone.",
            "","## Review checkpoint","",
            "The original Maven measurement refuted an unconditional reading of the landed change. Its default producer still serialized the nonmatching profile. The separate flattening assessment holds the project, controls and consumer fixed while changing the producer flag. For gRPC a production shutdown claim would need an independently observed channel termination. For Arrow an immediate release claim needs the allocator read before teardown.",
            "","The clearest missed opportunity in intake was XTable. Its first subject was CI/build users; the changed shade transformer serves a runtime ServiceLoader consumer. A regression should require an original bundled descriptor, an unchanged provider and a class-origin check.",
            "","The reusable improvement is to freeze a consumer readback and an independent control together. For binary compatibility this is a single compiled client. For durable values this is a reopened file. For the Gradle cache it is a clean output, a prior producer and an inspected class change that misses.",
            "","Source-only edits and small finite numeric domains are candidates for independent blind sampling. Binary linkage and durable persistence warrant sampling when the caller and reader checks qualify. Repeat large plugin packaging, downstream build-tool consumption, missing snapshot inputs and exceptional lifecycle observations on targeted cases before drawing broader conclusions.",
            "","The Maven review retains the competing intentions about nonmatching packaging profiles. Its Maintainer input section states the question. The setup record lists the missing Jackson snapshot and Gradle Ivy nightly, as well as the source and signature qualifications.",
            "","[Full scorecard, coverage limits, revisions and job receipts]("+link(PAGE,HERE/"results.json")+")","",
            "## Stopping point","",
            ("Reached. All ten positions have a revision-bound report and all admitted measurements have a collected outcome. Process changes and commissioning blind runs remain decisions for the review." if settled else "The ten positions and their first assessments are registered. The final scorecard awaits the outstanding measurements listed above."),""]
    PAGE.write_text("\n".join(lines))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--require-settled",action="store_true")
    ap.add_argument("--view",type=Path,help="use a previously captured jobs/pipeline.py view")
    args=ap.parse_args()
    view=read(args.view) if args.view else evidence.job_setup.queue_view()
    states={j["id"]:j for j in view["jobs"]}
    setup=read(SETUP/"setup-record.json")
    pins=read(HERE/"pins.json")
    cold=read(HERE/"first-routing.json")
    first=read(HERE/"first-assessments.json")
    members=read(SUBMISSION)["members"]
    check(len(pins)==len(cold["positions"])==len(first["positions"])==len(members)==10,"cohort denominator differs")
    rows=[]
    for i,(pin,member,decision,design) in enumerate(zip(pins,members,cold["positions"],first["positions"],strict=True),1):
        row,folder,pair=form_row(i,pin,member,decision,design,view,states,setup)
        if i==1:row["final"]=row["officialReview"]
        else:
            case_page(row,folder)
            row["final"]=path_in_repo(folder/"evidence-notes.md")
            attached=project_review.publish(ROOT,pair,view)
            check(attached.get("evidenceNotes",{}).get("sha256")==evidence.digest((folder/"evidence-notes.md").read_bytes()),"the public review lacks the case receipt")
        rows.append(row)
    attempts={a["job"]:a for row in rows for a in row["jobs"]}
    overall={"primary":dict(Counter(r["outcome"] for r in rows)),"strictParent":sum("parent" in r["strictSides"] for r in rows),
             "strictFix":sum("fix" in r["strictSides"] for r in rows),"strictPairs":sum(r["strictPair"] for r in rows),
             "originalFiniteQuestions":sum(r["finiteQuestions"] for r in rows),"attempts":len(attempts),
             "passed":sum(a.get("status")=="passed" for a in attempts.values()),"failed":sum(bool(a.get("status")) and a["status"]!="passed" for a in attempts.values()),
             "pending":sum(not a.get("status") for a in attempts.values()),"seconds":round(sum(a.get("seconds") or 0 for a in attempts.values()),1)}
    settled=overall["pending"]==0 and all(r["jobs"] or r["position"] in (1,7) for r in rows)
    payload={"schema":"guided-java-pr-calibration/v1","workflowBase":first["workflowBase"],"submission":path_in_repo(SUBMISSION),
             "classifier":cold["author"],"guidedCaller":first["guidance"],"settled":settled,"totals":overall,"positions":rows}
    evidence.write(HERE/"results.json",payload)
    render(rows,overall,settled)
    print(json.dumps(overall,sort_keys=True))
    if args.require_settled and not settled:raise SystemExit("some registered jobs have no collected result")


if __name__=="__main__":
    main()
