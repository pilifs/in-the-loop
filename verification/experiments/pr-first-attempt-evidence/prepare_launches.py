"""Derive the three successor launch registrations from verified locks, ready tasks and original caller bytes."""
from pathlib import Path
import sys

from register import HERE, ROOT, STUDY, KEY, PINS, SIDES, archived, pin, digest, folder, load, lookup, write
sys.path.insert(0,str(STUDY))
sys.path.insert(0,str(ROOT/"examples/tools"))
import deployment
from targets import class_binding
from project_call_path import preflight


CASES = {
    1: ("adaptive-conventional", ["org.springframework.http.client.JdkClientHttpRequestFactory",
                                  "org.springframework.http.client.JdkClientHttpRequest"], ["zero_int","zero_duration"], ["control_positive"]),
    7: ("conventional", ["org.jsoup.Jsoup","org.jsoup.nodes.Element","org.jsoup.parser.Parser"],
        ["dom_names","upper_lookup","lower_lookup"], ["control_ascii"]),
    10: ("adaptive-conventional", ["io.github.resilience4j.micrometer.Timer","io.micrometer.prometheusmetrics.PrometheusMeterRegistry"],
         ["success_first_counts","failure_first_counts","success_first_registration_failures","failure_first_registration_failures"],
         ["control_failure_only_counts","control_failure_only_registration_failures"])}


def prepare(n):
    group, names, fields, controls = CASES[n]
    original = PINS[n-1]
    pair = lookup(ROOT,original["url"],original["merge"],KEY)
    directory = folder(pair)
    task = STUDY/f"tasks/{group}/{n:02}.json"
    spec = load(task)
    previous, measured = archived(group,n)
    setup = load(ROOT/original["setup"])
    readiness = {}
    roles = {"compile":spec["receipt"], "observation":spec["receipt"]}
    if n == 10:
        roles["exporter"] = next(r["key"] for r in setup["ready"] if r["case"]==pair["setup"]["case"] and r["task"]=="micrometer-configurations")
    for role,key in roles.items():
        path = ROOT/"verification/readiness/receipts"/(key+".json")
        receipt = load(path)
        readiness[role] = {"receipt":str(path.relative_to(ROOT)),"sha256":pin(path)["sha256"],"key":key,
                           "task":receipt["operation"]["describes"]["task"],"level":"builds"}
    request = {"schema":"project-caller-launch/v1","revisions":{"parent":pair["before"],"fix":pair["after"]},
               "task":pin(task),"class":spec["class"],"callerClasses":measured["callerClasses"],"jdk":measured["jdk"],
               "lock":pin(ROOT/original["lock"]),"roles":readiness,"deployments":{},"providers":{},
               "previous":previous,"fields":fields,"controls":controls,
               "originalPlan":pin(ROOT/directory.parents[1]/"plan.json"),"predictions":{}}
    for side in SIDES:
        paths, rows = deployment.original_archives(spec["receipt"],side,n,spec["modules"],spec.get("auxiliary"))
        assert rows == measured["sides"][side]["orderedArchives"]
        request["deployments"][side] = rows
        classes = request["providers"][side] = {}
        for name in names:
            internal = name.replace(".","/")
            for i,path in enumerate(paths):
                data = class_binding.read(path,internal)
                if data is not None:
                    classes[name] = {"index":i,"archive":rows[i]["sha256"],"sha256":digest(data)}
                    break
            if name not in classes:
                raise ValueError(f"{side} {name}: missing from the pinned ordered artifacts")
        actual = dict(line.split("=",1) for line in measured["sides"][side]["calls"][0]["stdout"].splitlines()
                      if not line.startswith("[") and "=" in line)
        request["predictions"][side] = {k:actual[k] for k in [*fields,*controls]}
    preflight(ROOT,request,pair)
    write(ROOT/directory/"launch.json",request)
    return {"row":f"case-{n:02}", "override":{"case":pair["entry"],"purpose":"test","workload":"generic",
            "title":f"Bind the first-attempt caller and control for {pair['url'].split('/pull/')[0].split('/')[-1]} #{pair['url'].split('/')[-1]}",
            "description":"Reopen the exact setup roles, JDK and original archives. Run the frozen consumer and independent control and record which bytes actually supplied each required class.",
            "needs":[{"job":spec["needs"]}],"environment":{"network":"none"},"requires":["java","javac"],
            "labels":{"capability":["public:jvm","class-binding"]},"resources":{"cpus":2,"memory":"1G","duration":"2m"},
            "steps":[{"name":"Read both registered original calls and their controls","phase":"test",
                      "run":f"python3 {HERE.relative_to(ROOT)}/caller_launch.py {directory}"}],
            "outputs":[{"path":str(directory/"runs"),"required":True}]}}


if __name__ == "__main__":
    rows = [prepare(n) for n in CASES]
    write(HERE/"successors.manifest.json", {"schema":"itl-job-batch/v1","batch":"first-evidence-original-callers",
          "created":lookup(ROOT,PINS[0]["url"],PINS[0]["merge"],KEY)["submittedAt"],
          "title":"Original caller-path readbacks for the three first readiness withdrawals","template":{},"rows":rows})
