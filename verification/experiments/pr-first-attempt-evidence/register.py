"""Register disclosed successor claims against the original Transfer-20 materials and collectors."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STUDY = HERE.parent / "java-pr-proof-transfer-20"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
from project_evidence import JobOutput, digest, load, write
from project_pr import folder, lookup
from project_first_evidence import VERSION, IMPLEMENTATION

BASELINE = "3491ea2127f8e0483d87de6f547322926d324109"
KEY = "first-evidence-v1"
SIDES = ("parent", "fix")
ROWS = load(STUDY / "jobs.json")
PINS = load(STUDY / "inputs.json")
MATCHED = load(STUDY / "matched/matched.json")


def pin(path):
    return {"path": str(path.relative_to(ROOT)), "sha256": digest(path.read_bytes())}


def archived(group, n):
    row = next(r for r in ROWS[group] if r["position"] == n)
    receipt = load(ROOT / row["collector"])
    assert digest((ROOT / row["collector"]).read_bytes()) == row["collectorSha256"]
    return {"job":row["job"],"source":row["source"],"receiptSha256":row["collectorSha256"],
            "commands":[s["run"] for s in receipt["job"]["spec"]["steps"]],
            "output":row["measurement"],"outputSha256":row["measurementSha256"]}, load(ROOT/row["measurement"])


def remaining(*environment, schedules=(), symbolic=()):
    return {"symbolicInputs":list(symbolic), "schedules":list(schedules), "environment":list(environment)}


def finite(n):
    registered = MATCHED[n-1]
    collector, raw = archived("matched", n)
    fields = {3:"validTokensLimitAndClose", 4:"validArrayAndExplicitClose", 5:"bulkMatchesRepeatedPut",
              7:"nameAndValuesMatch", 8:"documentOrFragmentStructure", 9:"independentCopy",
              10:"bothPrometheusCountsAndLabels", 11:"inBudgetAllocationAndList"}
    return {"profile":"finite-selector/v1", "claim":"matched-domain", "control":"matched-oracle",
            "scope":registered["independent_oracle"], "challenge":"A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.",
            "collector":collector, "task":pin(STUDY / "tasks" / "matched" / f"{n:02}.json"),
            "driver":pin(STUDY / "matched" / registered["source"]), "registration":pin(STUDY / "matched/matched.json"),
            "gradeRevision":BASELINE, "grades":pin(STUDY/"engine-grades.json"), "field":fields[n],
            "class":registered["class"], "guard":registered["guard"], "jdk":raw["jdk"], "callerClasses":raw["callerClasses"],
            "deployments":{s:digest(json.dumps(raw["sides"][s]["orderedArchives"],sort_keys=True).encode()) for s in SIDES},
            "prediction":{s:all(registered["replay_expected_from_source"]["merge" if s=="fix" else s]) for s in SIDES},
            "remaining":remaining("Other deployments and histories outside this driver require separate evidence."),
            "role":"Preservation" if not registered["central_driver_provided"] else "Intent"}


def bytecode(n):
    collector, raw = archived("assurance", n)
    sides = {s:raw["originals"][s]["result"] for s in SIDES}
    fix = sides["fix"]
    directory = STUDY / ("assurance13" if n == 13 else "assurance")
    rule = {"collector":collector, "claim":"checked-method","control":"rule-control","role":"Intent",
            "checker":[pin(directory/name) for name in fix["checker"]],
            "originals":pin(directory/("pin13.json" if n == 13 else "pins.json")),
            "prediction":{"parent":False,"fix":True}}
    if n == 13:
        rule["evaluator"] = [pin(directory/"run_job.py")]
        rule["entry"] = [str((directory/"run_job.py").relative_to(ROOT))]
        rule.update(profile="signed-offset/v1", scope="Abbreviation of the fixed 16-character string at width ten for every nonpositive Java int offset.",
            challenge="A widened subtraction that first truncates to int can match the ordinary offsets but select the wrong suffix at the lowest 17. Check the signed partition and the independent boundary calls.",
            method="org/apache/commons/lang3/StringUtils.abbreviate(Ljava/lang/String;II)Ljava/lang/String;",
            guard=fix["domain"], caller=fix["caller"], assumptions=fix["assumptions"], witnessOffsets=[-2147483648,-2147483632,-2147483631,-1,0],
            classes={s:v["classSha256"] for s,v in sides.items()},
            methods={s:{m["method"]:m["codeSha256"] for m in v["methods"]} for s,v in sides.items()},
            remaining=remaining(fix["scope"]))
    else:
        rule["evaluator"] = [pin(STUDY/"assurance_job.py"),pin(directory/"SeedObservers.java"),pin(directory/"patch_variant.py")]
        rule["entry"] = [str((STUDY/"assurance_job.py").relative_to(ROOT)),"20"]
        observed = json.loads(next(s["stdout"] for s in raw["steps"] if s["step"] == "p20-omit-last original"))
        rule.update(profile="nested-search/v1", scope=fix["statement"], statement=fix["statement"], pinKey="20",
            challenge="A scalar search or a loop omitting the last candidate passes easy examples. Check the nested descriptor, loop body and the independently observed last-candidate control.",
            method="com/google/common/primitives/Ints.indexOf:([I[III)I", variant="p20-omit-last",
            guard={s:v["domain"] for s,v in sides.items()}, assumptions=[fix["condition"], *fix["trusted"]],
            classes={s:v["classes"] for s,v in sides.items()}, methods={s:v["methodEvidence"] for s,v in sides.items()},
            callerSha256=observed["driverSha256"], originalControlClass=observed["loadedClassSha256"], remaining=remaining(fix["limits"]))
    return rule


def store_reopen():
    collector, raw = archived("reproduction",19)
    spec = STUDY/"tasks/reproduction/19.json"
    return {"profile":"clean-reopen/v1","claim":"fresh-reopen","control":"unchanged-sentinel","role":"Preservation",
            "scope":"A fresh read-only JVM reopens the store after two clean commits and reads the final value.",
            "challenge":"A force preceding the final write can produce the same clean readback. The retained independent sentinel and synthetic event permutations distinguish these questions.",
            "collector":collector, "task":pin(spec),"driver":pin(STUDY/load(spec)["source"]),"callerClasses":raw["callerClasses"],
            "deployments":{s:digest(json.dumps(raw["sides"][s]["orderedArchives"],sort_keys=True).encode()) for s in SIDES},
            "readback":"R19 read freshVm=true phase=two sentinel=orchard-451 temporary=absent keys=3","sentinel":"orchard-451",
            "orderControl":"R19 synthetic permutations=6 accepted=1 rejected=5 staleSync=rejected freshSync=accepted",
            "prediction":dict.fromkeys(SIDES,True),"remaining":remaining("Original write/force order and crash durability require a new original implementation observation.")}


def sensitivity(n):
    if n == 3:
        return {"profile":"diagnostic-limit/v1","alternatives":["honors-limit","reads-limit-only"],
                "alternative":"An implementation can read the configured limit and retain ordinary diagnostic spelling while ignoring the display limit.",
                "observation":"displayed length at the configured synthetic limit","independentControl":"unchanged short diagnostic",
                "weak":"configurationRead","distinguishing":"displayedLength","controlField":"ordinaryLabel","expectedControl":"ok",
                "fixture":{"label":"ordinary sample","limit":4,"ordinary":"ok"},
                "remainingQuestion":"The retained original JVM driver parsed valid input. A receipt of the original public diagnostic would establish how that deployment applied the limit."}
    if n == 19:
        return {"profile":"write-force-order/v1","alternatives":["write-then-force","force-then-write"],
                "alternative":"Swapping a write and force preserves the final clean read and sentinel.",
                "observation":"which value had been written when force occurred","independentControl":"unchanged sentinel",
                "weak":"cleanRead","distinguishing":"forcedValue","controlField":"sentinel","expectedControl":"orchard-451",
                "fixture":{"value":"two","sentinel":"orchard-451","histories":{"write-then-force":["write","force"],"force-then-write":["force","write"]}},
                "remainingQuestion":"Qualify ordering only after instrumenting writes and forces on the original store. Crash durability also needs a defined crash model."}


def fresh(n, view):
    case = ROOT/folder(lookup(ROOT,PINS[n-1]["url"],PINS[n-1]["merge"],KEY))
    direct = n == 8
    batch = "first-evidence-call-path" if direct else "first-evidence-original-callers"
    row = "direct-parser" if direct else f"case-{n:02}"
    job = load(ROOT/"verification/batches"/(batch+".json"))["rows"][row]["current"]
    found = next((r for r in view.get("jobs", []) if r["id"] == job), {})
    if not found.get("result") or found["result"].get("where") in ("staged","staged-elsewhere"):
        raise ValueError(f"{job}: awaiting the committed collector receipt")
    read = JobOutput(ROOT,job,found["result"])
    if read.receipt["status"] != "passed":
        raise ValueError(f"{job}: {read.receipt['summary']}")
    path = case.relative_to(ROOT)/"runs"/job/("call-path.json" if direct else "launch.json")
    binding = {"job":job,"source":read.receipt["sourceCommit"],"receiptSha256":digest(read.raw),
               "commands":[s["run"] for s in read.receipt["job"]["spec"]["steps"]],"output":str(path),
               "outputSha256":read.outputs[str(path)]["sha256"]}
    location = found["result"]
    commit = location.get("commit") if location.get("where") == "other-head" else None
    saved = case / "plan.json"
    if saved.is_file():
        for rule in load(saved).get("firstEvidence", {}).get("rules", []):
            previous = rule["collector"]
            if previous["job"] == job and previous["receiptSha256"] == binding["receiptSha256"]:
                # The same collector can later land here or be visible on several heads.
                commit = previous.get("collectionCommit")
                break
    if commit:
        binding["collectionCommit"] = commit
    scopes = {1:"Both public zero-timeout setters allow the calibrated delayed GET to complete on the fixed revision.",
              7:"The original HTML caller distinguishes the two registered non-ASCII DOM names on the fixed revision.",
              8:"The direct parser completes the registered nested-template document and the closed-template control.",
              10:"The public scrape exposes both outcome series in either registration order on the fixed revision."}
    return {"profile":"bound-call/v1","claim":"consumer-change","control":"consumer-control","role":"Intent",
            "scope":scopes[n],"launch":pin(case/("call-path.json" if direct else "launch.json")),"collector":binding,
            "challenge":{1:"A fixture returning immediately could hide an immediate timeout. Preserve the independent positive-timeout result.",
                         7:"An ASCII-only observer can miss a non-ASCII identity change. The independent ASCII DOM lookup must still agree.",
                         8:"Requiring the facade rejects a valid direct parser call. The closed template must retain its documented shell.",
                         10:"Accepting the first registered series hides loss of the second. Reverse registration order and retain the single-failure control."}[n],
            "remaining":remaining("Additional histories in the original plan require their own observations."),
            "prediction":dict.fromkeys(SIDES,True)}


def plan_for(n, rules):
    pin_row = PINS[n-1]
    pair = lookup(ROOT, pin_row["url"], pin_row["merge"], KEY)
    directory = ROOT / folder(pair)
    prior = directory.parents[1]
    original = load(prior/"plan.json")
    subject, = [r["id"] for r in load(directory/"routing.json")["rows"] if r["subject"]=="shipped-runtime"]
    revisions = {"parent":pair["before"],"fix":pair["after"]}
    claims = []
    for rule in rules:
        rule["revisions"] = revisions
        for ident,role,statement in ((rule["claim"],rule["role"],rule["scope"]),
                                     (rule["control"],"Control",rule.get("controlStatement","The separately registered control agrees with the original observations on both revisions."))):
            claims.append({"id":ident,"role":role,"statement":statement,"subjectId":subject,"domain":rule["scope"],
                "basis":rule["challenge"],"falsifier":rule["challenge"],"control":rule["control"]})
    if not any(c["role"]=="Intent" for c in claims):
        claims.insert(0,{"id":"central","role":"Intent","statement":original["summary"],"subjectId":subject,
                         "basis":"Original independent Transfer-20 question.","domain":"The original change question.",
                         "falsifier":"An observation of the actual policy or ordering on the original deployment.",
                         "control":claims[-1]["control"],"blocker":"The registered readback measures preservation alone."})
    plan = {"schema":"project-review-plan/v1","url":pair["url"],"assessment":KEY,"routingSha256":pair["routingSha256"],
            "revisions":revisions, "summary":original["summary"],"claims":claims,"questions":original.get("questions",[]),
            "originalPlan":pin(prior/"plan.json"),"firstEvidence":{"version":VERSION,"implementationSha256":IMPLEMENTATION,"rules":rules},
            "limitations":["Disclosed successor assessment. Original first attempts retain their frozen scores."]}
    if extra := sensitivity(n):
        plan["observerChallenge"] = extra
    if (directory/"launch.json").is_file():
        plan["callPath"] = pin(directory/"launch.json")
        selected = next((r["collector"] for r in rules if r["profile"]=="bound-call/v1"),None)
        if selected:
            plan["callPath"]["receipt"] = {"job":selected["job"],"sha256":selected["receiptSha256"],"output":selected["output"],
                **({"location":{"where":"other-head","commit":selected["collectionCommit"]}} if selected.get("collectionCommit") else {})}
    ready = load(ROOT/pair["setup"]["record"])["ready"]
    task = next(r for r in ready if r["case"] == pair["setup"]["case"] and r["task"] == ("mvstore-build" if n==19 else "landed-tests"))
    prepared = load(ROOT/task["operation"])
    jdk_id = "tool:" + prepared["describes"]["jdk"]
    tool = next(e for e in load(ROOT/prepared["lock"]["file"])["entries"] if e["id"] == jdk_id)
    need = {"task":task["task"], "match":"exact","version":tool["release"].get("JAVA_RUNTIME_VERSION",tool["release"]["JAVA_VERSION"]),
            "vendor":tool["release"]["IMPLEMENTOR"],"treeSha256":tool["tree"]["sha256"]}
    plan["environments"] = {role:dict(need) for role in ("compile","observation")}
    target = directory / "plan.json"
    if (directory / "review.json").is_file():
        if not target.is_file() or load(target) != plan:
            raise ValueError(f"{pair['url']}: published plan differs; use project_plan.py revise for a successor")
    else:
        write(target, plan)
    return directory


if __name__ == "__main__":
    from project_evidence import job_setup
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collected", action="store_true", help="require the four collected original caller jobs")
    args = parser.parse_args()
    view = job_setup.queue_view()
    for n in (1,3,4,5,7,8,9,10,11,13,19,20):
        rules = []
        if n <= 12 and MATCHED[n-1]["source"]:
            rules.append(finite(n))
        if n in (13,20):
            rules.append(bytecode(n))
        if n == 19:
            rules.append(store_reopen())
        if n in (1,7,8,10) and (view or args.collected):
            rules.append(fresh(n,view))
        if rules:
            print(plan_for(n,rules).relative_to(ROOT))
