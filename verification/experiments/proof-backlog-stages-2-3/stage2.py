"""Execute one frozen Stage 2 card in a runner export. Keep the original receipts intact."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from intake import HERE, INDEX, ROOT, read, require, sha
from targets import interfaces, route, sidecar, workflow
from backlog_product import check

OLD = HERE.parent / "jvmcontract-18"
sys.path.insert(0, str(OLD))


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n")


def jackson(card, folder, out, result, work):
    import pr_gates as gates
    registry = OLD / "deployments.json"
    key = "jackson-1698" if card == "R01" else "jackson-1772"
    spec = read(registry)[key]
    plan = read(folder/"plan.json")
    require(spec["revisions"] == plan["revisions"], "different pins")
    for side, deploy in spec["sides"].items():
        require([e["sha256"] for e in deploy["jars"]] ==
                [e["sha256"] for e in read(folder/"original-deployment.json")["orderedClasspaths"]["pins"][side]],
                "changed archive order")
    result.update(deploymentSha256=sha(registry), sides={})
    if card == "R01":
        require(spec["assume"] == plan["route"]["formalAttempt"]["assume"], "changed spelling guard")
        gates.run(key, spec, work, result)
    else:
        # Only borrow the locked archives from the prefixed-builder gate.
        require(sha(folder/"plan.json") == sha(folder/"plan-revisions/1.plan.json"), "not revision 1")
        task, = [x for x in read(folder/"public/target.json")["tasks"] if x["id"] == "reject-negative-length-fix"]
        claim = read(folder/"public"/task["claim"])
        registered = plan["route"]["formalAttempt"]
        require(registered["assume"] == claim["assume"] and registered["assert"] == claim["assert"] == "result"
                and task["target"] == "EmptyBuilderRejectsNegativeLength#rejects(I)Z", "other question")
        job = next(a["job"] for a in read(folder/"review.json")["attempts"]
                   if (folder/"runs"/a["job"]/"native-fix.json").exists())
        prior = read(folder/"runs"/job/"native-fix.json")
        home = Path(spec["jdk"]).expanduser()
        require(sha(home/"release") == spec["jdkReleaseSha256"], "JDK changed")
        cp = {s: gates.original(d["jars"]) for s, d in spec["sides"].items()}
        classes = work/"caller"
        gates.prepare(folder/"public/caller", classes, home, cp["parent"], prior["callerClassSha256"])
        spec = dict(entry=registered["entry"], main=registered["replay"]["main"],
                    timeout=60, unwind=claim["bounds"]["unwind"], array=claim["bounds"]["maxArrayLength"])
        result.update(entry=task["target"], caller=prior["callerClassSha256"], registration=sha(folder/"plan.json"))
        for side, path in cp.items():
            obs = [gates.jvm_read(spec, home, classes, path, args) for args in registered["replay"]["inputs"]]
            result["sides"][side] = {"jvm": obs}
            require(obs == [side == "fix"]*2, "changed JVM readback on "+side)
        fix = result["sides"]["fix"]
        for name, guard, assertion in (("claim", claim["assume"], "result"), ("positive", "offset == 0", "result"),
                                       ("negative", "offset == 0", "!result")):
            fix[name] = gates.measure(spec, classes, home, cp["fix"], work / ("fix"+name), guard, assertion)
        fix["controlsPassed"] = (fix["positive"]["verdict"] == "verified" and fix["negative"]["verdict"] == "violation"
                                 and all("firstBlocker" not in fix[k] for k in ("positive", "negative")))
        fix["qualified"] = fix["controlsPassed"] and "firstBlocker" not in fix["claim"]
    for path in work.glob("*/proof.json"):
        shutil.copyfile(path, out/(path.parent.name+".json"))


def numbered(p, folder, out, result, work):
    example = read(folder / "example.json")
    target = sidecar.load(folder, example)
    shared = {}
    result["tasks"] = {}
    for name in p["tasks"]:
        task = result["tasks"][name] = {}
        if p["id"] == "G04":
            import controls
            task.update(controls.induction("337-" + name))
            continue
        old, = [r for r in p["historical"] if r["claim"] == name]
        plan = route.resolve(folder, example, target, name)
        require(workflow.inputs_key(plan) == old["inputsKey"] and plan.engine == "native" and plan.gaps == "strict", name)
        where = folder / "receipts" / name
        journals = where/"executions"
        before = set(journals.glob("*"))
        receipt = route.run(folder, example, target, name, work, shared=shared,
                            checker_seconds=120 if p["id"] == "G02" else None)
        task.update(inputsKey=old["inputsKey"], claim=plan.claim["key"], expected=plan.expected)
        for path in set(journals.glob("*")) - before:
            shutil.copytree(path, out/name/"executions"/path.name)
            j = read(path/"attempt.json")
            task.update(execution=path.name, started="checkerEvidence" in j, seconds=j.get("checkerSeconds"),
                        usage=j.get("usage"), firstBlocker=j.get("firstBlocker"))
        if isinstance(receipt, interfaces.Unsupported):
            task.update(firstBlocker=receipt.describe(), status="withheld")
        else:
            source = (folder / receipt.path).parent
            shutil.copytree(source, out/name/receipt.attempt)
            task.update(status=receipt.status, receipt=str(Path(name)/receipt.attempt/"result.json"),
                        sha256=sha(source/"result.json"))
        dump(out/"summary.json", result)


def main(card):
    p, = [r for r in read(INDEX)["positions"] if r["id"] == card and r["stage"] == 2]
    folder = ROOT/p["predecessor"]
    out = HERE/"runs"/card
    out.mkdir(parents=True)
    result = dict(card=card, job=os.environ["VERIFY_JOB_ID"], source=os.environ["VERIFY_SOURCE_COMMIT"])
    try:
        result["product"] = check(induction=card == "G04")
        for binding in p["bindings"]:
            require(sha(ROOT/binding["path"]) == binding["sha256"], binding["path"])
        with tempfile.TemporaryDirectory() as tmp:
            if card in ("R01", "R02"):
                jackson(card, folder, out, result, Path(tmp))
            else:
                numbered(p, folder, out, result, Path(tmp))
    except Exception as error:
        result.update(firstBlocker=str(error)[:600])
        raise
    finally:
        dump(out/"summary.json", result)


if __name__ == "__main__":
    main(sys.argv[1])
