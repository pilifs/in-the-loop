"""Compare real collector bytes, the separately registered bindings, and fixed reader handoffs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT/"lib/python"),str(ROOT/"llm-dlc/tools")]
from lean_application import FVO, FLOOR, application_key, archive
from project_evidence import JobOutput, digest, load
import project_lean
import review_preparation

BASE = "93e4c740768c5879fa9cc39fe753a4a4b22552ea"
CODEC, FLOOR_FIRST, DIVISOR = "lean-codec-first-use","lean-threeten-first-use","lean-threeten-divisor-control"


def case(name):
    directory, = (ROOT/"verification/projects").glob("*/*/releases/*/assessments/"+name)
    return directory


def read_collector(ref):
    result = JobOutput(ROOT,ref["job"],{"where":"other-head","commit":ref["commit"]})
    if (digest(result.raw) != ref["receiptSha256"] or result.receipt["attempt"]["id"] != ref["attempt"]
            or result.receipt["sourceCommit"] != ref["source"]):
        raise ValueError("original collector identity changed")
    return result


def binding_replay(ref, directory, previous):
    reader = read_collector(ref)
    model, applications, data = project_lean.validate_attempt(
        ROOT, load(directory / "comparison.json"), load(directory / "plan.json"), reader
    )
    receipt = digest(project_lean.immutable.encoded(model))
    raw = json.loads(data["model.json"])
    if receipt != previous["model"]["sha256"] or raw["kernelExecutions"] != 0:
        raise ValueError("the binding replay did not reuse the established mathematical receipt")
    sides = {}
    for name, application in applications["sides"].items():
        original = load(directory / previous["sides"][name]["path"])
        # This migration changes the binder and its identity format. Every deployment fact and judgment must agree.
        migrated = {"schema", "applicationId", "binderSha256"}
        old_facts = {k:v for k,v in original.items() if k not in migrated}
        new_facts = {k:v for k,v in application.items() if k not in migrated}
        if (original["schema"] != "lean-java-application/v1" or application["schema"] != "lean-java-application/v2"
                or old_facts != new_facts):
            raise ValueError(f"{name}: the v2 replay changed the registered binding or its conclusion")
        sides[name] = {key:application[key] for key in ("schema", "applicationId", "revision", "status", "firstBlocker")}
    path = (directory.relative_to(ROOT) / "runs" / ref["job"] / "applications.json").as_posix()
    return {"collector":ref, "previousAttempt":previous["attempts"][-1]["attempt"], "modelReceiptSha256":receipt,
            "kernelExecutions":raw["kernelExecutions"], "binderSha256":applications["sides"]["parent"]["binderSha256"],
            "packet":{"path":path, "sha256":digest(data["applications.json"])}, "sides":sides}


def publication_replay(ref, originals):
    reader = read_collector(ref)
    path = HERE / "writer-replay.json"
    raw = reader.output(str(path.relative_to(ROOT)))
    trial = json.loads(raw)
    first = load(HERE / "publication-first.json")
    if (raw != path.read_bytes() or reader.receipt["job"]["spec"]["supersedes"] != first["job"]
            or trial["previousAttempt"] != first["attempt"] or trial["attempt"] != ref["attempt"]
            or trial["source"] != ref["source"] or reader.receipt["status"] != "passed"
            or reader.receipt["fulfillment"]["state"] != "fulfilled"
            or not all(step["network"]["enforced"] for step in reader.receipt["steps"])):
        raise ValueError("publication recovery is not bound to the original failure and collected output")
    compared = {}
    for name in (CODEC, FLOOR_FIRST):
        directory = case(name)
        pair = load(directory / "comparison.json")
        original = originals[name]
        view = {"jobs":[{"id":original["job"], "case":pair["entry"], "state":"collected",
                         "result":{"where":"other-head", "commit":original["commit"], "receiptSha256":original["receiptSha256"]}}]}
        with tempfile.TemporaryDirectory(prefix="lean-first-use-compare-") as temporary:
            work = Path(temporary)
            frozen = review_preparation.freeze(ROOT, pair, view, work / "input")
            rendered, _ = review_preparation.prepare(frozen, work / "stage", repository=ROOT)
            staged = (work / "stage" / directory.relative_to(ROOT) / "review.json").read_bytes()
        historical = (directory / "review.json").read_bytes()
        observed = trial["observations"]["secondWorkspace"]["cases"][name]
        if (rendered != json.loads(historical) or digest(staged) != observed["reviewSha256"]
                or observed["attempt"] != original["attempt"]):
            raise ValueError(f"{name}: staged review differs from the frozen first use")
        compared[name] = {"originalSha256":digest(historical), "stagingSha256":digest(staged),
                          "canonicalJsonSha256":digest(project_lean.immutable.encoded(rendered)),
                          "diagnosticFiles":observed["diagnosticFiles"], "equalJson":True}
    return {"collector":ref, "originalAttempt":first["attempt"], "evidenceSha256":digest(raw), "reviews":compared}


def cards():
    # These are paired reader handoffs. Launch preparation, elapsed job time and provider costs are separate.
    old_tool = "lib/benchmark/organic-composition/assurance.py"
    old_module = "lib/benchmark/organic-composition/threeten/FloorMod.lean"
    def previous(p):
        return subprocess.check_output(["git","-C",ROOT,"show",BASE+":"+str(p)])
    historical = {path:previous(path) for path in (old_tool,old_module,str(FLOOR))}
    rows = {}
    for failed, name in ((False,FLOOR_FIRST),(True,DIVISOR)):
        directory = case(name)
        where = str(directory.relative_to(ROOT))
        old = ("Decide whether the original fix helper is covered at divisor 86401. Read the accepted divisor from the theorem, "
               "the JAR/member guard and the archived binding. Identify the first unsatisfied premise.\n" if failed else
               "Check that floorMod86400 covers the original parent and fix helpers. Read the theorem, the JAR/member guard "
               "and the archived binding. Report the domain and both sides.\n")
        new = ("Read the fix application's first blocker at divisor 86401.\n" if failed else
               "Read the model and both original helper qualifications.\n")
        command = ["python3","jobs/lean.py","show",where]
        visible = subprocess.check_output(command,cwd=ROOT)
        fresh = (new + " ".join(command) + "\n").encode() + visible
        before = old.encode() + b"".join(historical.values())
        rows["changedDivisor" if failed else "qualifiedOriginals"] = {
            "old":{"instructions":old.strip(),"inputs":[{"path":p,"revision":BASE,"bytes":len(b),"sha256":digest(b)} for p,b in historical.items()],
                   "visibleBytes":len(before),"visibleSha256":digest(before),"caseSpecificLauncherRead":1,"newLaunchersAuthored":0},
            "new":{"instructions":new.strip(),"command":command,"stdout":visible.decode(),"visibleBytes":len(fresh),
                   "visibleSha256":digest(fresh),"caseSpecificLauncherRead":0,"newLaunchersAuthored":0},
            "reductionBytes":len(before)-len(fresh),"reductionPercent":round(100*(1-len(fresh)/len(before)),2),
            "additionalPromptedRepairTurnsInScriptedReadback":{"old":0,"new":0},
            "historicalAgentRepairTurns":None,"tokenCounts":None}
    return {"method":"UTF-8 byte lengths of the displayed instructions plus the three original files, or the new command plus its exact stdout, including line endings. Reconstructed reader handoffs, not historical message sizes or provider billing.",
            "tokenizer":"No shared installed model tokenizer was available. No byte-to-token conversion was assumed.",
            "bespokeCommands":"The old worked example already had one case-owned launcher. Both fixed readbacks authored zero launchers. The new reader uses one standard command for either outcome.",
            "cases":rows}


def run():
    refs = load(HERE/"collectors.json")
    handoff = load(HERE/"hardening-handoff.json")
    codec = case(CODEC)
    codec_plan = load(codec/"plan.json")
    reg = codec_plan["route"]["lean"]
    original = project_lean.reopen(ROOT,codec)
    model = load(codec/original["attempts"][0]["raw"])
    full = {}
    for name in (CODEC,CODEC+"-replica"):
        reader = read_collector(refs[name])
        valid, apps, data = project_lean.validate_attempt(ROOT,load(codec/"comparison.json"),codec_plan,reader)
        full[name] = {"job":reader.receipt["id"],"attempt":reader.receipt["attempt"]["id"],"modelId":valid["modelId"],
                      "validatedModelSha256":digest(project_lean.immutable.encoded(valid)),
                      "applications":{s:a["applicationId"] for s,a in apps["sides"].items()},
                      "portableBindings":{s:application_key(a) for s,a in apps["sides"].items()},
                      "sha256":digest(reader.raw),"elapsedSeconds":reader.receipt["wallSeconds"],
                      "stepSeconds":reader.receipt["steps"][0]["wallSeconds"],"privateHome":reader.receipt["steps"][0]["network"]["alone"],
                      "boundedJava":{s:{"domain":a["domain"],"shapes":a["evidence"]["counts"]["public"],
                                       "equalities":a["evidence"]["symbolicEqualities"],"jvm":a["evidence"]["originalJvm"],
                                       "status":a["status"],"firstBlocker":a["firstBlocker"]} for s,a in apps["sides"].items()}}
    first,repeat=full.values()
    if any(first[k]!=repeat[k] for k in ("modelId","validatedModelSha256","applications","portableBindings")) or first["attempt"]==repeat["attempt"]:
        raise ValueError("fresh worker did not reproduce the original evidence")
    history = []
    for ref in reg["archiveProgression"]:
        record, files = archive(ROOT,ref)
        status = record["observation"]["status"]
        seen = {name:digest(files[name]) for name in ("Bridge.lean","kernel-model.stdout","kernel-bridge.stdout")}
        history.append({**ref,"trial":record["trial"],"pipeline":"passed","bridge":status,"sha256":seen})
    if [r["bridge"] for r in history] != ["open","open","established"]:
        raise ValueError("archived kernel progression differs")
    last = history[-1]["sha256"]
    if (last["Bridge.lean"] != model["inputs"]["modules"][1]["sha256"]
            or any(last[f"kernel-{label}.stdout"] != model["logs"]["compile-"+name]["stdout"]["sha256"]
                   for label,name in (("model","StreamHash"),("bridge","Bridge")))):
        raise ValueError("archived generated source or raw compiler stdout differs")
    setup_job=load(ROOT/FVO/"setup-caller.json")["setupJob"]
    setup=JobOutput(ROOT,setup_job)
    setup_lean=json.loads(setup.output(next(p for p in setup.outputs if p.endswith("/lean.json"))))
    controls=read_collector(refs["controls"])
    summary=json.loads(controls.output(next(p for p in controls.outputs if p.endswith("/summary.json"))))
    baseline=project_lean.reopen(ROOT,case(FLOOR_FIRST));changed=project_lean.reopen(ROOT,case(DIVISOR))
    latest = read_collector(refs[DIVISOR])
    project_lean.validate_attempt(ROOT,load(case(DIVISOR)/"comparison.json"),load(case(DIVISOR)/"plan.json"),latest)
    if not (changed["run"]=="completed" and changed["attempts"][0]["kernelExecutions"]==0 and
            baseline["model"]==changed["model"] and baseline["sides"]["parent"]==changed["sides"]["parent"] and
            changed["sides"]["fix"]["applicationId"] != baseline["sides"]["fix"]["applicationId"] and
            changed["sides"]["fix"]["firstBlocker"] == "the member call requires divisor 86400"):
        raise ValueError("a changed binding did not preserve the exact mathematics and independent parent")
    rows=[{"name":r["name"],"status":r["status"],"dependencies":r["dependencies"]} for r in model["declarations"]]
    return {"schema":"lean-first-use-evaluation/v1","originalSetup":{"job":setup_job,"checks":len(setup_lean["checks"]),
            "passed":sum(c["passed"] for c in setup_lean["checks"])},"codec":{"original":history,"fresh":full,
            "matchedFinalArchivedStdoutAndSource":True,"declarations":rows},
            "threeTen":{"positive":baseline["metrics"],"changedDivisor":changed["metrics"],
                        "model":changed["model"],"sameParentApplication":changed["sides"]["parent"]["applicationId"],
                        "firstBlocker":changed["sides"]["fix"]["firstBlocker"],"attempt":changed["attempts"][0],
                        "version2Replay":binding_replay(handoff["applicationReplay"]["collector"],case(DIVISOR),changed)},
            "publicationReplay":publication_replay(handoff["publication"]["recovery"]["collector"],refs),
            "privateControls":summary,"context":cards()}


if __name__ == "__main__":
    result=run()
    (HERE/"evaluation.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:r["reductionBytes"] for k,r in result["context"]["cases"].items()}))
