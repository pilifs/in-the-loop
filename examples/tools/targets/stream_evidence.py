"""Read a collected stream arm through its registered job, original input lock and ordered deployment."""
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import tarfile

import checker_output
from targets import interval_cover, workflow


def digest(data):
    return hashlib.sha256(data).hexdigest()


def below(base, relative):
    p = (base / relative).resolve()
    if Path(relative).is_absolute() or not p.is_relative_to(base.resolve()):
        raise ValueError("record leaves its evidence directory")
    return p


def contents(path, want):
    data = path.read_bytes()
    if digest(data) != want:
        raise ValueError(f"changed receipt or input {path.name}")
    return data


def read_attempt(root, study, job, claim, registration, *, stored_handoff=False):
    """Match the sealed collector's file inventory before reading any claimed verdict."""
    repo = root.resolve()
    local = below(study, "receipts/" + job["job"])
    raw = contents(local / "result.json", job["receiptSha256"])
    result = json.loads(raw)
    if result["id"] != job["job"] or result["sourceCommit"] != job["source"]:
        raise ValueError("foreign collector or measurement revision")
    path = below(repo, job["collectorFile"])
    def object_at(revision, name, expected):
        for repository in (repo, Path.home()/"code/in-the-loop"):
            if not (repository/".git").exists():
                continue
            resolve=subprocess.run(["git","-C",str(repository),"show",revision+":"+name],capture_output=True)
            if resolve.returncode==0 and digest(resolve.stdout)==expected:
                return True
        return False
    if not stored_handoff and not (path.is_file() and digest(path.read_bytes())==job["receiptSha256"]):
        if not object_at(job["collector"],job["collectorFile"],job["receiptSha256"]):
            raise ValueError("public collector receipt unavailable at its recorded commit")
    registration_path=(study/"registration.json").relative_to(repo).as_posix()
    original_hash=digest((study/"registration.json").read_bytes())
    if stored_handoff and job.get("sourceRegistrationSha256")!=original_hash:
        raise ValueError("archived source registration is missing or differs")
    if not stored_handoff and not object_at(job["source"],registration_path,original_hash):
        raise ValueError("registration missing or different at the measurement commit")
    original_job = json.loads(below(repo,result["job"]["path"]).read_bytes())
    if digest(json.dumps(original_job, sort_keys=True).encode()) != result["job"]["sha256"] or original_job != result["job"]["spec"]:
        raise ValueError("job spec differs from the collected, canonical job identity")
    if original_job["id"] != job["job"] or original_job["steps"][0]["run"] != result["steps"][0]["run"]:
        raise ValueError("different producing command")
    if "packSha256" not in job:
        raise ValueError("attempt did not retain its observations")
    contents(local/"evidence.tar.gz",job["packSha256"])
    wanted = {o["path"][len(job["output"]):]:o for o in result["outputs"] if o["path"].startswith(job["output"])}
    with tarfile.open(local/"evidence.tar.gz") as tar:
        members = tar.getmembers()
        if (len(members)!=len(wanted) or set(tar.getnames())!=set(wanted)
                or any(not m.isfile() or "/" in m.name or m.size!=wanted[m.name]["bytes"] for m in members)):
            raise ValueError("wrong collected output inventory")
        files = {m.name:tar.extractfile(m).read() for m in members}
    if any(digest(data)!=wanted[k]["sha256"] for k,data in files.items()):
        raise ValueError("wrong implementation or observation bytes")
    attempt = json.loads(files["attempt.json"])
    if (attempt["registrationSha256"] != digest((study/"registration.json").read_bytes())
            or attempt["task"]!=claim["id"] or attempt["arm"]!=job["arm"] or attempt["trial"]!=job["trial"]):
        raise ValueError("attempt belongs to another question, arm or registration")
    argv = shlex.split(original_job["steps"][0]["run"])
    if argv[:4] != ["python3",str(study.relative_to(repo)/"measure.py"),claim["id"],job["arm"]]:
        raise ValueError("foreign observer or entry point")
    if argv[4:] != ([] if job["trial"]=="first" else ["--trial",job["trial"]]):
        raise ValueError("foreign measurement trial")
    if result["limits"]!={"cpus":1.0,"memoryLimitBytes":4*1024**3,"timeoutSeconds":600.0}:
        raise ValueError("different whole-arm resource caps")
    if "error" in attempt or result["status"]!="passed":
        return result,attempt,files
    check_binding(repo, study, registration, claim, job, attempt["binding"])
    return result,attempt,files


def check_binding(repo, study, registration, claim, job, b):
    """Validate the caller and the code reached from it, even when the caller class did not change."""
    contents(below(repo,registration["inputLock"]["path"]), registration["inputLock"]["sha256"])
    folder=next((repo/"examples").glob(claim["example"]+"-*"))
    target=json.loads((folder/"target.json").read_bytes())
    task=next(t for t in target["tasks"] if t["id"]==claim["task"])
    current=json.loads(below(folder,task["claim"]).read_bytes())
    if (current["assume"]!=claim["guard"] or current["bounds"]!=claim["bounds"]
            or current["assert"]!=b["assertion"] or (current.get("adapter") or {}).get("entry",task["target"])!=b["checkedEntry"]):
        raise ValueError("frozen numbered statement differs from this attempted statement")
    if (b["inputLock"]!=registration["inputLock"]["sha256"] or b["subject"] != claim["subject"]
            or b["checkedEntry"]!=claim["entry"] or b["guard"]!=claim["guard"] or b["bounds"]!=claim["bounds"]
            or b["jdkModulesSha256"]!=registration["jdkModulesSha256"] or b["checkerSha256"]!=registration["checkerSha256"]
            or b["task"]!=claim["task"] or b["entry"]["entry"]!=claim["entry"]):
        raise ValueError("original subject, selector, toolchain or bounds differ")
    if target["preparation"]["route"] == "fixture":
        cp=json.loads((folder/"records/partitions.json").read_bytes())[claim["side"]]["classpath"]
        if [(r["sha256"],r["role"]) for r in cp]!=[(r["sha256"],r["role"]) for r in b["classpath"]]:
            raise ValueError("foreign decoder or BOM JAR")
    else:
        rev="v"+claim["side"].replace(".","-")
        archive=next(x for x in target["preparation"]["artifacts"] if x["revision"]==rev)
        if (b["revision"] != claim["revision"] or target["history"]["revisions"][rev]["commit"]!=claim["revision"]
                or [a["sha256"] for a in b["classpath"] if a["role"]=="original"]!=[archive["sha256"]]):
            raise ValueError("released classpath or Revision differs")
        if job["trial"] in ("setup-class", "confirm-setup", "whole-setup", "kernel-identity", "kernel-congruence"):
            spec = json.loads((study / "setup-caller.json").read_bytes())
            if claim["id"] not in spec["cases"] or b["entry"]["classSha256"] != spec["classSha256"]:
                raise ValueError("original setup caller class differs")
        if job["trial"] in ("numbered-observer","paired-replay"):
            paired=job["trial"]=="paired-replay"
            spec = json.loads((study / ("paired-observer.json" if paired else "numbered-observer.json")).read_bytes())["targets"][claim["example"]]
            manifest=folder/"target.json" if paired else study/"numbered-targets"/(claim["example"]+".json")
            contents(manifest, spec["numberedTargetSha256"])
            contents(below(folder, spec["driver"]), spec["driverSha256"])
            contents(folder / "controls/replay.py", spec["oracleSha256"])


def ranges(attempt, claim, files, expected):
    b=attempt["binding"]
    scope=workflow.canonical_digest(b)
    target=b["checkedEntry"].split("(")[0]+"(int)"
    def inspect(leaf,cell):
        execution=leaf["execution"]
        raw=files[execution["stdout"]]
        if digest(raw)!=execution["stdoutSha256"]:
            raise ValueError("substituted leaf receipt")
        if execution["status"]!="exited":
            return "open", execution["status"]
        decoded,ended=checker_output.wire.read(raw.decode(),"prove",execution["exit"],rows=1)
        if not ended.ok:
            return "open",ended.reason
        return interval_cover.leaf_status(decoded.outcomes[0],execution["exit"],target,
                     {"assume":claim["guard"],"assert":b["assertion"],"bounds":claim["bounds"]},cell)
    result=interval_cover.qualify(claim["guard"],attempt["cells"],expected,scope,attempt["leaves"],inspect)
    if result!=attempt["observation"]:
        raise ValueError("leaf replay differs from published result")
    return result


def handoff(folder, plan, name):
    """The evidence index is local to the numbered target. Bind even a displayed residual to its frozen claim."""
    path=folder/"records/stream-evidence.json"
    if not path.is_file():
        return None
    entry=json.loads(path.read_bytes()).get("tasks",{}).get(name)
    if entry is None:
        return None
    root=folder.parent.parent
    still=workflow.canonical_digest(plan.claim)
    if entry["claimDigest"]!=still:
        return {"status":"open","reason":"frozen numbered claim changed"}
    try:
        if digest((folder/"target.json").read_bytes()) != entry["targetSha256"]:
            raise ValueError("numbered target deployment changed")
        index=below(root,entry["comparison"])
        dataset=json.loads(contents(index,entry["comparisonSha256"]))
        record=dataset["claims"][name]
        if record["task"]!=name or str(record["example"])!=plan.example:
            raise ValueError("foreign target row")
        for ref in record["sources"]:
            contents(below(root,ref["path"]),ref["sha256"])
        # A refreshed page and its index cannot turn a foreign raw packet into evidence.
        study = index.parent
        registration = json.loads((study/"registration.json").read_bytes())
        table = json.loads(contents(study/"collected.json", entry["collectorIndexSha256"]))
        inventory = {row["job"]: row for row in table["jobs"]}
        questions = {row["id"]: row for row in registration["claims"]}
        question = questions[name]
        for arm, records in record["methods"].items():
            for observed in records:
                job = inventory[observed["job"]]
                other = questions[job["task"]]
                if (job["arm"] != arm or other["example"] != question["example"]
                        or (arm == "jvm" and other["side"] != question["side"])
                        or (arm not in ("jvm", "controls", "pilots", "kernel", "pair-replay") and other["id"] != name)):
                    raise ValueError("another deployment's evidence was attached to this task")
                if job.get("packSha256"):
                    _, attempt, files = read_attempt(root, study, job, other, registration, stored_handoff=True)
                    if arm == "ranges" and "cells" in attempt:
                        mapping = json.loads(contents(folder / "records/stream-intervals.json", entry["intervalSha256"]))
                        check = ranges(attempt, other, files, mapping["cells"])
                        if check["provedSelectors"] != observed.get("covered") or check["status"] != observed["status"]:
                            raise ValueError("the raw interval results disagree with the displayed coverage")
                    if arm == "transition" and observed["status"] == "checked transitions and caller":
                        if (digest(files["transition.smt2"]) != observed["formulaSha256"]
                                or files["z3.stdout"].decode().splitlines() != ["unsat"] * observed["obligations"]
                                or observed["counts"] != attempt["counts"]):
                            raise ValueError("the retained state-transition certificate is incomplete")
        return {"status":record["qualified"],"reason":record["firstOpen"],"review":entry["review"],
                "comparison":entry["comparison"],"methods":record["methods"]}
    except (ValueError, OSError, KeyError, TypeError, IndexError, StopIteration, tarfile.TarError) as exc:
        return {"status":"open","reason":str(exc)}
